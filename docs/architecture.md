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
- **URL layout:** the API and every file route (thumbnails, preview images, originals, video) live under `/api`, including the health check (`/api/health`). Every other path returns the UI's `index.html`, so UI addresses such as `/library/{dirId}/IMG.jpg` (and later `/album/{token}`) are handled by the UI's router. Development mode proxies the same `/api` prefix.
- **API contract:** code-first. Pydantic models and FastAPI routes generate `openapi.json`, which is committed; TypeScript types for the UI are generated from it with openapi-typescript. `scripts/check.sh` fails if either is out of date. Every type that crosses the API is a named Pydantic model or Enum, so it appears once in the contract and once as a named TypeScript type ([ADR-0002](adr/0002-api-contract-code-first-openapi.md)).
- **Storage:** one SQLite file in app data ([ADR-0003](adr/0003-sqlite-as-only-store.md)).
- **Background work:** an own generic task queue on SQLite, no queue library ([ADR-0004](adr/0004-generic-task-queue-on-sqlite.md)).
- **Media processing:** pyvips (libvips via pyvips-binary) for photos, ffprobe/ffmpeg for videos, output WebP ([ADR-0006](adr/0006-image-and-video-processing.md)).
- **Packaging and tests:** multi-stage Docker image based on python:3.12-slim-bookworm; Playwright for e2e ([ADR-0007](adr/0007-dev-mode-image-and-tests.md)).

## Modules and boundaries

Repository layout ([ADR-0007](adr/0007-dev-mode-image-and-tests.md)):

