# Features

What works today and what comes next. The [vision](vision.md) describes the product; [architecture](architecture.md) and [ADRs](adr/) explain the design.

Keep feature status here, not in proposal files. Each proposal describes the goal, scope, guidelines and acceptance criteria in one file. Update this table in the same PR as the implementation; link the PR for history. No separate archive step.

The proposals for delivered features consolidate earlier changes and describe the current code. PRs retain the original implementation history. Superseded approaches, such as the Launcher, are not part of these proposals; the old OpenSpec records remain historical only.

**Planned** means work has not started. **Proposed** means a proposal is ready for review. **Approved** means the user agreed to its scope. **In progress** means implementation has started. **Partial** means only the behavior described below works. **Done** means implemented and tested. Status changes belong in the implementation PR; the version on `main` describes merged work.

| Feature | Status | What works today | Proposal / PR |
| --- | --- | --- | --- |
| Web foundation | Done | Health endpoint, start-page connection status and safe built UI serving. No gallery browsing yet. | [Proposal](proposals/web-foundation.md) · [#7](https://github.com/skuligowski/pi-gallery/pull/7), [#10](https://github.com/skuligowski/pi-gallery/pull/10), [#12](https://github.com/skuligowski/pi-gallery/pull/12) |
| API contract | Done | OpenAPI and frontend types are generated from the backend and checked for consistency. | [Proposal](proposals/api-contract.md) · [#7](https://github.com/skuligowski/pi-gallery/pull/7), [#10](https://github.com/skuligowski/pi-gallery/pull/10) |
| Access-check hook | Done | Shared API access-check wiring; health and UI are public. The check currently allows everyone. | [Proposal](proposals/access-check-hook.md) · [#7](https://github.com/skuligowski/pi-gallery/pull/7), [#10](https://github.com/skuligowski/pi-gallery/pull/10), [#12](https://github.com/skuligowski/pi-gallery/pull/12) |
| Docker deployment | Done | ARM64 image, Web service, health check and graceful shutdown. | [Proposal](proposals/docker-deployment.md) · [#14](https://github.com/skuligowski/pi-gallery/pull/14), [#18](https://github.com/skuligowski/pi-gallery/pull/18) |
| Web and Indexer entrypoints | Done | Separate commands and Web reload. Indexer has its own subcommands. | [Proposal](proposals/application-entrypoints.md) · [#18](https://github.com/skuligowski/pi-gallery/pull/18) |
| SQLite storage | Done | Web and Indexer create or check one shared database in `PI_GALLERY_DATA_DIR` at startup and refuse unknown formats without changing them. No application tables yet. | [Proposal](proposals/sqlite-storage.md) · [#21](https://github.com/skuligowski/pi-gallery/pull/21) |
| Drive configuration and safe file lookup | Done | Web and Indexer read drives from `PI_GALLERY_DRIVES` at startup. Backend code lists drives and directories and resolves files without leaving a drive. No browsing endpoints or UI yet. | [Proposal](proposals/drive-configuration.md) · [#22](https://github.com/skuligowski/pi-gallery/pull/22) |
| Installation secret | Done | The first start creates one random secret in the `settings` table. A database with tables but no secret stops startup. Nothing uses the secret yet. | [Proposal](proposals/installation-secret.md) · [#23](https://github.com/skuligowski/pi-gallery/pull/23) |
| Stable directory and media links | Done | Directories have fixed IDs. Backend code lists directories and opens files by ID and file name. No link pages or endpoints yet. | [Proposal](proposals/directory-links.md) · [#24](https://github.com/skuligowski/pi-gallery/pull/24) |
| Browse API: drives and folders | Done | The API lists drives and shows one directory with its parents, subdirectories, photos and videos, read live from disk. | [Proposal](proposals/browse-api.md) · [#25](https://github.com/skuligowski/pi-gallery/pull/25) |
| Browse pages: drives and folders | Done | The start page lists the drives. Each directory has its own address and shows its path, subdirectories, photos and videos by name. | [Proposal](proposals/browse-pages.md) · [#26](https://github.com/skuligowski/pi-gallery/pull/26) |
| Persistent task queue and failure handling | Done | Backend code adds, takes, finishes, fails and retries tasks stored in the database. A task whose Indexer died is marked failed when the next task is taken. | [Proposal](proposals/task-queue.md) · [#27](https://github.com/skuligowski/pi-gallery/pull/27) |
| Scan drives for new and changed media | Done | `pi-gallery indexer enqueue` queues a scan of every drive and `indexer run` saves the name, size and modification time of each photo and video. Files deleted from a drive stay in the table. The pages do not use it yet. | [Proposal](proposals/scan-drives.md) · [#28](https://github.com/skuligowski/pi-gallery/pull/28) |
| Thumbnails for photos | Done | `pi-gallery indexer run` also makes a 400 × 400 WebP thumbnail of every new or changed JPG photo. Photos that failed are tried again by the next scan. | [Proposal](proposals/photo-thumbnails.md) · [#29](https://github.com/skuligowski/pi-gallery/pull/29) |
| Thumbnail grid | Done | The directory page shows its photos as a grid of thumbnails, three in a row on a phone. Files without an up-to-date thumbnail show an icon and their name. | [Proposal](proposals/thumbnail-grid.md) · [#30](https://github.com/skuligowski/pi-gallery/pull/30) |
| Read and save photo details | Done | `pi-gallery indexer run` also saves the date taken, camera, exposure, size and location of every new or changed JPG photo in the database. Only the date taken is used by the pages and the API. | [Proposal](proposals/photo-details.md) · [#33](https://github.com/skuligowski/pi-gallery/pull/33) |
| Sort by date taken | Done | The grid and the viewer show the files of a directory by date taken, oldest first. Files without a date inside, or not indexed yet, use the file date. There is no choice of order yet. | [Proposal](proposals/sort-by-date-taken.md) · [#34](https://github.com/skuligowski/pi-gallery/pull/34) |
| Video thumbnails | Done | `pi-gallery indexer run` makes a thumbnail of every video that PyAV can read and saves the date inside it, which the page sorts by. The grid shows it with a play icon. The viewer shows the same picture; it does not play videos yet. HDR videos may look pale. | [Proposal](proposals/video-thumbnails.md) · [#35](https://github.com/skuligowski/pi-gallery/pull/35) · [PyAV proposal](proposals/read-videos-with-pyav.md) · [#36](https://github.com/skuligowski/pi-gallery/pull/36) |
| Notice deleted media while scanning | Planned | — | — |
| Start indexing, view progress and retry selected failures | Planned | — | — |
| Full-screen photo viewer | Done | Tapping a square opens the file over the grid, and swiping, arrow keys or buttons show the next one. Photos are shown as an uncropped preview of at most 1600 pixels, which the Indexer makes with the thumbnail. Each file has its own address. Videos and photos without a preview show an icon and their name. | [Proposal](proposals/photo-viewer.md) · [#31](https://github.com/skuligowski/pi-gallery/pull/31) |
| Family/admin login and media authorization | Planned | No login, roles or media authorization yet. | — |
| Photo info in the viewer | Planned | — | — |
| Video playback | Planned | — | — |
| Original downloads | Planned | — | — |

Next proposal to write: **Video playback**. Later product ideas remain in the vision until we decide to work on them.
