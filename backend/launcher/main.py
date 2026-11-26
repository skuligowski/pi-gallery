import argparse
import importlib.util
import os
import signal
import subprocess
import sys
from pathlib import Path
from types import FrameType


def log(message: str) -> None:
    print(f"launcher: {message}", file=sys.stderr, flush=True)


def app_folder() -> Path:
    # Found without importing it: the launcher never imports `app`.
    spec = importlib.util.find_spec("app")
    if spec is None or spec.origin is None:
        raise SystemExit("launcher: the app package is not installed")
    return Path(spec.origin).parent


def web_command() -> list[str]:
    host = os.environ.get("PI_GALLERY_HOST", "0.0.0.0")
    port = os.environ.get("PI_GALLERY_PORT", "8000")
    command = [
        sys.executable,
        *("-m", "uvicorn", "app.main:create_app", "--factory"),
        *("--host", host, "--port", port),
    ]
    if os.environ.get("PI_GALLERY_RELOAD") == "1":
        command += ["--reload", "--reload-dir", str(app_folder())]
    return command


def run() -> int:
    web = subprocess.Popen(web_command())
    log(f"web process started (pid {web.pid})")
    stop_asked = False

    def stop(signum: int, _frame: FrameType | None) -> None:
        nonlocal stop_asked
        stop_asked = True
        log(f"stop asked for ({signal.Signals(signum).name})")
        web.send_signal(signal.SIGTERM)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    code = web.wait()
    log(f"web process ended with code {code}")
    return 0 if stop_asked else 1


def main() -> None:
    parser = argparse.ArgumentParser(prog="pi-gallery")
    parser.add_subparsers(dest="command", required=True).add_parser(
        "run", help="start the web process and watch it"
    )
    parser.parse_args()
    sys.exit(run())
