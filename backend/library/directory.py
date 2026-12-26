"""Directory IDs and the table that finds the path for an ID."""

import base64
import hashlib
import hmac
import unicodedata
from collections.abc import Sequence

from db import connect, installation_secret


def assign_ids(drive_id: str, paths: Sequence[str]) -> dict[str, str]:
    """The ID of each directory path, saved so that it can be found again."""
    if not paths:
        return {}
    secret = installation_secret()
    id_by_path = {path: _directory_id(secret, drive_id, path) for path in paths}
    print(f"assign_ids({drive_id}, {paths}) -> {id_by_path}")
    _save_new(drive_id, id_by_path)
    return id_by_path


def find_directory(directory_id: str) -> tuple[str, str] | None:
    """Drive id and relative path of a stored directory."""
    with connect() as connection:
        return connection.execute(
            "SELECT drive_id, path FROM directories WHERE id = ?", (directory_id,)
        ).fetchone()


def _save_new(drive_id: str, id_by_path: dict[str, str]) -> None:
    """Write only new or differently spelled paths; otherwise take no write lock."""
    # Two spellings of one visible name share an ID; the last one is kept.
    path_by_id = {directory_id: path for path, directory_id in id_by_path.items()}
    placeholders = ",".join("?" * len(path_by_id))
    with connect() as connection:
        saved = dict(
            connection.execute(
                f"SELECT id, path FROM directories WHERE id IN ({placeholders})",
                list(path_by_id),
            ).fetchall()
        )
        new_rows = [
            (directory_id, drive_id, path)
            for directory_id, path in path_by_id.items()
            if saved.get(directory_id) != path
        ]
        if not new_rows:
            return
        connection.execute("BEGIN IMMEDIATE")
        connection.executemany(
            "INSERT INTO directories (id, drive_id, path) VALUES (?, ?, ?) "
            "ON CONFLICT (id) DO UPDATE SET path = excluded.path",
            new_rows,
        )
        connection.execute("COMMIT")


def _directory_id(secret: bytes, drive_id: str, path: str) -> str:
    """Saved links depend on this exact format (docs/architecture.md, Directory IDs)."""
    message = f"{drive_id}\0{unicodedata.normalize('NFC', path)}".encode()
    digest = hmac.digest(secret, message, hashlib.sha256)
    return base64.b32encode(digest[:16]).decode().rstrip("=").lower()
