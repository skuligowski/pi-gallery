import json
import os
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from library import NotFound, resolve_file

NOT_FOUND = {"detail": "Directory not found"}


@pytest.fixture
def client(drive: Path) -> Iterator[TestClient]:
    with TestClient(create_app()) as client:
        yield client


def get(client: TestClient, directory_id: str) -> dict[str, Any]:
    response = client.get(f"/api/directories/{directory_id}")
    assert response.status_code == 200, response.text
    return response.json()


def open_directory(client: TestClient, drive_name: str, *names: str) -> str:
    """ID of a directory, reached only through IDs that the API returned."""
    drives = {d["name"]: d["directoryId"] for d in client.get("/api/drives").json()}
    directory_id = drives[drive_name]
    for name in names:
        found = get(client, directory_id)["directories"]
        directory_id = {d["name"]: d["directoryId"] for d in found}[name]
    return directory_id


def assert_not_found(client: TestClient, directory_id: str) -> None:
    response = client.get(f"/api/directories/{directory_id}")
    assert (response.status_code, response.json()) == (404, NOT_FOUND)


def test_a_nested_directory_is_reached_from_the_drives(
    client: TestClient, drive: Path
) -> None:
    summer = drive / "2024" / "07 Summer"
    (summer / "Beach").mkdir(parents=True)
    (summer / "IMG_1.jpg").write_bytes(b"jpg")
    (summer / "clip.mp4").write_bytes(b"mp4")
    for name in ["IMG_1.jpg", "clip.mp4"]:
        os.utime(summer / name, (1720785802, 1720785802))

    root = open_directory(client, "Sample")
    year = open_directory(client, "Sample", "2024")
    directory_id = open_directory(client, "Sample", "2024", "07 Summer")
    assert client.get("/api/drives").json() == [
        {"name": "Sample", "directoryId": root, "available": True}
    ]
    assert get(client, root) == {
        "name": "Sample",
        "parents": [],
        "directories": [{"name": "2024", "directoryId": year}],
        "files": [],
    }
    beach = open_directory(client, "Sample", "2024", "07 Summer", "Beach")
    directory = get(client, directory_id)
    files = f"/api/directories/{directory_id}/files"
    directory["files"].sort(key=lambda file: file["name"])
    assert directory == {
        "name": "07 Summer",
        "parents": [
            {"name": "Sample", "directoryId": root},
            {"name": "2024", "directoryId": year},
        ],
        "directories": [{"name": "Beach", "directoryId": beach}],
        "files": [
            {
                "name": "IMG_1.jpg",
                "kind": "photo",
                "thumbnailUrl": None,
                "previewUrl": None,
                "originalUrl": f"{files}/IMG_1.jpg/original?v=1720785802000000000",
                "takenAt": "2024-07-12T12:03:22Z",
            },
            {
                "name": "clip.mp4",
                "kind": "video",
                "thumbnailUrl": None,
                "previewUrl": None,
                "originalUrl": f"{files}/clip.mp4/original?v=1720785802000000000",
                "takenAt": "2024-07-12T12:03:22Z",
            },
        ],
    }

    (summer / "new.jpg").write_bytes(b"jpg")
    (summer / "New").mkdir()
    changed = get(client, directory_id)
    assert "new.jpg" in [file["name"] for file in changed["files"]]
    assert "New" in [found["name"] for found in changed["directories"]]


def test_only_media_files_without_a_leading_dot_are_visible(
    client: TestClient, drive: Path
) -> None:
    visible = {"IMG_1.JPG": "photo", "IMG_2.heic": "photo", "IMG_3.MOV": "video"}
    hidden = ["notes.txt", "jpg", "._IMG_1.JPG", ".hidden.jpg"]
    for name in [*visible, *hidden]:
        (drive / name).write_bytes(b"data")
    (drive / ".Trashes").mkdir()

    root = open_directory(client, "Sample")
    listed = get(client, root)
    assert {file["name"]: file["kind"] for file in listed["files"]} == visible
    assert listed["directories"] == []
    for name in visible:
        assert resolve_file(root, name) == (drive / name).resolve()
    for name in hidden:
        with pytest.raises(NotFound):
            resolve_file(root, name)


@pytest.mark.parametrize("mount_folder_stays", [True, False])
def test_an_unplugged_drive_is_unavailable_until_it_is_back(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, mount_folder_stays: bool
) -> None:
    usb, other = tmp_path / "usb", tmp_path / "other"
    for path in [usb, other]:
        (path / "2024").mkdir(parents=True)
    drives = [{"id": p.name, "name": p.name, "path": str(p)} for p in [usb, other]]
    monkeypatch.setenv("PI_GALLERY_DRIVES", json.dumps(drives))

    def available() -> dict[str, bool]:
        return {d["name"]: d["available"] for d in client.get("/api/drives").json()}

    with TestClient(create_app()) as client:
        root = open_directory(client, "usb")
        year = open_directory(client, "usb", "2024")
        shutil.move(usb, tmp_path / "unplugged")
        if mount_folder_stays:
            usb.mkdir()

        assert available() == {"usb": False, "other": True}
        assert_not_found(client, root)
        assert_not_found(client, year)
        assert get(client, open_directory(client, "other", "2024"))["name"] == "2024"

        if mount_folder_stays:
            usb.rmdir()
        shutil.move(tmp_path / "unplugged", usb)
        assert available() == {"usb": True, "other": True}
        assert get(client, year)["name"] == "2024"


def test_directories_that_cannot_be_opened_give_the_same_404(
    client: TestClient, drive: Path, caplog: pytest.LogCaptureFixture
) -> None:
    for name in ["deleted", "unreadable"]:
        (drive / name).mkdir()
    deleted = open_directory(client, "Sample", "deleted")
    unreadable = open_directory(client, "Sample", "unreadable")
    (drive / "deleted").rmdir()

    assert_not_found(client, "unknown")
    assert_not_found(client, deleted)
    (drive / "unreadable").chmod(0)
    try:
        assert_not_found(client, unreadable)
    finally:
        (drive / "unreadable").chmod(0o755)
    assert "Permission denied" in caplog.text  # the cause is only in the log


def test_an_original_is_sent_whole_or_in_parts(client: TestClient, drive: Path) -> None:
    originals = {"clip.MOV": "video/quicktime", "IMG 1 & #2?.jpg": "image/jpeg"}
    for name in originals:
        (drive / name).write_bytes(b"0123456789" * 20)
    files = get(client, open_directory(client, "Sample"))["files"]

    assert len(files) == 2
    for file in files:
        whole = client.get(file["originalUrl"])
        assert (whole.status_code, whole.content) == (200, b"0123456789" * 20)
        assert whole.headers["content-type"] == originals[file["name"]]
        part = client.get(file["originalUrl"], headers={"Range": "bytes=195-"})
        assert (part.status_code, part.content) == (206, b"56789")
        assert part.headers["content-range"] == "bytes 195-199/200"


def test_only_listed_files_have_an_original(client: TestClient, drive: Path) -> None:
    for name in ["a.mp4", ".hidden.mp4", "notes.txt"]:
        (drive / name).write_bytes(b"data")
    (drive / "link.mp4").symlink_to(drive / "a.mp4")
    root = open_directory(client, "Sample")

    for path in [
        *[f"{root}/files/{name}" for name in [".hidden.mp4", "notes.txt", "link.mp4"]],
        f"{root}/files/unknown.mp4",
        "unknown/files/a.mp4",
    ]:
        response = client.get(f"/api/directories/{path}/original")
        assert (response.status_code, response.json()) == (
            404,
            {"detail": "File not found"},
        ), path
