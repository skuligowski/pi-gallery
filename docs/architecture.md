# pi-gallery architecture

A small family photo gallery for a Raspberry Pi. The [vision](vision.md) describes the product; [features](features.md) lists implemented behavior and links to proposals for new work.

**Built today:** Web skeleton, access-check hook, health endpoint, UI serving, Docker image, Web startup command, SQLite storage, browsing with a full-screen viewer, the task queue and an Indexer that scans the drives for media files, makes their thumbnails and previews and saves their details. The start page has a button that requests indexing and shows its progress. **Target described below:** independent Web and Indexer, with SQLite and media indexing. Web runs directly; [ADR-0002](adr/0002-web-and-indexer.md) is the decision draft for review.

## How it runs

```text
Browser --> reverse proxy --> Web
                               |
                               v
                        SQLite + app data
                               ^
                               |
                           Indexer x N
```

Web serves the React UI, API and media files. It queues indexing runs, reports progress and lets the admin retry selected failures. It does no expensive media processing.

Indexer scans drives, reads metadata and creates thumbnails/previews. Each instance handles one task at a time. Neither application needs the other running. They communicate only through SQLite and shared files.

One Docker image contains both applications. Compose starts separate services, with one Indexer by default. Both read original drives through read-only mounts. All writes go into a separate app-data directory.

## Modules and boundaries

| Module | Responsibility |
| --- | --- |
| `app` | HTTP routes, access checks, serving UI and media |
| `main.py` | Parse commands and dispatch; no supervisor or business logic |
| `indexer` | Queue execution, scanning and media processing |
| `indexer/runs.py` | Shared enqueue/retry operations used by Web and CLI; no processing imports |
| `library` | Drives, safe file lookup, directory IDs and the directory table |
| `media` | Indexed file information and metadata |
| `taskqueue` | Task table, claiming, states, ownership and progress |
| `db` | Connections, initialization and format version |
| `frontend` | React UI using the generated HTTP API types |

`app` and `indexer` use `library`, `media` and `taskqueue`; those three use `db` and not each other. Indexer never imports HTTP code. Web may import `indexer/runs.py`, but never processing code. Package initialization must preserve that separation.

Stack: Python 3.14, FastAPI/Uvicorn, React/TypeScript/Vite, React Router in "data" mode, CSS Modules in LESS. See [ADR-0001](adr/0001-stack.md). Generate API types from Python and commit them ([ADR-0003](adr/0003-api-contract.md)). API field and path parameter names use camelCase, such as `directoryId`; Python code keeps snake_case. All API models extend `ApiModel` in `app`, which converts the names.

## Safe file access

Originals are never modified. `library` resolves a directory ID and accepts only file names present in its live listing. After following symlinks, every path must remain inside its configured drive. Symbolic links on a drive are not listed, scanned or served.

API and media routes start with `/api`. UI routes fall back to `index.html`; missing `/assets/` files get 404, and unknown API routes get JSON 404. Vite forwards `/api` during development.

## Access control

One app-wide access check covers routes by default. Health and UI files are public; login will be public when added. M1 allows all callers and stays on the home network. M2 adds family/admin login before internet exposure.

Every media response checks whether the caller may see that media file. Requests identify the source file by directory ID, file name and variant, never by an internal generated filename. This must also work for future album links restricted to selected files.

Starting runs and retrying tasks require admin access from M2. Web and CLI share the operation, but Web checks authorization first; the local CLI requires trusted filesystem access. Sessions use `HttpOnly`, `Secure` and `SameSite` cookies. Login protection and session lifetime belong to the login change.

## Data and storage

Use one local SQLite database, with separate tables for settings, directories, media and tasks. `settings` holds one plain value per key; the installation secret is its first, read-only key. Share the whole database directory, including WAL/SHM files. Keep connections separate, enable foreign keys and use short writes. Database settings and initialization rules are in [ADR-0004](adr/0004-sqlite.md).

