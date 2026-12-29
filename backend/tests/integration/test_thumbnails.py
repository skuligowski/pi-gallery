import os
import time
from pathlib import Path

import pytest
from PIL import Image, ImageCms

import indexer.main
import indexer.thumbnail
from db import connect
from media import preview_path, thumbnail_path

RED, BLUE = (220, 20, 20), (20, 20, 220)


def write_photo(path: Path, *, rotated: bool = False, **options: object) -> Path:
    """A wide photo, red on the left and blue on the right."""
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (1200, 900), RED)
    image.paste(BLUE, (600, 0, 1200, 900))
    if rotated:
        exif = Image.Exif()
        exif[0x0112] = 6  # turn a quarter clockwise to view
        exif[0x010F] = "SecretCamera"
        options["exif"] = exif
    image.save(path, "JPEG", **options)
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


def thumbnail(name: str) -> Path:
    return thumbnail_path(directory_of(name), name)


def preview(name: str) -> Path:
    return preview_path(directory_of(name), name)


def directory_of(name: str) -> str:
    with connect() as connection:
        ((directory_id,),) = connection.execute(
            "SELECT directory_id FROM media_files WHERE name = ?", (name,)
        ).fetchall()
    return directory_id


def tasks() -> list[tuple[str, str, str | None]]:
    """File name, state and reason of each thumbnail task."""
    with connect() as connection:
        rows = connection.execute(
            "SELECT key, state, reason FROM queue_tasks "
            "WHERE type = 'thumbnail' ORDER BY id"
        ).fetchall()
    return [(key.partition("/")[2], state, reason) for key, state, reason in rows]


def is_close(pixel: object, colour: tuple[int, int, int]) -> bool:
    assert isinstance(pixel, tuple)
    return all(abs(a - b) < 30 for a, b in zip(pixel, colour, strict=True))


