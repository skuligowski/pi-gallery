import os
import select
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

COMMAND = Path(__file__).parents[2] / ".venv/bin/pi-gallery"
TABLES = "SELECT name FROM sqlite_schema WHERE type = 'table'"
NEW_TABLES = [("settings",), ("directories",), ("queue_tasks",), ("media_files",)]


def test_connections_preserve_data_and_enforce_settings(data_dir: Path) -> None:
    from db import connect, initialize

    initialize()
    with connect() as connection:
        assert connection.execute(TABLES).fetchall() == NEW_TABLES
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("CREATE TABLE parent (id INTEGER PRIMARY KEY)")
        connection.execute("CREATE TABLE child (parent_id REFERENCES parent(id))")
        connection.execute("INSERT INTO parent VALUES (42)")
        connection.execute("COMMIT")

    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        connection.execute("SELECT 1")

    for _ in range(2):
        with connect() as reopened:
            assert reopened.execute("SELECT id FROM parent").fetchall() == [(42,)]
            assert reopened.execute("PRAGMA journal_mode").fetchone() == ("wal",)
            assert reopened.execute("PRAGMA synchronous").fetchone() == (2,)
            assert reopened.execute("PRAGMA busy_timeout").fetchone() == (5000,)
            with pytest.raises(sqlite3.IntegrityError):
                reopened.execute("INSERT INTO child VALUES (99)")


def test_a_new_connection_can_read_while_a_writer_holds_the_lock(
    data_dir: Path,
) -> None:
    from db import connect, initialize

    initialize()
    with connect() as writer:
        writer.execute("BEGIN IMMEDIATE")
        writer.execute("CREATE TABLE pending (value TEXT)")
        started = time.monotonic()
        with connect() as reader:
            assert reader.execute(TABLES).fetchall() == NEW_TABLES
        assert time.monotonic() - started < 1
        writer.execute("ROLLBACK")


def test_two_processes_initialize_one_empty_database(data_dir: Path) -> None:
    # Release both children together, after they have imported the database module.
    code = (
        "from db import initialize, installation_secret; print('ready', flush=True); "
        "input(); initialize(); print(installation_secret().hex())"
    )
    with (
        subprocess.Popen(
            [sys.executable, "-c", code],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        ) as first,
        subprocess.Popen(
            [sys.executable, "-c", code],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        ) as second,
    ):
        try:
            for process in (first, second):
                assert process.stdout is not None
                assert select.select([process.stdout], [], [], 5)[0], (
                    "Child did not start"
                )
                assert process.stdout.readline() == "ready\n"
            for process in (first, second):
                assert process.stdin is not None
                process.stdin.write("\n")
                process.stdin.flush()
            secrets: list[str] = []
            for process in (first, second):
                output, error = process.communicate(timeout=10)
                assert process.returncode == 0, error
                secrets.append(output)
        finally:
            for process in (first, second):
                if process.poll() is None:
                    process.kill()
    with closing(sqlite3.connect(data_dir / "gallery.sqlite3")) as connection:
        assert connection.execute("PRAGMA journal_mode").fetchone() == ("wal",)
        assert connection.execute("SELECT count(*) FROM settings").fetchone() == (1,)
    assert secrets[0] == secrets[1]
    assert len(bytes.fromhex(secrets[0])) == 32


