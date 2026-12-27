"""Read-only routes for walking through the drives."""

import logging
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path

import library
from app.api_model import ApiModel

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
    return Directory(
        name=directory.name,
        parents=_links(directory.parents),
        directories=_links(directory.directories),
        files=[MediaFile(name=file.name, kind=file.kind) for file in directory.files],
    )


def _links(directories: list[library.DirectoryLink]) -> list[DirectoryLink]:
    return [
        DirectoryLink(name=directory.name, directory_id=directory.directory_id)
        for directory in directories
    ]
