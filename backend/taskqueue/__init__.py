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


@dataclass(frozen=True)
class Counts:
    """How many tasks are in each state."""

    waiting: int = 0
    running: int = 0
    done: int = 0
    failed: int = 0


class ExecutionLost(Exception):
    """The caller no longer holds the task: its time ran out."""


class RetryRefused(Exception):
    """The task is not failed."""


# One task per type and key: finished work is queued again as the same task.
_ADD = (
    "INSERT INTO queue_tasks (type, key, state) VALUES (?, ?, 'waiting') "
    "ON CONFLICT (type, key) DO UPDATE SET state = 'waiting', reason = NULL "
    "WHERE state IN ('done', 'failed')"
)


def add(task_type: str, key: str) -> int:
    """Queue a task, unless it is already waiting or running; return its ID."""
    with _transaction() as connection:
        _fail_expired(connection)
        connection.execute(_ADD, (task_type, key))
        return connection.execute(
            "SELECT id FROM queue_tasks WHERE type = ? AND key = ?", (task_type, key)
        ).fetchone()[0]


def add_all(task_type: str, keys: Iterable[str]) -> None:
    """Queue many tasks at once, leaving out those already waiting or running."""
    rows = [(task_type, key) for key in keys]
    if not rows:
        return
    with _transaction() as connection:
        _fail_expired(connection)
        connection.executemany(_ADD, rows)


def start(task_type: str, keys: Iterable[str]) -> None:
    """Queue tasks like add_all. If no work was left, the done tasks are removed
    first, so that counting starts again."""
    with _transaction() as connection:
        _fail_expired(connection)
        connection.execute(
            "DELETE FROM queue_tasks WHERE state = 'done' AND NOT EXISTS "
            "(SELECT 1 FROM queue_tasks WHERE state IN ('waiting', 'running'))"
        )
        connection.executemany(_ADD, [(task_type, key) for key in keys])


def counts() -> Counts:
    """Count the tasks without changing any."""
    with connect() as connection:
        rows = connection.execute(
            # A task whose time ran out is marked failed only by the next write.
            "SELECT CASE WHEN state = 'running' AND expires_at <= ? THEN 'failed' "
            "ELSE state END AS current, COUNT(*) FROM queue_tasks GROUP BY current",
            (time.time(),),
        ).fetchall()
    return Counts(**dict(rows))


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
        changed = connection.execute(
            "UPDATE queue_tasks SET state = 'waiting', reason = NULL "
            "WHERE id = ? AND state = 'failed'",
            (task_id,),
        ).rowcount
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