Browsing reads the drives live and combines the listing with indexed metadata. It works before indexing; new media uses a placeholder. An unavailable drive is shown as unavailable, not empty. Skip it during indexing and delete none of its records or generated files.

### Directory IDs

Drive IDs are fixed installation settings; display names may change. Directory URLs use stable opaque IDs. Preserve this exact format once links exist:

- HMAC-SHA256 with the installation secret, over UTF-8 bytes of `<drive id>` + `\0` + `<relative path>`.
- Relative paths use `/`, no leading/trailing slash, and Unicode NFC. The drive root uses the empty string.
- Take the first 128 bits and encode as lowercase base32 without padding: 26 characters.

The directory table stores the actual on-disk path. Both browsing and scanning fill it, so links work before indexing. A Web cache must fall back to SQLite for rows added by Indexer. Moving or renaming a directory gives it a new ID.

Create the installation secret once, safely even with concurrent startup. Keep it and directory mappings across upgrades and rebuilds. If a database exists but the secret is missing, refuse startup rather than silently breaking saved links.

### Indexer queue

An indexing run lasts until the queue is empty, which means no task is waiting or running. It is not a process lifetime: one process may handle many runs. Starting a run queues a scan of every drive; it never starts a process. Starting from an empty queue removes the done tasks in the same transaction, so the counts begin again. Starting during a run resets nothing.

```text
waiting --> running --> done
                    --> skipped
                    --> failed
failed --selected manual retry--> waiting
```

`waiting` means queued, with no assigned process. Failures, timeouts and interruptions become failed. Retry only selected failed tasks; never reset running work.

The queue keeps one task for each type and key, with its latest state and failure reason. `GET /api/indexing` counts the tasks by state, and the start page asks for it every 2 seconds while there is work. Totals may grow during scanning. [ADR-0005](adr/0005-task-queue.md) defines these rules; [ADR-0002](adr/0002-web-and-indexer.md) explains expiring claims, attempt IDs and failure handling.

A scan lists directories, sizes and modification times without decoding originals. It records discoveries and queues media work in the same short transaction. Commit incrementally, checking ownership each time. Delete missing entries and generated files only after successful traversal, excluding unavailable drives. Interrupted scans and I/O errors authorize no deletions. A scan queues every JPG photo and every video whose current version is not processed, including those that failed before, so starting a new scan is the way to retry them.

### Thumbnails and preview images

Use Pillow for photos and PyAV for videos ([ADR-0006](adr/0006-media-processing.md)). Web serves generated files; it never creates them on demand.

One `photo` task makes both images of a photo: a 400 × 400 thumbnail and an uncropped preview of at most 1600 pixels. The media subprocess has the lowest priority, so that Web and other services go first, and at most 60 seconds. It writes temporary files next to the final ones, and the Indexer moves each into place in one step. The files are `thumbnails/3f/3fa2….webp` and `previews/3f/3fa2….webp`, named by a hash of the photo's directory ID and file name. New images replace the old ones.

The subprocess also reads the photo's details and prints them as JSON; the Indexer saves them in `media_files`. `taken_at` is the date taken on the camera's clock, without a time zone. The directory API returns it as `takenAt`, or the file date in UTC when it is empty or the file has changed since, and the page sorts the files by it, oldest first. `details` is a JSON text with the size, camera, exposure and location. Location stays in the database: never log it or return it from the API without a decision to show it.

Flush both files and their directory entries before recording them in `media_files`, where `processed` means that both are ready and the details are saved. Record them only when the photo still has the size and modification time saved by the scan. A crash before that leaves the photo unprocessed, so the next scan queues it again. A scan that finds a changed photo removes its old details.

One `video` task makes the thumbnail and preview of a video from its frame at 1 second, or the first frame when it is shorter. It works like the `photo` task: a media subprocess reads the video with PyAV, on one thread and without network access, and the Indexer saves the images and the date. Videos have no `details`. Their `taken_at` is the phone's clock when an iPhone recorded it, or else the UTC time in the file, ending with `Z`.

