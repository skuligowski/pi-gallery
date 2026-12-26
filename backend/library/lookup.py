"""Safe listing and lookup of files on the configured drives."""

import os
from dataclasses import dataclass
from pathlib import Path

from library.directory import assign_ids, find_directory
from library.drive import drives


@dataclass(frozen=True)
class Entry:
    """A drive, directory or file; files have no directory ID."""

    name: str
    directory_id: str | None

    @property
    def is_dir(self) -> bool:
        return self.directory_id is not None


class NotFound(LookupError):
    """No such drive, directory or file inside a drive."""


class DriveUnavailable(LookupError):
    """The drive's folder is missing, for example an unplugged USB drive."""


@dataclass(frozen=True)
class _Location:
    """Where a directory is, e.g. "07 Summer" on a drive mounted at /drives/family."""

    drive_id: str
    drive_root: Path  # /drives/family; nothing outside it may be opened
    stored_path: str  # 2024/07 Summer, as in the directories table
    real_path: Path  # /drives/family/2024/07 Summer, after following links


def list_drives() -> list[Entry]:
    """The configured drives, each with the ID of its root directory."""
    return [Entry(drive.name, assign_ids(drive.id, [""])[""]) for drive in drives()]


def list_directory(directory_id: str) -> list[Entry]:
    """Directories, then files; leaves out links that lead outside the drive."""
    location = _locate(directory_id)
    directories, files = _scan_location(location)
    prefix = f"{location.stored_path}/" if location.stored_path else ""
    ids = assign_ids(location.drive_id, [prefix + name for name in directories])
    return [Entry(name, ids[prefix + name]) for name in directories] + [
        Entry(name, None) for name in files
    ]


def resolve_file(directory_id: str, name: str) -> Path:
    """Real path of a file listed in the directory, for reading only."""
    location = _locate(directory_id)
    _, files = _scan_location(location)
    if name not in files:
        raise NotFound(f"No file {name!r} in directory {directory_id}")
    return (location.real_path / name).resolve()


def _locate(directory_id: str) -> _Location:
    """Find a stored directory on disk and check that it is inside its drive."""
    found = find_directory(directory_id)
    if found is None:
        raise NotFound(f"No directory {directory_id!r}")
    drive_id, stored_path = found
    drive = next((drive for drive in drives() if drive.id == drive_id), None)
    if drive is None:
        raise NotFound(f"No drive {drive_id!r}")
    parts = stored_path.split("/") if stored_path else []
    if "\0" in stored_path or any(part in ("", ".", "..") for part in parts):
        raise NotFound(f"Invalid path {stored_path!r} in drive {drive_id}")
    if not drive.path.is_dir():
        raise DriveUnavailable(f"Drive {drive_id} is unavailable: {drive.path}")
    drive_root = drive.path.resolve()
    real_path = _real_inside(drive_root, drive_root.joinpath(*parts))
    if real_path is None or not real_path.is_dir():
        raise NotFound(f"No directory {stored_path!r} in drive {drive_id}")
    return _Location(drive_id, drive_root, stored_path, real_path)


def _scan_location(location: _Location) -> tuple[list[str], list[str]]:
    """Names of the subdirectories and of the files, read live from disk."""
    directories: list[str] = []
    files: list[str] = []
    with os.scandir(location.real_path) as listing:
        for entry in listing:
            if not _is_utf8(entry.name):
                continue
            if entry.is_symlink() and not _real_inside(
                location.drive_root, Path(entry.path)
            ):
                continue
            if entry.is_dir():
                directories.append(entry.name)
            elif entry.is_file():
                files.append(entry.name)
    return directories, files


def _is_utf8(name: str) -> bool:
    """Linux drives can hold names that are not; they cannot be hashed or linked."""
    try:
        name.encode()
    except UnicodeEncodeError:
        return False
    return True


def _real_inside(drive_root: Path, path: Path) -> Path | None:
    """The real path after following links, or None when it leaves the drive."""
    try:
        real = path.resolve(strict=True)
    except OSError, RuntimeError:  # broken link or link loop
        return None
    return real if real.is_relative_to(drive_root) else None
