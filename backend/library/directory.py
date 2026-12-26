"""Directory IDs and the table that finds the path for an ID."""

import base64
import hashlib
import hmac
import unicodedata
from collections.abc import Sequence

from db import connect, installation_secret


def store_ids(drive_id: str, paths: Sequence[str]) -> dict[str, str]:
    """ID of each directory path; saves the ones that are new or spelled differently."""
    if not paths:
        return {}
    secret = installation_secret()
    ids = {path: _directory_id(secret, drive_id, path) for path in paths}
    # Two spellings of one visible name share an ID; the last one is kept.
    rows = {directory_id: path for path, directory_id in ids.items()}
    with connect() as connection:
        marks = ",".join("?" * len(rows))
        known = dict(
            connection.execute(
                f"SELECT id, path FROM directories WHERE id IN ({marks})", list(rows)
            ).fetchall()
        )
        changed = [
            (directory_id, drive_id, path)
            for directory_id, path in rows.items()
            if known.get(directory_id) != path
        ]
        if changed:
            connection.execute("BEGIN IMMEDIATE")
            connection.executemany(
                "INSERT INTO directories (id, drive_id, path) VALUES (?, ?, ?) "
                "ON CONFLICT (id) DO UPDATE SET path = excluded.path",
                changed,
            )
            connection.execute("COMMIT")
    return ids


def find_directory(directory_id: str) -> tuple[str, str] | None:
    """Drive id and relative path of a stored directory."""
    with connect() as connection:
        return connection.execute(
            "SELECT drive_id, path FROM directories WHERE id = ?", (directory_id,)
        ).fetchone()


def _directory_id(secret: bytes, drive_id: str, path: str) -> str:
    """Saved links depend on this exact format (docs/architecture.md, Directory IDs)."""
    message = f"{drive_id}\0{unicodedata.normalize('NFC', path)}".encode()
    digest = hmac.digest(secret, message, hashlib.sha256)
    return base64.b32encode(digest[:16]).decode().rstrip("=").lower()