### Originals

`originalUrl` is the address of the unchanged file on the drive. It works before indexing and sends any part the browser asks for, which starting and seeking a video needs. The viewer plays videos from it with the browser's own player, only after a tap. Nothing is converted, so the browser decides what it can play. Originals contain everything the camera saved, including the location.

### Upgrades

Run the same image version for Web and Indexer. Stop both for incompatible schema changes; do not support mixed-version rolling migrations. Initialization checks the stored format and rejects unsupported versions. Upgrade handling runs automatically; there is no manual database editing.

Rebuild derived metadata and images through the queue while browsing remains usable. Preserve directory mappings and installation identity. Interrupted rebuild tasks still require manual retry. Once albums store data that cannot be rebuilt, add migrations with a SQLite-safe backup first.

## Deployment

Web runs with `pi-gallery web` or `scripts/dev-be.sh`. `indexer enqueue`, `indexer run` and `indexer run --watch` work today; the other Indexer commands below remain planned. `enqueue` adds one scan task per drive, as `POST /api/indexing` does for the button on the start page. In development, `scripts/dev-indexer.sh enqueue` and `scripts/dev-indexer.sh run` use it on the same `.dev-data` as Web, and `scripts/dev-ui.sh` runs Vite.

| Command | Purpose |
| --- | --- |
| `pi-gallery web` | Run API and built UI |
| `pi-gallery indexer enqueue` | Queue a scan of every drive; add nothing for a scan already waiting or running |
| `pi-gallery indexer run` | Process claimable work, then exit |
| `pi-gallery indexer run --once` | Process at most one task |
| `pi-gallery indexer run --watch` | Keep polling, sleeping 2 seconds between empty checks; SIGTERM and Ctrl+C stop it |
| `pi-gallery indexer retry <task-id> ...` | Retry selected failed tasks |

`--once` and `--watch` cannot be combined. No claimable tasks does not mean the whole run is finished: another instance may still be scanning.

The image defaults to `web`. Compose runs Web on port 8000 and Indexer in watch mode. Use `init: true`, independent restart policies and measured service resource limits. Only Web has the HTTP health check. Add no dependency between services, Indexer port, fixed Indexer container name or Docker socket.

Use `docker compose up -d`, `up -d web`, `stop indexer` and `up -d --scale indexer=2`. An Indexer service entrypoint ending in `pi-gallery indexer` allows `docker compose run --rm indexer run` for one-off work.

On macOS, run backend commands with `uv run` from `backend/` and Vite with `npm run dev` from `frontend/`. Keep Web reload and independent Indexer debugging. Settings: `PI_GALLERY_HOST`, `PI_GALLERY_PORT`, `PI_GALLERY_RELOAD`, `PI_GALLERY_UI_DIR`, `PI_GALLERY_DATA_DIR` and `PI_GALLERY_DRIVES` (a JSON list of drives with `id`, `name` and `path`). Development uses `sample-library/` as its drive. Use environment settings, with non-secret development values in scripts/tasks. No `INDEXER_WORKERS` setting: Compose controls the instance count.

## Testing strategy

Use [ADR-0007](adr/0007-development-and-deployment.md) for development, packaging and test levels. Keep existing quality gates and ARM64 build/smoke tests. Logs go to stdout/stderr; Indexer messages identify the task and attempt.

The most important integration checks are concurrent claims, selected retry, expired/stale attempts, interrupted scans without deletion, safe file access, concurrent initialization and crashes around output publication. Measure browsing responsiveness and memory use on the Pi during indexing. Browser tests cover one happy path per user journey; failures use cheaper unit/integration tests.

## Not decided yet

Choose details when their feature needs them: login/session design, UI component library/grid rendering, processing deadlines, polling interval and resource limits. See the [vision's open questions](vision.md#open-questions).

The restart policy is decided: queued work continues, interrupted work fails and needs manual retry. The owner-controlled vision still needs this wording updated. See [features](features.md) for upcoming work and proposals.
