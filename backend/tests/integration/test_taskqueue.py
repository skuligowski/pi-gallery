import subprocess
import sys

import pytest

from db import connect, initialize
from taskqueue import (
    Counts,
    ExecutionLost,
    RetryRefused,
    add,
    add_all,
    counts,
    extend,
    fail,
    finish,
    retry,
    start,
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
    photo = add("photo", "abc/beach.jpg")

    assert take(["other"], 60) is None
    task = take(["other", "photo"], 60)
    assert task is not None and task.id == photo


def test_the_same_work_is_one_task_that_can_be_done_again() -> None:
    first = add("scan", "photos")
    assert add("scan", "photos") == first
    task = take(["scan"], 60)
    assert task is not None
    assert add("scan", "photos") == first

    assert state(first) == ("running", None)

    finish(task)
    assert add("scan", "photos") == first
    assert state(first) == ("waiting", None)
    task = take(["scan"], 60)
    assert task is not None
    fail(task, "broken")
    assert add("scan", "photos") == first
    assert state(first) == ("waiting", None)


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


def test_retry_is_refused_unless_the_task_failed() -> None:
    task_id = add("scan", "photos")
    with pytest.raises(RetryRefused):
        retry(task_id)
    task = take(["scan"], 60)
    assert task is not None
    with pytest.raises(RetryRefused):
        retry(task_id)
    finish(task)
    with pytest.raises(RetryRefused):
        retry(task_id)
    assert state(task_id) == ("done", None)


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
    old = take(["scan"], 0)
    assert old is not None

    assert add("scan", "photos") == dead
    assert state(dead) == ("waiting", None)
    with pytest.raises(ExecutionLost):
        finish(old)


def test_each_piece_of_work_counts_once_in_its_latest_state() -> None:
    add_all("photo", ["a", "b"])
    for _ in range(2):
        add_all("photo", ["a", "b"])
        while task := take(["photo"], 60):
            fail(task, "broken")
    assert counts() == Counts(failed=2)

    add_all("photo", ["a", "b", "c"])
    task = take(["photo"], 60)
    assert task is not None
    finish(task)
    assert take(["photo"], 60) is not None
    assert counts() == Counts(waiting=1, running=1, done=1)


def test_a_dead_task_counts_as_failed_without_being_changed() -> None:
    task_id = add("scan", "photos")
    assert take(["scan"], 0) is not None
    assert counts() == Counts(failed=1)
    assert state(task_id) == ("running", None)


def test_starting_forgets_done_tasks_only_when_no_work_is_left() -> None:
    add_all("photo", ["good", "broken", "last"])
    task = take(["photo"], 60)
    assert task is not None
    finish(task)
    task = take(["photo"], 60)
    assert task is not None
    fail(task, "broken")

    start("scan", ["photos"])
    assert counts() == Counts(waiting=2, done=1, failed=1)
    task = take(["photo"], 60)
    assert task is not None
    scan = take(["scan"], 60)
    assert scan is not None
    finish(scan)
    start("scan", ["photos"])  # the last photo is still running
    assert counts() == Counts(waiting=1, running=1, done=1, failed=1)

    finish(task)
    scan = take(["scan"], 60)
    assert scan is not None
    finish(scan)
    assert counts() == Counts(done=3, failed=1)
    start("scan", ["photos"])
    assert counts() == Counts(waiting=1, failed=1)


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
