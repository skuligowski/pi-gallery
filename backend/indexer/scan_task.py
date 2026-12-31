"""Saves every media file on one drive and queues the photos and videos to
process."""

from indexer.media_work import file_key
from indexer.photo_task import can_process
from library import (
    DriveUnavailable,
    MediaKind,
    NotFound,
    list_directory,
    list_drives,
)
from media import save_files, unprocessed_names
from taskqueue import Task, add_all, extend

# Reading and saving one directory must fit in this time.
HOLD_SECONDS = 5 * 60


class ScanFailed(Exception):
    """The drive could not be scanned completely; what was read is saved."""


def scan_drive(task: Task) -> None:
    """Walk the drive named by the task's key and save the files on it."""
    root = next((root for root in list_drives() if root.drive_id == task.key), None)
    if root is None:
        raise ScanFailed(f"Drive {task.key} is not configured")
    if not root.available:
        raise ScanFailed(f"Drive {task.key} is unavailable")

    saved = 0
    problems: list[str] = []
    pending = [root.directory_id]
    while pending:
        extend(task, HOLD_SECONDS)
        directory_id = pending.pop()
        try:
            directory = list_directory(directory_id)
        except NotFound:  # deleted since its parent was listed
            continue
        except DriveUnavailable as error:
            problems.append(str(error))
            continue
        save_files(
            directory_id,
            [(file.name, file.size, file.modified_ns) for file in directory.files],
        )
        saved += len(directory.files)
        names = unprocessed_names(directory_id)
        unprocessed = [file for file in directory.files if file.name in names]
        photos = [file.name for file in unprocessed if can_process(file.name)]
        videos = [file.name for file in unprocessed if file.kind is MediaKind.VIDEO]
        add_all("photo", [file_key(directory_id, name) for name in photos])
        add_all("video", [file_key(directory_id, name) for name in videos])
        pending += [link.directory_id for link in directory.directories]
    if problems:
        raise ScanFailed(f"{problems[0]} (unreadable directories: {len(problems)})")
    print(f"scan {task.key}: done, {saved} files", flush=True)
