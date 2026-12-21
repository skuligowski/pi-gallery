# Design

## Context

The existing backend only supervises Uvicorn. ADR-0002 requires independent application commands, and ADR-0007 keeps local development and ARM64 packaging.

## Decisions

Use argparse in top-level `backend/main.py` for dispatch and `app/web.py` for Uvicorn configuration. Call Uvicorn directly with an import string and factory mode. Keep existing host/port/reload environment settings and watch backend source in reload mode.

Remove the launcher package and replace its tests with direct-server startup, both termination signals, occupied-port failure and real reload checks. Keep HTTP/UI tests unchanged. Uvicorn re-raises SIGTERM after shutdown: POSIX tests expect -15 and Compose accepts 143 or zero, rather than adding a signal wrapper.

Use a Web-only Compose service with init enabled. Keep the existing ARM64 build job. Make dev.sh exec Web with reload; run Vite separately as documented. No compatibility alias, process manager or new dependencies.

At the user's request, dispatch `pi-gallery indexer` to `indexer/main.py`. This skeleton only prints `Hello indexer` and exits. Import each application only when its command is selected. Package both applications in the image; add no Indexer service until processing exists.

## Risks / Trade-offs

The old run command and combined dev script change intentionally. Update all current callers. Existing health, UI and API contract behavior must remain unchanged. The archive and main specs stay unchanged until merge/archive; deltas document this implementation.
