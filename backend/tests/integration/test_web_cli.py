"""web-cli: independent startup, shutdown, startup failure and reload."""

import os
import shutil
import signal
import socket
import subprocess
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import httpx
import pytest

BACKEND = Path(__file__).parents[2]
COMMAND = BACKEND / ".venv" / "bin" / "pi-gallery"
Start = Callable[[bool, int], tuple[subprocess.Popen[bytes], int]]


def wait_for_health(
    process: subprocess.Popen[bytes], port: int, version: str = "0.1.0"
) -> None:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        assert process.poll() is None, "Web exited before becoming ready"
        try:
            response = httpx.get(f"http://127.0.0.1:{port}/api/health", timeout=0.5)
            if response.status_code == 200 and response.json()["version"] == version:
                return
        except httpx.TransportError:
            pass
        time.sleep(0.1)
    raise AssertionError("Web did not return the expected health response")


@pytest.fixture
def start(tmp_path: Path) -> Iterator[Start]:
    processes: list[subprocess.Popen[bytes]] = []

    def start_web(
        reload: bool = False, port: int = 0
    ) -> tuple[subprocess.Popen[bytes], int]:
        if not port:
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
        env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("PI_GALLERY_UI_DIR", "PI_GALLERY_RELOAD")
        }
        env.update(PI_GALLERY_HOST="127.0.0.1", PI_GALLERY_PORT=str(port))
        if reload:
            shutil.copytree(
                BACKEND / "app",
                tmp_path / "app",
                ignore=shutil.ignore_patterns("__pycache__"),
            )
            env.update(PI_GALLERY_RELOAD="1", PYTHONPATH=str(tmp_path))
        process = subprocess.Popen(
            [str(COMMAND), "web"], env=env, cwd=tmp_path, start_new_session=True
        )
        processes.append(process)
        return process, port

    yield start_web
    for process in processes:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)


def test_web_when_started_then_health_answers(start: Start) -> None:
    process, port = start(False, 0)
    wait_for_health(process, port)


@pytest.mark.parametrize(
    ("stop_signal", "exit_code"),
    [(signal.SIGTERM, -signal.SIGTERM), (signal.SIGINT, 0)],
)
def test_web_when_stopped_then_exits_and_closes_port(
    start: Start, stop_signal: signal.Signals, exit_code: int
) -> None:
    process, port = start(False, 0)
    wait_for_health(process, port)
    process.send_signal(stop_signal)
    assert process.wait(timeout=10) == exit_code
    with pytest.raises(httpx.TransportError):
        httpx.get(f"http://127.0.0.1:{port}/api/health")


def test_web_when_port_occupied_then_exits_nonzero(start: Start) -> None:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        process, _ = start(False, sock.getsockname()[1])
        assert process.wait(timeout=10) != 0


def test_web_when_source_changes_then_reloads(start: Start, tmp_path: Path) -> None:
    process, port = start(True, 0)
    wait_for_health(process, port)
    source = tmp_path / "app" / "health.py"
    # Ensure the stat reloader and Python bytecode cache see a new modification time.
    time.sleep(1.1)
    source.write_text(
        source.read_text().replace("version=APP_VERSION", 'version="reloaded"')
    )
    wait_for_health(process, port, "reloaded")
    process.send_signal(signal.SIGTERM)
    assert process.wait(timeout=10) in (0, -signal.SIGTERM)
    with pytest.raises(httpx.TransportError):
        httpx.get(f"http://127.0.0.1:{port}/api/health")