def test_a_photo_gets_a_square_thumbnail_and_stays_unchanged(
    drive: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    photo = write_photo(drive / "2024" / "wide.JPG")
    before = (photo.read_bytes(), photo.stat().st_mtime_ns)

    assert index() == 0

    with Image.open(thumbnail("wide.JPG")) as image:
        assert (image.format, image.size) == ("WEBP", (400, 400))
        assert is_close(image.getpixel((20, 200)), RED)
        assert is_close(image.getpixel((380, 200)), BLUE)
    assert (photo.read_bytes(), photo.stat().st_mtime_ns) == before
    assert "thumbnails: 1 made, 0 failed" in capsys.readouterr().out


def test_a_rotated_photo_is_upright_and_loses_its_camera_data(drive: Path) -> None:
    write_photo(drive / "rotated.jpg", rotated=True)
    assert index() == 0

    with Image.open(thumbnail("rotated.jpg")) as image:
        assert is_close(image.getpixel((200, 20)), RED)
        assert is_close(image.getpixel((200, 380)), BLUE)
        assert not image.getexif()
    assert b"SecretCamera" not in thumbnail("rotated.jpg").read_bytes()


def test_a_photo_gets_an_uncropped_preview_that_is_never_enlarged(drive: Path) -> None:
    write_photo(drive / "small.jpg", rotated=True)
    with Image.open(drive / "small.jpg") as image:
        image.resize((4000, 1000)).save(drive / "panorama.jpg", "JPEG")
    assert index() == 0

    with Image.open(preview("small.jpg")) as image:
        assert (image.format, image.size) == ("WEBP", (900, 1200))
        assert is_close(image.getpixel((450, 20)), RED)
        assert is_close(image.getpixel((450, 1180)), BLUE)
        assert not image.getexif()
    with Image.open(preview("panorama.jpg")) as image:
        assert image.size == (1600, 400)
    assert b"SecretCamera" not in preview("small.jpg").read_bytes()


def test_colours_are_converted_to_srgb(drive: Path) -> None:
    # A profile in which the red and blue numbers have swapped meanings.
    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    swapped = (
        srgb.replace(b"rXYZ", b"????")
        .replace(b"bXYZ", b"rXYZ")
        .replace(b"????", b"bXYZ")
    )
    write_photo(drive / "other.jpg", icc_profile=swapped)
    write_photo(drive / "broken.jpg", icc_profile=b"not a profile")
    assert index() == 0

    with Image.open(thumbnail("other.jpg")) as image:
        assert is_close(image.getpixel((20, 200)), BLUE)
        assert "icc_profile" not in image.info
    with Image.open(thumbnail("broken.jpg")) as image:
        assert is_close(image.getpixel((20, 200)), RED)


def test_only_new_and_changed_photos_get_a_new_thumbnail(drive: Path) -> None:
    write_photo(drive / "same.jpg")
    changed = write_photo(drive / "changed.jpg")
    assert index() == 0
    assert index() == 0
    assert len(tasks()) == 2
    old = thumbnail("changed.jpg").read_bytes()
    old_preview = preview("changed.jpg").read_bytes()

    write_photo(changed, rotated=True)
    os.utime(changed, ns=(1, 1))
    assert index() == 0

    assert tasks()[2:] == [("changed.jpg", "done", None)]
    assert thumbnail("changed.jpg").read_bytes() != old
    assert preview("changed.jpg").read_bytes() != old_preview


def test_a_damaged_photo_fails_alone_and_is_tried_again_by_the_next_scan(
    drive: Path,
) -> None:
    good = write_photo(drive / "good.jpg").read_bytes()
    (drive / "cut.jpg").write_bytes(good[: len(good) // 2])
    (drive / "text.jpg").write_text("not a photo")

    assert index() == 1

    found = {name: (state, reason) for name, state, reason in tasks()}
    assert found["good.jpg"] == ("done", None)
    assert found["cut.jpg"][0] == found["text.jpg"][0] == "failed"
    assert "truncated" in str(found["cut.jpg"][1])
    assert "cannot identify" in str(found["text.jpg"][1])
    assert not thumbnail("cut.jpg").exists() and not preview("cut.jpg").exists()

    (drive / "cut.jpg").write_bytes(good)
    (drive / "text.jpg").unlink()
    assert index() == 0
    assert tasks()[3:] == [("cut.jpg", "done", None)]


def test_a_failed_photo_is_tried_again_even_when_unchanged(
    drive: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_photo(drive / "slow.jpg")
    monkeypatch.setattr(indexer.thumbnail, "TIMEOUT_SECONDS", 0.001)
    started = time.monotonic()
    assert index() == 1
    assert time.monotonic() - started < 5
    ((_, state, reason),) = tasks()
    assert state == "failed" and "took longer" in str(reason)
    assert list(thumbnail("slow.jpg").parent.iterdir()) == []

    monkeypatch.setattr(indexer.thumbnail, "TIMEOUT_SECONDS", 60)
    assert index() == 0
    assert tasks()[1:] == [("slow.jpg", "done", None)]


def test_a_photo_changed_after_the_scan_is_done_again(drive: Path) -> None:
    photo = write_photo(drive / "a.jpg")
    original = indexer.main.scan_drive

    def change_after_scan(task: object) -> int:
        saved = original(task)  # type: ignore[arg-type]
        os.utime(photo, ns=(1, 1))
        return saved

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(indexer.main, "scan_drive", change_after_scan)
        assert index() == 0
    assert index() == 0
    assert len(tasks()) == 2
    assert index() == 0
    assert len(tasks()) == 2


def test_other_formats_and_videos_get_no_task(drive: Path) -> None:
    for name in ["a.heic", "b.png", "c.mp4"]:
        (drive / name).write_bytes(b"x")
    assert index() == 0
    assert tasks() == []


def test_after_ctrl_c_the_next_run_continues_with_the_waiting_photos(
    drive: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ["a.jpg", "b.jpg"]:
        write_photo(drive / name)

    def interrupt(*args: object, **options: object) -> None:
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(indexer.thumbnail.subprocess, "run", interrupt)
        assert index() == 130
    assert sorted(state for _, state, _ in tasks()) == ["failed", "waiting"]
    assert "stopped" in [reason for _, _, reason in tasks()]

    indexer.main.run()
    assert sorted(state for _, state, _ in tasks()) == ["done", "failed"]
