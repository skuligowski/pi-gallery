"""indexer-cli: starts on an empty database and keeps its data."""

import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path


def test_indexer_run_without_tasks_exits_and_keeps_the_database(
    tmp_path: Path, data_dir: Path
) -> None:
    command = Path(__file__).parents[2] / ".venv" / "bin" / "pi-gallery"
    result = subprocess.run(
        [str(command), "indexer", "run"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == "No tasks are waiting\n"
    database = data_dir / "gallery.sqlite3"
    assert database.is_file()
    with closing(sqlite3.connect(database, autocommit=True)) as connection:
        assert connection.execute("SELECT key FROM settings").fetchall() == [
            ("installation_secret",)
        ]
        connection.execute("CREATE TABLE keep (value TEXT)")
        connection.execute("INSERT INTO keep VALUES ('saved')")
    restarted = subprocess.run(
        [str(command), "indexer", "run"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert restarted.returncode == 0, restarted.stderr
    assert restarted.stdout == "No tasks are waiting\n"
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute("SELECT * FROM keep").fetchall() == [("saved",)]
