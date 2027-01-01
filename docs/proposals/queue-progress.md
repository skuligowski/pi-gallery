# Show the progress of indexing

## Goal

Show on the start page what the Indexer is doing: how much is done, waiting and failed. Today this is visible only in its log.

## What to implement

**On the start page**

Under the drives there is one small box: two lines of status on the left, as high as the button, and the button on the right.

```text
┌──────────────────────────────────────────────────────────────┐
│ 120 done · 220 waiting · 3 failed         ┌────────────────┐ │
│ ██████████░░░░░░░░░░░░░░░░░░░░░░░░░░░░    │ Update library │ │
│                                           └────────────────┘ │
└──────────────────────────────────────────────────────────────┘
```

| The queue | First line | Second line |
| --- | --- | --- |
| Has work | "120 done · 220 waiting · 3 failed" | The progress bar |
| Is empty | "Queue empty" | "340 done · 3 failed" |

1. The **Start indexing** button becomes **Update library**. On a phone it is a square button with a refresh icon, and a screen reader still reads "Update library".
2. "failed" is shown only when there are failures, in the error colour. The task in progress is not done yet, so it counts as waiting.
3. The bar shows the finished tasks, done and failed, out of all tasks. It can move back during a scan, because the scan is still adding tasks.
4. The status is loaded when the page opens and after the button is pressed. While there is work, it is loaded again every 2 seconds.
5. When loading it again fails, the last numbers stay and the page keeps trying.
6. The button can be pressed at any time. When the request fails, the status says "Could not start the update. Try again."
7. The box keeps its height in every state, so nothing on the page moves.

**How tasks are counted**

1. The queue keeps one task for each file and type of work. Adding it again after it was done or has failed makes the same task wait again. So a file that failed three times counts once, and a file that failed and then worked does not count as failed.
2. The queue is empty when no task is waiting or running. Starting an update while it is empty first removes the done tasks, so a new count starts from zero. Failed tasks stay until the scan adds their files again.
3. Starting an update while there is work resets nothing. It does not matter how often or from how many phones the button is pressed.
4. A running task whose time has run out counts as failed.

`pi-gallery indexer enqueue` follows the same rules.

**In the API**

`GET /api/indexing` returns four numbers: `waiting`, `running`, `done` and `failed`. They count all tasks, so a scan of a drive is one task too.

These parts wait for later proposals:

- Next: the list of failed files with their reasons, and retrying them.
- Login, which will show all of this only to the admin.
- Noticing deleted files. Until then, a failed file that is deleted from the drive stays in the failed number.

## Guidelines

- No new dependencies, tables or columns. The rule that a file has only one active task becomes one task for each type and key, whatever its state. Databases are not upgraded: delete the app data and index again.
- Checking for an empty queue, removing done tasks and adding the scans happen in one transaction, so two requests at once cannot reset a count that has begun.
- Reading the numbers never writes to the database.
- `taskqueue` owns the counting and knows nothing about photos or drives.
- Use the browser's own `<progress>` element. The status is readable by a screen reader, but is not read aloud every 2 seconds.
- [ADR-0005](../adr/0005-task-queue.md) describes batches, which were never built, and keeps the history of failures. These rules replace both. Update the ADR and [architecture.md](../architecture.md) in the same change.
- Regenerate `openapi.json` and the UI types.

## Done when

- In a browser test, a user presses **Update library** and sees "Queue empty" and the done number when the Indexer has finished, without reloading the page.
- The page shows both states from the table above, and stops asking for the status when there is no work.
- On a phone 375 pixels wide, large numbers fit on one line beside the icon button.
- When one status request fails, the last numbers stay and the next answer replaces them.
- A photo that fails in two updates counts as one failure. When it then works, the failures go to zero.
- Starting an update with an empty queue resets the done number. Starting it again during the work does not.
- After the Indexer is killed during a task, that task counts as failed when its time has run out.
- Waiting tasks and the done number survive a restart.
- Existing checks pass. Update the row in [features.md](../features.md) with the delivered behavior and PR.
