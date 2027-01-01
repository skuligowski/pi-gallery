"""Starting the Indexer's work from the browser, and following it."""

from fastapi import APIRouter, Response

from app.api_model import ApiModel
from indexer.runs import enqueue_scans
from taskqueue import counts


class IndexingStatus(ApiModel):
    """How many tasks are in each state; the scan of a drive is a task too."""

    waiting: int
    running: int
    done: int
    failed: int


router = APIRouter()


@router.get("/api/indexing")
def get_indexing() -> IndexingStatus:
    found = counts()
    return IndexingStatus(
        waiting=found.waiting,
        running=found.running,
        done=found.done,
        failed=found.failed,
    )


@router.post("/api/indexing", status_code=202, response_class=Response)
def request_indexing() -> None:
    """Queue a scan of every drive. The Indexer does the work when it runs."""
    enqueue_scans()
