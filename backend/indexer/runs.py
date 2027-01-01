"""Starting work for the Indexer; never does the work itself."""

from library import drives
from taskqueue import start


def enqueue_scans() -> None:
    """Queue a scan of every drive."""
    start("scan", [drive.id for drive in drives()])
