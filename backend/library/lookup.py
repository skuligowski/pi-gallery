"""Safe listing and lookup of files on the configured drives."""

import os
from dataclasses import dataclass
from pathlib import Path

from library.drive import drives


@dataclass(frozen=True)
class Entry:
    name: str
    is_dir: bool


class NotFound(LookupError):
    """No such drive, directory or file inside a drive."""


class DriveUnavailable(LookupError):
    """The drive's folder is missing, for example an unplugged USB drive."""


def list_directory(drive_id: str, relative: str = "") -> list[Entry]:
    """List one directory; leaves out links that lead outside the drive."""
    return _entries(*_locate(drive_id, relative))


def resolve_file(drive_id: str, relative: str, name: str) -> Path:
    """Real path of a file listed in the directory, for reading only."""
    root, directory = _locate(drive_id, relative)
    if not any(
        entry.name == name and not entry.is_dir for entry in _entries(root, directory)
    ):
        raise NotFound(f"No file {name!r} in {drive_id}/{relative}")
    return (directory / name).resolve()


def _locate(drive_id: str, relative: str) -> tuple[Path, Path]:
    """Real drive root and real directory, which is checked to be inside it."""
    drive = next((drive for drive in drives() if drive.id == drive_id), None)
    if drive is None:
        raise NotFound(f"No drive {drive_id!r}")
    # Relative paths come from configuration or the directory table, never a request.
    parts = relative.split("/") if relative else []
    if "\0" in relative or any(part in ("", ".", "..") for part in parts):
        raise NotFound(f"Invalid path {relative!r} in drive {drive_id}")
    if not drive.path.is_dir():
        raise DriveUnavailable(f"Drive {drive_id} is unavailable: {drive.path}")
    root = drive.path.resolve()
    directory = _real_inside(root, root.joinpath(*parts))
    if directory is None or not directory.is_dir():
        raise NotFound(f"No directory {relative!r} in drive {drive_id}")
    return root, directory


def _entries(root: Path, directory: Path) -> list[Entry]:
    entries: list[Entry] = []
    with os.scandir(directory) as listing:
        for entry in listing:
            if entry.is_symlink() and _real_inside(root, Path(entry.path)) is None:
                continue
            if entry.is_dir():
                entries.append(Entry(entry.name, True))
            elif entry.is_file():
                entries.append(Entry(entry.name, False))
    return entries


def _real_inside(root: Path, path: Path) -> Path | None:
    """The real path after following links, or None when it leaves the drive."""
    try:
        real = path.resolve(strict=True)
    except OSError, RuntimeError:  # broken link or link loop
        return None
    return real if real.is_relative_to(root) else None
