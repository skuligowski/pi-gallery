# Browse API

## Goal

Let the UI list the drives and walk through their directories, read live from disk and without any indexing. This is the first half of browsing; the pages are a separate feature.

## What to implement

Two read-only routes, both behind the shared access check:

- `GET /api/drives` returns every configured drive: `name`, `directoryId` of its root, and `available`.
- `GET /api/directories/{directoryId}` returns one directory:
  - `name`: the directory's name, or the drive's display name for its root;
  - `parents`: `name` and `directoryId` of each directory above it, starting with the drive root, so the UI can show the way back up. Empty for the root;
  - `directories`: `name` and `directoryId` of each subdirectory;
  - `files`: `name` and `kind` (`photo` or `video`) of each media file.

If a directory cannot be opened, the answer is always `404`: the ID is unknown, the directory is gone, its drive is unplugged, or reading it fails. The UI needs only one message for all of them. The list of drives shows which drive is unavailable. The API contract documents the `404`, and the server log records the exact cause.

Changes in `library`:

- **Only media files are visible.** The file extension decides whether a file is a photo, a video or not media, in upper or lower case. Common formats that browsers cannot show, such as HEIC and RAW, are included, so nothing the user would miss is hidden. Non-media files are neither listed nor opened.
- **Names starting with a dot are hidden,** for files and directories. macOS leaves files such as `._IMG_2212.jpg` on USB drives, which look like photos but are not, and directories such as `.Trashes`.
- **A drive whose folder is completely empty is unavailable,** the same as a missing folder. When a USB drive is unplugged, its empty mount folder often stays behind. Inside `library` this stays different from "not found", because later the Indexer must not delete the records of an unplugged drive.
- **A read error** while listing, such as a drive unplugged at that moment or missing permissions, gives "unavailable".

Pages, sorting, opening files, thumbnails, dates and whether a video can be played belong to later features.

## Guidelines

- API field names use camelCase, such as `directoryId`, and Python code keeps snake_case. One shared base model with Pydantic's `to_camel` converts them; all API models use it from now on. The path parameter is `directoryId` too. Add this rule to [architecture.md](../architecture.md).
- Register both routes on the protected router, as described in [Access-check hook](access-check-hook.md).
- The `404` response has one fixed text. The exceptions in `library` contain paths, which must never reach a response.
- Return directories and files as two lists rather than one list with an `is_dir` flag. Then every directory always has an ID and every file a kind, and the generated TypeScript types say so.
- The order of both lists is not defined. The UI sorts, because the browser can sort by language and put `2` before `10`.
- Keep the extension rules in `library`, so listing, opening and later scanning agree on what is visible.
- Use plain `def` route functions. FastAPI runs them in a separate thread, so a slow drive does not block other requests.
- No new dependencies and no database change. Regenerate `openapi.json` and the TypeScript types with `scripts/contract.sh`.

## Done when

- Starting from `GET /api/drives`, a client reaches a nested directory using only returned IDs, on a database where nothing was indexed.
- A nested directory returns its name, its parents in order, its subdirectories and its media files with the right kind. New files and directories appear on the next request.
- Non-media files and names starting with a dot are missing from the response and cannot be opened with `resolve_file`. `IMG_1.JPG`, `IMG_2.heic` and `IMG_3.MOV` are listed.
- When a drive is unplugged, so its folder is missing or empty, it is still listed, with `available: false`. Opening any of its directories returns `404`, and other drives keep working. When the drive is back, the same links work again.
- An unknown ID, a deleted directory and an unreadable directory return the same `404`. The response contains no path.
- Both routes refuse callers when the access check refuses.
- The JSON and the generated TypeScript types use `directoryId`.
- Existing checks pass, including the contract check. Update the row in [features.md](../features.md) with the delivered behavior and PR.
