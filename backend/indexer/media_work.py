"""What the photo and video tasks share: running a tool and saving its images."""

import os
import subprocess
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from pathlib import Path

TIMEOUT_SECONDS = 60


class MediaFailed(Exception):
    """The file is damaged or takes too long."""


def file_key(directory_id: str, name: str) -> str:
    """The key of a task that works on one file."""
    return f"{directory_id}/{name}"


def run_tool(command: Sequence[str | Path], source: Path) -> str:
    """Run a command that reads the source file; return what it printed. It has the
    lowest priority, so that Web and other services go first."""
    try:
        result = subprocess.run(
            ["nice", "-n", "19", *command],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired as error:
        raise MediaFailed(
            f"{source}: took longer than {TIMEOUT_SECONDS} seconds"
        ) from error
    if result.returncode:
        # The last line of a Python traceback names the error.
        lines = result.stderr.strip().splitlines()
        reason = lines[-1] if lines else f"process ended with {result.returncode}"
        raise MediaFailed(f"{source}: {reason}")
    return result.stdout


@contextmanager
def replace_files(finals: list[Path], attempt: str) -> Generator[list[Path]]:
    """Give temporary paths to write to; move them into place unless it fails."""
    for final in finals:
        final.parent.mkdir(parents=True, exist_ok=True)
    temporaries = [final.with_suffix(f".{attempt}.tmp") for final in finals]
    try:
        yield temporaries
        for temporary, final in zip(temporaries, finals, strict=True):
            _flush(temporary)
            temporary.replace(final)
    finally:
        for temporary in temporaries:
            temporary.unlink(missing_ok=True)
    for final in finals:
        _flush(final.parent)


def _flush(path: Path) -> None:
    """Make a file's content, or the new names in a directory, survive a power loss."""
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
