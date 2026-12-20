# ADR-0008: Independent Web and Indexer applications

- **Status:** Proposed
- **Date:** 2026-12-20
- **Area:** core
- **Supersedes on acceptance:** ADR-0005; the launcher-dependent recovery decisions in ADR-0004; the single-container assumption in ADR-0003; worker-count configuration in ADR-0006; launcher-based layout and development in ADR-0007. Historical ADR bodies remain unchanged.

## Context

This spare-time project needs a process model that is easy to understand after a long break. The current launcher only supervises Uvicorn; the database, queue and Indexer are not implemented. Building worker supervision would duplicate Docker's service management.

The user chose a simpler failure policy: interruptions fail, and an authorized user retries selected tasks manually. This changes the vision's automatic resumption of interrupted tasks. Untouched queued tasks still continue after restart; committed completed tasks do not run again. The user-owned vision needs corresponding wording when this decision is accepted.

## Decision

### Applications and deployment

- One repository, Python environment, Dockerfile and versioned ARM64 image contain both applications and shared modules.
- `pi-gallery web` runs Uvicorn directly. `pi-gallery indexer` provides enqueueing, execution and selected retry operations. The CLI only dispatches commands.
- Compose runs independent `web` and `indexer` services. Neither starts, stops, monitors or calls the other. They share SQLite and application files, with identical drive configuration and read-only original mounts.
- Each Indexer executes one task at a time. Default to one instance; use Compose scaling for more. Keep `VIPS_CONCURRENCY=1`, measure CPU/memory limits per service on the Pi, and introduce no process pool or worker-count setting.
- Both commands also run directly on macOS. Uvicorn owns Web reload; Vite and Indexer run independently. VS Code tasks may group development commands without a custom supervisor.
- The image defaults to `web`. The Indexer service may override the entrypoint to include `indexer`, so `docker compose run --rm indexer run` is sufficient. No service dependency, fixed Indexer container name, Docker socket or Indexer HTTP endpoint is needed. HTTP health belongs to Web; Compose supplies init and restart behavior.

### Commands and shared operations

| Command | Behavior |
| --- | --- |
| `pi-gallery web` | Serve API and built UI; honor existing host, port and reload settings |
| `pi-gallery indexer enqueue` | Create an indexing batch and scan task, or return the existing unfinished indexing run |
| `pi-gallery indexer run` | Process claimable tasks, including tasks added during execution, until none remain |
| `pi-gallery indexer run --once` | Process at most one task |
| `pi-gallery indexer run --watch` | Keep polling, sleeping a configurable short interval when idle |
| `pi-gallery indexer retry <task-id> ...` | Return selected failed tasks to waiting in their original batches |

`--once` and `--watch` are mutually exclusive. No claimable task does not imply the whole batch is finished: another instance may still be scanning. `waiting` means queued, with no process assigned. A finished batch can contain failures.

Web and CLI use the same lightweight `indexer/runs.py` operations to enqueue and retry. This module imports no processing implementation or HTTP code. Web checks authorization before calling it; the local CLI requires trusted access to app data. Processing handlers remain private to Indexer. Keep the queue independent of media concepts.

Concurrent enqueue requests return one unfinished run atomically. Retry accepts only failed tasks and respects active-task deduplication. Reopening an older batch while another indexing run is unfinished is refused; selected retries must not introduce overlapping indexing runs. Exact API responses and partial-selection reporting belong to the retry change.

### Ownership and failure

