# Task queue

## Goal

Save work for the Indexer as tasks in the database, so it survives restarts and a failure is never lost. This is the base for scanning drives and creating thumbnails. It adds no real tasks yet, so nothing changes for the user.

## What to implement

Add a `taskqueue` module with one table, `queue_tasks`. A task has a type, which says what kind of work to do, and a key, which identifies what to do it on. For example, type `scan` with key `photos` means "scan the drive with the ID `photos`". The queue treats the key as plain text and uses it to prevent duplicates.

A task is always in one state:

```text
waiting --> running --> done
                    --> failed --> waiting (manual retry)
```

The module offers five operations:

- **Add** a task by type and key. If the same type and key is already waiting or running, no second task is created and the existing one is returned.
- **Take** the oldest waiting task of the given types and mark it running, or return nothing when there is none. The caller says how long it may hold the task.
- **Finish** a taken task: it becomes done.
- **Fail** a taken task with a reason: it becomes failed.
- **Retry** one failed task: it goes back to waiting. Retry is refused for a task in any other state, and when the same type and key is already waiting or running again.

What happens when the Indexer stops in the middle of a task:

1. Taking a task gives it an expiry time and a new attempt ID.
2. If the Indexer dies, nobody finishes the task and its time runs out.
3. The next take, by any Indexer, first marks every expired task as failed with the reason `execution lost`.
4. If the old Indexer was only slow and still tries to finish or fail the task, it is refused, because the time has run out or the attempt ID no longer matches.

Waiting tasks are not affected by a restart. Nothing is retried automatically.

These parts of the design wait for the feature that first needs them:

- With the first task that needs it: a payload for extra data that the key does not cover.
- With scanning: the Indexer's work loop, indexing runs (batches), the rule of one scan at a time, extending the expiry time of a long task, and saving results together with the task.
- With thumbnails: the `skipped` state.
- With the progress page: counts, lists of tasks and any HTTP endpoint or command.

## Guidelines

- Follow [ADR-0005](../adr/0005-task-queue.md), except for the parts listed above as waiting. The expiry time and attempt ID come from [ADR-0002](../adr/0002-web-and-indexer.md), which is still a draft: approving this proposal accepts that part of it.
- `taskqueue` uses only `db` and knows nothing about photos, drives or directories. Create the table in `db`, next to the others.
- Every operation is one short `BEGIN IMMEDIATE` transaction. Take the task with a single `UPDATE ... RETURNING`.
- Let the database prevent duplicates, with a unique index on type and key that covers only waiting and running tasks.
- No new dependencies. Add the module to packaging and strict type checking.
- Development databases are not upgraded. Delete `.dev-data` after this change; directory links from the old database stop working.

## Done when

- A task goes from waiting to running to done, and the oldest waiting task is taken first. A task of a type the caller did not ask for is not taken.
- Adding the same type and key twice while it is waiting or running gives one task. After it is done or failed, it can be added again.
- Two processes taking tasks at the same time never get the same task.
- A failed task keeps its reason and is not taken again until it is retried.
- A task whose time has run out becomes failed with `execution lost` on the next take. A late finish or fail from the old attempt is refused and changes nothing, also after the task was retried and taken again.
- After a restart, waiting tasks are still waiting and done tasks are still done.
- Integration tests use a real temporary database, and separate processes for taking at the same time. Existing checks pass. Update the row in [features.md](../features.md) with the delivered behavior and PR.
