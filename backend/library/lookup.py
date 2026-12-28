"""Safe listing and lookup of files on the configured drives."""

import os
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from library.directory import calculate_ids, find_directory, store_paths
from library.drive import Drive, drives
from library.media_kind import MediaKind, media_kind


@dataclass(frozen=True)
class DirectoryLink:
    name: str
    path: str  # relative to the drive, e.g. 2024/07 Summer; empty for the root
    directory_id: str


@dataclass(frozen=True)
class MediaFile:
    name: str
    kind: MediaKind
    size: int  # bytes
    modified_ns: int  # since 1970


@dataclass(frozen=True)
class DriveRoot:
    drive_id: str
    name: str
    directory_id: str
    available: bool


@dataclass(frozen=True)
class Directory:
    name: str
    parents: list[DirectoryLink]  # from the drive root down; empty for the root
    directories: list[DirectoryLink]
    files: list[MediaFile]


class NotFound(LookupError):
    """No such drive, directory or file inside a drive."""


class DriveUnavailable(LookupError):
    """The drive is unplugged or cannot be read; its files may still exist."""


@dataclass(frozen=True)
class _Location:
    """Where a directory is, e.g. "07 Summer" on a drive mounted at /drives/family."""

    drive: Drive
    stored_path: str  # 2024/07 Summer, as in the directories table
    real_path: Path  # /drives/family/2024/07 Summer, after following links


def list_drives() -> list[DriveRoot]:
    """The configured drives, each with the ID of its root directory."""
    roots: list[DriveRoot] = []
    for drive in drives():
        links = _directory_links(drive, [""])
        _store_directory_ids(drive, links)
        roots.append(
            DriveRoot(drive.id, drive.name, links[0].directory_id, _is_available(drive))
        )
    return roots


def list_directory(directory_id: str) -> Directory:
    """Read one directory live; leaves out everything the user should not see."""
    location = _locate(directory_id)
    directories, files = _scan_location(location)
    _store_directory_ids(location.drive, directories)
    return Directory(
        name=_directory_name(location.drive, location.stored_path),
        parents=_parents(location),
        directories=directories,
        files=files,
    )


def resolve_file(directory_id: str, name: str) -> Path:
    """Real path of a file listed in the directory, for reading only."""
    location = _locate(directory_id)
    _, files = _scan_location(location)
    if name not in [file.name for file in files]:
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
    if not _is_available(drive):
        raise DriveUnavailable(f"Drive {drive_id} is unavailable: {drive.path}")
    real_path = _real_inside(drive, drive.path.joinpath(*parts))
    if real_path is None or not real_path.is_dir():
        raise NotFound(f"No directory {stored_path!r} in drive {drive_id}")
    return _Location(drive, stored_path, real_path)


def _parents(location: _Location) -> list[DirectoryLink]:
    """Each directory above this one, from the drive root down; none for the root."""
    parts = PurePosixPath(location.stored_path).parts
    # For 2024/07 Summer/Beach: the root, 2024 and 2024/07 Summer.
    paths = ["/".join(parts[:depth]) for depth in range(len(parts))]
    return _directory_links(location.drive, paths)


def _directory_links(drive: Drive, paths: list[str]) -> list[DirectoryLink]:
    """Only calculates the IDs; stores nothing."""
    ids = calculate_ids(drive.id, paths)
    return [
        DirectoryLink(_directory_name(drive, path), path, ids[path]) for path in paths
    ]


def _directory_name(drive: Drive, path: str) -> str:
    return PurePosixPath(path).name or drive.name


def _store_directory_ids(drive: Drive, directories: list[DirectoryLink]) -> None:
    """Save where each directory is, so that its ID can be opened later."""
    # Two spellings of one visible name share an ID; the last one is kept.
    store_paths(drive.id, {link.directory_id: link.path for link in directories})


def _is_available(drive: Drive) -> bool:
    """An unplugged drive often leaves its empty mount folder behind."""
    try:
        with os.scandir(drive.path) as listing:
            return next(listing, None) is not None
    except OSError:
        return False


def _scan_location(location: _Location) -> tuple[list[DirectoryLink], list[MediaFile]]:
    """Visible subdirectories and media files, read live from disk."""
    paths: list[str] = []
    files: list[MediaFile] = []
    try:
        with os.scandir(location.real_path) as listing:
            for entry in listing:
                # macOS leaves files like ._IMG_1.jpg, which are not photos.
                if entry.name.startswith(".") or not _is_utf8(entry.name):
                    continue
                if entry.is_symlink():
                    continue
                if entry.is_dir():
                    paths.append(str(PurePosixPath(location.stored_path, entry.name)))
                elif entry.is_file() and (kind := media_kind(entry.name)):
                    try:
                        stat = entry.stat()
                    except FileNotFoundError:  # deleted a moment ago
                        continue
                    files.append(
                        MediaFile(entry.name, kind, stat.st_size, stat.st_mtime_ns)
                    )
    except OSError as error:
        raise DriveUnavailable(f"Cannot read {location.real_path}: {error}") from error
    return _directory_links(location.drive, paths), files


def _is_utf8(name: str) -> bool:
    """Linux drives can hold names that are not; they cannot be hashed or linked."""
    try:
        name.encode()
    except UnicodeEncodeError:
        return False
    return True


def _real_inside(drive: Drive, path: Path) -> Path | None:
    """The real path after following links, or None when it leaves the drive."""
    try:
        real = path.resolve(strict=True)
    except OSError, RuntimeError:  # broken link or link loop
        return None
    return real if real.is_relative_to(drive.path.resolve()) else None
