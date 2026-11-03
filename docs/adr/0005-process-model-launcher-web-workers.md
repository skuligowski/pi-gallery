# ADR-0005: Process model: one launcher, one web process, N indexer workers

- **Status:** Proposed
- **Date:** 2026-11-01
- **Area:** non-core

## Context

Browsing must stay fast during an indexing run that can take hours, and the Pi's other services must keep running normally. The indexer must survive crashes and restarts. The vision asks for one Docker image that is easy to install with docker-compose, and for a development mode on a Mac without Docker. The queue is stored in SQLite ([ADR-0003](0003-sqlite-as-only-store.md), [ADR-0004](0004-generic-task-queue-on-sqlite.md)).

## Decision

One launcher command, `pi-gallery run`, starts the web process (FastAPI on uvicorn, one process) and N indexer worker processes. N is set by `INDEXER_WORKERS`: 1 by default, maybe 2 after the Pi spike, a short performance test on the Pi ([ADR-0006](0006-image-and-video-processing.md)).

- The processes share data only through SQLite. Workers with nothing to do check the queue every 1-2 s; the UI asks for progress about every 2 s.
- The launcher gives each worker a name (`worker-1`, …). The queue stores this name as the owner of the task the worker is running.
- When a worker dies, the launcher marks that worker's running task failed ([ADR-0004](0004-generic-task-queue-on-sqlite.md)) and starts a new worker with the same name.
- When a worker's task has been running longer than its task type's time limit, the launcher stops the worker and handles it like a worker that died, with the reason "processing took too long" ([ADR-0004](0004-generic-task-queue-on-sqlite.md)).
- If the web process dies, the launcher exits, and Docker's restart policy restarts the container.
- On every start, all running tasks are set back to waiting.
- In the container, the launcher is the main process (PID 1, started with the exec form in the Dockerfile). On `docker stop` (which sends SIGTERM) or Ctrl+C, it passes the signal on to its processes and waits for them to finish. It does not treat them as dead workers, so an upgrade or a normal stop never marks tasks failed. Their tasks are set back to waiting on the next start.
- Workers run with low CPU priority (nice), and with low disk priority (ionice) where the system's disk scheduler supports it. Each worker has `VIPS_CONCURRENCY=1`. `docker-compose.example.yml` gives the container memory and CPU limits to protect the Pi's other services.
- The same command runs on the Mac (development mode, [ADR-0007](0007-dev-mode-image-and-tests.md)) and in the container.

## Alternatives considered

- **The web server starts the worker as its child process:** then browsing and indexing start and stop together, and automatic reloading during development gets messy.
- **Two compose services from one image:** makes installation harder, and development mode would differ from production.
- **A worker thread inside the web process:** a crash or a sudden memory jump while processing a large file would also hit browsing.

## Consequences

- A crash in image processing kills only one worker. Browsing keeps working, and only the task that worker was processing is marked failed ([ADR-0004](0004-generic-task-queue-on-sqlite.md)). The admin can retry it.
- Each idle worker runs a cheap SQLite query every 1-2 s. That is acceptable under the vision's limit on load while idle.
- The launcher is a small supervisor that must be tested: restarting workers, failing only the dead worker's task, stopping a worker that takes too long, a clean shutdown that fails no tasks, reset on start, and exiting when the web process dies.
- Memory use is one Python process per worker plus the web process. The spike confirms this fits next to the Pi's other services.
