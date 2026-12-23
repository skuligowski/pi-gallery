# SQLite storage

## Goal

Give Web and Indexer one persistent local database. Either application can start first, and simultaneous startup must be safe.

## What to implement

- Add `backend/db/` for opening connections, initializing the database and checking its format version.
- Read the app-data directory from `PI_GALLERY_DATA_DIR`. Require it when starting Web or Indexer, create the directory if needed, and store the database as `gallery.sqlite3` inside it. Report missing configuration or an unusable directory clearly and exit unsuccessfully.
- Initialize the database before Web starts serving requests and before Indexer prints its greeting. Each application uses the same database setup code without importing the other application.
- Set a new database's format version to `1` using `PRAGMA user_version`. Reopening a supported database preserves its data. Reject unsupported versions and an existing unversioned database containing application tables; never silently reset it.
- Make simultaneous initialization safe, including the first time WAL mode is enabled. Keep the version check and initialization in one short, exclusive write transaction.
- Configure a local app-data directory in the development script and document how to use the same directory for Indexer. Ignore local database files in Git. Give tests temporary data directories and configure a persistent app-data volume in Compose.

Queue, directory and media tables, installation identity, scanning, migration machinery and backups belong to later features. This change adds no application tables and no new HTTP endpoints. The Indexer remains a greeting skeleton after database initialization.

## Guidelines

- Follow [ADR-0004](../adr/0004-sqlite.md). Use Python's built-in `sqlite3`; add no dependencies or ORM.
- Each process opens and closes its own connections. Do not share a global connection across threads or processes.
- Enable foreign keys and a five-second busy timeout on every connection. Use WAL mode and `synchronous=FULL`.
- Use `BEGIN IMMEDIATE` for initialization and other writes. Keep transactions short; WAL setup happens outside the transaction. Handle startup lock contention within a bounded wait, then fail clearly.
- Check for SQLite 3.35 or later before initialization. Future task claiming needs its `RETURNING` support.
- Keep database access on a local filesystem. Mount the whole app-data directory, including SQLite's WAL and SHM files, rather than only the database file.
- Initialize at application startup, not during module import or API-contract generation. Include the new module in packaging and strict type checking.

## Done when

- Starting either application with an empty app-data directory creates a usable database at format version `1`; Web still serves health and Indexer still prints its greeting.
- Restarting either application preserves existing data and the format version.
- Two independent processes starting against the same empty directory both finish successfully and see the same supported database.
- New connections enforce foreign keys and use the required durability and lock-wait settings. A short competing write is allowed to finish; a lock held beyond the timeout produces a clear failure instead of hanging indefinitely.
- Unsupported SQLite versions, unsupported database formats and unversioned databases containing application tables are rejected without resetting existing data.
- Missing configuration and an unwritable or invalid data location cause a clear startup failure. Web does not report itself ready after initialization fails.
- Integration tests use real temporary database files and separate processes for concurrent initialization. Existing checks pass; the image smoke test uses the configured app-data volume. Update the SQLite row in [features.md](../features.md) with the delivered behavior and implementation PR.
