import subprocess
import sys

import pytest

from db import connect, initialize
from taskqueue import (
    ExecutionLost,
    RetryRefused,
    add,
    extend,
    fail,
    finish,
    retry,
    take,
)


@pytest.fixture(autouse=True)
def database(data_dir: object) -> None:
    initialize()


def state(task_id: int) -> tuple[str, str | None]:
    with connect() as connection:
        return connection.execute(
            "SELECT state, reason FROM queue_tasks WHERE id = ?", (task_id,)
        ).fetchone()


def test_the_oldest_waiting_task_is_taken_first_and_finished() -> None:
    first = add("scan", "photos")
    second = add("scan", "old")
    assert state(first) == ("waiting", None)

    task = take(["scan"], 60)
    assert task is not None
    assert (task.id, task.type, task.key) == (first, "scan", "photos")
    assert state(first) == ("running", None)

    finish(task)
    assert state(first) == ("done", None)
    following = take(["scan"], 60)
    assert following is not None and following.id == second
    assert take(["scan"], 60) is None


def test_only_the_requested_types_are_taken() -> None:
    add("scan", "photos")
    thumbnail = add("thumbnail", "abc/beach.jpg")

    assert take(["other"], 60) is None
    task = take(["other", "thumbnail"], 60)
    assert task is not None and task.id == thumbnail


def test_the_same_work_is_queued_once_until_it_ends() -> None:
    first = add("scan", "photos")
    assert add("scan", "photos") == first
    task = take(["scan"], 60)
    assert task is not None
    assert add("scan", "photos") == first

    finish(task)
    second = add("scan", "photos")
    assert second != first
    task = take(["scan"], 60)
    assert task is not None
    fail(task, "broken")
    assert add("scan", "photos") not in (first, second)


def test_a_failed_task_keeps_its_reason_and_waits_for_a_retry() -> None:
    task_id = add("scan", "photos")
    task = take(["scan"], 60)
    assert task is not None
    fail(task, "cannot read the drive")

    assert state(task_id) == ("failed", "cannot read the drive")
    assert take(["scan"], 60) is None

    retry(task_id)
    assert state(task_id) == ("waiting", None)
    again = take(["scan"], 60)
    assert again is not None and again.id == task_id


def test_retry_is_refused_unless_the_task_failed_and_is_not_queued_again() -> None:
    task_id = add("scan", "photos")
    with pytest.raises(RetryRefused):
        retry(task_id)
    task = take(["scan"], 60)
    assert task is not None
    with pytest.raises(RetryRefused):
        retry(task_id)
    fail(task, "broken")

    add("scan", "photos")
    with pytest.raises(RetryRefused):
        retry(task_id)
    assert state(task_id) == ("failed", "broken")


def test_a_task_whose_time_ran_out_is_lost_to_its_old_attempt() -> None:
    task_id = add("scan", "photos")
    old = take(["scan"], 0)
    assert old is not None
    with pytest.raises(ExecutionLost):
        finish(old)

    assert take(["scan"], 60) is None
    assert state(task_id) == ("failed", "execution lost")

    retry(task_id)
    new = take(["scan"], 60)
    assert new is not None and new.id == task_id
    with pytest.raises(ExecutionLost):
        finish(old)
    with pytest.raises(ExecutionLost):
        fail(old, "late")
    assert state(task_id) == ("running", None)
    finish(new)


def test_extending_sets_a_new_time_limit_until_the_task_is_lost() -> None:
    task_id = add("scan", "photos")
    task = take(["scan"], 60)
    assert task is not None
    extend(task, 60)
    assert take(["scan"], 60) is None
    assert state(task_id) == ("running", None)

    extend(task, 0)
    with pytest.raises(ExecutionLost):
        extend(task, 60)


def test_adding_the_work_of_a_dead_task_queues_it_again() -> None:
    dead = add("scan", "photos")
    assert take(["scan"], 0) is not None

    assert add("scan", "photos") != dead
    assert state(dead) == ("failed", "execution lost")


def test_tasks_survive_a_restart() -> None:
    done = add("scan", "photos")
    task = take(["scan"], 60)
    assert task is not None
    finish(task)
    waiting = add("scan", "old")

    # Another process starts on the same database.
    code = (
        "from db import initialize; from taskqueue import take; "
        "initialize(); print(take(['scan'], 60).id)"
    )
    output = subprocess.check_output([sys.executable, "-c", code], text=True)

    assert int(output) == waiting
    assert state(done) == ("done", None)


def test_two_processes_never_take_the_same_task() -> None:
    added = [add("scan", str(number)) for number in range(100)]
    code = (
        "from taskqueue import take; print('ready', flush=True); input()\n"
        "while task := take(['scan'], 60): print(task.id)"
    )
    processes = [
        subprocess.Popen(
            [sys.executable, "-c", code],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )
        for _ in range(2)
    ]
    try:
        # Release both together, after they have imported the queue.
        for process in processes:
            assert process.stdout is not None
            assert process.stdout.readline() == "ready\n"
        for process in processes:
            assert process.stdin is not None
            process.stdin.write("\n")
            process.stdin.flush()
        taken: list[int] = []
        for process in processes:
            output, _ = process.communicate(timeout=20)
            assert process.returncode == 0
            taken += map(int, output.split())
    finally:
        for process in processes:
            process.kill()
    assert sorted(taken) == added