```
backend/                    uv project
  app/                      web process: FastAPI routes, Pydantic models, access checks, library browsing, serving files and UI
  library/                  drives, directories, safe path resolution, {dirId}
  index/                    the index tables: media files and their metadata
  queue/                    generic task queue on SQLite
  db/                       SQLite connection setup, schema creation, data-format version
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

- **`db`:** opens the SQLite connection (WAL, `busy_timeout`, write transactions with `BEGIN IMMEDIATE`), creates the schema of every module at start-up, stores and checks the data-format version. Depends on SQLite only. Knows no domain tables itself; each module hands it its own schema. It is the bottom of the dependency graph ([ADR-0003](adr/0003-sqlite-as-only-store.md)).
- **`queue`:** runs and tasks tables, enqueue (ignoring a task whose type and key are already waiting or running) / claim / complete / fail / retry / stats, handler registry, exclusive task types, reset on start, failing a dead or timed-out worker's task. Depends on `db` only. Must not know about photos, drives, directories or any other module ([ADR-0004](adr/0004-generic-task-queue-on-sqlite.md)).
- **`library`:** the drives as configured, live directory listings, path normalisation, safe path resolution (see [Safe file access](#safe-file-access)), `{dirId}` calculation and the `dirId -> path` table. Depends on the file system and `db` only. Must not depend on `app`, `index`, `indexer` or `queue`.
- **`index`:** the index tables (media files with their size, modification time, kind, supported/unsupported and metadata such as date taken) and the queries on them. Depends on `db` only.
- **`indexer`:** the handlers registered with the queue: the scan task (walks the drives, fills the `dirId -> path` table, records new/changed/deleted media files in the index, enqueues thumbnail tasks for new or changed media files, removes index entries and thumbnail/preview files of deleted files) and the thumbnail task (reads metadata, writes thumbnail and, for photos, preview image; marks unsupported media files as skipped). Depends on `queue`, `library`, `index`, pyvips and ffmpeg. Must not depend on `app` (HTTP) code.
- **`app`:** the web process. HTTP API and its Pydantic models (the contract), access checks, directory listings read live from the drives and combined with the index, `{dirId}` resolution, serving thumbnails, preview images and (from M3) originals, starting an indexing run and reporting queue stats, serving the built UI. Depends on `library`, `index` and `queue` (enqueue, stats, retry). Must not run indexer work itself (no image processing in the web process).
- **`launcher`:** starts one web process and `INDEXER_WORKERS` worker processes, restarts crashed or timed-out workers after marking their running task failed through the `queue` API, resets running tasks on start, stops everything cleanly on shutdown, exits when the web process dies ([ADR-0005](adr/0005-process-model-launcher-web-workers.md)). Depends on `queue` and on the entry points of `app` and `indexer`. Contains no domain logic.
- **`frontend`:** the UI. Talks to the backend only through the HTTP API, using types generated from `openapi.json`. Must not depend on anything in `backend/`; it can be rewritten from `openapi.json` alone ([ADR-0002](adr/0002-api-contract-code-first-openapi.md)).

Dependency direction is `app`/`indexer` -> `library`, `index` and `queue` -> `db`, never the reverse; `library`, `index` and `queue` don't depend on each other. The reviewer agent checks this on every change that touches `backend/db/`, `backend/library/`, `backend/index/` or `backend/queue/`.

Drive access, path normalisation and `{dirId}` calculation are used by both `app` (browsing) and `indexer` (scan), so they live in `library`; `indexer` never imports from `app`.

## Safe file access

- **Paths never come from requests.** A request names a directory by `{dirId}` and a file by its name; `library` resolves the `{dirId}` through the `dirId -> path` table and accepts the name only if it matches an entry of that directory's live listing. Request strings are never joined into a path.
- **Nothing outside the drives.** Every resolved path is checked with its real path (symlinks followed) to lie inside its drive's root. Symlinks that point outside the drive are treated as if they don't exist: not listed, not scanned, not served.
- **Nothing written to the drives.** The drives are mounted read-only and the app only reads them.

## Access control

The login mechanism itself is decided in M2 ([Not decided yet](#not-decided-yet)), but these rules hold from the first API change, so M2 changes one function instead of every route:

- **Locked by default.** Every route requires an allowed caller, configured once for the whole app, except an explicit list of public routes (login, `/api/health`, the UI's static files). A test walks all registered routes and checks that each one outside that list refuses a request without a session. In M1 the check lets everyone in.
- **One access function for files.** Every route that serves a thumbnail, preview image, original or video calls one function that answers "may this caller see this media file?". In M2 it allows a family member or admin; album links from the roadmap add a third kind of caller that may see only the album's own media files.
- **Files are addressed by media file.** Thumbnails and preview images are served by `{dirId}` + file name + variant, never by their storage hash and never through a static-files mount, so the access function always knows which media file is asked for.
- **Admin actions** (starting an indexing run, retrying failed tasks) check the admin role in the same place.
- **Cookies** are `HttpOnly`, `Secure` and `SameSite`, which also protects admin actions from forged cross-site requests.

## Data and storage

### Volumes

- **Drives:** one Docker volume per drive, each with a fixed id and a display name set at install time through environment variables. The app only reads them. Exact variable names are set by the change that introduces drives.
- **App data:** one separate volume holding everything the app writes: the SQLite database, thumbnails, preview images and the installation secret.

### SQLite

One SQLite file in app data, opened by the `db` module in WAL mode with `busy_timeout` of about 5 s, so the web process and the workers can read concurrently while one of them writes ([ADR-0003](adr/0003-sqlite-as-only-store.md)). It holds:

- **Index** (owned by `index`): what the app knows about media files beyond the directory listing (size and modification time to detect changed files on the next run, kind, supported/unsupported, metadata such as date taken).
- **`dirId -> path` table** (owned by `library`, see below).
- **Queue:** the `runs` and `tasks` tables owned by the `queue` module ([ADR-0004](adr/0004-generic-task-queue-on-sqlite.md)).
- **Data-format version**, so a version that changes the format detects it at start-up and rebuilds (see [Upgrades](#upgrades)).

Rules for using it:

- Slow work (image decoding, encoding, ffmpeg) always happens outside a transaction; transactions are short.
- Write transactions start with `BEGIN IMMEDIATE`, so a writer waits for `busy_timeout` instead of failing at once when it upgrades a read to a write.
- Routes that touch SQLite or the drives are plain (sync) functions, which FastAPI runs in its thread pool, so a slow query or a slow USB disk never blocks other requests.
- The web process writes only when it has something new: subdirectory ids already known (in its in-memory cache) are not written again.

### `{dirId}`

- **Calculated, not random.** `{dirId}` is an HMAC of the drive's fixed id plus the directory's normalised relative path. The HMAC key is the **installation secret**, generated automatically on first start and stored in app data; the admin sets nothing up. Same drive id + same path + same secret gives the same `{dirId}`, so ids survive upgrades and rebuilds of the index.
- **Exact formula** (fixed for good once links are saved): HMAC-SHA256 with the installation secret as key, over the UTF-8 bytes of `<drive id>` + `\0` + `<relative path>`. The relative path uses `/` as separator, has no leading or trailing `/`, and is in Unicode NFC (macOS and Linux may store the same visible name in different forms; NFC makes them the same id). A drive's root directory has the empty path. The id is the first 128 bits of the HMAC, encoded as lowercase base32 without padding (26 characters). The `dirId -> path` table stores the path as it is on disk, so the directory can be opened even when its stored form isn't NFC.
- **Reveals nothing:** without the secret the id cannot be computed or guessed from the path.
- **Moved or renamed directory:** a new path gives a new `{dirId}`; old links stop working, as the vision specifies.
- **`dirId -> path` table.** An HMAC can't be reversed, so the index keeps a persistent table from `{dirId}` to drive id + relative path. Browsing fills it live: listing a directory calculates and stores the ids of its subdirectories, so any link a user could have copied is resolvable even before the indexer has ever run. The scan task fills it for every directory it walks. An in-memory cache in the web process on top of the table is allowed. A rebuild of app data never drops this table, so saved links keep working through upgrades.

### Indexer queue

The indexer's work is a persistent queue in SQLite ([ADR-0004](adr/0004-generic-task-queue-on-sqlite.md)). Starting an indexing run creates a run of kind `indexing` and enqueues one **scan task**.

- **Scan task** (one per run; exclusive type: never two scan tasks at once): walks all drives, only listing directories and reading file sizes and modification times, never opening media files. It fills the `dirId -> path` table, writes the index entry (size, modification time) for each new or changed media file and enqueues a **thumbnail task** for it, and removes index entries, thumbnails and preview images of media files and directories that no longer exist. It commits directory by directory, so its transactions stay short and browsing never waits behind it. An unavailable drive (root directory missing or empty while the index still has files for it) is skipped and nothing is deleted for it.
- **Thumbnail task:** reads the metadata into the index entry and creates the thumbnail and, for photos, the preview image. Unsupported media files (decided by format for photos and by codec via ffprobe for videos) end as **skipped**, not failed.
- **Order:** with one worker, thumbnail tasks start after the scan finishes; the scan is expected to take minutes, not hours. The total number of thumbnail tasks is known from then on.
- **No duplicates:** every task has a key (one fixed key for the scan task, the media file for a thumbnail task); enqueueing a task whose type and key are already waiting or running does nothing.
- **Safe to repeat:** a scan interrupted by a restart starts over; files already in the index with the same size and modification time are skipped, and task keys prevent a second thumbnail task, so a restart costs only the re-listing.
- **Processing:** by default one worker processes one task at a time; `INDEXER_WORKERS` may become 2 after the Pi spike ([ADR-0005](adr/0005-process-model-launcher-web-workers.md), [ADR-0006](adr/0006-image-and-video-processing.md)).
- **Failures:** an exception in a task marks it failed, with the error as the reason.
- **Worker died:** if a worker process dies (e.g. a crash inside libvips or the system killing it for memory), the launcher marks that worker's running task failed with reason "worker stopped while processing this file", then starts a new worker.
- **Hung task:** ffprobe and ffmpeg run with a time limit. Each task type may have a running-time limit (thumbnail tasks: minutes, set in the indexer change; the scan task: none). If a task stays running longer than its type's limit, the launcher kills the worker, marks the task failed with reason "processing took too long", and starts a new worker, as for a worker that died.
- **Restarts:** on every start (reboot, power cut, upgrade), tasks left running are reset to waiting, not failed; done tasks are never redone.
- **Shutdown:** on a normal stop (`docker stop`, Ctrl+C in development mode) the launcher stops all processes and does not apply the worker-died rule; the tasks they were running are reset to waiting on the next start.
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
- They are stored under a hash of the media file's drive id + relative path (never of the file's content, which would mean reading whole videos), with the variant and format in the file name, for example `thumbs/3f/a2/<hash>-thumb.webp`. The first characters of the hash spread them over many subdirectories, so no single directory holds tens of thousands of files. The hash is internal: requests address the media file, not the stored file ([Access control](#access-control)).
- They are only ever produced by the indexer; the web process serves them and never creates them from originals on the fly. They are deleted together with the index entry of their media file.

### Upgrades

- Upgrading is pulling a new image version tag and restarting; no manual steps.
- In the first version all app data except the installation secret is derived: it can be rebuilt from the drives plus the secret. A version that changes the data format (database layout, thumbnail format or size) detects it by the data-format version stored in the database and rebuilds through the queue, in the background, while the gallery stays usable. Switching the thumbnail format works the same way. The `dirId -> path` table is kept across rebuilds.
- The installation secret must never be regenerated while app data exists, because it is what keeps `{dirId}` and therefore saved links stable. If the database exists but the secret is missing, the app refuses to start with a clear error instead of generating a new one.
- Once albums exist (roadmap), they are data that can't be rebuilt. From then on the database needs automatic migrations, with a backup of the database taken before migrating (`VACUUM INTO` or SQLite's backup API; copying the file of a live WAL database is not a safe backup).

## Deployment

See [ADR-0005](adr/0005-process-model-launcher-web-workers.md) and [ADR-0007](adr/0007-dev-mode-image-and-tests.md).

- **One command everywhere:** `pi-gallery run` (the launcher) is the container's entry point (exec form, so it is PID 1 and receives `docker stop`'s signal) and is also what development mode runs on the Mac. It forwards the stop signal to its processes and waits for them to exit.
- **Configuration:** environment variables only (drives, passwords from M2, `INDEXER_WORKERS`, thumbnail format). Development values are written in `scripts/dev.sh`, not in a `.env` file; real passwords live only in the compose file on the Pi.
- **Image:** multi-stage `Dockerfile`. A Node stage builds the UI; the final stage is python:3.12-slim-bookworm (Debian, tag pinned) with the backend installed by uv, ffmpeg from apt and the built UI. Expected size about 300-400 MB. FastAPI serves API and UI on one plain-HTTP port; HTTPS is the reverse proxy's job. Images are published with version tags.
- **ARM64 build:** in CI with docker buildx and QEMU; building on the Pi is the fallback. Whether a native ARM runner can replace QEMU is decided in the walking skeleton.
- **Install:** `docker-compose.example.yml` shows one service with the drive volumes, the app data volume, environment variables and a restart policy. If the web process dies, the launcher exits and Docker's restart policy restarts the container.
- **Resource limits on the Pi:** workers run at low CPU priority (nice) with `VIPS_CONCURRENCY=1` each, so browsing stays responsive during an indexing run. ionice is set too, but only has an effect with the BFQ I/O scheduler, so the real protection for the Pi's other services is a memory and CPU limit on the container (`mem_limit`, `cpus`), shown in `docker-compose.example.yml`.
- **Development mode:** `scripts/dev.sh` runs the launcher (web with auto-reload + workers) and the Vite dev server, which proxies `/api` to the backend. Drives are the `sample-library/`, app data is `.dev-data/` (gitignored). The Mac needs uv, node and ffmpeg (Homebrew).

## Testing strategy

See [ADR-0007](adr/0007-dev-mode-image-and-tests.md).

| Level | Tool | What it covers | Where it runs |
| --- | --- | --- | --- |
| Unit | pytest, vitest | pure logic: `{dirId}` calculation, path normalisation, queue state transitions, UI components and hooks | `check.sh test`, locally and in CI |
| Integration | pytest | API routes against a temporary SQLite and the sample library, queue with real SQLite (claim, no duplicates, reset on start, worker-died and timeout rules, clean shutdown, exclusive types), safe file access (symlinks, names not in the listing), every route locked by default, indexer handlers with pyvips/ffmpeg on sample media files | `check.sh test`, locally and in CI |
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

- **Login mechanism** (sessions, password hashing, login-attempt limiting behind the proxy): M2 login change, own ADR. It plugs into the rules in [Access control](#access-control), which already leave room for album link tokens from the roadmap.
- **Video streaming with HTTP range requests** (seeking): verify Starlette/FastAPI support in the video playback change.
- **UI internals** (router, virtualised grid, data fetching): M1 UI changes.
- **ARM64 build in CI** (QEMU vs native runner): walking skeleton.
- **Frontend lint/format tool and where e2e and the contract check sit in `scripts/check.sh`:** walking skeleton.
- **Health check and logs** (what `/api/health` checks, log format and where logs go): walking skeleton.
- **Metadata reading** (date taken and other EXIF fields for photos, creation time for videos): which library (pyvips's EXIF fields, exifread, ffprobe tags) is chosen in the M1 indexer change, with the dependency approved there.
- **The vision's [open questions](vision.md#open-questions)** (directory sorting, sessions, starting indexing twice, operations) stay with the changes named there.
