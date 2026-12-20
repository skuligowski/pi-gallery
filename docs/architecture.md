# pi-gallery — Architecture

> Drafted by the architect agent in Phase 1.2 (`/opsx:explore`) and approved by the user in a PR. The decisions are in [`adr/`](adr/); this file describes the shape that results from them.

**Status:** the walking skeleton, UI serving, Docker image and launcher are implemented. The sections below describe the proposed target from [ADR-0008](adr/0008-independent-web-and-indexer.md), for review before implementation. Today `pi-gallery run` still starts the launcher; the independent commands and Indexer do not exist yet. Current behavior remains in `openspec/specs/`.

Terms follow the [vision's glossary](vision.md#glossary), with one proposed clarification: an **indexing run** is a persisted batch of kind `indexing`, not the lifetime of an Indexer process. One process may handle many runs. The new interruption policy requires a later owner-approved update to the vision: interrupted tasks fail and need manual retry; untouched queued tasks continue automatically.

## How it runs

```text
browser --> reverse proxy --> Web service
                                  |
                                  v
                           SQLite + app data
                                  ^
                                  |
                            Indexer service x N

Web and Indexer read original drives through read-only mounts.
Compose runs both services from one ARM64 image; default N = 1.
```

Web serves the API and built UI. Indexer claims queued work and processes one task at a time. Neither application starts, stops or monitors the other; neither requires the other to run. Communication uses SQLite and shared files only. Each process opens its own database connections. The browser polls progress about every 2 s; continuous Indexers sleep between idle checks.

## Stack

See [ADR-0001](adr/0001-backend-stack.md).

- **Backend:** Python 3.14 and FastAPI, run by uvicorn as one process. Tools: uv (environments, dependencies, running), ruff (lint and format), pyright (type checks: strict for the code, standard for tests), pytest (tests).
- **UI:** React and TypeScript, built with Vite and tested with vitest. In production, FastAPI serves the built UI as static files on the same port as the API.
- **UI styles:** CSS Modules written in LESS (`*.module.less`). Vite supports both out of the box; only the `less` compiler is added as a development dependency. Styles belong to one component, so class names never collide. Shared variables (colours, spacing, breakpoints) live in global LESS files that the modules import. No CSS-in-JS.
- **UI component library:** to be chosen in the first UI change (see [Not decided yet](#not-decided-yet)). It must work with CSS Modules and LESS and must not need a CSS-in-JS runtime, so a headless or CSS-based library fits best.
- **URLs:** the API and every route that returns a file (thumbnails, preview images, originals, video) start with `/api`. This includes the health check, `/api/health`. A request for a file of the built UI gets that file. Any other path gets the UI's `index.html`, except a missing file under `/assets/`, which gets 404. The UI's router handles addresses such as `/library/{dirId}/IMG.jpg` (and later `/album/{token}`). In development mode, the Vite dev server forwards the same `/api` paths to the backend.
- **API contract:** code-first. FastAPI generates `openapi.json` from the Python code (Pydantic models and routes), and the file is committed. The UI's TypeScript types are generated from it with openapi-typescript. The `contract` gate in `scripts/check.sh` regenerates both files and fails if that changes either of them. Every type used in the API is a named Pydantic model or Enum, so it appears once in the contract and becomes one named TypeScript type ([ADR-0002](adr/0002-api-contract-code-first-openapi.md)).
- **Storage:** one SQLite file in app data ([ADR-0003](adr/0003-sqlite-as-only-store.md)).
- **Background work:** our own small task queue on SQLite, without a queue library ([ADR-0004](adr/0004-generic-task-queue-on-sqlite.md)).
- **Media processing:** pyvips (the libvips library, installed with pyvips-binary) for photos, ffprobe and ffmpeg for videos. Output is WebP ([ADR-0006](adr/0006-image-and-video-processing.md)).
- **Packaging and tests:** a Docker image built in several stages, based on `python:3.14-slim-trixie`. Playwright for end-to-end (e2e) tests ([ADR-0007](adr/0007-dev-mode-image-and-tests.md)).

## Modules and boundaries

Target layout ([ADR-0008](adr/0008-independent-web-and-indexer.md), updating ADR-0007):

```
backend/                    uv project
  app/                      web process: FastAPI routes, Pydantic models, access checks, browsing, serving files and the UI
  library/                  drives, directories, safe path lookup, {dirId}
  media/                    the index: the `media` table with media files and their metadata
  taskqueue/                general-purpose task queue on SQLite
  db/                       SQLite connection setup, table creation, data-format version
  indexer/                  scan and thumbnail task handlers, photo and video processing
  cli/                      minimal command dispatch for Web and Indexer
frontend/                   React + TypeScript (Vite), an npm project
  package.json              dependencies and scripts (dev, build, test, lint)
  vite.config.ts            build, dev server, forwarding /api to the backend
  tsconfig.json
  index.html                the page that loads the app
  public/                   files served as they are (favicon, web app manifest)
  src/
    main.tsx                entry point: mounts the app
    api/                    TypeScript types generated from openapi.json (committed) and the API client
    pages/                  one component per screen (library, Viewer, indexing progress)
    components/             shared components, each with its own *.module.less
    styles/                 global LESS: variables, reset
    assets/                 images and fonts imported by the code
openapi.json                generated API contract, committed
sample-library/             drives with sample media files for development mode and tests
scripts/check.sh            all gates
scripts/setup.sh            installs the locked dependencies
scripts/contract.sh         regenerates openapi.json and the UI types
scripts/dev.sh              development mode
Dockerfile
docker-compose.example.yml
```

For each module: what it does, what it may use, and what it must not use.

- **`db`:** opens the SQLite connection (WAL mode, `busy_timeout`, write transactions that start with `BEGIN IMMEDIATE`). At start-up it creates the tables of every module, and it stores and checks the data-format version. It uses SQLite only. It has no tables of its own; each module gives it the definitions of its own tables. It is the lowest layer: every module that stores data uses it, and it uses none of them ([ADR-0003](adr/0003-sqlite-as-only-store.md)).
- **`taskqueue`:** the `queue_batches` and `queue_tasks` tables and these operations:
  - add a task (ignored if a task with the same type and key is already waiting or running), claim, complete, fail, retry, statistics;
  - a registry that maps each task type to its handler function;
  - exclusive task types;
  - attempt ownership, lease renewal and expiry-to-failed;
  - selected manual retry of failed tasks in their original batches.

  It uses `db` only. It must not know about photos, drives, directories or any other module ([ADR-0004](adr/0004-generic-task-queue-on-sqlite.md)).
- **`library`:** the configured drives, live directory listings, path normalisation (writing every path the same way), safe path lookup (see [Safe file access](#safe-file-access)), calculating `{dirId}`, and the `directories` table. It uses the file system and `db` only. It must not use `app`, `media`, `indexer` or `taskqueue`.
- **`media`:** the index, stored in the `media` table (one row per media file, with its size, modification time, kind, supported or unsupported, and metadata such as date taken), and the queries on it. It uses `db` only.
- **`indexer`:** the task handlers it registers with the queue:
  - the **scan task** walks the drives, fills the `directories` table, records new, changed and deleted media files in the index, adds thumbnail tasks for new or changed media files, and removes the index entries, thumbnails and preview images of deleted files;
  - the **thumbnail task** reads metadata and writes the thumbnail and, for photos, the preview image. It marks unsupported media files as skipped.

  It uses `taskqueue`, `library`, `media`, pyvips and ffmpeg. It must not use `app` (the HTTP code).
- **`app`:** the web process. The HTTP API and its Pydantic models (the contract), access checks, directory listings read live from the drives and combined with the index, looking up `{dirId}`, serving thumbnails, preview images and (from M3) originals, starting an indexing run, reporting queue progress, and serving the built UI. It uses `library`, `media` and `taskqueue` (add tasks, statistics, retry). It must not do indexer work itself: no image processing in the web process.
- **`cli`:** parses arguments and dispatches to Web or Indexer. It has no supervision loop or business logic. Uvicorn owns Web startup, shutdown and development reload.
- **`indexer/runs.py`:** shared enqueue and selected retry operations for Web and CLI. It imports `taskqueue`, not HTTP or processing implementations. This is the only Indexer module Web may import; package initialization must not load media processing.
- **`frontend`:** the UI. It talks to the backend only through the HTTP API, using the types generated from `openapi.json`. It must not use anything in `backend/`, so it can be rewritten using only `openapi.json` ([ADR-0002](adr/0002-api-contract-code-first-openapi.md)).

Dependencies point one way only:

```
app, indexer  -->  library, media, taskqueue  -->  db
app, cli      -->  indexer/runs             -->  taskqueue
```

Never the other way. `library`, `media` and `taskqueue` don't use each other. The reviewer agent checks this on every change that touches `backend/db/`, `backend/library/`, `backend/media/` or `backend/taskqueue/`.

Drive access, path normalisation and the `{dirId}` calculation are needed both for browsing (`app`) and for the scan (`indexer`). That is why they live in `library`: `indexer` never imports from `app`.

## Safe file access

- **Paths never come from requests.** A request names a directory by its `{dirId}` and a file by its name. `library` looks up the `{dirId}` in the `directories` table and accepts the file name only if that name is in the directory's live listing. Text from a request is never used to build a file path.
- **Nothing outside the drives.** After following symlinks, every path must still be inside its drive's root directory. A symlink that points outside the drive is treated as if it didn't exist: it is not listed, not scanned and not served.
- **Nothing written to the drives.** The drives are mounted read-only, and the app only reads them.

## Access control

How users log in is decided in M2 (see [Not decided yet](#not-decided-yet)). These rules apply from the first API change, so that M2 only has to change one function, not every route:

- **Locked by default.** Every route requires an allowed caller. This is set once for the whole app. The only exceptions are an explicit list of public routes: login, `/api/health` and the UI's static files. A test goes through all routes and checks that every route not on that list refuses a request without a session. In M1 the check lets everyone in.
- **One access function for files.** Every route that returns a thumbnail, preview image, original or video calls the same function, which answers one question: "may this caller see this media file?". In M2 it allows family members and the admin. Album links from the roadmap will add a third kind of caller, who may see only the media files of that album.
- **Files are requested by media file.** A thumbnail or preview image is requested by `{dirId}` + file name + variant (thumbnail or preview). It is never requested by the name it is stored under, and never served as a plain static file. This way, the access function always knows which media file is being asked for.
- **Admin actions** (starting an indexing run, retrying failed tasks) check the admin role in the same place.
- **Cookies** are set with `HttpOnly`, `Secure` and `SameSite`. `SameSite` also stops other websites from triggering admin actions in a logged-in admin's browser.

## Data and storage

### Volumes

- **Drives:** one Docker volume per drive. Each drive has a fixed id and a display name, set at install time through environment variables. The app only reads drives. The exact variable names are decided by the change that adds drives.
- **App data:** one separate volume for everything the app writes: the SQLite database, thumbnails, preview images and the installation secret.

### SQLite

There is one SQLite file in app data. The `db` module opens it in WAL mode with a `busy_timeout` of about 5 s. In WAL mode, the web process and the workers can all read while one of them writes; a writer that has to wait for another writer waits up to the `busy_timeout` ([ADR-0003](adr/0003-sqlite-as-only-store.md)). The file holds:

- **`media` table** (owned by `media`), which is the index: what the app knows about media files beyond the directory listing. That is size and modification time (to find changed files on the next run), kind, supported or unsupported, and metadata such as date taken.
- **`directories` table** (owned by `library`, see below): every known `{dirId}` with its drive id and path.
- **`queue_batches` and `queue_tasks` tables**, owned by the `taskqueue` module ([ADR-0004](adr/0004-generic-task-queue-on-sqlite.md)).
- **Data-format version**, kept in SQLite's built-in `PRAGMA user_version` (a number in the file header, so no table is needed): a new app version that changes the format sees the old version number at start-up and rebuilds the data (see [Upgrades](#upgrades)).

Rules for using the database:

- Share the complete SQLite directory (including WAL/SHM) on a local filesystem suitable for SQLite locking. Every connection enables foreign keys and busy timeout. Use `synchronous=FULL` for committed-work durability; serialize first-use schema and installation-secret initialization.

- Slow work (decoding and encoding images, running ffmpeg) never happens inside a transaction. Transactions are short.
- Write transactions start with `BEGIN IMMEDIATE`. Without it, a transaction that first reads and then writes can fail at once when another process is writing, instead of waiting.
- Routes that use SQLite or the drives are normal (sync) functions, not `async` ones. FastAPI runs them in separate threads, so a slow query or a slow USB drive never holds up other requests.
- The web process writes only when it has something new. Subdirectory ids it already knows (from its in-memory cache) are not written again.

### `{dirId}`

- **Calculated, not random.** `{dirId}` is an HMAC (a keyed hash) of the drive's fixed id and the directory's relative path. The key is the **installation secret**. The app creates it automatically on first start and stores it in app data, so the admin has nothing to set up. The same drive id, path and secret always give the same `{dirId}`, so ids stay the same after upgrades and after the index is rebuilt.
- **Exact formula.** It must never change once people have saved links:
  - HMAC-SHA256, with the installation secret as the key, over the UTF-8 bytes of `<drive id>` + `\0` + `<relative path>`;
  - the relative path uses `/` between directories and has no `/` at the start or end; a drive's root directory has the empty path;
  - the path is in Unicode NFC form. macOS and Linux can store the same visible name as different bytes; NFC makes them give the same id;
  - the id is the first 128 bits of the HMAC, written as lowercase base32 without padding (26 characters).

  The `directories` table stores the path exactly as it is on disk, so the directory can be opened even when its name on disk isn't in NFC form.
- **Reveals nothing.** Without the secret, nobody can calculate or guess the id from the path.
- **Moved or renamed directory:** a new path gives a new `{dirId}`, so old links stop working, as the vision says.
- **`directories` table.** An HMAC can't be turned back into the path, so the database keeps a `directories` table: one row per known directory, with its `{dirId}`, drive id and relative path. Browsing fills it: listing a directory calculates and stores the ids of its subdirectories. So every link a user could have copied works, even before the indexer has ever run. The scan task also fills it for every directory it walks. The web process may cache known directory rows but must query SQLite on a cache miss, since Indexer can add rows independently. Rebuilding app data never deletes this table, so saved links keep working through upgrades.

### Indexer queue

Keep ADR-0004's separate `queue_batches` and `queue_tasks`, with the lifecycle and failure policy from [ADR-0008](adr/0008-independent-web-and-indexer.md):

```text
waiting --> running --> done
                    --> skipped
                    --> failed
failed --selected manual retry--> waiting
```

- **Enqueue:** Web and CLI use the same operation. Concurrent requests atomically return the existing unfinished indexing run rather than creating another. Web remains usable without an Indexer; waiting tasks consume no dedicated process.
- **Scan:** one exclusive scan task walks the configured drives, fills directories and records new or changed media. Recording discovery and enqueueing a thumbnail task happen in the same short transaction. Scan checkpoints verify ownership and renew the lease. Interrupted scans and unavailable drives authorize no deletions; reconciliation begins only after successful traversal and excludes unavailable drives.
- **Thumbnail task:** extracts metadata and generates supported photo thumbnails/previews or video thumbnails. Unsupported formats are skipped. Processing uses bounded subprocesses; no expensive work runs in a database write transaction.
- **Batches and duplicates:** child tasks join the scan's batch. Active tasks are unique by type and key. A batch finishes when no tasks are waiting or running, even if some failed. Scans never implicitly retry unchanged failed media. Retry reopens the original batch; reopening an older run is refused while another run is unfinished.
- **Claim:** a short atomic database operation checks waiting state and exclusivity, assigns the Indexer's unique invocation identity, a fresh attempt ID and lease expiry. No valid active claim is assigned twice.
- **Writes:** every effect checks running state, matching attempt and unexpired ownership in the same transaction. An old execution cannot renew using a newer claim's expiry, enqueue work, change the index or publish results. Expiry removes authority, not the process; obsolete scan reads may overlap a new authorized attempt.
- **Failures:** processing exceptions, deadlines and deliberate interruptions fail with a reason. On shutdown, stop claiming, terminate/reap active processing and mark the owned unfinished task failed. Never reset running tasks to waiting on startup.
- **Lost execution:** during startup and queue polling, Indexers mark expired running claims failed. If none are available, reconciliation waits. Power loss, forced termination and whole-process OOM may be indistinguishable; report execution loss rather than inventing a cause.
- **Retry:** only an explicit selection of failed tasks returns to waiting. Completed and currently running tasks are unaffected. A fresh attempt ID is assigned at the next claim. There are no automatic retries or recovery counters.
- **Progress:** show counts for all five states and all current running tasks. Totals can grow during scanning. With one Indexer the scan finishes before its thumbnail tasks run; multiple instances can process thumbnails during scanning.
- **Limits:** media deadlines are shorter than their leases, including termination/publication allowance. A hung sole Indexer or uninterruptible filesystem operation may need manual intervention. Leases do not guarantee unattended recovery from every hang.

### Thumbnails and preview images

- Thumbnails are square, cut from the centre and turned the right way up. Preview images are not cut and are sized for phone screens. Both are WebP files in the sRGB colour space ([ADR-0006](adr/0006-image-and-video-processing.md)). If the Pi spike shows that WebP encoding is too slow, JPEG is used instead; the format is one setting.
- Each file is stored under a hash of its media file's drive id and relative path, with a unique attempt identifier, variant and format, for example `thumbs/3f/a2/<hash>-<attempt>-thumb.webp`. The hash is of the path, not of the file's content: hashing the content would mean reading every video in full. The first characters of the hash are used as subdirectory names, so no single directory holds tens of thousands of files. The hash is internal: requests name the media file, not the stored file (see [Access control](#access-control)).
- Write temporary files on the destination filesystem, then atomically publish complete immutable outputs and flush them before committing references. Check source revision and ownership; update metadata, output references and task completion in one transaction. A crash before commit can leave unreferenced files for later cleanup; an obsolete attempt never overwrites newer output.
- Only the indexer creates them. The web process serves them and never creates them from the originals while answering a request. They are deleted together with their media file's index entry.

### Upgrades

- Both services use the same image version. Coordinate schema-changing upgrades with both stopped; do not perform rolling incompatible migrations. Serialize schema/version initialization, reject unsupported formats and never recreate established installation identity. Background regeneration preserves directory identities and does not automatically retry failed tasks.

- Upgrading means pulling a new image version and restarting. There are no manual steps.
- In the first version, all app data except the installation secret can be recreated from the drives and the secret. When a new version changes the data format (database layout, thumbnail format or size), it notices this from the data-format version in the database and rebuilds the data through the queue, in the background. The gallery stays usable meanwhile. Switching the thumbnail format works the same way. The `directories` table is kept during a rebuild.
- The installation secret must never be created again while app data exists, because it keeps `{dirId}`, and therefore saved links, the same. If the database exists but the secret is missing, the app does not start and shows a clear error, instead of creating a new secret.
- Once albums exist (roadmap), the database holds data that can't be recreated. From then on it needs automatic migrations, with a backup of the database before each migration. The backup is made with `VACUUM INTO` or SQLite's backup API, because copying the file while the database is in use (WAL mode) can give a broken copy.

## Deployment

See [ADR-0008](adr/0008-independent-web-and-indexer.md). These are target changes; the current image still runs the launcher.

- **Image:** retain one multi-stage Dockerfile, built UI and Python environment. Default entrypoint is `pi-gallery` with command `web`. Add media dependencies when processing needs them. Preserve ARM64 buildx/QEMU and the existing image smoke test.
- **Compose:** independent `web` and `indexer` services share app data and identical read-only drive mounts. Web publishes port 8000 and owns the HTTP health check. Indexer defaults to `indexer run --watch`; no dependency on Web, fixed container name or published port. Use `init: true` and independent restart policies and resource limits.
- **Operations:** `docker compose up -d` starts both; `up -d web` starts Web alone; `stop indexer` leaves Web running; `up -d --scale indexer=2` adds concurrency. With the Indexer service entrypoint ending in `pi-gallery indexer`, use `docker compose run --rm indexer run` for one-off work. Add the service only once a real handler exists.
- **CLI:** `pi-gallery web`, `pi-gallery indexer enqueue`, `pi-gallery indexer run` (drain), `run --once`, `run --watch` and `retry <task-id> ...`. No claimable work is not proof the batch is finished. Watch sleeps when idle; once and watch are mutually exclusive.
- **Development:** independently run `uv run pi-gallery web` and Indexer commands from `backend/`, and `npm run dev` from `frontend/`. Keep Web reload through Uvicorn, with Vite forwarding `/api`. Prefer simple scripts or VS Code tasks. Frontend development requires no Indexer.
- **Configuration:** retain `PI_GALLERY_HOST`, `PI_GALLERY_PORT`, `PI_GALLERY_RELOAD` and `PI_GALLERY_UI_DIR`. Add shared drive/app-data settings with their features. No `INDEXER_WORKERS`; deployment controls instance count. Keep `VIPS_CONCURRENCY=1`, measure service limits and consider low CPU/I/O priority where supported.
- **Logs and shutdown:** plain stdout/stderr with task and attempt identity for Indexer events. Stop claiming on termination; cancel processing and record interrupted failure before exiting. Keep cancellation shorter than the Compose grace period. Forced kills leave claims to expire. Validate direct Uvicorn's graceful signal exit status when replacing launcher-specific exit-code tests.

## Testing strategy

See [ADR-0007](adr/0007-dev-mode-image-and-tests.md).

| Level | Tool | What it covers | Where it runs |
| --- | --- | --- | --- |
| Unit | pytest, vitest | logic without files or a database: `{dirId}` calculation, path normalisation, queue status changes, UI components and hooks | `check.sh test`, locally and in CI |
| Integration | pytest | API routes with a temporary SQLite database and the sample library; the queue with real SQLite (claiming, no duplicates, expiry-to-failed, selected retry, obsolete attempts, processing deadlines, interrupted shutdown, exclusive types); safe file access (symlinks, names not in the listing); every route locked by default; indexer handlers with pyvips and ffmpeg on sample media files | `check.sh test`, locally and in CI |
| End-to-end (e2e) | Playwright (Chromium in place of Brave, WebKit in place of Safari) | every user-facing scenario, against development mode with the sample library | locally and in CI |
| Image smoke test | CI job | the built image starts, the health check answers, one page loads | CI |
| Performance | by hand | the vision's success criteria, measured on the reference Pi | by the user, at milestones |

Gates in `scripts/check.sh` (changing `scripts/check.sh` and CI needs the user's request, as CLAUDE.md says). `scripts/setup.sh` installs the dependencies once; the gates never install anything.

- **lint:** ruff for the backend, Biome for the frontend.
- **typecheck:** pyright for the backend (strict for the code, standard for tests), `tsc` for the frontend.
- **test:** pytest and vitest.
- **contract:** regenerates `openapi.json` and the TypeScript types, and fails if that changes either file, which means it was out of date ([ADR-0002](adr/0002-api-contract-code-first-openapi.md)). `scripts/contract.sh` regenerates both; commit the result.
- **spec:** `openspec validate --all --strict`.
- **e2e:** Playwright in Chromium and WebKit. It starts two servers, so it is not part of `all`.
- **fast** is lint and typecheck (after every edit). **all** is every gate except e2e (the stop hook). **full** is all plus e2e, and CI runs the same gates.

Test names follow CLAUDE.md: `<capability>: WHEN … THEN …`.

## Not decided yet

These are left on purpose to the change that needs them. Each may get its own ADR then.

- **How login works** (sessions, password hashing, limiting login attempts behind the proxy): the M2 login change, with its own ADR. It must follow the rules in [Access control](#access-control), which already leave room for the album links from the roadmap.
- **Video seeking** (HTTP range requests): check that Starlette/FastAPI supports it, in the video playback change.
- **UI internals** (router, a grid that only renders what is on screen, data fetching): the M1 UI changes.
- **UI component library:** the first UI change, with the dependency approved there. It must not need CSS-in-JS (see [Stack](#stack)). Candidates are Mantine (v7 and later use plain CSS), React Aria Components and Radix Primitives (both headless: behaviour and accessibility only, styled by our own CSS Modules). It is judged by its bundle size on phones and by its touch and keyboard support.
- **Reading metadata** (date taken and other EXIF fields for photos, creation time for videos): the M1 indexer change chooses the library (pyvips's EXIF fields, exifread or ffprobe tags), and the dependency is approved there.
- **The vision's [open questions](vision.md#open-questions)** about directory sorting and sessions stay with their feature changes. Concurrent indexing starts are resolved below.
- **Starting indexing twice:** atomically return the existing unfinished indexing run. Selected retries must not reopen an older batch while another run is unfinished (ADR-0008). The API and CLI response details belong to the indexing change.
