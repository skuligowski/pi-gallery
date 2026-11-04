# ADR-0003: SQLite as the only store

- **Status:** Accepted
- **Date:** 2026-11-01
- **Amended:** 2026-11-04, before any code was written: base image `python:3.12-slim-bookworm` → `python:3.14-slim-trixie` (see ADR-0001). The user approved editing this accepted ADR as a one-time exception.
- **Area:** core

## Context

The app must keep the index (metadata of tens of thousands of media files), the `directories` table and the indexer queue. All of these must survive reboots and processes being killed. The web process and one or more indexer workers read and write at the same time ([ADR-0005](0005-process-model-launcher-web-workers.md)). The Pi 4 also runs other services, so idle memory use and the number of parts to run must stay small. Installation should stay one container with one app data volume.

## Decision

All data that must be kept lives in one SQLite file in app data. It is opened in WAL mode, which lets readers continue while one process writes, with a `busy_timeout` of about 5 s, which is how long a writer waits for another writer to finish. The file holds the index (the `media` table), the `directories` table, the queue (`queue_batches`, `queue_tasks`, [ADR-0004](0004-generic-task-queue-on-sqlite.md)) and a data-format version, kept in `PRAGMA user_version`. Thumbnails and preview images are files in app data, not stored inside the database.

A small `db` module owns the connection setup, the creation of tables and the data-format version. Write transactions start with `BEGIN IMMEDIATE`, so a writer waits when another process is writing instead of failing at once. Every other module owns its own tables.

## Alternatives considered

- **PostgreSQL:** handles many writers well, but it is one more service to install and run, and it uses memory on the Pi even when idle. Too much for a handful of users.
- **Redis:** one more service, and not meant to be the only copy of important data (saving to disk comes second). The queue and the index need data that is kept safely and can be queried.
- **JSON files:** several processes can't write them safely at the same time, and a restart in the middle of a write can break them.

## Consequences

- No extra service. A backup is one file (plus the thumbnail directories), made with `VACUUM INTO` or SQLite's backup API. Copying the file while the database is in use (WAL mode) can give a broken copy.
- WAL mode lets the web process read while a worker writes. Only one process can write at a time, so transactions must be short, and slow work (image processing) happens outside them.
- Claiming a queue task in one statement uses `UPDATE ... RETURNING`, which needs SQLite 3.35 or newer. The base image is fixed to `python:3.14-slim-trixie` (Debian 13), whose SQLite (3.46) is new enough. (The plain `python:3.14-slim` tag moves to newer Debian versions over time.) The app checks the SQLite version at start-up.
- Workers on other machines (for example a future AI worker) can't share a SQLite file over the network. They would need an API in front of the queue, decided when it is needed.
