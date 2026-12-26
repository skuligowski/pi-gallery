# Stable directory and media links

## Goal

Give every directory a fixed ID that can be used in links, and open directories and files by that ID instead of by path. The same directory in the same place always has the same ID, and the ID reveals nothing about its name or location.

## What to implement

- Calculate directory IDs in `library`, exactly as described in [Directory IDs](../architecture.md#directory-ids): a keyed hash of the drive id and the relative path, written as 26 characters. The key is the installation secret.
- Add a `directories` table that finds the path for an ID: `id TEXT PRIMARY KEY`, `drive_id TEXT NOT NULL` and `path TEXT NOT NULL`. `path` is the relative path exactly as it is on disk; the drive root is the empty string.
- Change the public operations of `library` to use IDs. Relative paths stay inside the module:
  - list the drives, each with the ID of its root directory;
  - list one directory by its ID, returning each entry's name and, for a subdirectory, its ID;
  - resolve one file by directory ID and file name to its real path for reading.
- Store IDs while listing. Listing the drives stores the root IDs, and listing a directory stores the IDs of its subdirectories. So every ID the app hands out can be opened later, also after a restart and before any indexing.
- An ID that is unknown, belongs to a drive that is no longer configured, or points to a directory that is gone gives "not found". If the drive's folder is missing, the result is "unavailable", as today.
- Leave out files and directories whose names are not valid UTF-8. Such names can exist on Linux drives, but cannot be put in a link or hashed. One of them must not break the listing of its directory.

A media link is the directory ID plus the exact file name, so media files need no ID or table of their own. HTTP endpoints, `/library/…` pages, hiding non-media files, scanning and an in-memory cache belong to later features.

## Guidelines

- Use `hmac`, `hashlib`, `base64` and `unicodedata` from the standard library. No new dependencies.
- Create the table together with `settings` when a new database is created. There is no upgrade step: delete an existing development database once.
- Read the table first and write only when an ID is missing or its stored path changed, in one short `BEGIN IMMEDIATE` transaction. Opening a directory that is already known must not wait for a writer. Never read the drive inside a write transaction.
- The same visible name can be written in two ways in Unicode, for example `é` as one character or as `e` plus an accent. Both give the same ID, and the table keeps the spelling that is on disk. If both spellings exist side by side, they share one ID and only one of them can be opened. This is rare, and we accept it.
- Keep every existing safety check. A path from the table goes through the same checks as today: no `..`, and the real location must be inside the drive.

## Done when

- For a fixed secret, drive id and path, the ID equals a fixed expected value written in the test, so the format cannot change by accident. A different secret, drive or path gives a different ID.
- Starting from the list of drives, nested directories and their files can be opened using only IDs and file names, including names with non-English characters.
- An ID from an earlier listing still works after a restart. Changing a drive's display name or mount path does not change its IDs.
- A new subdirectory gets an ID the next time its parent is listed. A renamed directory gets a new ID, and its old ID gives "not found".
- Listing a directory whose subdirectories are all known works while another connection holds the write lock.
- Unknown IDs, IDs of removed drives and IDs of missing drive folders give the results described above. Links that lead outside the drive never get an ID and never open, even if the directory was replaced by such a link after its ID was stored.
- A name that is not valid UTF-8 is left out, and the rest of the directory is listed. macOS refuses to create such names, so this is tested without a real file or only on Linux.
- Existing checks pass. Update the row in [features.md](../features.md) with the delivered behavior and PR.
