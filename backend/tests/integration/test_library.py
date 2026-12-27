import json
import os
import subprocess
import sys
import time
import unicodedata
from pathlib import Path
from typing import Literal

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from db import connect, initialize
from library import (
    DriveUnavailable,
    NotFound,
    drives,
    list_directory,
    list_drives,
    resolve_file,
)

COMMAND = Path(__file__).parents[2] / ".venv/bin/pi-gallery"


def set_drives(monkeypatch: pytest.MonkeyPatch, value: object) -> None:
    monkeypatch.setenv("PI_GALLERY_DRIVES", json.dumps(value))


def open_directory(*names: str) -> str:
    """ID of a directory, reached only through listings: drive name, then folders."""
    ids = {d.name: d.directory_id for d in list_drives()}
    directory_id = ""
    for name in names:
        directory_id = ids[name]
        ids = {d.name: d.directory_id for d in list_directory(directory_id).directories}
    return directory_id


def names(directory_id: str) -> list[str]:
    directory = list_directory(directory_id)
    return sorted(entry.name for entry in directory.directories + directory.files)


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
    (root,) = list_drives()
    assert root.available is False
    with pytest.raises(DriveUnavailable, match="usb"):
        list_directory(root.directory_id)


def test_nested_directories_and_files_open_by_id(drive: Path) -> None:
    (drive / "2024" / "Café").mkdir(parents=True)
    (drive / "2024" / "Café" / "espresso.jpg").write_bytes(b"jpg")
    (drive / "2024" / "IMG_2212.jpg").write_bytes(b"jpg")
    initialize()

    year = open_directory("Sample", "2024")
    assert names(year) == ["Café", "IMG_2212.jpg"]
    assert [found.name for found in list_directory(year).directories] == ["Café"]
    assert [file.name for file in list_directory(year).files] == ["IMG_2212.jpg"]
    cafe = open_directory("Sample", "2024", "Café")
    assert names(cafe) == ["espresso.jpg"]
    assert (
        resolve_file(cafe, "espresso.jpg")
        == (drive / "2024" / "Café" / "espresso.jpg").resolve()
    )


@pytest.mark.parametrize("form", ["NFC", "NFD"])
def test_the_id_format_never_changes(drive: Path, form: Literal["NFC", "NFD"]) -> None:
    name = unicodedata.normalize(form, "Café")
    (drive / "2024" / name).mkdir(parents=True)
    initialize()
    with connect() as connection:
        connection.execute("UPDATE settings SET value = ?", (bytes(range(32)),))

    # Calculated with openssl. If this fails, every saved link breaks.
    expected = "6pdgg254u46onqc5wwlkczgwyi"
    assert open_directory("Sample", "2024", name) == expected


