# ADR-0007: Develop locally and ship one ARM64 image

- **Status:** Accepted
- **Date:** 2026-11-01
- **Area:** non-core

## Decision

Keep Python in `backend/` and React in `frontend/`. Develop on macOS without Docker. Ship both applications and the built UI in one ARM64 image for the Pi.

Use a multi-stage Dockerfile: Node builds the UI; the final Python image contains the installed backend and UI. Keep the Debian release fixed (`slim-trixie`). Web serves API and UI on one plain-HTTP port; the reverse proxy handles HTTPS.

The target development setup runs Web, Indexer and Vite independently. Uvicorn reloads Web code; Vite forwards `/api` requests. Simple scripts or VS Code tasks can make this convenient.

Configure through environment variables. Keep non-secret development settings in scripts or tasks, not `.env` files. Use `sample-library/` for originals and `.dev-data/` for generated data when those features exist. Commit only safe sample media: no personal photos or GPS locations.

## Checks

| Check | Purpose |
| --- | --- |
| pytest / Vitest | Small logic tests and integration tests |
| Playwright, Chromium and WebKit | One happy path per user journey, without a Docker build |
| ARM64 image smoke test | Image starts, serves API/UI and shuts down cleanly |
| Manual Pi measurements | Browsing speed and resource use during indexing |

`scripts/setup.sh` installs dependencies. `scripts/check.sh` runs checks without installing anything: `fast` is lint/types, `all` adds tests/contract/specs, and `full` also runs browser tests. CI runs the same gates and builds ARM64 with buildx/QEMU.

## Why and trade-offs

Local tests are faster to run and debug than tests requiring an emulated ARM64 build. The image smoke test checks packaging separately.

Chromium and WebKit approximate the real browsers; still check Brave and iPhone Safari manually. Measure on the actual Pi before choosing resource limits. A build on the Pi remains a fallback if emulated builds are too slow.
