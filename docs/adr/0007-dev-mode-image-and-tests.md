# ADR-0007: Repository layout, development mode, Docker image and test levels

- **Status:** Accepted
- **Date:** 2026-11-01
- **Amended:** 2026-11-04, before any code was written: base image `python:3.12-slim-bookworm` → `python:3.14-slim-trixie` (see ADR-0001). The user approved editing this accepted ADR as a one-time exception.
- **Area:** non-core
- **Amended:** 2026-11-04, before any code was written: the module `queue` is renamed `taskqueue`, because a top-level `queue` package would shadow Python's standard library module `queue`. The user approved editing this accepted ADR as a one-time exception.

## Context

The vision asks for:

- a development mode on a MacBook, without building an image or installing on the Pi;
- a sample library in the repository, used by development mode and by e2e (end-to-end) tests;
- one ARM64 Docker image, installed with docker-compose;
- configuration set at install time, without code changes.

CLAUDE.md forbids agents from reading `.env*` files and requires an e2e test for every user-facing scenario. The repository is private. The main browser is Brave; Safari on iPhone and Chrome on Android must also work.

## Decision

- **Layout:** `backend/` (a uv project with `app`, `library`, `media`, `taskqueue`, `db`, `indexer`, `launcher`), `frontend/` (a Vite npm project with `package.json`, `index.html`, `public/` and `src/`, which holds `api/`, `pages/`, `components/`, `styles/` and `assets/`; see the [architecture](../architecture.md#modules-and-boundaries)), `openapi.json`, `sample-library/`, `scripts/check.sh`, `scripts/dev.sh`, `Dockerfile`, `docker-compose.example.yml`.
- **Development mode:** `scripts/dev.sh` runs the launcher (the web process, which reloads on code changes, and the workers, [ADR-0005](0005-process-model-launcher-web-workers.md)) and the Vite dev server, which forwards `/api` to the backend. `sample-library/` is used as the drives and `.dev-data/` (ignored by git) as app data. The Mac needs uv, node and ffmpeg (from Homebrew).
- **Configuration:** environment variables. Development values are written in `scripts/dev.sh`, not in a `.env` file: agents must not read `.env*`, and development passwords are not secret. Real passwords exist only in the compose file on the Pi.
- **Image:** the `Dockerfile` has several stages. A Node stage builds the UI. The final stage is `python:3.14-slim-trixie` (a fixed version) with the backend installed by uv, ffmpeg from apt, and the built UI. FastAPI serves the UI and the API on one port. Expected size: about 300-400 MB. CI builds the ARM64 image with docker buildx and QEMU, which emulates ARM64 on a normal CI machine, because real ARM CI machines may not be available for a private repository. Building on the Pi is the fallback.
- **Tests:**
  - unit and integration tests with pytest and vitest;
  - e2e tests with Playwright against development mode with the sample library, locally and in CI. Chromium stands in for Brave, WebKit for Safari;
  - a smoke test of the built image in CI: the container starts, the health check answers, one page loads;
  - performance against the vision's success criteria, measured by hand on the reference Pi.

## Alternatives considered

- **E2E tests against the built Docker image:** closest to production, but every run would need a slow, emulated ARM64 build, and failures are harder to investigate. The image smoke test checks the packaging instead.

## Consequences

- One command gives a working app on the Mac, and the e2e tests run against the same setup.
- `scripts/check.sh` and CI must install uv, node, ffmpeg and the Playwright browsers. This is part of the walking skeleton (the first, smallest change that runs end to end), and it changes gate files, which needs the user's request.
- Emulated ARM64 builds with QEMU are slow. The image build may need its own CI job and a longer time limit than the current 20 minutes.
- Chromium and WebKit only stand in for the real browsers. Problems specific to Brave or iOS are found only by checking by hand on real devices.
- The sample library must contain only files that are safe to commit (no personal photos, no GPS data) and must cover the cases listed in the vision.
