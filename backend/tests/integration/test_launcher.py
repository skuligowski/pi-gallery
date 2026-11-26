"""launcher: `pi-gallery run` starts the web process, stops it cleanly and exits when it dies."""

import os
import signal
import socket
import subprocess
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import httpx
import pytest

COMMAND = Path(__file__).parents[2] / ".venv" / "bin" / "pi-gallery"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_for_health(port: int) -> None:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            if httpx.get(f"http://127.0.0.1:{port}/api/health").status_code == 200:
                return
        except httpx.TransportError:
            pass
        time.sleep(0.1)
    raise AssertionError(
        f"/api/health did not answer 200 on port {port} within 10 seconds"
    )


def children_of(pid: int) -> list[int]:
    result = subprocess.run(["pgrep", "-P", str(pid)], capture_output=True, text=True)
    return [int(line) for line in result.stdout.split()]


Start = Callable[[], tuple[subprocess.Popen[bytes], int]]


@pytest.fixture
def start() -> Iterator[Start]:
    started: list[subprocess.Popen[bytes]] = []

    def start_launcher() -> tuple[subprocess.Popen[bytes], int]:
        port = free_port()
        env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("PI_GALLERY_UI_DIR", "PI_GALLERY_RELOAD")
        }
        env.update(PI_GALLERY_HOST="127.0.0.1", PI_GALLERY_PORT=str(port))
        process = subprocess.Popen([str(COMMAND), "run"], env=env)
        started.append(process)
        return process, port

    yield start_launcher
    # Never leave a server running, even when the test failed.
    for process in started:
        for pid in children_of(process.pid):
            os.kill(pid, signal.SIGKILL)
        process.kill()
        process.wait()


def test_launcher_when_started_then_health_answers_200_within_10_seconds(
    start: Start,
) -> None:
    """
    WHEN `pi-gallery run` is started with `PI_GALLERY_HOST=127.0.0.1` and a free port in `PI_GALLERY_PORT`
    THEN `GET /api/health` on that port answers 200 within 10 seconds
    """
    _, port = start()

    wait_for_health(port)


def test_launcher_when_it_gets_sigterm_then_it_exits_with_0_and_the_port_is_closed(
    start: Start,
) -> None:
    """
    WHEN the running launcher gets SIGTERM
    THEN it exits with code 0 within 10 seconds, and the port no longer answers
    """
    process, port = start()
    wait_for_health(port)

    process.send_signal(signal.SIGTERM)

    assert process.wait(timeout=10) == 0
    with pytest.raises(httpx.TransportError):
        httpx.get(f"http://127.0.0.1:{port}/api/health")


def test_launcher_when_the_web_process_dies_then_it_exits_with_a_non_zero_code(
    start: Start,
) -> None:
    """
    WHEN the web process of a running launcher is killed
    THEN the launcher exits with a non-zero code within 10 seconds
    """
    process, port = start()
    wait_for_health(port)

    os.kill(children_of(process.pid)[0], signal.SIGKILL)

    assert process.wait(timeout=10) != 0
