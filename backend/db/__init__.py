"""Local SQLite connections and database initialization."""

import os
import sqlite3
import time
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path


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


def _database_path() -> Path:
    directory = os.environ.get("PI_GALLERY_DATA_DIR")
    if not directory:
        raise RuntimeError("PI_GALLERY_DATA_DIR must name a local app-data directory")
    return Path(directory) / "gallery.sqlite3"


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
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                existing = connection.execute(
                    "SELECT name FROM sqlite_schema "
                    "WHERE name NOT GLOB 'sqlite_*' LIMIT 1"
                ).fetchone()
                if existing:
                    raise ValueError(
                        "Unknown format in unversioned database; refusing to reset it"
                    )
                connection.execute("PRAGMA user_version=1")
            elif version != 1:
                raise ValueError(f"Unsupported database format {version}; expected 1")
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
