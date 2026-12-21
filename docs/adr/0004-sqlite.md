# ADR-0004: Store application data in SQLite

- **Status:** Accepted
- **Date:** 2026-11-01
- **Area:** core

## Decision

Use one SQLite database in the application data directory. Store media metadata, directory lookup, queue tasks and batches there. Store thumbnails and previews as ordinary files beside it.

Web and Indexer share the complete directory, including SQLite's WAL and SHM files. It must be on a local filesystem with working SQLite locks, not a network share.

The `db` module opens connections and handles initialization and format versions. Each module owns its own tables.

## Rules that matter

- Each process opens its own connections. Enable foreign keys and a busy timeout of about five seconds on each connection.
- Use WAL so readers can continue while one writer works. Use `synchronous=FULL` to preserve committed work across power loss, assuming storage honors writes.
- Keep writes short and start them with `BEGIN IMMEDIATE`. Never process images or walk drives inside a write transaction.
- Serialize first-time setup so simultaneous starts cannot create conflicting schemas or installation identities. Use `PRAGMA user_version` for the format version; reject unsupported versions.
- Check the SQLite version at startup: atomic claims using `UPDATE ... RETURNING` require SQLite 3.35 or later.
- Back up with SQLite's backup API or `VACUUM INTO`. Do not copy a live database file on its own.

## Why and trade-offs

SQLite avoids running another service on the Pi. PostgreSQL and Redis add setup and maintenance we do not need; plain JSON files cannot safely handle concurrent updates.

Only one writer runs at a time. This is acceptable for a handful of users when transactions are short. A future Indexer on another machine would need a different connection boundary; do not build it now.
