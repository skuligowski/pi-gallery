# ADR-0005: Keep a small persistent task queue

- **Status:** Accepted
- **Date:** 2026-11-01
- **Area:** core

## Decision

Keep queue data separate from media metadata. `taskqueue` owns `queue_tasks` and uses only `db`. It knows task types, not photos or directories. A small registry maps supported task types to their handlers; consumers claim only types they handle.

The queue keeps one task for each type and key, for example one for each photo. It stores the state, the current attempt with its time limit, and the reason of a failure. Queueing finished work again makes the same task wait again, so the table holds the latest result of each piece of work and no history.

| State | Meaning |
| --- | --- |
| `waiting` | Queued; no process is assigned |
| `running` | Claimed by an Indexer |
| `done` | Finished successfully |
| `skipped` | Unsupported media; no processing needed |
| `failed` | Error or interruption; manual retry needed |

## Rules that matter

- Claim atomically: two Indexers cannot own the same valid claim.
- Adding work that is already waiting or running changes nothing.
- Scan is an exclusive type: only one valid scan claim may exist. Other Indexers may process media during scanning.
- The queue is empty when no task is waiting or running; that does not mean every task succeeded.
- Starting an indexing run queues the scans. If the queue was empty, it first removes the done tasks, so the counts always describe the current or latest run. Starting during a run only adds scans that are not active. Failed tasks stay until their work is queued again.
- Show counts for all states, running tasks and failure reasons. Totals can grow while scanning.
- Retry only selected failed tasks. The next claim gets a fresh attempt ID. Never reset running tasks on startup or retry failures automatically.

[ADR-0002](0002-web-and-indexer.md) defines expiring ownership and what happens when an Indexer disappears.

## Why and trade-offs

We already need queryable progress and failure reasons. Keeping them in SQLite is simpler than adding a queue service and a second set of records. A queue library would not remove these application-specific needs.

The claiming, ownership and retry rules need integration tests with separate consumers. Add no scheduler, automatic retry policy or remote-worker service before it is needed.
