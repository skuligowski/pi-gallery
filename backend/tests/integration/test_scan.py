import json
import os
import time
from pathlib import Path

import pytest

import indexer.main
import indexer.scan_task
from db import connect, initialize
from library import Directory, list_directory, list_drives
from taskqueue import ExecutionLost, add, finish, take

SAMPLE = Path(__file__).parents[3] / "sample-library" / "sample"


@pytest.fixture(autouse=True)
def no_photo_tasks(monkeypatch: pytest.MonkeyPatch) -> None:
    """The files here are not real photos; test_photos.py covers photos."""

    def skip(task: object) -> None:
        pass

    monkeypatch.setattr(indexer.main, "run_photo_task", skip)


@pytest.fixture
def usb(tmp_path: Path, drive: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A second drive, configured before the sample one."""
    path = tmp_path / "drives" / "usb"
    path.mkdir()
    drives = [
        {"id": "usb", "name": "USB", "path": str(path)},
        {"id": "sample", "name": "Sample", "path": str(drive)},
    ]
    monkeypatch.setenv("PI_GALLERY_DRIVES", json.dumps(drives))
    return path


def write(path: Path, content: bytes = b"jpg") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def scan() -> int:
    """Queue and run the scans; return the exit code."""
    indexer.main.enqueue()
    try:
        indexer.main.run()
    except SystemExit as stop:
        assert isinstance(stop.code, int)
        return stop.code
    return 0


def saved() -> list[tuple[str, int]]:
    with connect() as connection:
        return connection.execute(
            "SELECT name, size FROM media_files ORDER BY name"
        ).fetchall()


def tasks() -> list[tuple[str, str, str | None]]:
    with connect() as connection:
        return connection.execute(
            "SELECT key, state, reason FROM queue_tasks WHERE type = 'scan' ORDER BY id"
        ).fetchall()


def test_a_scan_saves_the_sample_library(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    drives = [{"id": "sample", "name": "Sample", "path": str(SAMPLE)}]
    monkeypatch.setenv("PI_GALLERY_DRIVES", json.dumps(drives))

    assert scan() == 0

    (root,) = list_drives()
    (year,) = list_directory(root.directory_id).directories
    summer = next(
        link
        for link in list_directory(year.directory_id).directories
        if link.name == "07 Summer"
    )
    beach = (SAMPLE / "2024" / "07 Summer" / "beach.jpg").stat()
    with connect() as connection:
        rows = connection.execute(
            "SELECT directory_id, name, size, modified_ns FROM media_files"
        ).fetchall()
    assert (
        summer.directory_id,
        "beach.jpg",
        beach.st_size,
        beach.st_mtime_ns,
    ) in rows
    assert sorted(row[1] for row in rows) == [
        "beach.jpg",
        "tree.jpg",
        "waves.mp4",
    ]
    assert "scan sample: done, 3 files" in capsys.readouterr().out


def test_only_visible_media_is_saved(drive: Path) -> None:
    for name in ["a.jpg", "._a.jpg", "notes.txt", ".Trashes/b.jpg"]:
        write(drive / name)
    assert scan() == 0
    assert saved() == [("a.jpg", 3)]


def test_scanning_again_adds_new_and_updates_changed_files(drive: Path) -> None:
    write(drive / "same.jpg")
    changed = write(drive / "changed.jpg")
    assert scan() == 0

    changed.write_bytes(b"longer")
    os.utime(changed, ns=(1, 1))
    write(drive / "2024" / "new.heic")
    assert scan() == 0

    assert saved() == [("changed.jpg", 6), ("new.heic", 3), ("same.jpg", 3)]
    with connect() as connection:
        assert connection.execute(
            "SELECT modified_ns FROM media_files WHERE name = 'changed.jpg'"
        ).fetchone() == (1,)


def test_enqueuing_twice_gives_one_scan_per_drive(drive: Path, usb: Path) -> None:
    indexer.main.enqueue()
    indexer.main.enqueue()
    assert tasks() == [("usb", "waiting", None), ("sample", "waiting", None)]


def test_an_unavailable_drive_fails_alone_and_keeps_its_files(
    drive: Path, usb: Path
) -> None:
    write(usb / "old.jpg")
    write(drive / "a.jpg")
    assert scan() == 0

    (usb / "old.jpg").unlink()  # an unplugged drive leaves an empty folder
    write(drive / "b.jpg")
    assert scan() == 1

    assert tasks()[2:] == [
        ("usb", "failed", "Drive usb is unavailable"),
        ("sample", "done", None),
    ]
    assert [name for name, _ in saved()] == ["a.jpg", "b.jpg", "old.jpg"]


def test_an_unreadable_directory_is_reported_after_scanning_the_rest(
    drive: Path,
) -> None:
    for name in ["a", "locked", "z"]:
        write(drive / name / f"{name}.jpg")
    (drive / "locked").chmod(0)
    try:
        assert scan() == 1
    finally:
        (drive / "locked").chmod(0o700)

    assert [name for name, _ in saved()] == ["a.jpg", "z.jpg"]
    ((_, state, reason),) = tasks()
    assert state == "failed" and reason is not None
    assert "locked" in reason and "unreadable directories: 1" in reason


def test_a_link_to_a_parent_directory_does_not_loop(drive: Path) -> None:
    write(drive / "2024" / "a.jpg")
    (drive / "2024" / "up").symlink_to(drive)
    assert scan() == 0
    assert saved() == [("a.jpg", 3)]


def test_a_directory_deleted_during_the_scan_is_skipped(
    drive: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write(drive / "a.jpg")
    (drive / "gone").mkdir()

    def delete_after_listing(directory_id: str) -> Directory:
        directory = list_directory(directory_id)
        if (drive / "gone").exists():
            (drive / "gone").rmdir()
        return directory

    monkeypatch.setattr(indexer.scan_task, "list_directory", delete_after_listing)
    assert scan() == 0
    assert saved() == [("a.jpg", 3)]


def test_a_scan_can_take_longer_than_one_time_limit(
    drive: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for number in range(5):
        write(drive / str(number) / "a.jpg")

    def slow(directory_id: str) -> Directory:
        time.sleep(0.25)
        return list_directory(directory_id)

    monkeypatch.setattr(indexer.scan_task, "list_directory", slow)
    monkeypatch.setattr(indexer.scan_task, "HOLD_SECONDS", 1)
    initialize()
    add("scan", "sample")
    task = take(["scan"], 1)
    assert task is not None
    started = time.monotonic()
    indexer.scan_task.scan_drive(task)
    assert time.monotonic() - started > 1
    assert len(saved()) == 5
    finish(task)


def test_a_scan_whose_task_is_lost_stops(drive: Path) -> None:
    write(drive / "a.jpg")
    initialize()
    add("scan", "sample")
    task = take(["scan"], 0)
    assert task is not None
    with pytest.raises(ExecutionLost):
        indexer.scan_task.scan_drive(task)
    assert saved() == []


@pytest.mark.parametrize(
    ("error", "code", "reason"),
    [(KeyboardInterrupt(), 130, "stopped"), (ValueError("broken"), 1, "broken")],
)
def test_an_interrupted_or_broken_scan_fails_with_its_reason(
    monkeypatch: pytest.MonkeyPatch, error: BaseException, code: int, reason: str
) -> None:
    def broken(task: object) -> None:
        raise error

    monkeypatch.setattr(indexer.main, "scan_drive", broken)
    assert scan() == code
    assert tasks() == [("sample", "failed", reason)]
