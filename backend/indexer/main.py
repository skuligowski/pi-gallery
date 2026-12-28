import sys

from db import initialize
from indexer.runs import enqueue_scans
from indexer.scan import HOLD_SECONDS, scan_drive
from library import drives
from taskqueue import ExecutionLost, Task, fail, finish, take


def enqueue() -> None:
    _start()
    for drive_id, task_id in enqueue_scans().items():
        print(f"scan {drive_id}: queued as task {task_id}")


def run() -> None:
    """Work until no tasks are waiting; exit unsuccessfully if any of them failed."""
    _start()
    succeeded = True
    while task := take(["scan"], HOLD_SECONDS):
        try:
            succeeded = _execute(task) and succeeded
        except ExecutionLost as error:
            print(f"{task.type} {task.key}: {error}", flush=True)
            succeeded = False
    print("No tasks are waiting")
    if not succeeded:
        sys.exit(1)


def _start() -> None:
    drives()
    initialize()


def _execute(task: Task) -> bool:
    """Do one task and record how it ended."""
    try:
        saved = scan_drive(task)
        finish(task)
    except KeyboardInterrupt:
        fail(task, "stopped")
        print(f"{task.type} {task.key}: stopped")
        sys.exit(130)
    except ExecutionLost:
        raise
    except Exception as error:
        reason = str(error) or repr(error)
        fail(task, reason)
        print(f"{task.type} {task.key}: failed: {reason}", flush=True)
        return False
    print(f"{task.type} {task.key}: done, {saved} files", flush=True)
    return True
