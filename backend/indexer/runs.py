"""Starting work for the Indexer; never does the work itself."""

from library import drives
from taskqueue import add


def enqueue_scans() -> dict[str, int]:
    """Queue a scan of every drive; return the task ID for each drive ID."""
    return {drive.id: add("scan", drive.id) for drive in drives()}
