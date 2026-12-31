import io
import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from PIL.ExifTags import IFD, Base

import indexer.main
from app.main import create_app


@pytest.fixture
def client(drive: Path) -> Iterator[TestClient]:
    with TestClient(create_app()) as client:
        yield client


def write_photo(path: Path, colour: str = "red") -> None:
    Image.new("RGB", (900, 900), colour).save(path, "JPEG")


def index() -> None:
    indexer.main.enqueue()
    indexer.main.run()


def root_id(client: TestClient) -> str:
    return client.get("/api/drives").json()[0]["directoryId"]


def thumbnail_urls(client: TestClient) -> dict[str, str | None]:
    files = client.get(f"/api/directories/{root_id(client)}").json()["files"]
    return {file["name"]: file["thumbnailUrl"] for file in files}


def preview_urls(client: TestClient) -> dict[str, str | None]:
    files = client.get(f"/api/directories/{root_id(client)}").json()["files"]
    return {file["name"]: file["previewUrl"] for file in files}


def test_only_an_indexed_photo_has_a_thumbnail_address(
    client: TestClient, drive: Path
) -> None:
    write_photo(drive / "a.jpg")
    (drive / "b.heic").write_bytes(b"x")
    (drive / "c.mp4").write_bytes(b"x")
    index()
    write_photo(drive / "new.jpg")

    urls = thumbnail_urls(client)
    assert [name for name, url in urls.items() if url] == ["a.jpg"]
    assert urls.keys() == {"a.jpg", "b.heic", "c.mp4", "new.jpg"}
    response = client.get(str(urls["a.jpg"]))
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/webp"
    assert response.headers["cache-control"] == "private, max-age=31536000, immutable"
    assert response.content[8:12] == b"WEBP"

    previews = preview_urls(client)
    assert [name for name, url in previews.items() if url] == ["a.jpg"]
    preview = client.get(str(previews["a.jpg"]))
    assert preview.headers["content-type"] == "image/webp"
    assert preview.headers["cache-control"] == response.headers["cache-control"]
    with Image.open(io.BytesIO(preview.content)) as image:
        assert image.size == (900, 900)


def test_a_changed_photo_gets_a_new_address_after_indexing(
    client: TestClient, drive: Path
) -> None:
    photo = drive / "a.jpg"
    write_photo(photo)
    index()
    old_url = str(thumbnail_urls(client)["a.jpg"])
    old_picture = client.get(old_url).content

    write_photo(photo, "blue")
    os.utime(photo, ns=(1, 1))
    assert thumbnail_urls(client) == {"a.jpg": None}

    index()
    new_url = str(thumbnail_urls(client)["a.jpg"])
    assert new_url != old_url
    assert client.get(new_url).content != old_picture


def test_date_taken_comes_from_the_camera_or_else_from_the_file(
    client: TestClient, drive: Path
) -> None:
    exif = Image.Exif()
    exif.get_ifd(IFD.Exif)[Base.DateTimeOriginal] = "2024:07:12 14:03:22"
    photo = drive / "camera.jpg"
    Image.new("RGB", (900, 900)).save(photo, "JPEG", exif=exif)
    write_photo(drive / "none.jpg")
    os.utime(drive / "none.jpg", (1720785802, 1720785802))
    index()

    def dates() -> dict[str, str]:
        files = client.get(f"/api/directories/{root_id(client)}").json()["files"]
        return {file["name"]: file["takenAt"] for file in files}

    assert dates() == {
        "camera.jpg": "2024-07-12T14:03:22",
        "none.jpg": "2024-07-12T12:03:22Z",
    }
    os.utime(photo, (0, 0))  # changed, and not indexed again
    assert dates()["camera.jpg"] == "1970-01-01T00:00:00Z"


def test_names_with_special_characters_get_a_working_address(
    client: TestClient, drive: Path
) -> None:
    # Not "%25": the test client, unlike a real server, decodes addresses twice.
    names = ["a#1?.jpg", "100% & more+.jpg", "Zażółć gęślą.jpg", 'say "hi".jpg']
    for name in names:
        write_photo(drive / name)
    index()

    urls = thumbnail_urls(client)
    assert len(urls) == len(names)
    for name, url in urls.items():
        assert client.get(str(url)).status_code == 200, name


def test_a_missing_image_gives_404_that_is_not_kept(
    client: TestClient, drive: Path
) -> None:
    write_photo(drive / "a.jpg")
    for path in [
        f"{root_id(client)}/files/a.jpg",
        f"{root_id(client)}/files/unknown.jpg",
        "unknown/files/a.jpg",
    ]:
        for image in ["thumbnail", "preview"]:
            response = client.get(f"/api/directories/{path}/{image}")
            assert response.status_code == 404
            assert response.json() == {"detail": f"{image.capitalize()} not found"}
            assert response.headers["cache-control"] == "no-store"
