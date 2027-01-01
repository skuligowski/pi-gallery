"""`indexer run --watch` waits for new tasks until it is stopped."""

import os
import signal
import subprocess
import time
from pathlib import Path

import pytest
from PIL import Image

import indexer.main
from db import connect

COMMAND = Path(__file__).parents[2] / ".venv" / "bin" / "pi-gallery"


def states(task_type: str) -> list[tuple[str, str | None]]:
    with connect() as connection:
        return connection.execute(
            "SELECT state, reason FROM queue_tasks WHERE type = ? ORDER BY id",
            (task_type,),
        ).fetchall()


def wait_until_done(task_type: str, count: int) -> list[str]:
    """Wait for this many finished tasks; return their states."""
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        found = [state for state, _ in states(task_type)]
        if len(found) == count and not {"waiting", "running"} & set(found):
            return found
        time.sleep(0.05)
    raise AssertionError(f"{task_type}: {states(task_type)}")


def test_new_tasks_are_done_while_it_runs_also_after_a_failure(drive: Path) -> None:
    (drive / "broken.jpg").write_bytes(b"not a photo")
    indexer.main.enqueue()
    with subprocess.Popen(
        [str(COMMAND), "indexer", "run", "--watch"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ) as process:
        try:
            assert process.stdout
            assert wait_until_done("photo", 1) == ["failed"]
            # The counts come when it becomes idle, and are not held back.
            while process.stdout.readline() != "photo: 0 done, 1 failed\n":
                assert process.poll() is None

            (drive / "broken.jpg").unlink()
            Image.new("RGB", (9, 9)).save(drive / "new.jpg")
            indexer.main.enqueue()
            assert wait_until_done("photo", 2) == ["failed", "done"]
            while process.stdout.readline() != "photo: 1 done, 0 failed\n":
                assert process.poll() is None

            process.send_signal(signal.SIGTERM)
            output, error = process.communicate(timeout=5)
            assert (process.returncode, output, error) == (130, "", "")
        finally:
            if process.poll() is None:
                process.kill()


def test_stopping_the_container_fails_the_current_task(
    drive: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def stopped_by_docker(task: object) -> None:
        os.kill(os.getpid(), signal.SIGTERM)
        time.sleep(5)

    monkeypatch.setattr(indexer.main, "scan_drive", stopped_by_docker)
    indexer.main.enqueue()
    before = signal.getsignal(signal.SIGTERM)
    # Without the handler under test, the signal must not end the test run.
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    try:
        with pytest.raises(SystemExit) as stop:
            indexer.main.run(watch=True)
    finally:
        signal.signal(signal.SIGTERM, before)

    assert stop.value.code == 130
    assert states("scan") == [("failed", "stopped")]