1. Claim a task atomically in SQLite, recording a unique Indexer invocation identity, a fresh attempt ID and lease expiry. No slow work runs inside the transaction.
2. Renew a scan lease at bounded checkpoints. Media work has a deadline shorter than its lease, with time reserved for termination and publication. Timing values are measured in the relevant implementation changes.
3. Every mutation checks the running state, attempt ID and unexpired ownership in the same transaction. This includes scan updates, child-task enqueueing, renewal and final results. An obsolete attempt cannot use a newer attempt's lease.
4. On successful processing, commit metadata, output references and `done` together. Unsupported media becomes `skipped`; processing errors and deadlines become `failed` with a reason.
5. On deliberate stop, stop claiming, terminate and reap active media processing, then mark the owned unfinished task `failed` with an interruption reason. Never requeue automatically. A committed done task stays done.
6. During startup and normal polling, Indexers atomically mark expired running claims `failed` with reason `execution lost`. Do not reset valid claims belonging to other instances. Without an available Indexer, this reconciliation waits until one starts.
7. Manual retry changes selected failed tasks to `waiting`; the next claim gets a fresh attempt ID. No automatic retries, recovery counters or retry policies.

Expiry removes authority, not the process. A stalled execution can resume later, but all its writes are rejected. Exclusive scan types allow one valid claim; an obsolete scanner may still be reading. Scan effects must therefore be guarded at every commit.

### Media execution and files

Native image code can crash or hang. Run media processing in a short-lived subprocess with a deadline, like the existing plan for ffmpeg. It reads originals and writes attempt-specific temporary outputs; it never claims tasks or writes SQLite. The Indexer collects the result and handles termination. There is no persistent worker pool or service supervisor.

Publish complete outputs atomically under immutable attempt-specific names on the same filesystem. Flush files and directory entries before committing their references. Check the source revision and current ownership before committing; discard obsolete results. Filesystem publication and SQLite are not one transaction: a crash may leave unreferenced files, which later cleanup can remove without touching live attempts or referenced outputs. An old attempt can never overwrite newer files.

A surviving Indexer can record a subprocess crash or timeout as failed. If the Indexer or container dies, expiry records execution loss instead. Do not infer OOM from SIGKILL alone. If SQLite cannot record an outcome, exit with a clear error and leave reconciliation to a later invocation. A hung sole Indexer or uninterruptible device I/O can require manual intervention; a lease is not a watchdog.

### Shared storage and scanning

Retain ADR-0003's local SQLite database and ADR-0004's separate queue tables and five states. Share the complete database directory, including WAL/SHM. Use separate connections, foreign keys, busy timeout, short `BEGIN IMMEDIATE` writes and WAL with `synchronous=FULL` for committed-work durability, subject to functioning storage.

Serialize first-use initialization, including installation identity and schema version. Never replace an established secret. Reject unsupported formats; coordinate schema-changing upgrades with both services stopped and restart the same image version. Rolling mixed-version migrations are outside this design. Regeneration remains background queued work; it does not reset interrupted tasks or remove directory identity.

Scan discovery and enqueueing of derived work commit together. Persist discoveries incrementally; only reconcile deletions after successful traversal, excluding unavailable drives. Interrupted scans and mid-traversal I/O errors authorize no deletions. A manually retried scan repeats traversal safely. A later scan must not implicitly retry a failed processing task for an unchanged source.

## Alternatives considered

- Keep the Launcher: duplicates service lifecycle management and adds worker supervision tests.
- Run processing inside Web: couples browsing availability to indexing failures and reloads.
- Automatically requeue expired tasks: adds crash loops and requires a recovery-limit policy the user does not want.
- Reset running tasks at startup: corrupts ownership when other Indexers are alive.
- Remove waiting/done: hides the necessary distinction between queued, executing and successfully finished work.
- Process native media entirely in the Indexer: cannot reliably enforce hard deadlines or isolate native crashes. The bounded subprocess is the specific exception to avoiding child-process management.
- Separate queue service or worker registry: unnecessary for local SQLite and one-task-per-instance consumers.

## Consequences

Web stays usable with no Indexer, and queued work waits safely. Indexing survives a Web restart. Failed interruptions need selected manual retry, including after power loss; this is intentional. No new runtime dependencies are introduced by this documentation change. Exact deadlines, poll intervals and resource limits follow measurements, not guessed defaults.
