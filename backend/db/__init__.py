"""Local SQLite connections and database initialization."""

import os
import secrets
import sqlite3
import time
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

_SECRET = "installation_secret"


@contextmanager
def connect() -> Generator[sqlite3.Connection]:
    """Open a connection to the initialized database; always close it, rolling back
    unfinished writes."""
    path = _database_path()
    try:
        connection = sqlite3.connect(path, timeout=5, autocommit=True)
    except sqlite3.Error as error:
        raise RuntimeError(f"Cannot open SQLite database {path}: {error}") from error
    try:
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA synchronous=FULL")
        yield connection
    finally:
        connection.close()


def initialize() -> None:
    """Create or check the database once, before an application starts work."""
    if sqlite3.sqlite_version_info < (3, 35, 0):
        raise RuntimeError("SQLite 3.35 or later is required")
    path = _database_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise RuntimeError(f"Cannot open SQLite database {path}: {error}") from error
    with connect() as connection:
        try:
            _prepare(connection)
        except (sqlite3.Error, ValueError) as error:
            raise RuntimeError(
                f"Cannot initialize SQLite database {path}: {error}"
            ) from error


def installation_secret() -> bytes:
    """The installation's fixed random secret; directory IDs are derived from it."""
    with connect() as connection:
        row = connection.execute(
            "SELECT value FROM settings WHERE key = ?", (_SECRET,)
        ).fetchone()
    value: object = row[0] if row else None
    if not isinstance(value, bytes):
        raise RuntimeError("The installation secret is missing")
    return value


def data_dir() -> Path:
    """The app-data directory, shared by Web and Indexer."""
    directory = os.environ.get("PI_GALLERY_DATA_DIR")
    if not directory:
        raise RuntimeError("PI_GALLERY_DATA_DIR must name a local app-data directory")
    return Path(directory)


def _database_path() -> Path:
    return data_dir() / "gallery.sqlite3"


def _prepare(connection: sqlite3.Connection) -> None:
    deadline = time.monotonic() + 5
    while True:
        remaining_ms = max(1, int((deadline - time.monotonic()) * 1000))
        connection.execute(f"PRAGMA busy_timeout={remaining_ms}")
        try:
            # Changing journal mode can return BUSY immediately despite busy_timeout.
            mode = connection.execute("PRAGMA journal_mode=WAL").fetchone()[0]
            if mode != "wal":
                raise ValueError("WAL mode could not be enabled")
            connection.execute("BEGIN IMMEDIATE")
            has_tables = connection.execute(
                "SELECT 1 FROM sqlite_schema WHERE name NOT GLOB 'sqlite_*' LIMIT 1"
            ).fetchone()
            if not has_tables:
                _create_schema(connection)
            elif not _has_secret(connection):
                raise ValueError(
                    "The installation secret is missing; refusing to create a new "
                    "one, which would break saved links"
                )
            connection.execute("COMMIT")
            return
        except sqlite3.OperationalError as error:
            if connection.in_transaction:
                connection.execute("ROLLBACK")
            if (
                error.sqlite_errorcode & 0xFF != sqlite3.SQLITE_BUSY
                or time.monotonic() >= deadline
            ):
                raise
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))


def _create_schema(connection: sqlite3.Connection) -> None:
    """The layout changes freely until the first deployment, which also brings back
    the format version (ADR-0004). Until then, delete an old development database."""
    # settings: one plain value per key; SQLite keeps each value's type.
    connection.execute(
        "CREATE TABLE settings (key TEXT PRIMARY KEY, value BLOB NOT NULL)"
    )
    connection.execute(
        "INSERT INTO settings VALUES (?, ?)", (_SECRET, secrets.token_bytes(32))
    )
    # directories: finds the path for a directory ID; only library uses it.
    connection.execute(
        "CREATE TABLE directories "
        "(id TEXT PRIMARY KEY, drive_id TEXT NOT NULL, path TEXT NOT NULL)"
    )
    # queue_tasks: work for the Indexer; only taskqueue uses it.
    connection.execute(
        "CREATE TABLE queue_tasks "
        "(id INTEGER PRIMARY KEY, type TEXT NOT NULL, key TEXT NOT NULL, "
        "state TEXT NOT NULL, attempt TEXT, expires_at REAL, reason TEXT)"
    )
    connection.execute(
        "CREATE UNIQUE INDEX queue_tasks_active ON queue_tasks (type, key) "
        "WHERE state IN ('waiting', 'running')"
    )
    # media_files: every photo and video the Indexer found; only media uses it.
    connection.execute(
        "CREATE TABLE media_files "
        "(directory_id TEXT NOT NULL, name TEXT NOT NULL, size INTEGER NOT NULL, "
        "modified_ns INTEGER NOT NULL, processed INTEGER NOT NULL DEFAULT 0, "
        "taken_at TEXT, details TEXT, PRIMARY KEY (directory_id, name))"
    )


def _has_secret(connection: sqlite3.Connection) -> bool:
    has_table = connection.execute(
        "SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = 'settings'"
    ).fetchone()
    return bool(
        has_table
        and connection.execute(
            "SELECT 1 FROM settings WHERE key = ?", (_SECRET,)
        ).fetchone()
    )
