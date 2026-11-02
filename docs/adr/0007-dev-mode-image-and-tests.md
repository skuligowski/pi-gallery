# ADR-0007: Repository layout, development mode, Docker image and test levels

- **Status:** Proposed
- **Date:** 2026-11-01
- **Area:** non-core

## Context

The vision asks for a development mode on a MacBook without building an image or deploying to the Pi, a sample library in the repository used by development mode and e2e tests, one ARM64 Docker image installed with docker-compose, and configuration set at install time without code changes. CLAUDE.md forbids agents reading `.env*` files and requires an e2e test for every user-facing scenario. The repository is private. Primary browser is Brave; Safari on iPhone and Chrome on Android must work.

## Decision

- **Layout:** `backend/` (uv project with `app`, `library`, `index`, `queue`, `db`, `indexer`, `launcher`), `frontend/` (Vite), `openapi.json`, `sample-library/`, `scripts/check.sh`, `scripts/dev.sh`, `Dockerfile`, `docker-compose.example.yml`.
- **Development mode:** `scripts/dev.sh` runs the launcher (web with auto-reload + workers, [ADR-0005](0005-process-model-launcher-web-workers.md)) and the Vite dev server proxying `/api`, with `sample-library/` as the drives and `.dev-data/` (gitignored) as app data. The Mac needs uv, node and ffmpeg (Homebrew).
- **Configuration:** environment variables. Development values are written in `scripts/dev.sh`, not in a `.env` file (agents must not read `.env*`, and development passwords are not secrets). Real passwords exist only in the Pi's compose file.
- **Image:** multi-stage `Dockerfile`: a Node stage builds the UI; a python:3.12-slim-bookworm stage (tag pinned) has the backend installed with uv, ffmpeg from apt and the built UI. FastAPI serves the UI and API on one port. Expected size about 300-400 MB. ARM64 is built with docker buildx and QEMU in CI (native ARM runners may not be available for a private repository); building on the Pi is the fallback.
- **Tests:** unit and integration with pytest and vitest; e2e with Playwright (Chromium as stand-in for Brave, WebKit for Safari) against development mode with the sample library, locally and in CI; a smoke test of the built image in CI (container starts, health check OK, one page loads); performance against the vision's success criteria measured manually on the reference Pi.

## Alternatives considered

- **E2E against the built Docker image:** closest to production, but each run would need a slow emulated ARM64 build and failures are harder to debug. The image smoke test covers packaging instead.

## Consequences

- One command gives a working app on the Mac, and the e2e tests run against the same setup.
- `scripts/check.sh` and CI must set up uv, node, ffmpeg and Playwright browsers; this is part of the walking skeleton and changes gate files, which needs the user's request.
- QEMU-emulated ARM64 builds are slow; the image build may need its own CI job and a longer timeout than the current 20 minutes.
- Chromium and WebKit are stand-ins: Brave- or iOS-specific issues are caught only by manual checks on real devices.
- The sample library must contain only files that are safe to commit (no personal photos, no GPS) and cover the cases listed in the vision.
