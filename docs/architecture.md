# pi-gallery — Architecture

> Drafted by the architect agent in Phase 1.2 (`/opsx:explore`), approved by the user in a PR.
> Decisions live in [`adr/`](adr/); this file describes the resulting shape.

**Status:** proposed in [ADR-0001](adr/0001-backend-stack.md) to [ADR-0007](adr/0007-dev-mode-image-and-tests.md), all `Status: Proposed`. Nothing is built yet; the walking skeleton is the first change that implements this shape.

Terms (drive, library, directory, `{dirId}`, media file, thumbnail, preview image, Viewer, index, indexer, indexing run, queue, task, app data, sample library) have the meaning given in the [vision's glossary](vision.md#glossary). This file additionally uses **run** for a group of tasks in the queue; an indexing run is a run of kind `indexing`.

## Runtime shape

```
  browser (phone, laptop)
      |  HTTPS
      v
  reverse proxy (nginx, Caddy, Traefik; not part of pi-gallery)
      |  plain HTTP, one port, to the web process
      v
+----------------------------------------------------------------------+
| pi-gallery container (one ARM64 image)                               |
|                                                                      |
|        +-----------------------------+                               |
|        | launcher  (pi-gallery run)  |                               |
|        +-----------------------------+                               |
|           | starts, watches, restarts                                |
|           +------------------------+                                 |
|           v                        v                                 |
|   +-------------------+      +-------------------------+             |
|   | web process       |      | indexer worker x N      |             |
|   | FastAPI, uvicorn  |      | default N = 1, nice,    |             |
|   | API + built UI    |      | libvips, ffmpeg         |             |
|   +-------------------+      +-------------------------+             |
|      |           |              |                 |                  |
|      |           | read/write   | read/write      |                  |
|      |           v              v                 |                  |
|      |    +--------------------------------+      |                  |
|      |    | app data volume                |      |                  |
|      |    |   SQLite (WAL): index,         |      |                  |
|      |    |     dirId -> path, queue       |      |                  |
|      |    |   thumbnails, preview images   |      |                  |
|      |    |   installation secret          |      |                  |
|      |    +--------------------------------+      |                  |
|      | read                                       | read             |
+------|--------------------------------------------|------------------+
       v                                            v
  +----------------------------------------------------------+
  | drives (Docker volumes, never written by the app)        |
  +----------------------------------------------------------+
```

The web process and the workers never talk to each other directly. They share only the SQLite database and the thumbnail/preview files in app data ([ADR-0005](adr/0005-process-model-launcher-web-workers.md)). The browser polls the API for queue progress about every 2 s; idle workers poll the queue every 1-2 s.

## Stack

See [ADR-0001](adr/0001-backend-stack.md).

- **Backend:** Python 3.12, FastAPI, served by uvicorn (one process). Tooling: uv (environments, dependencies, running), ruff (lint and format), pyright in strict mode (typecheck), pytest (tests).
- **UI:** React + TypeScript, built with Vite. Tests with vitest. In production the built UI is static files served by FastAPI on the same port as the API.
- **API contract:** code-first. Pydantic models and FastAPI routes generate `openapi.json`, which is committed; TypeScript types for the UI are generated from it with openapi-typescript. `scripts/check.sh` fails if either is out of date ([ADR-0002](adr/0002-api-contract-code-first-openapi.md)).
- **Storage:** one SQLite file in app data ([ADR-0003](adr/0003-sqlite-as-only-store.md)).
- **Background work:** an own generic task queue on SQLite, no queue library ([ADR-0004](adr/0004-generic-task-queue-on-sqlite.md)).
- **Media processing:** pyvips (libvips via pyvips-binary) for photos, ffprobe/ffmpeg for videos, output WebP ([ADR-0006](adr/0006-image-and-video-processing.md)).
- **Packaging and tests:** multi-stage Docker image based on python:3.12-slim; Playwright for e2e ([ADR-0007](adr/0007-dev-mode-image-and-tests.md)).

## Modules and boundaries

Repository layout ([ADR-0007](adr/0007-dev-mode-image-and-tests.md)):

```
backend/                    uv project
  app/                      web process: FastAPI routes, Pydantic models, library browsing, serving files and UI
  library/                  drives, directories, safe path resolution, {dirId}
  queue/                    generic task queue on SQLite
  indexer/                  scan and thumbnail task handlers, photo/video processing
  launcher/                 `pi-gallery run`: starts and supervises web + workers
frontend/                   React + TypeScript (Vite)
openapi.json                generated API contract, committed
sample-library/             drives with sample media files for dev mode and tests
scripts/check.sh            all gates
scripts/dev.sh              development mode
Dockerfile
docker-compose.example.yml
```

One line per module: responsibility; may depend on; must not depend on.

- **`queue`:** runs and tasks tables, enqueue / claim / complete / fail / retry / stats, handler registry, exclusive task types, reset on start, failing a dead worker's task. Depends on SQLite only. Must not know about photos, drives, directories or any other module; it is the bottom of the dependency graph ([ADR-0004](adr/0004-generic-task-queue-on-sqlite.md)).
- **`library`:** the drives as configured, live directory listings, path normalisation, safe path resolution (nothing outside the drives, nothing written to them), `{dirId}` calculation and the `dirId -> path` table. Depends on the file system and SQLite only. Must not depend on `app`, `indexer` or `queue`.
- **`indexer`:** the handlers registered with the queue: the scan task (walks drives, fills the `dirId -> path` table, records new/changed/deleted media files, enqueues thumbnail tasks, removes index entries of deleted files) and the thumbnail task (reads metadata, writes thumbnail and, for photos, preview image; marks unsupported media files as skipped). Depends on `queue`, `library`, the index tables, pyvips and ffmpeg. Must not depend on `app` (HTTP) code.
- **`app`:** the web process. HTTP API and its Pydantic models (the contract), directory listings read live from the drives and combined with the index, `{dirId}` resolution, serving thumbnails, preview images and (from M3) originals, starting an indexing run and reporting queue stats, serving the built UI. Depends on `library`, `queue` (enqueue, stats, retry) and the index tables. Must not run indexer work itself (no image processing in the web process).
- **`launcher`:** starts one web process and `INDEXER_WORKERS` worker processes, restarts crashed workers after marking their running task failed through the `queue` API, resets running tasks on start, exits when the web process dies ([ADR-0005](adr/0005-process-model-launcher-web-workers.md)). Depends on `queue` and on the entry points of `app` and `indexer`. Contains no domain logic.
- **`frontend`:** the UI. Talks to the backend only through the HTTP API, using types generated from `openapi.json`. Must not depend on anything in `backend/`; it can be rewritten from `openapi.json` alone ([ADR-0002](adr/0002-api-contract-code-first-openapi.md)).

Dependency direction is `app`/`indexer` -> `library` and `queue`, never the reverse; `library` and `queue` don't depend on each other. The reviewer agent checks this on every change that touches `backend/library/` or `backend/queue/`.

Drive access, path normalisation and `{dirId}` calculation are used by both `app` (browsing) and `indexer` (scan), so they live in `library`; `indexer` never imports from `app`.

## Data and storage

### Volumes

- **Drives:** one Docker volume per drive, each with a fixed id and a display name set at install time through environment variables. The app only reads them. Exact variable names are set by the change that introduces drives.
- **App data:** one separate volume holding everything the app writes: the SQLite database, thumbnails, preview images and the installation secret.

### SQLite

One SQLite file in app data, opened in WAL mode with `busy_timeout` of about 5 s, so the web process and the workers can read concurrently while one of them writes ([ADR-0003](adr/0003-sqlite-as-only-store.md)). It holds:

- **Index:** what the app knows about media files beyond the directory listing (metadata such as date taken, kind, supported/unsupported, and what is needed to detect changed files on the next run).
- **`dirId -> path` table** (see below).
- **Queue:** the `runs` and `tasks` tables owned by the `queue` module ([ADR-0004](adr/0004-generic-task-queue-on-sqlite.md)).

Slow work (image decoding, encoding, ffmpeg) always happens outside a transaction; transactions are short.

### `{dirId}`

- **Calculated, not random.** `{dirId}` is an HMAC of the drive's fixed id plus the directory's normalised relative path (Unicode-normalised, so the same visible name always gives the same id). The HMAC key is the **installation secret**, generated automatically on first start and stored in app data; the admin sets nothing up. Same drive id + same path + same secret gives the same `{dirId}`, so ids survive upgrades and rebuilds of the index.
- **Reveals nothing:** without the secret the id cannot be computed or guessed from the path.
- **Moved or renamed directory:** a new path gives a new `{dirId}`; old links stop working, as the vision specifies.
- **`dirId -> path` table.** An HMAC can't be reversed, so the index keeps a persistent table from `{dirId}` to drive id + relative path. Browsing fills it live: listing a directory calculates and stores the ids of its subdirectories, so any link a user could have copied is resolvable even before the indexer has ever run. The scan task fills it for every directory it walks. An in-memory cache in the web process on top of the table is allowed.

### Indexer queue

The indexer's work is a persistent queue in SQLite ([ADR-0004](adr/0004-generic-task-queue-on-sqlite.md)). Starting an indexing run creates a run of kind `indexing` and enqueues one **scan task**.

- **Scan task** (exclusive type: never two scan tasks at once; thumbnail tasks run while a scan is still going, so thumbnails appear early): walks the drives for new, changed and deleted directories and media files, fills the `dirId -> path` table, enqueues one **thumbnail task** per new or changed media file, and removes index entries for deleted files. An unavailable drive (directory missing or empty while the index still has files for it) is skipped and nothing is deleted for it.
- **Thumbnail task:** reads the metadata and creates the thumbnail and, for photos, the preview image. Unsupported media files (decided by format for photos and by codec via ffprobe for videos) end as **skipped**, not failed.
- **Processing:** by default one worker processes one task at a time; `INDEXER_WORKERS` may become 2 after the Pi spike ([ADR-0005](adr/0005-process-model-launcher-web-workers.md), [ADR-0006](adr/0006-image-and-video-processing.md)).
- **Failures:** an exception in a task marks it failed, with the error as the reason.
- **Worker died:** if a worker process dies (e.g. a crash inside libvips or the system killing it for memory), the launcher marks that worker's running task failed with reason "worker stopped while processing this file", then starts a new worker.
- **Restarts:** on every start (reboot, power cut, upgrade), tasks left running are reset to waiting, not failed; done tasks are never redone.
- **No automatic retries:** failed tasks stay failed until the admin retries them manually.

The atomic claim, safe because SQLite has a single writer:

```sql
UPDATE tasks
SET status = 'running', owner = :worker
WHERE id = (
  SELECT id FROM tasks
  WHERE status = 'waiting' AND type IN (:types)
  ORDER BY priority DESC, id
  LIMIT 1
)
RETURNING id, type, payload;
```

(Illustrative; the exclusive-type check and exact columns are settled in the queue change.)

### Thumbnails and preview images

- Thumbnails (square, centre-cropped, auto-rotated) and preview images (uncropped, sized for phone screens) are WebP files in sRGB ([ADR-0006](adr/0006-image-and-video-processing.md)). JPEG is the fallback if the Pi spike shows WebP encoding is too slow; the format is one setting.
- They are spread over many subdirectories of app data named by the first characters of a hash (for example `thumbs/3f/a2/<hash>.webp`), so no single directory holds tens of thousands of files.
- They are only ever produced by the indexer; the web process serves them and never creates them from originals on the fly.

### Upgrades

- Upgrading is pulling a new image version tag and restarting; no manual steps.
- In the first version all app data except the installation secret is derived: it can be rebuilt from the drives plus the secret. A version that changes the data format (database layout, thumbnail format or size) may simply rebuild it through the queue, in the background, while the gallery stays usable. Switching the thumbnail format works the same way.
- The installation secret must never be regenerated while app data exists, because it is what keeps `{dirId}` and therefore saved links stable.
- Once albums exist (roadmap), they are data that can't be rebuilt. From then on the database needs automatic migrations, with a backup of the database taken before migrating.

## Deployment

See [ADR-0005](adr/0005-process-model-launcher-web-workers.md) and [ADR-0007](adr/0007-dev-mode-image-and-tests.md).

- **One command everywhere:** `pi-gallery run` (the launcher) is the container's entry point and is also what development mode runs on the Mac.
- **Configuration:** environment variables only (drives, passwords from M2, `INDEXER_WORKERS`, thumbnail format). Development values are written in `scripts/dev.sh`, not in a `.env` file; real passwords live only in the compose file on the Pi.
- **Image:** multi-stage `Dockerfile`. A Node stage builds the UI; the final stage is python:3.12-slim (Debian) with the backend installed by uv, ffmpeg from apt and the built UI. Expected size about 300-400 MB. FastAPI serves API and UI on one plain-HTTP port; HTTPS is the reverse proxy's job. Images are published with version tags.
- **ARM64 build:** in CI with docker buildx and QEMU; building on the Pi is the fallback. Whether a native ARM runner can replace QEMU is decided in the walking skeleton.
- **Install:** `docker-compose.example.yml` shows one service with the drive volumes, the app data volume, environment variables and a restart policy. If the web process dies, the launcher exits and Docker's restart policy restarts the container.
- **Resource limits on the Pi:** workers run at low CPU and I/O priority (nice/ionice) with `VIPS_CONCURRENCY=1` each, so browsing and the Pi's other services stay responsive during an indexing run.
- **Development mode:** `scripts/dev.sh` runs the launcher (web with auto-reload + workers) and the Vite dev server, which proxies `/api` to the backend. Drives are the `sample-library/`, app data is `.dev-data/` (gitignored). The Mac needs uv, node and ffmpeg (Homebrew).

## Testing strategy

See [ADR-0007](adr/0007-dev-mode-image-and-tests.md).

| Level | Tool | What it covers | Where it runs |
| --- | --- | --- | --- |
| Unit | pytest, vitest | pure logic: `{dirId}` calculation, path normalisation, queue state transitions, UI components and hooks | `check.sh test`, locally and in CI |
| Integration | pytest | API routes against a temporary SQLite and the sample library, queue with real SQLite (claim, reset on start, worker-died rule, exclusive types), indexer handlers with pyvips/ffmpeg on sample media files | `check.sh test`, locally and in CI |
| E2E | Playwright (Chromium for Brave, WebKit for Safari) | every user-facing scenario, against development mode with the sample library | locally and in CI |
| Image smoke | CI job | the built image starts, the health check answers, one page loads | CI |
| Performance | manual | the vision's success criteria, measured on the reference Pi | by the user, at milestones |

Gates in `scripts/check.sh` once the walking skeleton wires them (changing `scripts/check.sh` and CI needs the user's request, per CLAUDE.md):

- **lint:** ruff (backend); frontend linter chosen in the walking skeleton.
- **typecheck:** pyright strict (backend), `tsc` (frontend).
- **test:** pytest and vitest; where e2e runs inside the gates is set by the walking skeleton.
- **spec:** `openspec validate --all --strict`.
- **contract:** regenerates `openapi.json` and the TypeScript types and fails if they differ from the committed files ([ADR-0002](adr/0002-api-contract-code-first-openapi.md)); which gate name hosts it is set by the walking skeleton.

Test names follow CLAUDE.md: `<capability>: WHEN … THEN …`.

## Not decided yet

Deliberately left to the change that needs them; each may get its own ADR then.

- **Login mechanism** (sessions, password hashing, login-attempt limiting behind the proxy): M2 login change, own ADR. It must leave room for album link tokens from the roadmap without reworking login.
- **Video streaming with HTTP range requests** (seeking): verify Starlette/FastAPI support in the video playback change.
- **UI internals** (router, virtualised grid, data fetching): M1 UI changes.
- **ARM64 build in CI** (QEMU vs native runner): walking skeleton.
- **Frontend lint/format tool and where e2e and the contract check sit in `scripts/check.sh`:** walking skeleton.