@pytest.mark.parametrize("release_lock", [True, False])
def test_startup_waits_for_a_writer_but_has_a_deadline(
    data_dir: Path, release_lock: bool
) -> None:
    data_dir.mkdir()
    # Hold a DELETE-mode database open to also exercise first-time WAL setup.
    with closing(sqlite3.connect(data_dir / "gallery.sqlite3")) as holder:
        holder.execute("BEGIN IMMEDIATE")
        with subprocess.Popen(
            [str(COMMAND), "indexer", "run"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        ) as process:
            try:
                time.sleep(0.3)
                assert process.poll() is None
                started = time.monotonic()
                if release_lock:
                    holder.rollback()
                output, error = process.communicate(timeout=8)
                assert time.monotonic() - started < 7
                if release_lock:
                    assert process.returncode == 0, error
                    assert output == "No tasks are waiting\n"
                else:
                    assert process.returncode != 0
                    assert "locked" in error.lower()
                    assert "gallery.sqlite3" in error
                    assert "No tasks are waiting" not in output
            finally:
                if process.poll() is None:
                    process.kill()


@pytest.mark.parametrize("command", ["web", "indexer run"])
def test_a_database_of_another_app_fails_startup_without_changes(
    data_dir: Path, command: str
) -> None:
    # Also stands for a development database from before the settings table.
    data_dir.mkdir()
    database = data_dir / "gallery.sqlite3"
    with closing(sqlite3.connect(database, autocommit=True)) as connection:
        connection.execute("CREATE TABLE keep (value TEXT)")
        connection.execute("INSERT INTO keep VALUES ('saved')")
    result = subprocess.run(
        [str(COMMAND), *command.split()],
        capture_output=True,
        text=True,
        timeout=10,
        env={**os.environ, "PI_GALLERY_RELOAD": "0", "PI_GALLERY_PORT": "0"},
    )
    assert result.returncode != 0
    assert "installation secret is missing" in result.stderr
    assert "Application startup complete" not in result.stderr
    assert "No tasks are waiting" not in result.stdout
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute("SELECT * FROM keep").fetchall() == [("saved",)]


@pytest.mark.parametrize("problem", ["missing", "file", "unwritable"])
@pytest.mark.parametrize("command", ["web", "indexer run"])
def test_invalid_configuration_prevents_application_startup(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, problem: str, command: str
) -> None:
    if problem == "missing":
        monkeypatch.delenv("PI_GALLERY_DATA_DIR")
    elif problem == "file":
        data_dir.write_text("not a directory")
    else:
        data_dir.mkdir(mode=0o500)
    try:
        result = subprocess.run(
            [str(COMMAND), *command.split()],
            capture_output=True,
            text=True,
            timeout=10,
            env={**os.environ, "PI_GALLERY_RELOAD": "0", "PI_GALLERY_PORT": "0"},
        )
        assert result.returncode != 0
        assert (
            "PI_GALLERY_DATA_DIR" if problem == "missing" else str(data_dir)
        ) in result.stderr
        assert "Application startup complete" not in result.stderr
        assert "No tasks are waiting" not in result.stdout
    finally:
        if problem == "unwritable":
            data_dir.chmod(0o700)


def test_old_sqlite_is_rejected_before_creating_data(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from db import initialize

    monkeypatch.setattr(sqlite3, "sqlite_version_info", (3, 34, 0))
    with pytest.raises(RuntimeError, match="SQLite 3.35"):
        initialize()
    assert not data_dir.exists()


def test_app_creation_has_no_database_effect_but_startup_initializes(
    data_dir: Path,
) -> None:
    app = create_app()
    assert app.openapi()["paths"]["/api/health"]
    assert not data_dir.exists()
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        assert (data_dir / "gallery.sqlite3").is_file()
        with closing(
            sqlite3.connect(data_dir / "gallery.sqlite3", autocommit=True)
        ) as connection:
            connection.execute("CREATE TABLE keep (value TEXT)")
            connection.execute("INSERT INTO keep VALUES ('saved')")
    with TestClient(create_app()) as client:
        assert client.get("/api/health").status_code == 200
        with closing(sqlite3.connect(data_dir / "gallery.sqlite3")) as connection:
            assert connection.execute("SELECT * FROM keep").fetchall() == [("saved",)]


def test_the_installation_secret_is_created_once_and_kept(data_dir: Path) -> None:
    from db import initialize, installation_secret

    initialize()
    secret = installation_secret()
    assert len(secret) == 32
    initialize()
    assert installation_secret() == secret
    with closing(sqlite3.connect(data_dir / "gallery.sqlite3")) as connection:
        assert connection.execute("SELECT key FROM settings").fetchall() == [
            ("installation_secret",)
        ]


@pytest.mark.parametrize("command", ["web", "indexer run"])
def test_a_missing_secret_stops_startup_without_changes(
    data_dir: Path, command: str
) -> None:
    from db import initialize

    initialize()
    database = data_dir / "gallery.sqlite3"
    with closing(sqlite3.connect(database, autocommit=True)) as connection:
        connection.execute("DELETE FROM settings")
        connection.execute("CREATE TABLE keep (value TEXT)")
        connection.execute("INSERT INTO keep VALUES ('saved')")
    result = subprocess.run(
        [str(COMMAND), *command.split()],
        capture_output=True,
        text=True,
        timeout=10,
        env={**os.environ, "PI_GALLERY_RELOAD": "0", "PI_GALLERY_PORT": "0"},
    )
    assert result.returncode != 0
    assert "installation secret is missing" in result.stderr
    assert "Application startup complete" not in result.stderr
    assert "No tasks are waiting" not in result.stdout
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute("SELECT * FROM keep").fetchall() == [("saved",)]
        assert connection.execute("SELECT * FROM settings").fetchall() == []
