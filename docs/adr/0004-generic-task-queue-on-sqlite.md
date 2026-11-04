# ADR-0004: Our own general-purpose task queue on SQLite

- **Status:** Accepted
- **Date:** 2026-11-01
- **Area:** core
- **Amended:** 2026-11-04, before any code was written: the module `queue` is renamed `taskqueue`, because a top-level `queue` package would shadow Python's standard library module `queue`. The user approved editing this accepted ADR as a one-time exception.

## Context

The vision requires an indexing run that:

- works in the background for hours;
- survives reboots and killed processes without doing finished tasks again;
- has a queue that can be watched from any device: how many tasks are waiting, running, done, failed and skipped, which task is running now, overall progress, and the failed tasks with their file and reason;
- lets the admin retry failed tasks by hand. Failed tasks are never retried automatically.

The roadmap adds an AI worker that may run on another machine and may handle other task types. Storage is SQLite ([ADR-0003](0003-sqlite-as-only-store.md)).

## Decision

pi-gallery has its own general-purpose queue module, `taskqueue` (`backend/taskqueue/`), on SQLite. In M1 it uses no queue library.

- **Tables:** `queue_batches` (a batch is a group of tasks with a kind; an indexing run is a batch of kind `indexing`) and `queue_tasks`. A task has a status (`waiting`, `running`, `done`, `failed`, `skipped`), an owner (the worker's name), a type, a key, a payload (JSON), a reason, a priority and a start time.
- **Batches:** every task belongs to exactly one batch. A task added by a handler joins the batch of the task that added it, so the thumbnail tasks a scan adds belong to the scan's indexing run. A batch has no status of its own: it is finished when none of its tasks is `waiting` or `running`. Retrying a failed task by hand sets it back to `waiting` in its own batch, so that batch is unfinished again. Statistics per batch count only that batch's tasks.
- **Duplicates across batches:** when `enqueue` is ignored because a task with the same type and key is already waiting or running, the existing task stays in its own batch. The new batch doesn't count it, even though its work depends on it. Each kind of batch decides whether a second batch of that kind may start while one is unfinished. For indexing runs, that is the vision's open question about starting indexing twice, settled in the indexer change.
- **Operations, roughly:** `enqueue` (add a task), `claim(worker, types)`, `complete`, `fail(reason)`, `retry`, and statistics per batch and per type.
- **No duplicates:** each task has a key chosen by its handler, for example the media file for a thumbnail task. `enqueue` does nothing if a task with the same type and key is already waiting or running.
- **Handler registry:** maps each task type to a function. The queue knows nothing about photos, drives or directories. Other modules use the queue; the queue never uses them. The reviewer agent checks this.
- **Exclusive types:** two tasks of the same exclusive type never run at the same time; tasks of other types can still run. The scan task (one per indexing run, walking all drives) is exclusive, so two scans never run at once. With more than one worker, thumbnail tasks can run while the scan is running.
- **Claim by type:** a worker claims only the task types it can handle, so a future AI worker (maybe written in Python, maybe on another machine) takes only its own tasks.
- **Claim in one statement:** `UPDATE queue_tasks SET status = 'running', owner = ? WHERE id = (SELECT id ... LIMIT 1) RETURNING ...`. SQLite runs only one write at a time, so two workers can never claim the same task. Slow work happens outside transactions.
- **Failures:** if a handler raises an error, the task is marked `failed`, with the error as the reason.
- **Worker died:** a worker process can die before finishing its task, for example after a crash inside native code, or when the system stops it because memory ran out. The launcher then marks that worker's running task `failed` with the reason "worker stopped while processing this file". It finds the task by its owner, in one statement ([ADR-0005](0005-process-model-launcher-web-workers.md)). This stops a file that crashes the worker from crashing it again and again.
- **Task takes too long:** each task type can have a time limit. The scan task has none, because it can take many minutes. When a task has been `running` longer than its type's limit (counted from its start time), the launcher stops its worker and marks the task `failed` with the reason "processing took too long". Then the worker is restarted, as above.
- **Restarts:** on every start, tasks that were still `running` are set back to `waiting`, not failed, so an indexing run continues after a reboot.
- **Shutdown:** a normal stop is not treated as a worker dying. Tasks that were still `running` are set back to waiting on the next start.
- **No automatic retries**, as the vision requires; `retry` is only done by hand.
- **Built now:** tables, operations, handler registry, exclusive types, claim by type, no duplicates, statistics.
- **Not built until needed:** scheduling, retry policies, complex priorities, leases for workers on other machines, tasks that depend on other tasks.

## Alternatives considered

- **Huey with SQLite storage:** runs tasks, but doesn't keep a history of task statuses that can be queried. The visible queue the vision requires would still need its own table, so the library would add a dependency without saving any work.
- **Celery, RQ, Dramatiq, arq:** need Redis or RabbitMQ, an extra service on the Pi, which [ADR-0003](0003-sqlite-as-only-store.md) rules out.

## Consequences

- Progress, failures and retry are simple queries on tables the app owns, so the progress view is simple and exact.
- The queue is a small piece of core code that must be well tested: claiming, no duplicates, exclusive types, the rules for dead and slow workers, reset on start, statistics.
- New background work (for example creating thumbnails again after a format change, or AI tagging) is a new task type with a handler, not a new mechanism.
- Workers on other machines will need leases (a claim that expires) and a claim API over the network. That is a future ADR.
