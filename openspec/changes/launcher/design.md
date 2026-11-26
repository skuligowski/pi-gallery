# Design

## Context

See proposal.md for why. Today the `Dockerfile` starts uvicorn directly, and the e2e test does the same. There are no workers. This design relies on ADR-0005 (one launcher, one web process, N workers; the launcher is the container's main process) and ADR-0007 (`scripts/dev.sh`, configuration in environment variables). No new ADR is needed.

## Goals / Non-Goals

**Goals:** one start command with a clean stop and a clear exit when the web process dies; development mode in one script.

**Non-Goals:** workers and everything about them, the sample library, app data, a structured log format.

## Decisions

### 1. The launcher starts uvicorn as a child process

`backend/launcher/main.py` has `main()`, which the `pi-gallery` command runs. It accepts one subcommand, `run`.

1. It reads `PI_GALLERY_HOST`, `PI_GALLERY_PORT` and `PI_GALLERY_RELOAD` from the environment.
2. It starts the web process with `subprocess.Popen`: `python -m uvicorn app.main:create_app --factory --host … --port …`, using the same Python (`sys.executable`). With reload on, it adds `--reload --reload-dir <the folder of the app package>`.
3. It sets handlers for SIGTERM and SIGINT. A handler remembers that a stop was asked for and sends SIGTERM to the web process.
4. It waits for the web process to end.
5. If a stop was asked for, it exits with 0, whatever code the web process ended with. Otherwise it exits with 1.

The launcher never imports `app`. It starts it by name, so the two stay separate, as the module rules ask (docs/architecture.md, "Modules and boundaries").

Why a child process when there is only one: the workers come next, and ADR-0005 needs the web process and the workers to be separate children of the launcher. Starting the web process the same way now means the workers only add more children.

This also removes a quirk found in `docker-image`: uvicorn sends the stop signal to itself again after shutting down. As PID 1 that signal is ignored; as a child it ends uvicorn with a signal code. The launcher asked for the stop, so it exits with 0 either way.

Rejected:
- Running uvicorn inside the launcher's own process (`uvicorn.run`): then the workers would later need a different design.
- `os.execv` into uvicorn: the launcher would disappear, and nothing would be left to watch the workers later.

### 2. Configuration: three environment variables

| Variable | Default | Used by |
|---|---|---|
| `PI_GALLERY_HOST` | `0.0.0.0` | the container listens on all addresses; `dev.sh` and the e2e test set `127.0.0.1` |
| `PI_GALLERY_PORT` | `8000` | the tests and the e2e test set their own port |
| `PI_GALLERY_RELOAD` | off | `dev.sh` sets `1` |

`PI_GALLERY_UI_DIR` stays as it is: the web process reads it.

### 3. Logs: plain lines on the launcher's output

The web process writes to the same output as the launcher, so nothing is lost or reordered. The launcher writes one line per event to its error output, each starting with `launcher:`: the web process started (with its process id), a stop was asked for, the web process ended (with its code). In the container, `docker logs` shows everything.

Rejected: a JSON log format. Nothing reads the logs yet except a person.

### 4. Development mode: `scripts/dev.sh`

1. Starts `pi-gallery run` from `backend/.venv` with `PI_GALLERY_HOST=127.0.0.1` and `PI_GALLERY_RELOAD=1`, in the background.
2. Starts the Vite dev server in the foreground. Vite already forwards `/api` to `127.0.0.1:8000`.
3. A `trap` stops the launcher when the script ends, so Ctrl+C stops both.

The gates never install anything, and neither does `dev.sh`: it expects `scripts/setup.sh` to have run.

### 5. The image and the e2e test use the launcher

- `Dockerfile`: `CMD ["/app/.venv/bin/pi-gallery", "run"]`. The image's `ENV` sets nothing new: the defaults are what the container needs.
- `frontend/playwright.config.ts`: the backend's command becomes `../backend/.venv/bin/pi-gallery run`, with `PI_GALLERY_HOST=127.0.0.1` and `PI_GALLERY_PORT=18000` in its `env`. So the e2e test starts the backend like `dev.sh` does (ADR-0007: e2e against development mode).

### 6. Tests: the real command in a child process

`backend/tests/integration/test_launcher.py` starts `.venv/bin/pi-gallery run` with `subprocess.Popen` on a free port, and polls `/api/health` with `httpx` until it answers.

- "Stopping the app": send SIGTERM to the launcher, expect exit code 0 and the port closed.
- "The web process dies": find the launcher's child with `pgrep -P <launcher pid>`, send it SIGKILL, expect a non-zero exit code.

Each test kills whatever is left at the end, so a failing test never leaves a server running.

## Risks / Trade-offs

- [The tests start real processes and take a few seconds] → 3 tests, each with a 10-second limit.
- [`pgrep` must exist where the tests run] → it does on macOS and on the Ubuntu CI machine.
- [With reload on, uvicorn has its own reloader process between the launcher and the server] → only in development mode. A stop still reaches the server through the reloader.
