"""Does the photo task: makes and saves the thumbnail, preview and details of a
photo."""

import json
import os
import subprocess
import sys
from pathlib import Path, PurePath

from library import resolve_file
from media import mark_processed, preview_path, thumbnail_path
from taskqueue import Task

TIMEOUT_SECONDS = 60


class PhotoFailed(Exception):
    """The photo is damaged or takes too long."""


def can_process(name: str) -> bool:
    return PurePath(name).suffix.lower() in (".jpg", ".jpeg")


def photo_key(directory_id: str, name: str) -> str:
    return f"{directory_id}/{name}"


def run_photo_task(task: Task) -> None:
    """Process the photo named by the task's key."""
    directory_id, _, name = task.key.partition("/")
    photo = resolve_file(directory_id, name)
    source = photo.stat()
    finals = [thumbnail_path(directory_id, name), preview_path(directory_id, name)]
    for final in finals:
        final.parent.mkdir(parents=True, exist_ok=True)
    temporaries = [final.with_suffix(f".{task.attempt}.tmp") for final in finals]
    try:
        output = json.loads(_run_process(photo, temporaries))
        for temporary, final in zip(temporaries, finals, strict=True):
            temporary.replace(final)
    finally:
        for temporary in temporaries:
            temporary.unlink(missing_ok=True)
    for final in finals:
        _flush_directory(final.parent)
    mark_processed(
        directory_id,
        name,
        source.st_size,
        source.st_mtime_ns,
        taken_at=output["taken_at"],
        details=output["details"],
    )


def _run_process(photo: Path, outputs: list[Path]) -> str:
    """Return the last line the process printed: the details as JSON."""
    command = [sys.executable, "-m", "indexer.process_photo", photo, *outputs]
    try:
        result = subprocess.run(
            command, capture_output=True, text=True, timeout=TIMEOUT_SECONDS
        )
    except subprocess.TimeoutExpired as error:
        raise PhotoFailed(
            f"{photo}: took longer than {TIMEOUT_SECONDS} seconds"
        ) from error
    if result.returncode:
        # The last line of a Python traceback names the error.
        lines = result.stderr.strip().splitlines()
        reason = lines[-1] if lines else f"process ended with {result.returncode}"
        raise PhotoFailed(f"{photo}: {reason}")
    # Only the last line, so a print left in the process does no harm.
    return result.stdout.splitlines()[-1]


def _flush_directory(directory: Path) -> None:
    """Make the new file name survive a power loss."""
    descriptor = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
