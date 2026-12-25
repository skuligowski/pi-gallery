import json
import os
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from library import (
    DriveUnavailable,
    Entry,
    NotFound,
    drives,
    list_directory,
    resolve_file,
)

COMMAND = Path(__file__).parents[2] / ".venv/bin/pi-gallery"


def set_drives(monkeypatch: pytest.MonkeyPatch, value: object) -> None:
    monkeypatch.setenv("PI_GALLERY_DRIVES", json.dumps(value))


def drive_json(**fields: str) -> dict[str, str]:
    return {"id": "sample", "name": "Sample", "path": "/drives/sample", **fields}


@pytest.mark.parametrize(
    ("value", "problem"),
    [
        (None, "must list"),
        ("not json", "Invalid JSON"),
        ({"id": "sample"}, "valid array"),
        ([], "at least 1 item"),
        (["sample"], "drive 1: Input should be an object"),
        ([{"id": "sample", "name": "Sample"}], "drive 1 path: Field required"),
        ([drive_json(id="Family")], "drive 1 id: String should match pattern"),
        ([drive_json(id="a" * 33)], "drive 1 id: String should match pattern"),
        ([drive_json(), drive_json(name="Other")], "drive id 'sample' is repeated"),
        ([drive_json(name=" ")], "drive 1 name: String should have at least 1"),
        ([drive_json(path="drives/sample")], "drive 1 path: Value error, 'drives/"),
    ],
)
def test_invalid_drive_configuration_names_the_problem(
    monkeypatch: pytest.MonkeyPatch, value: object, problem: str
) -> None:
    if value is None:
        monkeypatch.delenv("PI_GALLERY_DRIVES")
    elif isinstance(value, str):
        monkeypatch.setenv("PI_GALLERY_DRIVES", value)
    else:
        set_drives(monkeypatch, value)
    with pytest.raises(RuntimeError, match="PI_GALLERY_DRIVES") as error:
        drives()
    assert problem in str(error.value)


@pytest.mark.parametrize("command", ["web", "indexer"])
def test_invalid_drive_configuration_stops_startup(
    monkeypatch: pytest.MonkeyPatch, data_dir: Path, command: str
) -> None:
    set_drives(monkeypatch, [])
    result = subprocess.run(
        [str(COMMAND), command],
        capture_output=True,
        text=True,
        timeout=10,
        env={**os.environ, "PI_GALLERY_RELOAD": "0", "PI_GALLERY_PORT": "0"},
    )
    assert result.returncode != 0
    assert "PI_GALLERY_DRIVES" in result.stderr
    assert "Application startup complete" not in result.stderr
    assert "Hello indexer" not in result.stdout
    assert not data_dir.exists()


def test_a_missing_drive_folder_starts_and_lists_as_unavailable(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    unplugged = tmp_path / "unplugged"
    set_drives(monkeypatch, [drive_json(id="usb", path=str(unplugged))])
    with TestClient(create_app()) as client:
        assert client.get("/api/health").status_code == 200
    indexer = subprocess.run(
        [str(COMMAND), "indexer"], capture_output=True, text=True, timeout=10
    )
    assert indexer.stdout == "Hello indexer\n", indexer.stderr
    with pytest.raises(DriveUnavailable, match="usb"):
        list_directory("usb")
    with pytest.raises(NotFound):
        list_directory("other")


def test_listing_returns_files_and_directories_with_any_names(drive: Path) -> None:
    (drive / "2024" / "Café").mkdir(parents=True)
    (drive / "2024" / "Café" / "espresso.jpg").write_bytes(b"jpg")
    (drive / "2024" / "IMG_2212.jpg").write_bytes(b"jpg")

    assert list_directory("sample") == [Entry("2024", True)]
    assert sorted(list_directory("sample", "2024"), key=lambda e: e.name) == [
        Entry("Café", True),
        Entry("IMG_2212.jpg", False),
    ]
    assert list_directory("sample", "2024/Café") == [Entry("espresso.jpg", False)]
    assert (
        resolve_file("sample", "2024/Café", "espresso.jpg")
        == (drive / "2024" / "Café" / "espresso.jpg").resolve()
    )


def test_lookups_never_leave_the_drive(drive: Path, tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    (outside / "private").mkdir(parents=True)
    (outside / "secret.txt").write_text("secret")
    (drive / "album").mkdir()
    (drive / "album" / "photo.jpg").write_bytes(b"jpg")
    (drive / "album" / "secret.txt").symlink_to(outside / "secret.txt")
    (drive / "album" / "private").symlink_to(outside / "private")
    (drive / "album" / "broken.jpg").symlink_to(drive / "missing.jpg")
    (drive / "album" / "loop").symlink_to(drive / "album" / "loop")

    assert list_directory("sample", "album") == [Entry("photo.jpg", False)]
    for relative in ["..", "album/..", "/etc", "album/../..", "album\0", "album/"]:
        with pytest.raises(NotFound):
            list_directory("sample", relative)
    with pytest.raises(NotFound):
        list_directory("sample", "album/private")
    for name in ["secret.txt", "broken.jpg", "loop", "../photo.jpg", "missing.jpg"]:
        with pytest.raises(NotFound):
            resolve_file("sample", "album", name)
    with pytest.raises(NotFound):
        resolve_file("sample", "", "album")


def test_links_to_other_places_in_the_same_drive_are_followed(drive: Path) -> None:
    (drive / "2024" / "07 Summer").mkdir(parents=True)
    (drive / "2024" / "07 Summer" / "beach.jpg").write_bytes(b"jpg")
    (drive / "favourites").mkdir()
    (drive / "favourites" / "beach.jpg").symlink_to(
        drive / "2024" / "07 Summer" / "beach.jpg"
    )
    (drive / "summer").symlink_to(drive / "2024" / "07 Summer")

    assert list_directory("sample", "favourites") == [Entry("beach.jpg", False)]
    assert (
        resolve_file("sample", "favourites", "beach.jpg")
        == (drive / "2024" / "07 Summer" / "beach.jpg").resolve()
    )
    assert Entry("summer", True) in list_directory("sample")
    assert list_directory("sample", "summer") == [Entry("beach.jpg", False)]
