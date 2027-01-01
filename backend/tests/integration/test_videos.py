import os
import struct
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import av
import pytest
from fastapi.testclient import TestClient
from PIL import Image

import indexer.main
import indexer.media_work
from app.main import create_app
from db import connect
from media import preview_path, thumbnail_path

RED, BLUE = (220, 20, 20), (20, 20, 220)
FILE_DATE = "2023-01-02T03:04:05Z"


@pytest.fixture
def client(drive: Path) -> Iterator[TestClient]:
    with TestClient(create_app()) as client:
        yield client


def write_video(
    path: Path,
    *,
    seconds: float = 2,
    codec: str = "libx264",
    tags: dict[str, str] | None = None,
) -> Path:
    """A wide video in HD colours, red on the left and blue on the right."""
    picture = Image.new("RGB", (640, 360), RED)
    picture.paste(BLUE, (320, 0, 640, 360))
    frame = av.VideoFrame.from_image(picture).reformat(
        format="yuv420p", dst_colorspace="ITU709"
    )
    options = {"movflags": "use_metadata_tags"}
    with av.open(path, "w", options=options) as container:
        container.metadata.update(tags or {})
        stream = container.add_stream(codec, rate=10)
        assert isinstance(stream, av.VideoStream)
        context = stream.codec_context
        context.width, context.height, context.pix_fmt = 640, 360, "yuv420p"
        context.colorspace = 1  # HD
        for number in range(int(seconds * 10)):
            frame.pts = number
            container.mux(stream.encode(frame))
        container.mux(stream.encode())
    os.utime(path, (1672628645, 1672628645))
    return path


def turn_clockwise(video: Path) -> None:
    """Say in the file, as phones do, that it must be turned a quarter to view."""
    data = bytearray(video.read_bytes())
    matrix = data.index(b"tkhd") + 44
    data[matrix : matrix + 36] = struct.pack(
        ">9i", 0, 0x10000, 0, -0x10000, 0, 0, 0, 0, 0x40000000
    )
    video.write_bytes(data)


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


def preview(client: TestClient, name: str) -> Path:
    root = client.get("/api/drives").json()[0]["directoryId"]
    return preview_path(root, name)


def is_close(pixel: object, colour: tuple[int, int, int]) -> bool:
    assert isinstance(pixel, tuple)
    return all(abs(a - b) < 12 for a, b in zip(pixel, colour, strict=True))


@pytest.mark.parametrize("codec", ["libx264", "libx265"])
def test_a_video_gets_a_square_thumbnail_and_an_uncropped_preview(
    client: TestClient, drive: Path, codec: str
) -> None:
    location = {"com.apple.quicktime.location.ISO6709": "+43.5081+016.4402/"}
    video = write_video(drive / "a.MOV", codec=codec, tags=location)
    before = (video.read_bytes(), video.stat().st_mtime_ns)
    assert index() == 0

    file = listed(client)["a.MOV"]
    for url in [file["thumbnailUrl"], file["previewUrl"]]:
        assert client.get(url).status_code == 200
    with Image.open(thumbnail(client, "a.MOV")) as image:
        assert (image.format, image.size) == ("WEBP", (400, 400))
        assert is_close(image.convert("RGB").getpixel((20, 200)), RED)
        assert is_close(image.convert("RGB").getpixel((380, 200)), BLUE)
    with Image.open(preview(client, "a.MOV")) as image:
        # Not enlarged.
        assert (image.format, image.size) == ("WEBP", (640, 360))
        assert is_close(image.convert("RGB").getpixel((20, 180)), RED)
        assert is_close(image.convert("RGB").getpixel((620, 180)), BLUE)
    for picture in [thumbnail(client, "a.MOV"), preview(client, "a.MOV")]:
        assert b"43.5081" not in picture.read_bytes()
    assert (video.read_bytes(), video.stat().st_mtime_ns) == before


def test_rotated_and_very_short_videos_get_an_upright_thumbnail(
    client: TestClient, drive: Path
) -> None:
    turn_clockwise(write_video(drive / "up.mp4", seconds=0.5))
    assert index() == 0

    with Image.open(thumbnail(client, "up.mp4")) as image:
        assert is_close(image.convert("RGB").getpixel((200, 20)), RED)
        assert is_close(image.convert("RGB").getpixel((200, 380)), BLUE)
    with Image.open(preview(client, "up.mp4")) as image:
        assert image.size == (360, 640)
        assert is_close(image.convert("RGB").getpixel((180, 20)), RED)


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
    assert tasks() == [("cut.mp4", "done", None)]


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
    assert len(tasks()) == 1
    assert index() == 0
    assert tasks() == []

    os.utime(video, ns=(1, 1))
    assert index() == 0
    assert tasks() == [("a.mp4", "done", None)]


def test_tools_run_at_the_lowest_priority() -> None:
    command = [
        sys.executable,
        "-c",
        "import os; print(os.getpriority(os.PRIO_PROCESS, 0))",
    ]
    # 19 on Linux, 20 on a Mac.
    assert int(indexer.media_work.run_tool(command, Path("a.mp4"))) >= 19
