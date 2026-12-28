"""What the app knows about the media files on the drives."""

from collections.abc import Iterable

from db import connect


def save_files(directory_id: str, files: Iterable[tuple[str, int, int]]) -> None:
    """Add or update a directory's files, each a name, size and modification time."""
    rows = [(directory_id, *file) for file in files]
    if not rows:
        return
    with connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.executemany(
            "INSERT INTO media_files (directory_id, name, size, modified_ns) "
            "VALUES (?, ?, ?, ?) ON CONFLICT (directory_id, name) "
            "DO UPDATE SET size = excluded.size, modified_ns = excluded.modified_ns",
            rows,
        )
        connection.execute("COMMIT")
