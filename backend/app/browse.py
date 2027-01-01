"""Read-only routes for walking through the drives."""

import logging
from datetime import UTC, datetime
from pathlib import Path as FilePath
from typing import Annotated, Any, Literal
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Path
from fastapi.responses import FileResponse

import library
from app.api_model import ApiModel
from media import ProcessedFile, preview_path, processed_files, thumbnail_path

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
    # None: no up-to-date image
    thumbnail_url: str | None
    preview_url: str | None
    original_url: str
    # The camera's local time, without a zone, or else a time in UTC, with Z.
    taken_at: str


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
    # A file changed since it was processed is not found here.
    processed = {
        (file.name, file.size, file.modified_ns): file
        for file in processed_files(directory_id)
    }
    return Directory(
        name=directory.name,
        parents=_links(directory.parents),
        directories=_links(directory.directories),
        files=[
            _media_file(
                directory_id,
                file,
                processed.get((file.name, file.size, file.modified_ns)),
            )
            for file in directory.files
        ],
    )


_IMAGE_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {"content": {"image/webp": {}}},
    404: {"model": ApiError},
    "4XX": {"model": ApiError},
}


@router.get(
    "/api/directories/{directoryId}/files/{name}/thumbnail",
    response_class=FileResponse,
    responses=_IMAGE_RESPONSES,
)
def get_thumbnail(
    directory_id: Annotated[str, Path(alias="directoryId")], name: str
) -> FileResponse:
    return _image(thumbnail_path(directory_id, name), "Thumbnail not found")


@router.get(
    "/api/directories/{directoryId}/files/{name}/preview",
    response_class=FileResponse,
    responses=_IMAGE_RESPONSES,
)
def get_preview(
    directory_id: Annotated[str, Path(alias="directoryId")], name: str
) -> FileResponse:
    return _image(preview_path(directory_id, name), "Preview not found")


@router.get(
    "/api/directories/{directoryId}/files/{name}/original",
    response_class=FileResponse,
    responses={
        200: {"content": {"application/octet-stream": {}}},
        206: {"description": "The requested part of the file"},
        404: {"model": ApiError},
        "4XX": {"model": ApiError},
    },
)
def get_original(
    directory_id: Annotated[str, Path(alias="directoryId")], name: str
) -> FileResponse:
    """The file as it is on the drive, or the part named in the Range header."""
    try:
        path = library.resolve_file(directory_id, name)
    except (library.NotFound, library.DriveUnavailable) as error:
        # The cause can contain a path, so it goes only to the log.
        logger.warning("Cannot open file %r: %s", name, error)
        raise HTTPException(404, "File not found") from error
    return FileResponse(path, headers={"Cache-Control": "private"})


def _image(path: FilePath, not_found: str) -> FileResponse:
    if not path.is_file():
        raise HTTPException(404, not_found, headers={"Cache-Control": "no-store"})
    # Safe to keep for a year: a changed photo gets a different address.
    return FileResponse(
        path,
        media_type="image/webp",
        headers={"Cache-Control": "private, max-age=31536000, immutable"},
    )


def _media_file(
    directory_id: str, file: library.MediaFile, processed: ProcessedFile | None
) -> MediaFile:
    return MediaFile(
        name=file.name,
        kind=file.kind,
        thumbnail_url=_file_url(directory_id, file, "thumbnail") if processed else None,
        preview_url=_file_url(directory_id, file, "preview") if processed else None,
        original_url=_file_url(directory_id, file, "original"),
        taken_at=(processed and processed.taken_at) or _file_date(file),
    )


def _file_date(file: library.MediaFile) -> str:
    date = datetime.fromtimestamp(file.modified_ns // 10**9, UTC)
    return date.strftime("%Y-%m-%dT%H:%M:%SZ")


def _file_url(
    directory_id: str,
    file: library.MediaFile,
    variant: Literal["thumbnail", "preview", "original"],
) -> str:
    """The address of get_thumbnail, get_preview or get_original; v only changes
    when the file does."""
    name = quote(file.name, safe="")
    return (
        f"/api/directories/{directory_id}/files/{name}/{variant}?v={file.modified_ns}"
    )


def _links(directories: list[library.DirectoryLink]) -> list[DirectoryLink]:
    return [
        DirectoryLink(name=directory.name, directory_id=directory.directory_id)
        for directory in directories
    ]
