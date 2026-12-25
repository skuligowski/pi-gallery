import json
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "data"
    monkeypatch.setenv("PI_GALLERY_DATA_DIR", str(path))
    return path


@pytest.fixture(autouse=True)
def drive(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "drives" / "sample"
    path.mkdir(parents=True)
    drives = [{"id": "sample", "name": "Sample", "path": str(path)}]
    monkeypatch.setenv("PI_GALLERY_DRIVES", json.dumps(drives))
    return path
