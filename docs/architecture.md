# pi-gallery — Architecture

> Drafted by the architect agent in Phase 1.2 (`/opsx:explore`) and approved by the user in a PR. The decisions are in [`adr/`](adr/); this file describes the shape that results from them.

**Status:** accepted in [ADR-0001](adr/0001-backend-stack.md) to [ADR-0007](adr/0007-dev-mode-image-and-tests.md). The **walking skeleton** is built: an empty backend and UI, the health check, the access check, the API contract, the gates and CI. The UI is served by the backend, the Docker image is built, and the launcher starts the web process. The indexer workers follow with the indexer change.

Terms such as drive, library, directory, `{dirId}`, media file, thumbnail, preview image, Viewer, index, indexer, indexing run, queue, task, app data and sample library mean what the [vision's glossary](vision.md#glossary) says. This file also uses **batch** for a group of tasks in the queue. An indexing run is a batch of kind `indexing`.

## How it runs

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
|        | launcher, taskqueue, db     |                               |
|        +-----------------------------+                               |
|           | starts, watches, restarts                                |
|           +------------------------+                                 |
|           v                        v                                 |
|   +-------------------+      +-------------------------+             |
|   | web process       |      | indexer worker x N      |             |
|   | FastAPI, uvicorn  |      | default N = 1, nice,    |             |
|   | API + built UI    |      | libvips, ffmpeg         |             |
|   | app, library,     |      | indexer, library,       |             |
|   | media, taskqueue, |      | media, taskqueue, db    |             |
|   | db                |      |                         |             |
|   +-------------------+      +-------------------------+             |
|      |           |              |                 |                  |
|      |           | read/write   | read/write      |                  |
|      |           v              v                 |                  |
|      |    +--------------------------------+      |                  |
|      |    | app data volume                |      |                  |
|      |    |   SQLite (WAL): media,         |      |                  |
|      |    |     directories, queue         |      |                  |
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

The last lines of each process box name the backend modules that run in it (see [Modules and boundaries](#modules-and-boundaries)). Every process opens its own SQLite connection through `db`.

The web process and the workers never talk to each other directly. They share only the SQLite database and the thumbnail and preview files in app data ([ADR-0005](adr/0005-process-model-launcher-web-workers.md)). The browser asks the API for queue progress about every 2 s. Workers with nothing to do check the queue for new tasks every 1-2 s.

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

Repository layout ([ADR-0007](adr/0007-dev-mode-image-and-tests.md)):

```
backend/                    uv project
  app/                      web process: FastAPI routes, Pydantic models, access checks, browsing, serving files and the UI
  library/                  drives, directories, safe path lookup, {dirId}
  media/                    the index: the `media` table with media files and their metadata
  taskqueue/                general-purpose task queue on SQLite
  db/                       SQLite connection setup, table creation, data-format version
  indexer/                  scan and thumbnail task handlers, photo and video processing
  launcher/                 `pi-gallery run`: starts and watches the web process and the workers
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
  - resetting tasks on start;
  - failing the task of a worker that died or took too long.

  It uses `db` only. It must not know about photos, drives, directories or any other module ([ADR-0004](adr/0004-generic-task-queue-on-sqlite.md)).
- **`library`:** the configured drives, live directory listings, path normalisation (writing every path the same way), safe path lookup (see [Safe file access](#safe-file-access)), calculating `{dirId}`, and the `directories` table. It uses the file system and `db` only. It must not use `app`, `media`, `indexer` or `taskqueue`.
- **`media`:** the index, stored in the `media` table (one row per media file, with its size, modification time, kind, supported or unsupported, and metadata such as date taken), and the queries on it. It uses `db` only.
- **`indexer`:** the task handlers it registers with the queue:
  - the **scan task** walks the drives, fills the `directories` table, records new, changed and deleted media files in the index, adds thumbnail tasks for new or changed media files, and removes the index entries, thumbnails and preview images of deleted files;
  - the **thumbnail task** reads metadata and writes the thumbnail and, for photos, the preview image. It marks unsupported media files as skipped.

  It uses `taskqueue`, `library`, `media`, pyvips and ffmpeg. It must not use `app` (the HTTP code).
- **`app`:** the web process. The HTTP API and its Pydantic models (the contract), access checks, directory listings read live from the drives and combined with the index, looking up `{dirId}`, serving thumbnails, preview images and (from M3) originals, starting an indexing run, reporting queue progress, and serving the built UI. It uses `library`, `media` and `taskqueue` (add tasks, statistics, retry). It must not do indexer work itself: no image processing in the web process.
- **`launcher`:** today it starts the web process (uvicorn with the app) as a child process, passes a stop signal on to it and exits with code 0, and exits with a non-zero code when the web process dies. The rest of this entry is the target design: the workers are added by the indexer change. It will start one web process and `INDEXER_WORKERS` worker processes. When a worker crashes or takes too long, it marks the worker's running task failed (through the `taskqueue` module) and starts a new worker. It resets running tasks on start, stops everything cleanly on shutdown, and exits when the web process dies ([ADR-0005](adr/0005-process-model-launcher-web-workers.md)). It uses `taskqueue` and the start functions of `app` and `indexer`. It contains no gallery logic.
- **`frontend`:** the UI. It talks to the backend only through the HTTP API, using the types generated from `openapi.json`. It must not use anything in `backend/`, so it can be rewritten using only `openapi.json` ([ADR-0002](adr/0002-api-contract-code-first-openapi.md)).

Dependencies point one way only:

```
app, indexer  -->  library, media, taskqueue  -->  db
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
- **`directories` table.** An HMAC can't be turned back into the path, so the database keeps a `directories` table: one row per known directory, with its `{dirId}`, drive id and relative path. Browsing fills it: listing a directory calculates and stores the ids of its subdirectories. So every link a user could have copied works, even before the indexer has ever run. The scan task also fills it for every directory it walks. The web process may keep a copy of the table in memory. Rebuilding app data never deletes this table, so saved links keep working through upgrades.

### Indexer queue

The indexer's work is a queue stored in SQLite, so it survives restarts ([ADR-0004](adr/0004-generic-task-queue-on-sqlite.md)). Starting an indexing run creates a batch of kind `indexing` and adds one **scan task** to the queue.

- **Scan task.** There is one per indexing run. It is an exclusive type, so two scan tasks never run at the same time.
  - It walks all drives. It only lists directories and reads file sizes and modification times; it never opens media files.
  - It fills the `directories` table.
  - For each new or changed media file, it writes the index entry (size, modification time) and adds a **thumbnail task**.
  - It removes the index entries, thumbnails and preview images of media files and directories that no longer exist.
  - It commits after each directory, so its transactions stay short and browsing never has to wait for it.
  - If a drive is unavailable (its root directory is missing or empty, while the index still has files for it), the scan skips it and deletes nothing for it.
- **Thumbnail task:** reads the metadata into the index entry and creates the thumbnail and, for photos, the preview image. Unsupported media files end as **skipped**, not failed. Photos are judged by their format, videos by their codec (found with ffprobe).
- **One batch per run:** the thumbnail tasks the scan adds join the scan's batch, so the progress view shows the whole indexing run, not only the scan. The scan task can be done while the run is still going: the run is finished when none of its tasks is waiting or running ([ADR-0004](adr/0004-generic-task-queue-on-sqlite.md)).
- **Order:** with one worker, thumbnail tasks start after the scan has finished. The scan should take minutes, not hours. From then on, the total number of thumbnail tasks is known.
- **No duplicates:** every task has a key. The scan task always has the same key; a thumbnail task's key is its media file. Adding a task does nothing if a task with the same type and key is already waiting or running.
- **Safe to repeat:** if a restart interrupts the scan, it starts again from the beginning. It skips files that are already in the index with the same size and modification time, and the task keys stop it from adding a second thumbnail task for the same file. So a restart only costs listing the directories again.
- **Processing:** by default one worker handles one task at a time. `INDEXER_WORKERS` may be raised to 2 after the Pi spike, a short performance test on the Pi ([ADR-0005](adr/0005-process-model-launcher-web-workers.md), [ADR-0006](adr/0006-image-and-video-processing.md)).
- **Failures:** if a task raises an error, it is marked failed, with the error as the reason.
- **Worker died:** if a worker process dies (for example, a crash inside libvips, or the system stopping it because memory ran out), the launcher marks that worker's running task failed with the reason "worker stopped while processing this file". Then it starts a new worker.
- **Task takes too long:** ffprobe and ffmpeg are always run with a time limit. On top of that, each task type can have a time limit: thumbnail tasks get a limit of some minutes (the exact value is set in the indexer change); the scan task has none. If a task runs longer than its limit, the launcher stops the worker, marks the task failed with the reason "processing took too long" and starts a new worker, the same as when a worker dies.
- **Restarts:** on every start (reboot, power cut, upgrade), tasks that were still running are set back to waiting, not failed. Tasks that are done are never done again.
- **Shutdown:** on a normal stop (`docker stop`, or Ctrl+C in development mode), the launcher stops all processes and does not treat them as dead workers. Their running tasks are set back to waiting on the next start.
- **No automatic retries:** failed tasks stay failed until the admin retries them.

How a worker claims its next task. It is a single SQL statement, and SQLite runs only one write at a time, so two workers can never claim the same task:

```sql
UPDATE queue_tasks
SET status = 'running', owner = :worker
WHERE id = (
  SELECT id FROM queue_tasks
  WHERE status = 'waiting' AND type IN (:types)
  ORDER BY priority DESC, id
  LIMIT 1
)
RETURNING id, type, payload;
```

(Example only. The check for exclusive types and the exact columns are decided in the queue change.)

### Thumbnails and preview images

- Thumbnails are square, cut from the centre and turned the right way up. Preview images are not cut and are sized for phone screens. Both are WebP files in the sRGB colour space ([ADR-0006](adr/0006-image-and-video-processing.md)). If the Pi spike shows that WebP encoding is too slow, JPEG is used instead; the format is one setting.
- Each file is stored under a hash of its media file's drive id and relative path, with the variant and format in the file name, for example `thumbs/3f/a2/<hash>-thumb.webp`. The hash is of the path, not of the file's content: hashing the content would mean reading every video in full. The first characters of the hash are used as subdirectory names, so no single directory holds tens of thousands of files. The hash is internal: requests name the media file, not the stored file (see [Access control](#access-control)).
- Only the indexer creates them. The web process serves them and never creates them from the originals while answering a request. They are deleted together with their media file's index entry.

### Upgrades

- Upgrading means pulling a new image version and restarting. There are no manual steps.
- In the first version, all app data except the installation secret can be recreated from the drives and the secret. When a new version changes the data format (database layout, thumbnail format or size), it notices this from the data-format version in the database and rebuilds the data through the queue, in the background. The gallery stays usable meanwhile. Switching the thumbnail format works the same way. The `directories` table is kept during a rebuild.
- The installation secret must never be created again while app data exists, because it keeps `{dirId}`, and therefore saved links, the same. If the database exists but the secret is missing, the app does not start and shows a clear error, instead of creating a new secret.
- Once albums exist (roadmap), the database holds data that can't be recreated. From then on it needs automatic migrations, with a backup of the database before each migration. The backup is made with `VACUUM INTO` or SQLite's backup API, because copying the file while the database is in use (WAL mode) can give a broken copy.

## Deployment

See [ADR-0005](adr/0005-process-model-launcher-web-workers.md) and [ADR-0007](adr/0007-dev-mode-image-and-tests.md).

- **One command everywhere:** `pi-gallery run` (the launcher) is what the container starts. It is also what development mode and the e2e test run. In the container it runs as the main process (PID 1, using the exec form in the Dockerfile), so it receives the stop signal from `docker stop`. It passes the signal on to its processes and waits for them to finish.
- **Configuration:** environment variables only. The launcher reads `PI_GALLERY_HOST` (default `0.0.0.0`), `PI_GALLERY_PORT` (default `8000`) and `PI_GALLERY_RELOAD` (`1` makes the web process reload on code changes). Later come drives, passwords from M2, `INDEXER_WORKERS` and the thumbnail format. Development values are written in `scripts/dev.sh`, not in a `.env` file. Real passwords exist only in the compose file on the Pi.
- **Logs:** plain lines, no log format. The web process writes to the launcher's output, and the launcher adds one line for each event (start, stop asked for, web process ended), starting with `launcher:`. In the container, `docker logs` shows all of it.
- **Image:** the `Dockerfile` has several stages. A Node stage builds the UI. The final stage is `python:3.14-slim-trixie` (a fixed Debian version) with the backend installed by uv, ffmpeg from apt, and the built UI. Expected size: about 300-400 MB. FastAPI serves the API and the UI on one plain-HTTP port, 8000; HTTPS is handled by the reverse proxy. Today the image holds the backend and the built UI (about 160 MB), and starts `pi-gallery run`; ffmpeg is added by the change that first uses it. The image is built with `docker build -t pi-gallery .`; publishing it with version tags comes later.
- **ARM64 build:** the CI job `image` builds the ARM64 image with docker buildx and QEMU (which emulates ARM64 on a normal CI machine), then runs `scripts/image-smoke.sh` on it. The UI is built without emulation, because its output works on any platform. Building on the Pi is the fallback. If the job gets too slow, a real ARM CI machine replaces QEMU.
- **Install:** `docker-compose.example.yml` shows one service with the port, a restart policy and a health check that asks `/api/health`, so `docker compose ps` shows whether the app answers. The drive volumes, the app data volume and the environment variables are added by the changes that need them. If the web process dies, the launcher exits and Docker's restart policy restarts the container.
- **Resource limits on the Pi:** workers run with low CPU priority (nice) and with `VIPS_CONCURRENCY=1` each, so browsing stays fast during an indexing run. ionice (low disk priority) is set too, but it only works with the BFQ disk scheduler. So the real protection for the Pi's other services is a memory and CPU limit on the container (`mem_limit`, `cpus`), added to `docker-compose.example.yml` with the workers.
- **Development mode:** `scripts/dev.sh` runs the launcher with reload (`PI_GALLERY_RELOAD=1`, so the web process restarts on code changes) and the Vite dev server, which forwards `/api` to the backend. Ctrl+C stops both. The e2e test starts the backend with `pi-gallery run` too. The workers will run under the launcher once the indexer change adds them. The drives will be `sample-library/` and app data `.dev-data/` (ignored by git) once the changes that add drives and app data exist. The Mac needs uv and node, and ffmpeg (from Homebrew) once the indexer needs it.

## Testing strategy

See [ADR-0007](adr/0007-dev-mode-image-and-tests.md).

| Level | Tool | What it covers | Where it runs |
| --- | --- | --- | --- |
| Unit | pytest, vitest | logic without files or a database: `{dirId}` calculation, path normalisation, queue status changes, UI components and hooks | `check.sh test`, locally and in CI |
| Integration | pytest | API routes with a temporary SQLite database and the sample library; the queue with real SQLite (claiming, no duplicates, reset on start, dead and slow workers, clean shutdown, exclusive types); safe file access (symlinks, names not in the listing); every route locked by default; indexer handlers with pyvips and ffmpeg on sample media files | `check.sh test`, locally and in CI |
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
- **The vision's [open questions](vision.md#open-questions)** (directory sorting, sessions, starting indexing twice, operations) stay with the changes named there.
- **Starting indexing twice** (indexer change): if a second run may start while one is unfinished, a thumbnail task still waiting from the first run stays in the first run's batch, and the second run's progress doesn't count it ([ADR-0004](adr/0004-generic-task-queue-on-sqlite.md)). Refusing a second run while one is unfinished, and showing the current run instead, avoids this. That is the suggested answer.
