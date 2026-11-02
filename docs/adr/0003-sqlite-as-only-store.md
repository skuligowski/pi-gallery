# ADR-0003: SQLite as the only store

- **Status:** Proposed
- **Date:** 2026-11-01
- **Area:** core

## Context

The app must persist the index (metadata of tens of thousands of media files), the `dirId -> path` table and the indexer queue, which must survive reboots and process kills. The web process and one or more indexer workers read and write concurrently ([ADR-0005](0005-process-model-launcher-web-workers.md)). The Pi 4 runs other services, so idle memory and the number of moving parts must stay small. Installation should stay one container with one app data volume.

## Decision

All persistent state lives in one SQLite file in app data, opened in WAL mode with a `busy_timeout` of about 5 s. It holds the index, the `dirId -> path` table, the queue ([ADR-0004](0004-generic-task-queue-on-sqlite.md)) and a data-format version. Thumbnails and preview images are files in app data, not blobs in the database.

One small `db` module owns the connection setup (WAL, `busy_timeout`, write transactions with `BEGIN IMMEDIATE` so a writer waits instead of failing at once), schema creation and the data-format version. Each other module owns its own tables.

## Alternatives considered

- **PostgreSQL:** robust concurrency, but an extra service to install and run, with idle memory on the Pi, for a handful of users.
- **Redis:** an extra service, and not a source of truth (persistence is secondary); the queue and index need durable, queryable state.
- **JSON files:** no safe concurrent writes from several processes and no restart safety mid-write.

## Consequences

- No extra service; backup is one file (plus the thumbnail directories), taken with `VACUUM INTO` or SQLite's backup API, because copying the file of a live WAL database is not safe.
- WAL lets the web process read while a worker writes; only one writer at a time, so transactions must be short and slow work (image processing) happens outside them.
- The atomic queue claim uses `UPDATE ... RETURNING`, which needs SQLite >= 3.35. The base image is pinned to `python:3.12-slim-bookworm` (the plain `python:3.12-slim` tag moves to newer Debian releases), whose SQLite satisfies this, and the requirement is checked at start-up.
- Remote workers (e.g. a future AI worker on another machine) cannot share a SQLite file over the network; that would need an API in front of the queue, decided when needed.
