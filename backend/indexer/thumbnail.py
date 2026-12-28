"""Makes and saves the thumbnail of one photo."""

import os
import subprocess
import sys
from pathlib import Path, PurePath

from library import resolve_file
from media import record_thumbnail, thumbnail_path
from taskqueue import Task

TIMEOUT_SECONDS = 60


class ThumbnailFailed(Exception):
    """The photo is damaged or takes too long."""


def can_have_thumbnail(name: str) -> bool:
    return PurePath(name).suffix.lower() in (".jpg", ".jpeg")


def thumbnail_key(directory_id: str, name: str) -> str:
    return f"{directory_id}/{name}"


def save_thumbnail(task: Task) -> None:
    """Make the thumbnail of the photo named by the task's key."""
    directory_id, _, name = task.key.partition("/")
    photo = resolve_file(directory_id, name)
    source = photo.stat()
    final = thumbnail_path(directory_id, name)
    final.parent.mkdir(parents=True, exist_ok=True)
    temporary = final.with_suffix(f".{task.attempt}.tmp")
    try:
        _run_process(photo, temporary)
        temporary.replace(final)
    finally:
        temporary.unlink(missing_ok=True)
    _flush_directory(final.parent)
    record_thumbnail(directory_id, name, source.st_size, source.st_mtime_ns)


def _run_process(photo: Path, output: Path) -> None:
    command = [sys.executable, "-m", "indexer.make_thumbnail", str(photo), str(output)]
    try:
        result = subprocess.run(
            command, capture_output=True, text=True, timeout=TIMEOUT_SECONDS
        )
    except subprocess.TimeoutExpired as error:
        raise ThumbnailFailed(
            f"{photo}: took longer than {TIMEOUT_SECONDS} seconds"
        ) from error
    if result.returncode:
        # The last line of a Python traceback names the error.
        lines = result.stderr.strip().splitlines()
        reason = lines[-1] if lines else f"process ended with {result.returncode}"
        raise ThumbnailFailed(f"{photo}: {reason}")


def _flush_directory(directory: Path) -> None:
    """Make the new file name survive a power loss."""
    descriptor = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
