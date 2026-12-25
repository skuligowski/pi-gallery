# Installation secret

## Goal

Give each installation one random secret that never changes. Directory IDs are calculated from it in the next feature, so saved links keep working across restarts, upgrades and rebuilds. The admin sets nothing up.

## What to implement

- Add a `settings` table owned by `db`: `key TEXT PRIMARY KEY` and `value BLOB NOT NULL`. SQLite keeps each value's own type (bytes, integer, text), so later settings need no table change.
- Store the secret under the key `installation_secret` as 32 raw random bytes.
- Create the secret during database initialization, in the same `BEGIN IMMEDIATE` transaction that sets the format version. So Web and Indexer starting together create exactly one secret.
- Raise the format version from `1` to `2`:
  - A new database gets the table, a fresh secret and version `2`.
  - A version `1` database, from the SQLite storage feature, is upgraded to version `2` the same way. Its other data is kept. No links exist yet, so a new secret breaks nothing.
  - A version `2` database without its secret stops startup with a clear message and is not changed. Creating a new secret there would silently break saved links.
  - Other versions are still rejected, as today.
- Add `installation_secret()` to `db`, returning the secret as `bytes`.

The secret is read-only because `db` offers no way to change it. Writing or editing other settings, the directory IDs, the directory table and any HTTP endpoints belong to later features. Backups and a general migration framework are not part of this change.

## Guidelines

- One setting is one row with one plain value. Don't group several settings in one value. The code that reads a setting knows its type and converts it.
- Generate the secret with `secrets.token_bytes(32)`. No new dependencies.
- Never put the secret in logs, error messages, API responses or the generated contract.
- Keep the upgrade from `1` to `2` as one plain step in the existing initialization code; don't build migration machinery for one step.
- Follow [ADR-0004](../adr/0004-sqlite.md): one short exclusive transaction, and no silent reset of existing data.

## Done when

- Starting either application with an empty app-data directory creates a version `2` database with one `installation_secret` setting holding 32 bytes.
- Restarting returns the same secret.
- Two processes starting together against the same empty directory both succeed and see the same single secret.
- A version `1` database is upgraded to version `2` with a secret, and its existing data is kept.
- A version `2` database whose secret is missing stops startup with a clear message, and the database is left unchanged.
- `installation_secret()` returns the stored secret. Integration tests use real temporary databases and separate processes for concurrent startup. Existing checks pass. Update the row in [features.md](../features.md) with the delivered behavior and PR.
