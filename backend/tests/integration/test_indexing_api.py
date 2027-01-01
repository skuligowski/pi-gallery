import json
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import indexer.main
from app.main import create_app
from db import connect


def test_a_request_queues_one_scan_per_drive_and_a_second_adds_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    drives = [
        {"id": name, "name": name, "path": str(tmp_path / name)}
        for name in ("usb", "sample")
    ]
    monkeypatch.setenv("PI_GALLERY_DRIVES", json.dumps(drives))

    with TestClient(create_app()) as client:
        for _ in range(2):
            response = client.post("/api/indexing")
            assert response.status_code == 202
            assert response.content == b""

    with connect() as connection:
        assert connection.execute(
            "SELECT type, key, state FROM queue_tasks ORDER BY id"
        ).fetchall() == [("scan", "usb", "waiting"), ("scan", "sample", "waiting")]


def test_the_status_counts_the_tasks_of_the_last_update(
    drive: Path,
) -> None:
    for name in ("one.jpg", "two.jpg"):
        Image.new("RGB", (9, 9)).save(drive / name)
    (drive / "broken.jpg").write_bytes(b"not a photo")

    with TestClient(create_app()) as client:

        def status() -> dict[str, int]:
            return client.get("/api/indexing").json()

        assert status() == {"waiting": 0, "running": 0, "done": 0, "failed": 0}
        client.post("/api/indexing")
        assert status() == {"waiting": 1, "running": 0, "done": 0, "failed": 0}
        for done in (3, 1):  # the scan and 2 photos, then only the scan
            with pytest.raises(SystemExit):
                indexer.main.run()
            assert status() == {"waiting": 0, "running": 0, "done": done, "failed": 1}
            client.post("/api/indexing")


def test_web_does_not_load_the_media_libraries() -> None:
    code = "import sys, app.main; print({'PIL', 'av'} & set(sys.modules))"
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=Path(__file__).parents[2],
        capture_output=True,
        text=True,
    )
    assert result.stdout == "set()\n", result.stderr
