"""Safe listing and lookup of files on the configured drives."""

import os
from dataclasses import dataclass
from pathlib import Path

from library.directory import find_directory, store_ids
from library.drive import drives


@dataclass(frozen=True)
class Entry:
    """A drive, directory or file; files have no directory ID."""

    name: str
    directory_id: str | None


class NotFound(LookupError):
    """No such drive, directory or file inside a drive."""


class DriveUnavailable(LookupError):
    """The drive's folder is missing, for example an unplugged USB drive."""


def list_drives() -> list[Entry]:
    """The configured drives, each with the ID of its root directory."""
    return [Entry(drive.name, store_ids(drive.id, [""])[""]) for drive in drives()]


def list_directory(directory_id: str) -> list[Entry]:
    """List one directory; leaves out links that lead outside the drive."""
    drive_id, relative, root, directory = _locate(directory_id)
    entries = _entries(root, directory)
    prefix = f"{relative}/" if relative else ""
    ids = store_ids(drive_id, [prefix + name for name, is_dir in entries if is_dir])
    return [Entry(name, ids.get(prefix + name)) for name, _ in entries]


def resolve_file(directory_id: str, name: str) -> Path:
    """Real path of a file listed in the directory, for reading only."""
    _, _, root, directory = _locate(directory_id)
    if (name, False) not in _entries(root, directory):
        raise NotFound(f"No file {name!r} in directory {directory_id}")
    return (directory / name).resolve()


def _locate(directory_id: str) -> tuple[str, str, Path, Path]:
    """Drive id, relative path, real drive root and real directory inside it."""
    found = find_directory(directory_id)
    if found is None:
        raise NotFound(f"No directory {directory_id!r}")
    drive_id, relative = found
    drive = next((drive for drive in drives() if drive.id == drive_id), None)
    if drive is None:
        raise NotFound(f"No drive {drive_id!r}")
    parts = relative.split("/") if relative else []
    if "\0" in relative or any(part in ("", ".", "..") for part in parts):
        raise NotFound(f"Invalid path {relative!r} in drive {drive_id}")
    if not drive.path.is_dir():
        raise DriveUnavailable(f"Drive {drive_id} is unavailable: {drive.path}")
    root = drive.path.resolve()
    directory = _real_inside(root, root.joinpath(*parts))
    if directory is None or not directory.is_dir():
        raise NotFound(f"No directory {relative!r} in drive {drive_id}")
    return drive_id, relative, root, directory


def _entries(root: Path, directory: Path) -> list[tuple[str, bool]]:
    """Name of each visible entry and whether it is a directory."""
    entries: list[tuple[str, bool]] = []
    with os.scandir(directory) as listing:
        for entry in listing:
            if not _is_utf8(entry.name):
                continue
            if entry.is_symlink() and _real_inside(root, Path(entry.path)) is None:
                continue
            if entry.is_dir():
                entries.append((entry.name, True))
            elif entry.is_file():
                entries.append((entry.name, False))
    return entries


def _is_utf8(name: str) -> bool:
    """Linux drives can hold names that are not; they cannot be hashed or linked."""
    try:
        name.encode()
    except UnicodeEncodeError:
        return False
    return True


def _real_inside(root: Path, path: Path) -> Path | None:
    """The real path after following links, or None when it leaves the drive."""
    try:
        real = path.resolve(strict=True)
    except OSError, RuntimeError:  # broken link or link loop
        return None
    return real if real.is_relative_to(root) else None
