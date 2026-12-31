"""What the app knows about the media files on the drives."""

import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from db import connect, data_dir


@dataclass(frozen=True)
class ProcessedFile:
    """The version of a file whose thumbnail and preview are ready."""

    name: str
    size: int
    modified_ns: int
    taken_at: str | None  # the camera's local time


def save_files(directory_id: str, files: Iterable[tuple[str, int, int]]) -> None:
    """Add or update a directory's files, each a name, size and modification time.
    A changed file loses its details and must be processed again."""
    rows = [(directory_id, *file) for file in files]
    if not rows:
        return
    with connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.executemany(
            "INSERT INTO media_files (directory_id, name, size, modified_ns) "
            "VALUES (?, ?, ?, ?) ON CONFLICT (directory_id, name) "
            "DO UPDATE SET size = excluded.size, modified_ns = excluded.modified_ns, "
            "processed = 0, taken_at = NULL, details = NULL "
            "WHERE size != excluded.size OR modified_ns != excluded.modified_ns",
            rows,
        )
        connection.execute("COMMIT")


def unprocessed_names(directory_id: str) -> set[str]:
    """Saved files of a directory whose current version is not processed."""
    with connect() as connection:
        rows = connection.execute(
            "SELECT name FROM media_files WHERE directory_id = ? AND NOT processed",
            (directory_id,),
        ).fetchall()
    return {name for (name,) in rows}


def processed_files(directory_id: str) -> list[ProcessedFile]:
    with connect() as connection:
        rows = connection.execute(
            "SELECT name, size, modified_ns, taken_at FROM media_files "
            "WHERE directory_id = ? AND processed",
            (directory_id,),
        )
        return [ProcessedFile(*row) for row in rows]


def thumbnail_path(directory_id: str, name: str) -> Path:
    """Where the thumbnail of a file is stored, whether or not it exists."""
    return _image_path("thumbnails", directory_id, name)


def preview_path(directory_id: str, name: str) -> Path:
    """Where the preview of a file is stored, whether or not it exists."""
    return _image_path("previews", directory_id, name)


def _image_path(kind: str, directory_id: str, name: str) -> Path:
    digest = hashlib.sha256(f"{directory_id}/{name}".encode()).hexdigest()
    # Subdirectories keep any one of them from holding tens of thousands of files.
    return data_dir() / kind / digest[:2] / f"{digest}.webp"


def mark_processed(
    directory_id: str,
    name: str,
    size: int,
    modified_ns: int,
    *,
    taken_at: str | None,
    details: dict[str, Any],
) -> None:
    """Save the details and mark the thumbnail and preview as made, unless the saved
    file is a different version. taken_at is the camera's local time."""
    with connect() as connection:
        connection.execute(
            "UPDATE media_files SET processed = 1, taken_at = ?, details = ? "
            "WHERE directory_id = ? AND name = ? AND size = ? AND modified_ns = ?",
            (taken_at, json.dumps(details), directory_id, name, size, modified_ns),
        )
