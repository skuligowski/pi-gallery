"""Read-only routes for walking through the drives."""

import logging
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Path
from fastapi.responses import FileResponse

import library
from app.api_model import ApiModel
from media import ready_thumbnails, thumbnail_path

logger = logging.getLogger(__name__)


class Drive(ApiModel):
    name: str
    directory_id: str
    available: bool


class DirectoryLink(ApiModel):
    name: str
    directory_id: str


class MediaFile(ApiModel):
    name: str
    kind: library.MediaKind
    thumbnail_url: str | None  # None: no up-to-date thumbnail


class Directory(ApiModel):
    name: str
    parents: list[DirectoryLink]
    directories: list[DirectoryLink]
    files: list[MediaFile]


class ApiError(ApiModel):
    detail: str


router = APIRouter()


@router.get("/api/drives")
def get_drives() -> list[Drive]:
    return [
        Drive(
            name=drive.name,
            directory_id=drive.directory_id,
            available=drive.available,
        )
        for drive in library.list_drives()
    ]


@router.get(
    "/api/directories/{directoryId}",
    # "4XX" also keeps out FastAPI's 422, which cannot happen for a plain text ID.
    responses={404: {"model": ApiError}, "4XX": {"model": ApiError}},
)
def get_directory(
    directory_id: Annotated[str, Path(alias="directoryId")],
) -> Directory:
    try:
        directory = library.list_directory(directory_id)
    except (library.NotFound, library.DriveUnavailable) as error:
        # The cause can contain a path, so it goes only to the log.
        logger.warning("Cannot open directory %r: %s", directory_id, error)
        raise HTTPException(404, "Directory not found") from error
    ready = ready_thumbnails(directory_id)
    return Directory(
        name=directory.name,
        parents=_links(directory.parents),
        directories=_links(directory.directories),
        files=[
            MediaFile(
                name=file.name,
                kind=file.kind,
                thumbnail_url=_thumbnail_url(directory_id, file)
                if (file.name, file.size, file.modified_ns) in ready
                else None,
            )
            for file in directory.files
        ],
    )


@router.get(
    "/api/directories/{directoryId}/files/{name}/thumbnail",
    response_class=FileResponse,
    responses={
        200: {"content": {"image/webp": {}}},
        404: {"model": ApiError},
        "4XX": {"model": ApiError},
    },
)
def get_thumbnail(
    directory_id: Annotated[str, Path(alias="directoryId")], name: str
) -> FileResponse:
    path = thumbnail_path(directory_id, name)
    if not path.is_file():
        raise HTTPException(
            404, "Thumbnail not found", headers={"Cache-Control": "no-store"}
        )
    # Safe to keep for a year: a changed photo gets a different address.
    return FileResponse(
        path,
        media_type="image/webp",
        headers={"Cache-Control": "private, max-age=31536000, immutable"},
    )


def _thumbnail_url(directory_id: str, file: library.MediaFile) -> str:
    """The address of get_thumbnail; v only tells versions of the photo apart."""
    name = quote(file.name, safe="")
    return (
        f"/api/directories/{directory_id}/files/{name}/thumbnail?v={file.modified_ns}"
    )


def _links(directories: list[library.DirectoryLink]) -> list[DirectoryLink]:
    return [
        DirectoryLink(name=directory.name, directory_id=directory.directory_id)
        for directory in directories
    ]
