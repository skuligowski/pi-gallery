import os
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import indexer.main
import indexer.media_work
from app.main import create_app
from db import connect
from media import thumbnail_path

RED, BLUE = (220, 20, 20), (20, 20, 220)
FILE_DATE = "2023-01-02T03:04:05Z"


@pytest.fixture
def client(drive: Path) -> Iterator[TestClient]:
    with TestClient(create_app()) as client:
        yield client


def ffmpeg(*arguments: str | Path) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *arguments], check=True)


def write_video(
    path: Path,
    *,
    seconds: float = 2,
    codec: str = "libx264",
    tags: dict[str, str] | None = None,
) -> Path:
    """A wide video in HD colours, red on the left and blue on the right."""
    halves = [f"color=0x{bytes(c).hex()}:s=320x360:d={seconds}" for c in (RED, BLUE)]
    joined = "[0][1]hstack,scale=out_color_matrix=bt709,format=yuv420p"
    metadata = [
        part for tag in (tags or {}).items() for part in ("-metadata", "=".join(tag))
    ]
    ffmpeg(
        *["-f", "lavfi", "-i", halves[0], "-f", "lavfi", "-i", halves[1]],
        *["-filter_complex", joined, "-c:v", codec, "-colorspace", "bt709"],
        *["-movflags", "use_metadata_tags", *metadata, path],
    )
    os.utime(path, (1672628645, 1672628645))
    return path


def index() -> int:
    """Queue a scan and do all work; return the exit code."""
    indexer.main.enqueue()
    try:
        indexer.main.run()
    except SystemExit as stop:
        assert isinstance(stop.code, int)
        return stop.code
    return 0


def tasks() -> list[tuple[str, str, str | None]]:
    """File name, state and reason of each video task."""
    with connect() as connection:
        rows = connection.execute(
            "SELECT key, state, reason FROM queue_tasks "
            "WHERE type = 'video' ORDER BY id"
        ).fetchall()
    return [(key.partition("/")[2], state, reason) for key, state, reason in rows]


def listed(client: TestClient) -> dict[str, dict[str, Any]]:
    """The files in the drive, as the API returns them."""
    root = client.get("/api/drives").json()[0]["directoryId"]
    files = client.get(f"/api/directories/{root}").json()["files"]
    return {file["name"]: file for file in files}


def thumbnail(client: TestClient, name: str) -> Path:
    root = client.get("/api/drives").json()[0]["directoryId"]
    return thumbnail_path(root, name)


def is_close(pixel: object, colour: tuple[int, int, int]) -> bool:
    assert isinstance(pixel, tuple)
    return all(abs(a - b) < 12 for a, b in zip(pixel, colour, strict=True))


@pytest.mark.parametrize("codec", ["libx264", "libx265"])
def test_a_video_gets_a_square_thumbnail_and_no_preview(
    client: TestClient, drive: Path, codec: str
) -> None:
    location = {"com.apple.quicktime.location.ISO6709": "+43.5081+016.4402/"}
    video = write_video(drive / "a.MOV", codec=codec, tags=location)
    before = (video.read_bytes(), video.stat().st_mtime_ns)
    assert index() == 0

    file = listed(client)["a.MOV"]
    assert file["previewUrl"] is None
    assert client.get(file["thumbnailUrl"]).status_code == 200
    with Image.open(thumbnail(client, "a.MOV")) as image:
        assert (image.format, image.size) == ("WEBP", (400, 400))
        assert is_close(image.convert("RGB").getpixel((20, 200)), RED)
        assert is_close(image.convert("RGB").getpixel((380, 200)), BLUE)
    assert b"43.5081" not in thumbnail(client, "a.MOV").read_bytes()
    assert (video.read_bytes(), video.stat().st_mtime_ns) == before


def test_rotated_and_very_short_videos_get_an_upright_thumbnail(
    client: TestClient, drive: Path, tmp_path: Path
) -> None:
    flat = write_video(tmp_path / "flat.mp4", seconds=0.5)
    # Turned a quarter clockwise to view.
    ffmpeg("-display_rotation", "-90", "-i", flat, "-c", "copy", drive / "up.mp4")
    assert index() == 0

    with Image.open(thumbnail(client, "up.mp4")) as image:
        assert is_close(image.convert("RGB").getpixel((200, 20)), RED)
        assert is_close(image.convert("RGB").getpixel((200, 380)), BLUE)


def test_the_date_inside_a_video_is_used_when_it_makes_sense(
    client: TestClient, drive: Path
) -> None:
    utc = "2024-07-12T12:03:22Z"
    apple = {"com.apple.quicktime.creationdate": "2024-07-12T14:03:22+0200"}
    write_video(drive / "iphone.mov", tags={"creation_time": utc} | apple)
    write_video(drive / "android.mp4", tags={"creation_time": utc})
    write_video(drive / "unset.mp4", tags={"creation_time": "1970-01-01T00:00:00Z"})
    write_video(drive / "none.mp4")
    assert index() == 0

    assert {name: file["takenAt"] for name, file in listed(client).items()} == {
        "iphone.mov": "2024-07-12T14:03:22",
        "android.mp4": utc,
        "unset.mp4": FILE_DATE,
        "none.mp4": FILE_DATE,
    }


def test_a_damaged_video_fails_alone_and_is_tried_again(
    client: TestClient, drive: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    good = write_video(drive / "good.mp4").read_bytes()
    (drive / "cut.mp4").write_bytes(good[:200])
    assert index() == 1

    found = {name: (state, reason) for name, state, reason in tasks()}
    assert found["good.mp4"] == ("done", None)
    assert found["cut.mp4"][0] == "failed" and found["cut.mp4"][1]
    assert listed(client)["cut.mp4"]["thumbnailUrl"] is None
    assert not thumbnail(client, "cut.mp4").exists()
    printed = capsys.readouterr().out
    assert "/cut.mp4: failed: " in printed
    assert "video: 1 done, 1 failed" in printed

    (drive / "cut.mp4").write_bytes(good)
    assert index() == 0
    assert tasks()[2:] == [("cut.mp4", "done", None)]


def test_a_video_that_takes_too_long_fails(
    drive: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_video(drive / "slow.mp4")
    monkeypatch.setattr(indexer.media_work, "TIMEOUT_SECONDS", 0.001)
    assert index() == 1
    ((_, state, reason),) = tasks()
    assert state == "failed" and "took longer" in str(reason)


def test_only_a_changed_video_is_processed_again(drive: Path) -> None:
    video = write_video(drive / "a.mp4")
    assert index() == 0
    assert index() == 0
    assert len(tasks()) == 1

    os.utime(video, ns=(1, 1))
    assert index() == 0
    assert len(tasks()) == 2
