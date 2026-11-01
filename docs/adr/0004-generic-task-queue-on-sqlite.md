# ADR-0004: Own generic task queue on SQLite

- **Status:** Proposed
- **Date:** 2026-11-01
- **Area:** core

## Context

The vision requires an indexing run that works in the background for hours, survives reboots and process kills without redoing done tasks, and has a queue visible from any device: counts of waiting, running, done, failed and skipped tasks, the task running now, overall progress, failed tasks with file and reason, and manual retry. Failed tasks are not retried automatically. The roadmap adds an AI worker that may run elsewhere and may handle different task types. Storage is SQLite ([ADR-0003](0003-sqlite-as-only-store.md)).

## Decision

pi-gallery has its own generic queue module (`backend/queue/`) on SQLite, with no queue library dependency in M1.

- **Tables:** `runs` (a group of tasks with a kind; an indexing run is a run of kind `indexing`) and `tasks` with status (`waiting`, `running`, `done`, `failed`, `skipped`), owner (worker id), type, payload (JSON), reason, priority.
- **API, roughly:** `enqueue`, `claim(worker, types)`, `complete`, `fail(reason)`, `retry`, and stats per run and per type.
- **Handler registry:** maps a task type to a function. The queue knows nothing about photos, drives or directories. Dependency direction is feature -> queue only; the reviewer agent checks this.
- **Exclusive types:** two tasks of the same exclusive type never run at the same time; other types keep running alongside. The scan task is exclusive, so thumbnail tasks run while a scan is still going.
- **Claim by type:** a worker claims only the types it supports, so a future AI worker (possibly Python on another machine) can take only its own tasks.
- **Atomic claim:** a single `UPDATE tasks SET status = 'running', owner = ? WHERE id = (SELECT id ... LIMIT 1) RETURNING ...`. This is safe because SQLite has one writer. Slow work happens outside transactions.
- **Failures:** an exception in a handler marks the task `failed` with the error as reason.
- **Worker died:** when a worker process dies without finishing its task (a crash inside native code, the system killing it for memory), the launcher marks that worker's running task `failed` with reason "worker stopped while processing this file" (one statement on `owner`, [ADR-0005](0005-process-model-launcher-web-workers.md)). This prevents an endless crash loop on a file that kills the worker.
- **Restarts:** on every start, tasks left `running` are reset to `waiting`, not failed, so an indexing run continues after a reboot.
- **No automatic retries**, as the vision requires; `retry` is manual.
- **Built now:** tables, API, handler registry, exclusive types, claim by type, stats.
- **Deliberately not built until needed:** scheduling, retry policies, rich priorities, leases for remote workers, task dependencies.

## Alternatives considered

- **Huey with SQLite storage:** executes tasks, but keeps no queryable history of task status. The visible queue the vision requires would need a second bookkeeping table anyway, so the library adds a dependency without removing the work.
- **Celery, RQ, Dramatiq, arq:** need Redis or RabbitMQ, an extra service on the Pi that [ADR-0003](0003-sqlite-as-only-store.md) rules out.

## Consequences

- Progress, failures and retry are plain queries on tables the app owns, so the progress view is simple and exact.
- The queue is a small piece of core code the project must test well: claim atomicity, exclusive types, the worker-died rule, reset on start, stats.
- New background work (e.g. regenerating thumbnails after a format change, AI tagging) is a new task type plus a handler, not a new mechanism.
- Remote workers will need leases and a network-facing claim API; that is a future ADR.
