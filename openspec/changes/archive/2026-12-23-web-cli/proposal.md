# Proposal

## Why

Apply the documented independent Web design to the existing backend. The user explicitly requested this implementation after reviewing the architecture.

## What Changes

- **Area:** non-core. **BREAKING:** replace `pi-gallery run` with `pi-gallery web` and remove custom supervision.
- Uvicorn owns Web startup, reload and shutdown. A normal SIGTERM may exit with signal status rather than the old launcher's forced zero.
- Update packaging, Compose service name, smoke tests, development commands and Playwright callers.
- At the user's request, add an Indexer skeleton: `pi-gallery indexer` prints `Hello indexer` and exits.

## Capabilities

### New Capabilities

- `web-cli`: direct Web startup, shutdown, startup failure and development reload.
- `indexer-cli`: greeting-only skeleton showing independent dispatch.

### Modified Capabilities

- `launcher`: remove the three obsolete supervision requirements.
- `container-image`: graceful shutdown accepts zero or SIGTERM status 143, never forced SIGKILL.

## Impact

Files: backend launcher/CLI/Web entrypoint, pyproject.toml and startup tests; Dockerfile, Compose, scripts/dev.sh and image-smoke.sh; Playwright configuration; current usage documentation and these change artifacts.
Include the Indexer skeleton and its packaging/test. No dependencies, database, queue, indexing work, API changes, CI/gate edits or archive edits. Existing API/UI/security tests remain intact. Replace obsolete launcher tests with corresponding direct-server tests.
Validation: failing startup tests first, fast/full gates, strict spec validation, and image smoke test if Docker is available.
Keep the current branch and uncommitted diff for the user's review, as requested. No PR or archive in this session.
