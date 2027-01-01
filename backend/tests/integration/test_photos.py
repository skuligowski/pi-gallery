import json
import os
import time
from pathlib import Path
from typing import Any

import pytest
from PIL import Image, ImageCms
from PIL.ExifTags import GPS, IFD, Base

import indexer.main
import indexer.media_work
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
    """File name, state and reason of each photo task."""
    with connect() as connection:
        rows = connection.execute(
            "SELECT key, state, reason FROM queue_tasks "
            "WHERE type = 'photo' ORDER BY id"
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
    assert "photo: 1 done, 0 failed" in capsys.readouterr().out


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
    assert len(tasks()) == 2
    assert index() == 0
    assert tasks() == []
    old = thumbnail("changed.jpg").read_bytes()
    old_preview = preview("changed.jpg").read_bytes()

    write_photo(changed, rotated=True)
    os.utime(changed, ns=(1, 1))
    assert index() == 0

    assert tasks() == [("changed.jpg", "done", None)]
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
    found = {name: (state, reason) for name, state, reason in tasks()}
    assert found.pop("text.jpg")[0] == "failed"  # deleted, so not tried again
    assert found == {"cut.jpg": ("done", None)}


def test_a_failed_photo_is_tried_again_even_when_unchanged(
    drive: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_photo(drive / "slow.jpg")
    monkeypatch.setattr(indexer.media_work, "TIMEOUT_SECONDS", 0.001)
    started = time.monotonic()
    assert index() == 1
    assert time.monotonic() - started < 5
    ((_, state, reason),) = tasks()
    assert state == "failed" and "took longer" in str(reason)
    assert list(thumbnail("slow.jpg").parent.iterdir()) == []

    monkeypatch.setattr(indexer.media_work, "TIMEOUT_SECONDS", 60)
    assert index() == 0
    assert tasks() == [("slow.jpg", "done", None)]


def test_a_photo_changed_after_the_scan_is_done_again(drive: Path) -> None:
    photo = write_photo(drive / "a.jpg")
    original = indexer.main.scan_drive

    def change_after_scan(task: object) -> None:
        original(task)  # type: ignore[arg-type]
        os.utime(photo, ns=(1, 1))

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(indexer.main, "scan_drive", change_after_scan)
        assert index() == 0
    assert index() == 0
    assert tasks() == [("a.jpg", "done", None)]
    assert index() == 0
    assert tasks() == []


def test_other_photo_formats_get_no_task(drive: Path) -> None:
    for name in ["a.heic", "b.png"]:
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
        patch.setattr(indexer.media_work.subprocess, "run", interrupt)
        assert index() == 130
    assert sorted(state for _, state, _ in tasks()) == ["failed", "waiting"]
    assert "stopped" in [reason for _, _, reason in tasks()]

    indexer.main.run()
    assert sorted(state for _, state, _ in tasks()) == ["done", "failed"]


def camera_data(**changes: object) -> Image.Exif:
    """What an iPhone lying on its side saves in Rio de Janeiro."""
    values: dict[str, object] = {
        "Make": "Apple",
        "Model": "iPhone 13\0",
        "Orientation": 6,
        "DateTimeOriginal": "2024:07:12 14:03:22",
        "ExposureTime": 1 / 120,
        "FNumber": 1.6,
        "ISOSpeedRatings": 50,
        "FocalLength": 5.1,
        "GPSLatitudeRef": "S",
        "GPSLatitude": (22.0, 57.0, 6.84),
        "GPSLongitudeRef": "W",
        "GPSLongitude": (43.0, 12.0, 37.8),
    } | changes
    exif = Image.Exif()
    for name, value in values.items():
        if name.startswith("GPS"):
            exif.get_ifd(IFD.GPSInfo)[GPS[name]] = value
        elif name in ("Make", "Model", "Orientation"):
            exif[Base[name]] = value
        else:
            exif.get_ifd(IFD.Exif)[Base[name]] = value
    return exif


def saved_details(name: str) -> tuple[str | None, dict[str, Any] | None]:
    """Date taken, and the other details that are not empty."""
    with connect() as connection:
        ((taken_at, details),) = connection.execute(
            "SELECT taken_at, details FROM media_files WHERE name = ?", (name,)
        ).fetchall()
    if details is None:
        return taken_at, None
    return taken_at, {k: v for k, v in json.loads(details).items() if v is not None}


def test_the_details_of_a_photo_are_saved(drive: Path) -> None:
    write_photo(drive / "a.jpg", exif=camera_data())
    assert index() == 0

    taken_at, details = saved_details("a.jpg")
    assert taken_at == "2024-07-12T14:03:22"
    assert details == {
        "width": 900,
        "height": 1200,
        "camera": "Apple iPhone 13",
        "exposure_seconds": pytest.approx(1 / 120, abs=1e-5),
        "aperture": 1.6,
        "iso": 50,
        "focal_length_mm": 5.1,
        "latitude": pytest.approx(-22.9519, abs=1e-5),
        "longitude": pytest.approx(-43.2105, abs=1e-5),
    }
    for image in [thumbnail("a.jpg"), preview("a.jpg")]:
        assert b"iPhone" not in image.read_bytes()
        with Image.open(image) as opened:
            assert not opened.getexif()


def test_width_and_height_are_those_of_the_original(drive: Path) -> None:
    # Large enough to be read at half its size.
    Image.new("RGB", (6600, 6400)).save(drive / "large.jpg", "JPEG")
    assert index() == 0
    assert saved_details("large.jpg") == (None, {"width": 6600, "height": 6400})


def test_missing_and_senseless_details_stay_empty(drive: Path) -> None:
    write_photo(drive / "none.jpg")
    senseless = camera_data(
        Make="NIKON CORPORATION",
        Model="NIKON D90",
        DateTimeOriginal="0000:00:00 00:00:00",
        ExposureTime=0.0,
        GPSLatitude=(222.0, 0.0, 0.0),
    )
    write_photo(drive / "senseless.jpg", exif=senseless)
    assert index() == 0

    assert saved_details("none.jpg") == (None, {"width": 1200, "height": 900})
    taken_at, details = saved_details("senseless.jpg")
    assert taken_at is None and details is not None
    assert details["camera"] == "NIKON D90"
    assert details["aperture"] == 1.6
    assert not details.keys() & {"exposure_seconds", "latitude", "longitude"}


def test_broken_camera_data_does_not_stop_the_images(drive: Path) -> None:
    good = camera_data().tobytes()
    broken = {
        "text.jpg": b"Exif\0\0not camera data",
        "header.jpg": good[:14],
        "cut.jpg": good[: len(good) // 2],
        "noise.jpg": good[:20] + b"\xff" * (len(good) - 20),
    }
    for name, exif in broken.items():
        write_photo(drive / name, exif=exif)
    assert index() == 0

    for name in broken:
        assert thumbnail(name).exists() and preview(name).exists()
        assert (saved_details(name)[1] or {}).keys() >= {"width", "height"}


def test_a_changed_photo_has_no_details_until_it_is_processed_again(
    drive: Path,
) -> None:
    photo = write_photo(drive / "a.jpg", exif=camera_data())
    assert index() == 0
    indexer.main.enqueue()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(indexer.main, "run_photo_task", lambda task: None)
        indexer.main.run()
        assert saved_details("a.jpg")[0] == "2024-07-12T14:03:22"

        write_photo(photo, exif=camera_data(DateTimeOriginal="2025:01:02 03:04:05"))
        os.utime(photo, ns=(1, 1))
        indexer.main.enqueue()
        indexer.main.run()
        assert saved_details("a.jpg") == (None, None)

    assert index() == 0
    assert saved_details("a.jpg")[0] == "2025-01-02T03:04:05"
