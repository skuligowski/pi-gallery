# Proposal: launcher

**Area:** non-core (process start and stop). Nothing it does touches data yet: there are no workers and no queue.

## Why

ADR-0005 says one command, `pi-gallery run`, starts the app everywhere: in the container and on the Mac. Today the image starts uvicorn directly, and there is no development mode script. The indexer workers will need a launcher that starts and watches them. This change builds that launcher with the one process that exists today, the web process, and adds `scripts/dev.sh`.

## What Changes

**Task:** add `pi-gallery run`, which starts the web process and watches it, and use it in the image, in development mode and in the e2e test.

1. **`pi-gallery run`.** Starts the web process (uvicorn with the app) as a child process. Host and port come from `PI_GALLERY_HOST` (default `0.0.0.0`) and `PI_GALLERY_PORT` (default `8000`). `PI_GALLERY_RELOAD=1` makes the web process reload when the backend code changes.
2. **Clean stop.** On `docker stop` or Ctrl+C, the launcher passes the stop signal to the web process, waits for it, and exits with code 0.
3. **The web process dies.** The launcher exits with a non-zero code, so Docker's restart policy restarts the container (ADR-0005).
4. **Logs.** The web process writes to the launcher's output, as today. The launcher adds one line for each start, stop and exit, starting with `launcher:`. In the container, `docker logs` shows all of it.
5. **Uses.** The `Dockerfile` starts `pi-gallery run`. `scripts/dev.sh` starts `pi-gallery run` with reload, next to the Vite dev server. The e2e test starts the backend with `pi-gallery run` too.

**Scope in:** the five points above, their tests, the docs that name the launcher.

**Scope out:**
- Indexer workers, `INDEXER_WORKERS`, restarting workers, time limits, resetting tasks, nice and ionice. They come with the indexer, the first change that has workers.
- The sample library and `.dev-data/` in development mode. They come with the changes that add drives and app data.
- A log format other than plain lines.

### Expected files

| File | Change |
|---|---|
| `backend/launcher/__init__.py`, `backend/launcher/main.py` | new, about 60 lines: `pi-gallery run` |
| `backend/pyproject.toml` | the `pi-gallery` command, the `launcher` package, pyright strict for `launcher` |
| `backend/tests/integration/test_launcher.py` | new: 3 tests |
| `Dockerfile` | copies the `launcher` package and starts `pi-gallery run` |
| `scripts/dev.sh` | new, about 25 lines |
| `frontend/playwright.config.ts` | the backend starts with `pi-gallery run` |
| `docs/architecture.md` | the launcher, development mode and logs as they are now |
| `CLAUDE.md` | the status line names the next change |

`backend/uv.lock` changes only to record the new command. The changes to `CLAUDE.md` and to the e2e start command are requested by the user through this proposal.

### Validation

- `scripts/check.sh full` passes locally and in CI.
- Each of the 3 scenarios has one integration test.
- The CI job `image` still passes: its smoke test now stops the launcher, so it also checks the clean stop in the container.
- Checked by hand once: `scripts/dev.sh`, open the Vite address, see "Backend connected (version 0.1.0)", change a line in `backend/app`, and see the web process reload. Then Ctrl+C stops everything. The result goes into the PR.

### Submit

Branch `change/launcher`, Conventional Commits, one PR.

### Forbidden

- No change in `backend/app/` or `frontend/src/`.
- No change to `scripts/check.sh`, `.github/`, `.claude/` or `docs/adr/`.
- No `.env` file. Development values are written in `scripts/dev.sh` (ADR-0007).

### New dependencies

None. The launcher uses Python's standard library (`subprocess`, `signal`) and the uvicorn that is already installed.

## Capabilities

### New Capabilities

- `launcher`: the `pi-gallery run` command: how it starts the web process, how it stops it, and what it does when the web process dies.

### Modified Capabilities

None. The `container-image` spec stays the same; its smoke test now runs against the launcher.

## Impact

- Backend: a new package `launcher` next to `app`. It does not import `app`; it starts it in a separate process.
- Image: the main process is the launcher instead of uvicorn.
- Development: `scripts/dev.sh` is the one command to start the app on the Mac.
- e2e: the backend starts the same way as in development mode.
