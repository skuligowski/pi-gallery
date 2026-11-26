# Proposal: docker-image

**Area:** non-core (packaging). No part of it protects data yet: the image has no drives and no app data.

## Why

The app runs only on a Mac today. The vision asks for one ARM64 Docker image that is installed on the Pi with docker-compose (ADR-0007). This change builds that image, with what exists now: the API and the built UI on one port.

## What Changes

**Task:** add a Docker image that builds the UI and runs the backend with it, a compose file to install it, and a CI job that builds the ARM64 image and checks that it works.

1. **`Dockerfile`, in stages.** A Node stage builds the UI. The final stage is `python:3.14-slim-trixie` with the backend installed by uv and the built UI. It starts uvicorn and sets `PI_GALLERY_UI_DIR`, so the backend serves the UI (the `ui-serving` spec).
2. **`docker-compose.example.yml`.** One service: the port, a restart policy, and a health check that asks `/api/health`.
3. **`scripts/image-smoke.sh`.** Starts the image with the compose file, waits until it is healthy, asks for the health check, one page of the UI and its script, then stops it and checks that it stopped cleanly.
4. **CI job `image`.** Builds the image for ARM64 (docker buildx with QEMU, which emulates ARM64 on a normal CI machine) and runs the smoke script on it.

**Scope in:** the four points above, `.dockerignore`, and the "Deployment" section of `docs/architecture.md`.

**Scope out:**
- The launcher. Until the `launcher` change, the image starts uvicorn directly. That change replaces it with `pi-gallery run` (ADR-0005).
- ffmpeg, drives and the app data volume. They come with the changes that first use them.
- Running as a non-root user. It is decided with the drives change, because it depends on the file permissions of the drive volumes.
- Publishing the image to a registry. Until then the image is built on the Pi or on the Mac (`docker build`). This is the fallback that ADR-0007 already names.
- A browser test against the image. The smoke script checks the page with HTTP requests (ADR-0007, "Image smoke test").

### Expected files

| File | Change |
|---|---|
| `Dockerfile` | new, about 35 lines |
| `.dockerignore` | new, about 15 lines |
| `docker-compose.example.yml` | new, about 20 lines |
| `scripts/image-smoke.sh` | new, about 45 lines |
| `.github/workflows/ci.yml` | a second job, `image`, about 25 lines |
| `docs/architecture.md` | "Deployment": what the image holds today, the port, how to build it |

The change to `.github/workflows/ci.yml` is requested by the user through this proposal. `scripts/check.sh` does not change: the gates stay without Docker, so the hooks keep working on a machine without it.

### Validation

- `scripts/check.sh full` passes locally and in CI.
- The CI job `image` passes on the PR. It is the test for all 3 scenarios.
- Checked by hand once on the Mac (Apple silicon, so the image is ARM64 without emulation): `docker build -t pi-gallery .`, then `scripts/image-smoke.sh`, then open `http://localhost:8000/library/x` and see "Backend connected (version 0.1.0)". The result goes into the PR.

### Submit

Branch `change/docker-image`, Conventional Commits, one PR.

### Forbidden

- No change in `backend/` or `frontend/`.
- No change to `scripts/check.sh`, `.claude/` or `docs/adr/`.
- No `.env` file, and no secret in the image, the compose file or CI. `.dockerignore` keeps `.env*` and `secrets/` out of the build.
- No registry push, no CI secrets.

### New dependencies

None in the app. New in CI only, both needed to build an ARM64 image on a normal CI machine:
- `docker/setup-qemu-action`: installs QEMU, which emulates ARM64.
- `docker/setup-buildx-action`: installs docker buildx, which builds for another platform.

Base images, each pinned to a fixed version: `python:3.14-slim-trixie` (ADR-0007), `node:22-slim` (matches `frontend/.nvmrc`), and `ghcr.io/astral-sh/uv` (copies the uv binary into the build stage).

## Capabilities

### New Capabilities

- `container-image`: the Docker image and the compose file: what the image serves, how it reports its health, and how it stops.

### Modified Capabilities

None.

## Impact

- New files at the repository root and in `scripts/`. One more CI job, which runs next to the existing `check` job.
- CI time: the ARM64 build under QEMU is slow. The job gets its own time limit of 30 minutes. If it is much slower than that, the fallback is a real ARM64 CI machine (design.md, decision 4).
- Next change: `launcher` replaces the uvicorn start command in the `Dockerfile` with `pi-gallery run`.
