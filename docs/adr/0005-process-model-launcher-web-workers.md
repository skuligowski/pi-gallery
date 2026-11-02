# ADR-0005: Process model: one launcher, one web process, N indexer workers

- **Status:** Proposed
- **Date:** 2026-11-01
- **Area:** non-core

## Context

Browsing must stay responsive during an indexing run that can take hours, and the Pi's other services must keep running normally. The indexer must survive crashes and restarts. The vision asks for one Docker image that is easy to install with docker-compose, and a development mode on a Mac without Docker. The queue lives in SQLite ([ADR-0003](0003-sqlite-as-only-store.md), [ADR-0004](0004-generic-task-queue-on-sqlite.md)).

## Decision

One launcher command (e.g. `pi-gallery run`) starts the web process (FastAPI on uvicorn, one process) and N indexer worker processes, set by `INDEXER_WORKERS` (default 1; may become 2 after the Pi spike, [ADR-0006](0006-image-and-video-processing.md)).

- Processes communicate only through SQLite. Idle workers poll for tasks every 1-2 s; the UI polls progress about every 2 s.
- The launcher gives each worker a name (`worker-1`, …) that the queue stores as the task owner. When a worker dies, the launcher marks that worker's running task failed ([ADR-0004](0004-generic-task-queue-on-sqlite.md)) and starts a new worker under the same name. If the web process dies, the launcher exits and Docker's restart policy restarts the container. On every start, all running tasks are reset to waiting.
- The launcher also kills a worker whose task has been running longer than its task type's limit and handles it like a worker that died, with reason "processing took too long" ([ADR-0004](0004-generic-task-queue-on-sqlite.md)).
- The launcher is the container's PID 1 (exec-form entry point). On `docker stop` (SIGTERM) or Ctrl+C it forwards the signal, waits for its processes to exit and does not apply the worker-died rule, so an upgrade or a normal stop never marks tasks failed; their tasks are reset to waiting on the next start.
- Workers run at low priority (nice, and ionice where the I/O scheduler supports it) and with `VIPS_CONCURRENCY=1` each. The container gets memory and CPU limits in `docker-compose.example.yml` to protect the Pi's other services.
- The same command runs on the Mac (development mode, [ADR-0007](0007-dev-mode-image-and-tests.md)) and in the container.

## Alternatives considered

- **Web server spawns the worker as a child:** couples the lifetimes of browsing and indexing, and gets messy with auto-reload in development.
- **Two compose services from one image:** complicates installation and makes development mode differ from production.
- **Worker thread inside the web process:** a crash or memory spike while processing a large file would hit browsing.

## Consequences

- A crash in image processing kills only one worker; browsing is unaffected and only the task that worker was processing is marked failed ([ADR-0004](0004-generic-task-queue-on-sqlite.md)); the admin can retry it.
- Polling costs a cheap SQLite query every 1-2 s per idle worker; acceptable for the idle-load constraint.
- The launcher is a small supervisor the project must test: worker restart, failing only the dead worker's task, killing a hung worker, clean shutdown without failing tasks, reset on start, exit on web death.
- Memory is one Python process per worker plus the web process; the spike confirms this fits next to the Pi's other services.
