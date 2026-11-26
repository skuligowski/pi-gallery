# Design

## Context

See proposal.md for why. The backend serves the built UI when `PI_GALLERY_UI_DIR` is set (the `ui-serving` spec). There is no launcher yet, no drives and no app data. This design relies on ADR-0007 (the image, its stages, the base image, the smoke test, ARM64 with QEMU) and ADR-0005 (the launcher is the main process, started with the exec form). No new ADR is needed. Two parts of ADR-0007's image come later, with the changes that first use them: ffmpeg and the launcher.

## Goals / Non-Goals

**Goals:** an ARM64 image that serves the app, a compose file that shows Docker whether the app is healthy, and a CI job that proves both on every PR.

**Non-Goals:** the launcher, ffmpeg, volumes, a non-root user, publishing the image, a browser test against the image.

## Decisions

### 1. Three stages: UI, backend, final

1. **`ui` stage** (`node:22-slim`): `npm ci`, then `npm run build`. It runs on the build machine's own platform (`--platform=$BUILDPLATFORM`), because the built UI is plain files that work on any platform. So the slowest step never runs under emulation.
2. **`backend` stage** (`python:3.14-slim-trixie`): the uv binary is copied from `ghcr.io/astral-sh/uv`. First only `pyproject.toml` and `uv.lock` are copied, and `uv sync` installs the dependencies into `/app/.venv`. Then the code is copied and installed into the same `.venv` as a normal package, not as a link to the source. So Docker reuses the installed dependencies when only the code changes, and the app finds its own version (`0.1.0`) as it does today.
3. **Final stage** (`python:3.14-slim-trixie`): copies `/app/.venv`, which holds the backend code too, and the built UI into `/app/ui`. No uv, no Node, no build tools.

The final stage sets `PI_GALLERY_UI_DIR=/app/ui` and starts:

```
CMD ["/app/.venv/bin/uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
```

This is the exec form: uvicorn is the main process (PID 1) and gets the stop signal from `docker stop` directly. The `launcher` change replaces this line with `pi-gallery run`.

Each base image is pinned to a fixed version tag when the Dockerfile is written (ADR-0007: "a fixed version").

Rejected:
- One stage with Node and Python: about 300 MB more, and build tools in the image that runs on the Pi.
- `CMD` in shell form (`CMD uvicorn …`): then a shell is the main process and does not pass the stop signal on. Docker kills the app after 10 seconds.

### 2. Compose file: one service, a health check, a restart policy

```yaml
services:
  pi-gallery:
    image: pi-gallery
    ports: ["8000:8000"]
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"]
      interval: 30s
      start_period: 30s
```

The health check uses Python, which is already in the image, so no `curl` is installed for it. `urlopen` raises on any answer that is not 2xx, which makes the check fail.

`image: pi-gallery` is the name `docker build -t pi-gallery .` gives the image. There is no registry yet.

Rejected: `build: .` in the compose file. The compose file is copied to the Pi on its own, without the repository.

### 3. Smoke test: one shell script, also run by hand

`scripts/image-smoke.sh` expects an image called `pi-gallery`:

1. `docker compose -f docker-compose.example.yml up -d`.
2. Wait until `docker inspect` shows the health status `healthy`, at most 60 seconds (scenario "The container becomes healthy").
3. `curl` `/api/health` and check the version; `curl` `/library/abc123`, check it is `index.html`, read the script path from it, and `curl` that path (scenario "The started image serves the API and the UI").
4. `docker compose stop`, then check the container's exit code is 0 (scenario "Stopping the container").
5. Always `docker compose down` at the end, also when a step failed, and print the container's log on failure.

It is not a gate in `scripts/check.sh`. The gates must run without Docker, because the hooks run them after every edit.

Rejected: Playwright against the container. It needs the browsers in the CI job too, and ADR-0007 asks only that "one page loads". The page's script loading is the part the image can get wrong.

### 4. CI: a second job, ARM64 under QEMU

1. A new job `image` in `.github/workflows/ci.yml`, next to `check`. It has its own time limit of 30 minutes.
2. `docker/setup-qemu-action` and `docker/setup-buildx-action` set up the ARM64 build.
3. `docker buildx build --platform linux/arm64 --load -t pi-gallery .` builds the image and loads it into the local Docker.
4. `scripts/image-smoke.sh` runs it. The ARM64 container runs under QEMU too. That is slow, but the app only has to start once.

The build uses no cache between runs, so the job stays simple. If it turns out too slow, the next step is a real ARM64 CI machine, not a more complex cache.

Rejected:
- Building for the CI machine's own platform (`amd64`): faster, but then CI never sees the image that runs on the Pi.
- Making the job part of `check`: a slow image build would delay the fast gates.

## Risks / Trade-offs

- [The ARM64 build under QEMU takes longer than 30 minutes] → the UI stage runs without emulation, and the backend stage only installs ready-made wheels. If it is still too slow, a real ARM64 CI machine is the next change.
- [A base image tag changes under us] → each tag is pinned to a fixed version.
- [The image is never tried on a real Pi in this change] → the by-hand check runs the ARM64 image on the Mac without emulation. Trying it on the Pi is the first step of installing it.
- [The image runs as root] → it has no drives and no data yet. The drives change decides the user.
