"""Does the video task: makes and saves the thumbnail, preview and date of a
video."""

import json
import sys

from indexer.media_work import replace_files, run_tool
from library import resolve_file
from media import mark_processed, preview_path, thumbnail_path
from taskqueue import Task


def run_video_task(task: Task) -> None:
    """Process the video named by the task's key."""
    directory_id, _, name = task.key.partition("/")
    video = resolve_file(directory_id, name)
    source = video.stat()
    finals = [thumbnail_path(directory_id, name), preview_path(directory_id, name)]
    with replace_files(finals, task.attempt) as temporaries:
        command = [sys.executable, "-m", "indexer.process_video", video, *temporaries]
        # Only the last line, so a print left in the process does no harm.
        output = json.loads(run_tool(command, video).splitlines()[-1])
    mark_processed(
        directory_id,
        name,
        source.st_size,
        source.st_mtime_ns,
        taken_at=output["taken_at"],
        details={},
    )
