"""Starting the Indexer's work from the browser."""

from fastapi import APIRouter, Response

from indexer.runs import enqueue_scans

router = APIRouter()


@router.post("/api/indexing", status_code=202, response_class=Response)
def request_indexing() -> None:
    """Queue a scan of every drive. The Indexer does the work when it runs."""
    enqueue_scans()
