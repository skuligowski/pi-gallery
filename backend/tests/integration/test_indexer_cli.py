"""indexer-cli: the skeleton prints its greeting and exits."""

import subprocess
from pathlib import Path


def test_indexer_when_started_then_prints_greeting_and_exits(tmp_path: Path) -> None:
    command = Path(__file__).parents[2] / ".venv" / "bin" / "pi-gallery"
    result = subprocess.run(
        [str(command), "indexer"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == "Hello indexer\n"
