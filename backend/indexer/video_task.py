"""Does the video task: saves the thumbnail and the date of a video."""

import json
from datetime import datetime
from pathlib import Path

from indexer.media_work import MediaFailed, replace_files, run_tool
from library import resolve_file
from media import mark_processed, thumbnail_path
from taskqueue import Task

# A video file can name other files or addresses to read; allow no network.
_LOCAL_ONLY = ["-protocol_whitelist", "file"]
# Fills the square and cuts off the rest. RGB keeps the colours of HD video right.
_SQUARE = "scale=400:400:force_original_aspect_ratio=increase,crop=400:400,format=bgra"


def run_video_task(task: Task) -> None:
    """Process the video named by the task's key."""
    directory_id, _, name = task.key.partition("/")
    video = resolve_file(directory_id, name)
    source = video.stat()
    taken_at = _read_date(video)
    finals = [thumbnail_path(directory_id, name)]
    with replace_files(finals, task.attempt) as temporaries:
        _save_frame(video, temporaries[0])
    mark_processed(
        directory_id,
        name,
        source.st_size,
        source.st_mtime_ns,
        taken_at=taken_at,
        details={},
    )


def _save_frame(video: Path, thumbnail: Path) -> None:
    # The first frame is often dark or blurred; a short video has no later one.
    for second in ["1", "0"]:
        # ffmpeg turns the frame upright by itself.
        command = ["ffmpeg", "-v", "error", "-y", *_LOCAL_ONLY, "-ss", second]
        command += ["-i", video, "-frames:v", "1", "-vf", _SQUARE]
        command += ["-map_metadata", "-1", "-c:v", "libwebp", "-quality", "75"]
        run_tool([*command, "-f", "webp", thumbnail], video)
        if thumbnail.exists() and thumbnail.stat().st_size:
            return
    raise MediaFailed(f"{video}: has no picture")


def _read_date(video: Path) -> str | None:
    command = ["ffprobe", "-v", "error", *_LOCAL_ONLY, "-print_format", "json"]
    printed = run_tool([*command, "-show_entries", "format_tags", video], video)
    tags = json.loads(printed).get("format", {}).get("tags", {})
    # iPhones: the phone's clock with its zone. The clock is kept, as for photos.
    if date := _parse(tags.get("com.apple.quicktime.creationdate")):
        return date.strftime("%Y-%m-%dT%H:%M:%S")
    # Other phones: only UTC.
    if date := _parse(tags.get("creation_time")):
        return date.strftime("%Y-%m-%dT%H:%M:%SZ")
    return None


def _parse(value: str | None) -> datetime | None:
    try:
        date = datetime.fromisoformat(value or "")
    except ValueError:
        return None
    # An unset clock gives 1904 or 1970.
    return date if date.year > 1970 else None
