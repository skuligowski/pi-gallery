# ADR-0005: Keep a small persistent task queue

- **Status:** Accepted
- **Date:** 2026-11-01
- **Area:** core

## Decision

Keep queue data separate from media metadata. `taskqueue` owns `queue_tasks` and `queue_batches` and uses only `db`. It knows task types, not photos or directories. A small registry maps supported task types to their handlers; consumers claim only types they handle.

An indexing run is a batch containing a scan task and the media tasks it creates. Every task belongs to one batch. Tasks store their type, key, payload, state, owner, timing and failure reason.

| State | Meaning |
| --- | --- |
| `waiting` | Queued; no process is assigned |
| `running` | Claimed by an Indexer |
| `done` | Finished successfully |
| `skipped` | Unsupported media; no processing needed |
| `failed` | Error or interruption; manual retry needed |

## Rules that matter

- Claim atomically: two Indexers cannot own the same valid claim.
- Allow only one active task for a given type and key. If enqueue finds one, it stays in its original batch and is not counted in the new batch.
- Scan is an exclusive type: only one valid scan claim may exist. Other Indexers may process media during scanning.
- Child tasks join the parent's batch. A batch finishes when none of its tasks are waiting or running; finished does not mean every task succeeded.
- Show counts for all states, running tasks and failure reasons. Totals can grow while scanning.
- Retry only selected failed tasks, in their original batch. The next claim gets a fresh attempt ID. Never reset running tasks on startup or retry failures automatically.
- The shared indexing operation allows one unfinished indexing run. A second start returns that run. Reopening an older run is refused while another run is unfinished.

[ADR-0002](0002-web-and-indexer.md) defines expiring ownership and what happens when an Indexer disappears.

## Why and trade-offs

We already need queryable progress and failure history. Keeping them in SQLite is simpler than adding a queue service and a second set of records. A queue library would not remove these application-specific needs.

The claiming, ownership and retry rules need integration tests with separate consumers. Add no scheduler, automatic retry policy or remote-worker service before it is needed.
