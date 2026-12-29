"""What the app knows about the media files on the drives."""

import hashlib
from collections.abc import Iterable
from pathlib import Path

from db import connect, data_dir


def save_files(directory_id: str, files: Iterable[tuple[str, int, int]]) -> None:
    """Add or update a directory's files, each a name, size and modification time.
    A changed file needs a new thumbnail."""
    rows = [(directory_id, *file) for file in files]
    if not rows:
        return
    with connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.executemany(
            "INSERT INTO media_files (directory_id, name, size, modified_ns) "
            "VALUES (?, ?, ?, ?) ON CONFLICT (directory_id, name) "
            "DO UPDATE SET size = excluded.size, modified_ns = excluded.modified_ns, "
            "has_thumbnail = has_thumbnail AND size = excluded.size "
            "AND modified_ns = excluded.modified_ns",
            rows,
        )
        connection.execute("COMMIT")


def names_without_thumbnail(directory_id: str) -> set[str]:
    """Saved files of a directory that have no up-to-date thumbnail."""
    with connect() as connection:
        rows = connection.execute(
            "SELECT name FROM media_files WHERE directory_id = ? AND NOT has_thumbnail",
            (directory_id,),
        ).fetchall()
    return {name for (name,) in rows}


def ready_thumbnails(directory_id: str) -> set[tuple[str, int, int]]:
    """Name, size and modification time of each file whose thumbnail and preview
    are ready."""
    with connect() as connection:
        rows = connection.execute(
            "SELECT name, size, modified_ns FROM media_files "
            "WHERE directory_id = ? AND has_thumbnail",
            (directory_id,),
        )
        return set(rows)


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


def record_thumbnail(directory_id: str, name: str, size: int, modified_ns: int) -> None:
    """Mark the thumbnail and preview as made, unless the saved file is a different
    version."""
    with connect() as connection:
        connection.execute(
            "UPDATE media_files SET has_thumbnail = 1 "
            "WHERE directory_id = ? AND name = ? AND size = ? AND modified_ns = ?",
            (directory_id, name, size, modified_ns),
        )
