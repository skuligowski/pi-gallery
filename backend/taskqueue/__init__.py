"""Persistent queue of work for the Indexer."""

import sqlite3
import time
import uuid
from collections.abc import Collection, Generator, Iterable
from contextlib import contextmanager
from dataclasses import dataclass

from db import connect


@dataclass(frozen=True)
class Task:
    """A taken task; the attempt proves who holds it."""

    id: int
    type: str
    key: str
    attempt: str


class ExecutionLost(Exception):
    """The caller no longer holds the task: its time ran out."""


class RetryRefused(Exception):
    """The task is not failed, or the same work is already queued again."""


def add(task_type: str, key: str) -> int:
    """Queue a task and return its ID, or the ID of the same waiting or running one."""
    with _transaction() as connection:
        _fail_expired(connection)
        existing = connection.execute(
            "SELECT id FROM queue_tasks "
            "WHERE type = ? AND key = ? AND state IN ('waiting', 'running')",
            (task_type, key),
        ).fetchone()
        if existing:
            return existing[0]
        return connection.execute(
            "INSERT INTO queue_tasks (type, key, state) VALUES (?, ?, 'waiting') "
            "RETURNING id",
            (task_type, key),
        ).fetchone()[0]


def add_all(task_type: str, keys: Iterable[str]) -> None:
    """Queue many tasks at once, leaving out those already waiting or running."""
    rows = [(task_type, key) for key in keys]
    if not rows:
        return
    with _transaction() as connection:
        _fail_expired(connection)
        connection.executemany(
            "INSERT INTO queue_tasks (type, key, state) VALUES (?, ?, 'waiting') "
            "ON CONFLICT DO NOTHING",
            rows,
        )


def take(task_types: Collection[str], hold_seconds: float) -> Task | None:
    """Mark the oldest waiting task of these types running, for a limited time."""
    with _transaction() as connection:
        _fail_expired(connection)
        marks = ", ".join("?" * len(task_types))
        row = connection.execute(
            "UPDATE queue_tasks SET state = 'running', attempt = ?, expires_at = ? "
            "WHERE id = (SELECT id FROM queue_tasks "
            f"WHERE state = 'waiting' AND type IN ({marks}) ORDER BY id LIMIT 1) "
            "RETURNING id, type, key, attempt",
            (uuid.uuid4().hex, time.time() + hold_seconds, *task_types),
        ).fetchone()
        return Task(*row) if row else None


def extend(task: Task, hold_seconds: float) -> None:
    """Hold a task for this long from now; raise ExecutionLost when it is lost."""
    _update_held(task, "expires_at = ?", (time.time() + hold_seconds,))


def finish(task: Task) -> None:
    """Mark a held task done; raise ExecutionLost when it is no longer held."""
    _update_held(task, "state = 'done'", ())


def fail(task: Task, reason: str) -> None:
    """Mark a held task failed; raise ExecutionLost when it is no longer held."""
    _update_held(task, "state = 'failed', reason = ?", (reason,))


def retry(task_id: int) -> None:
    """Put a failed task back to waiting; raise RetryRefused when not possible."""
    with _transaction() as connection:
        try:
            changed = connection.execute(
                "UPDATE queue_tasks SET state = 'waiting', reason = NULL "
                "WHERE id = ? AND state = 'failed'",
                (task_id,),
            ).rowcount
        except sqlite3.IntegrityError as error:
            raise RetryRefused(
                f"The work of task {task_id} is already queued again"
            ) from error
        if not changed:
            raise RetryRefused(f"Task {task_id} is not failed")


def _fail_expired(connection: sqlite3.Connection) -> None:
    connection.execute(
        "UPDATE queue_tasks SET state = 'failed', reason = 'execution lost' "
        "WHERE state = 'running' AND expires_at <= ?",
        (time.time(),),
    )


def _update_held(task: Task, change: str, values: tuple[str | float, ...]) -> None:
    with _transaction() as connection:
        changed = connection.execute(
            f"UPDATE queue_tasks SET {change} "
            "WHERE id = ? AND state = 'running' AND attempt = ? AND expires_at > ?",
            (*values, task.id, task.attempt, time.time()),
        ).rowcount
        if not changed:
            raise ExecutionLost(f"Task {task.id} is no longer held by this attempt")


@contextmanager
def _transaction() -> Generator[sqlite3.Connection]:
    """One short write; an exception rolls it back when the connection closes."""
    with connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        yield connection
        connection.execute("COMMIT")
