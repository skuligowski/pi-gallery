# ADR-0002: Run Web and Indexer independently

- **Status:** Proposed
- **Date:** 2026-12-20
- **Area:** core

## Decision

Run Web and Indexer as separate applications from the same Docker image. Compose manages their services. They share SQLite and application files, read originals through read-only mounts, and never start or monitor each other.

Each Indexer handles one task at a time. Start with one instance; use Compose scaling for more. No custom service supervisor or worker pool.

Interrupted tasks fail. The admin can retry selected failed tasks. There are no automatic retries, including after a reboot. Untouched queued tasks remain waiting; completed tasks stay done.

## Task ownership

1. An Indexer claims a waiting task in a short SQLite transaction. It records a unique identity created when this Indexer started, a new attempt ID and an expiry time. This time-limited permission is a **lease**.
2. Before any task write, check the running state, attempt ID and unexpired lease in the same transaction. This includes renewal, scan updates, enqueueing child tasks and completing work.
3. A long scan renews its lease at regular checkpoints. Media processing has a deadline shorter than its lease, leaving time to stop processing and save the result.
4. Indexers check for expired claims on startup and while polling. They mark them failed with reason `execution lost`. They never reset another valid claim.
5. Manual retry returns selected failed tasks to waiting. The next claim gets a new attempt ID, so an old execution cannot overwrite new results.

Expiry does not stop a process. An old attempt might still be reading a drive, but cannot change shared state. Without a running Indexer, expired claims are marked failed when one next starts.

## Failures and shutdown

| Event | Result |
| --- | --- |
| Successful processing | `done` |
| Unsupported media | `skipped` |
| Processing error, subprocess crash or timeout | `failed`, with the observed reason |
| Deliberate stop | Stop claiming; terminate and wait for media processing; mark owned unfinished work `failed` |
| Indexer/container dies or Pi loses power | Claim expires; an available Indexer marks it `failed` |

Use a short-lived subprocess for native media processing so a crash or hang can be contained. It never writes SQLite. This is bounded task execution, not a pool of supervised workers. Cancellation should finish before Docker's shutdown grace period.

If the database cannot record the outcome, exit with a clear error and let the claim expire. Do not assume SIGKILL proves memory exhaustion. A hung sole Indexer or blocked device may need manual intervention; neither leases nor restart policies repair every hang.

## Why and trade-offs

Compose already manages service lifetimes. Keeping that responsibility out of the application makes local debugging and deployment easier. Web works without Indexer, and restarting Web does not interrupt indexing.

Automatic requeueing could repeatedly crash on the same file. Failing interruptions is simpler, but requires manual retry after power loss. This intentionally changes the vision's automatic-resumption requirement; its owner must update that wording.

A single in-process decoder cannot reliably contain native crashes or enforce deadlines. The temporary subprocess is the small exception to avoiding child-process management. Safe file publication, commands and module boundaries are in the [architecture](../architecture.md).
