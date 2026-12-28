"""Saves every media file on one drive and queues the missing thumbnails."""

from indexer.thumbnail import can_have_thumbnail, thumbnail_key
from library import DriveUnavailable, NotFound, list_directory, list_drives
from media import names_without_thumbnail, save_files
from taskqueue import Task, add_all, extend

# Reading and saving one directory must fit in this time.
HOLD_SECONDS = 5 * 60


class ScanFailed(Exception):
    """The drive could not be scanned completely; what was read is saved."""


def scan_drive(task: Task) -> int:
    """Walk the drive named by the task's key; return the number of files saved."""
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
        missing = names_without_thumbnail(directory_id)
        add_all(
            "thumbnail",
            [
                thumbnail_key(directory_id, file.name)
                for file in directory.files
                if file.name in missing and can_have_thumbnail(file.name)
            ],
        )
        pending += [link.directory_id for link in directory.directories]
    if problems:
        raise ScanFailed(f"{problems[0]} (unreadable directories: {len(problems)})")
    return saved
