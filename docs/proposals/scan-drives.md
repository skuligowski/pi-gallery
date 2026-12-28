# Scan drives

## Goal

Let the Indexer walk through the drives and save every photo and video it finds in the database. This is the first real use of the [task queue](task-queue.md), and thumbnails will be built from this list. The gallery's pages do not change yet.

## What to implement

**Two commands**

- `pi-gallery indexer enqueue` adds one `scan` task for each configured drive, with the drive ID as the key. A drive that already has a waiting or running scan gets no second one. It prints what was queued and exits.
- `pi-gallery indexer run` takes scan tasks one by one until none are waiting, prints the result of each, and exits. The exit code reports whether any task failed.

They replace the `Hello indexer` greeting. `pi-gallery indexer` without a command shows the usage help.

**How a scan works**

1. Start at the root directory of the drive.
2. List the directory with the same code that browsing uses, so both always agree on what is visible.
3. Save its media files, then continue with its subdirectories. Saving directory by directory keeps the work done so far if the scan stops.
4. When every directory is done, mark the task as done.

**What is saved**

A new `media_files` table has one row per file: directory ID, file name, size and modification time. Scanning again adds new files, updates the size and time of changed ones and creates no duplicates. The files themselves are never opened.

**When something goes wrong**

- An unavailable drive fails its task with a clear reason. The scans of other drives still run, and everything saved earlier stays.
- A directory that cannot be read does not stop the scan. The rest is scanned, and then the task fails with a reason that names the first such directory and says how many there were.
- A directory deleted during the scan is skipped.
- Any other error fails the task with its message, and the Indexer continues with the next task.
- Ctrl+C fails the current task with the reason `stopped` and exits.
- After a crash or power loss, the task fails with `execution lost` when its time runs out, as the queue already does. Running `enqueue` and `run` again starts a new scan.

**Two small additions to the queue**

- **Extend** a taken task: it gets more time. The scan does this before each directory, so a long scan does not run out of time. If the task is already lost, extending is refused and the scan stops.
- **Add** first marks expired tasks as failed, as taking already does. Otherwise, after a crash, `enqueue` could return the dead task instead of adding a new one.

These parts wait for later proposals:

- Next: noticing deleted files. Until then, their rows stay in the table.
- With thumbnails: reacting to changed files.
- With the progress page: starting a scan from the browser, indexing runs (batches), progress counts and retrying.
- With the Indexer service in Docker Compose: `run --watch`, handling `docker stop`, and several Indexers at once.

## Guidelines

- The new `media` module owns `media_files` and uses only `db`. `indexer` connects `library`, `media` and `taskqueue`, as [architecture.md](../architecture.md) describes. Create the table in `db`, next to the others.
- `library` returns the size and modification time of each file. The API does not change.
- Save one directory in one short transaction. Never read a drive inside a transaction.
- Ignore symbolic links on a drive, both when browsing and scanning, so the two always agree and a link cannot make the scan run forever. This replaces the rule in [Drive configuration](drive-configuration.md) that links inside the same drive are listed. A linked directory can be added as its own drive instead.
- Hold a task for five minutes at a time. Reading one directory must fit in that time.
- `scripts/dev-indexer.sh` passes its arguments on, for example `scripts/dev-indexer.sh run`.
- Tests that wait for the greeting use the new commands instead, and keep checking the same startup behavior.
- No new dependencies. Add the module to packaging and strict type checking.
- Development databases are not upgraded. Delete `.dev-data` after this change.

## Done when

- After `enqueue` and `run` on the sample library, the table holds `beach.jpg` and `tree.jpg` with their directory ID, size and modification time. Hidden files and files that are not media are missing.
- Scanning again after adding one file and changing another gives one new row and one updated row, without duplicates.
- Running `enqueue` twice before `run` gives one scan per drive.
- With one drive unavailable, its task fails with a clear reason, the other drive is scanned, and rows saved earlier for the unavailable drive are still there.
- An unreadable directory fails the task and is named in the reason, while files in the other directories are saved.
- Links on a drive are not listed and not scanned, and a link to a parent directory does not make the scan run forever.
- A scan that extends its task can run longer than one time limit. A scan whose task is lost stops and does not mark it done.
- After a crash, once the time has run out, `enqueue` adds a new scan.
- Ctrl+C leaves the task failed with the reason `stopped`.
- Existing checks pass. Update [architecture.md](../architecture.md) and the row in [features.md](../features.md) with the delivered behavior and PR.
