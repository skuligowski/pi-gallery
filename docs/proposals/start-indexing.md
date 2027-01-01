# Start indexing from the app

## Goal

Let people start indexing with a button in the gallery, from any device. Today it takes two commands in a terminal on the Raspberry Pi.

## What to implement

**On the start page**

1. Under the list of drives there is a **Start indexing** button.
2. Pressing it asks for a scan of every drive. The page then says "Indexing requested. New thumbnails appear as they are ready."
3. When the request fails, the page says "Could not request indexing. Try again." and the button can be pressed again.

Pressing the button again is safe: a drive whose scan is already waiting or running gets no second one. Closing the page does not stop the work.

**In the API**

`POST /api/indexing` queues the scans, as `pi-gallery indexer enqueue` does, and answers 202 without content. It only adds the work and never waits for it.

**In the Indexer**

`pi-gallery indexer run --watch` keeps running:

1. It does all waiting tasks, as `run` does today.
2. When none are left, it prints the same counts of done and failed tasks as today.
3. It then checks for new tasks every 2 seconds, and prints nothing until it has done some.

A failed task does not end it. `run` without `--watch` works as before.

When Docker stops it, or on Ctrl+C, the current task is marked as failed with the reason `stopped` and the Indexer exits. Tasks still waiting continue at the next start. The stopped one does not: starting indexing again picks it up.

**In Docker**

`docker-compose.example.yml` gets a second service, `indexer`, which runs `indexer run --watch` from the same image. It uses the same app data, drives and settings as `web`, and restarts by itself. Neither service needs the other to start.

These parts wait for later proposals, in this order:

1. Showing the progress of the queue, and whether the Indexer is running at all.
2. A list of failed files with their reasons and a retry button.
3. Login, which will allow only the admin to start indexing.

## Guidelines

- No new dependencies and no database change.
- Web calls `enqueue_scans` in `indexer/runs.py` and imports nothing else from `indexer`, so Pillow and PyAV are never loaded in Web.
- The endpoint goes through the shared access check, like the other API routes.
- Wait between checks outside any database transaction. An empty check writes nothing, which spares the memory card.
- Treat Docker's stop signal (SIGTERM) like Ctrl+C. It must work while waiting and while a photo or video is processed, within Docker's 10 seconds.
- When the database cannot be used, the Indexer exits with the error and Docker starts it again.
- Do not promise on the page that indexing has started. Web does not know whether an Indexer is running.
- Until there is a progress page, an unavailable drive and failed files show up only in the Indexer's log.
- Regenerate `openapi.json` and the UI types. Update [architecture.md](../architecture.md).

## Done when

- In a browser test, a user presses the button on the start page and sees that indexing was requested.
- When the request fails, the page shows the error and the button works again.
- After the request, every configured drive has one waiting scan. A second request adds none.
- With `--watch`, a scan added after the Indexer has become idle is done without starting it again, also after an earlier task failed.
- Stopping the Indexer while it waits ends it cleanly. Stopping it during a task leaves that task failed with the reason `stopped`.
- `run` without `--watch` still exits when no tasks are waiting, with the same exit codes.
- In the image test, the two Compose services start, one request to the API makes the sample photos and video get thumbnails, and both services stop within Docker's time limit.
- Existing checks pass. Update the row in [features.md](../features.md) with the delivered behavior and PR.
