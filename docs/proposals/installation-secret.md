# Installation secret

## Goal

Give each installation one random secret that never changes. Directory IDs are calculated from it in the next feature, so saved links keep working across restarts, upgrades and rebuilds. The admin sets nothing up.

## What to implement

- Add a `settings` table owned by `db`: `key TEXT PRIMARY KEY` and `value BLOB NOT NULL`. SQLite keeps each value's own type (bytes, integer, text), so later settings need no table change.
- Store the secret under the key `installation_secret` as 32 raw random bytes.
- Create the secret during database initialization, in one `BEGIN IMMEDIATE` transaction. So Web and Indexer starting together create exactly one secret.
- Use no format version until the first deployment. The layout changes freely, and an old development database is deleted and recreated:
  - A database without tables is new: it gets the table and a fresh secret.
  - A database with tables but no secret stops startup with a clear message and is not changed. This covers a lost secret, whose replacement would silently break saved links, a database of another app, and a development database from before this change.
- ADR-0004's format version (`PRAGMA user_version`) and upgrade steps come back with the first deployment. Until then the code knowingly does not follow that rule.
- Add `installation_secret()` to `db`, returning the secret as `bytes`.

The secret is read-only because `db` offers no way to change it. Writing or editing other settings, the directory IDs, the directory table and any HTTP endpoints belong to later features. Upgrade steps, backups and a migration framework are not part of this change.

## Guidelines

- One setting is one row with one plain value. Don't group several settings in one value. The code that reads a setting knows its type and converts it.
- Generate the secret with `secrets.token_bytes(32)`. No new dependencies.
- Never put the secret in logs, error messages, API responses or the generated contract.
- Follow [ADR-0004](../adr/0004-sqlite.md): one short exclusive transaction, and no silent reset of existing data.

## Done when

- Starting either application with an empty app-data directory creates a database with one `installation_secret` setting holding 32 bytes.
- Restarting returns the same secret.
- Two processes starting together against the same empty directory both succeed and see the same single secret.
- A database with tables but no secret, including one from before this change or of another app, stops startup with a clear message, and the database is left unchanged.
- `installation_secret()` returns the stored secret. Integration tests use real temporary databases and separate processes for concurrent startup. Existing checks pass. Update the row in [features.md](../features.md) with the delivered behavior and PR.