def test_ids_depend_on_the_secret_the_drive_and_the_path(
    drive: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (drive / "2023").mkdir()
    (drive / "2024").mkdir()
    initialize()
    first = open_directory("Sample", "2024")
    ids = {first, open_directory("Sample", "2023")}
    set_drives(monkeypatch, [drive_json(id="other", path=str(drive))])
    ids.add(open_directory("Sample", "2024"))
    with pytest.raises(NotFound):
        list_directory(first)  # its drive is no longer configured
    set_drives(monkeypatch, [drive_json(path=str(drive))])
    with connect() as connection:
        connection.execute("UPDATE settings SET value = ?", (bytes(32),))
    ids.add(open_directory("Sample", "2024"))
    assert len(ids) == 4


def test_ids_survive_a_restart_and_a_renamed_or_remounted_drive(
    drive: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (drive / "2024").mkdir()
    initialize()
    year = open_directory("Sample", "2024")
    moved = drive.rename(drive.with_name("moved"))
    (moved / "2024" / "IMG_1.jpg").write_bytes(b"jpg")
    set_drives(monkeypatch, [drive_json(name="Renamed", path=str(moved))])
    code = (
        "import sys; from db import initialize; from library import list_directory; "
        "initialize(); print([f.name for f in list_directory(sys.argv[1]).files])"
    )
    restarted = subprocess.run(
        [sys.executable, "-c", code, year], capture_output=True, text=True, timeout=10
    )
    assert restarted.stdout == "['IMG_1.jpg']\n", restarted.stderr
    assert open_directory("Renamed", "2024") == year


def test_new_and_renamed_directories_get_ids_when_the_parent_is_listed(
    drive: Path,
) -> None:
    (drive / "2024").mkdir()
    initialize()
    year = open_directory("Sample", "2024")
    (drive / "2024" / "Trip").mkdir()
    trip = open_directory("Sample", "2024", "Trip")
    assert names(year) == ["Trip"]
    (drive / "2024" / "Trip").rename(drive / "2024" / "Holiday")

    assert open_directory("Sample", "2024", "Holiday") != trip
    with pytest.raises(NotFound):
        list_directory(trip)


def test_a_known_directory_opens_while_a_writer_holds_the_lock(drive: Path) -> None:
    (drive / "2024" / "Trip").mkdir(parents=True)
    initialize()
    trip = open_directory("Sample", "2024", "Trip")
    with connect() as writer:
        writer.execute("BEGIN IMMEDIATE")
        started = time.monotonic()
        assert open_directory("Sample", "2024", "Trip") == trip
        assert time.monotonic() - started < 1


def test_lookups_never_leave_the_drive(drive: Path, tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    (outside / "private").mkdir(parents=True)
    (outside / "secret.jpg").write_text("secret")
    (drive / "album").mkdir()
    (drive / "album" / "photo.jpg").write_bytes(b"jpg")
    (drive / "album" / "secret.jpg").symlink_to(outside / "secret.jpg")
    (drive / "album" / "private").symlink_to(outside / "private")
    (drive / "album" / "broken.jpg").symlink_to(drive / "missing.jpg")
    (drive / "album" / "loop.jpg").symlink_to(drive / "album" / "loop.jpg")
    initialize()

    album = open_directory("Sample", "album")
    assert names(album) == ["photo.jpg"]
    for name in ["secret.jpg", "broken.jpg", "loop.jpg", "../photo.jpg", "missing.jpg"]:
        with pytest.raises(NotFound):
            resolve_file(album, name)
    with pytest.raises(NotFound):
        resolve_file(open_directory("Sample"), "album")
    for unknown in ["", "album", "../album"]:
        with pytest.raises(NotFound):
            list_directory(unknown)

    # Even a bad path in the table must not lead outside.
    for path in ["..", "album/..", "/etc", "album\0", "album/", "album/private"]:
        with connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO directories VALUES ('bad', 'sample', ?)",
                (path,),
            )
        with pytest.raises(NotFound):
            list_directory("bad")


def test_a_directory_replaced_by_an_outside_link_no_longer_opens(
    drive: Path, tmp_path: Path
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.jpg").write_text("secret")
    (drive / "album").mkdir()
    initialize()
    album = open_directory("Sample", "album")
    (drive / "album").rmdir()
    (drive / "album").symlink_to(outside)

    with pytest.raises(NotFound):
        list_directory(album)
    with pytest.raises(NotFound):
        resolve_file(album, "secret.jpg")


def test_links_to_other_places_in_the_same_drive_are_followed(drive: Path) -> None:
    beach = drive / "2024" / "07 Summer" / "beach.jpg"
    beach.parent.mkdir(parents=True)
    beach.write_bytes(b"jpg")
    (drive / "favourites").mkdir()
    (drive / "favourites" / "beach.jpg").symlink_to(beach)
    (drive / "summer").symlink_to(beach.parent)
    initialize()

    for name in ["favourites", "summer"]:
        directory = open_directory("Sample", name)
        assert names(directory) == ["beach.jpg"]
        assert resolve_file(directory, "beach.jpg") == beach.resolve()


@pytest.mark.skipif(sys.platform == "darwin", reason="macOS refuses such names")
def test_names_that_are_not_utf8_are_left_out(drive: Path) -> None:
    (drive / "2024").mkdir()
    os.mkdir(os.fsencode(drive) + b"/caf\xe9")
    Path(os.fsdecode(os.fsencode(drive) + b"/\xe9.jpg")).write_bytes(b"jpg")
    initialize()
    assert names(open_directory("Sample")) == ["2024"]
