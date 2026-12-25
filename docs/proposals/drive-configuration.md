# Drive configuration and safe file lookup

## Goal

Tell Web and Indexer which folders hold the photos, and give later features one safe way to list and open files in them. No request may ever reach a file outside a drive, and nothing may write to a drive.

## What to implement

- Read the drives from `PI_GALLERY_DRIVES` at startup of Web and Indexer. Each drive has a fixed `id`, a display `name` and an absolute `path` inside the container.
- Reject missing or invalid configuration clearly and exit unsuccessfully: bad format, an empty list, duplicate ids, an id that is not 1–32 lowercase letters, digits or hyphens, an empty name, or a relative path.
- A drive whose folder is missing is not a startup error, because a USB drive can be unplugged. Listing it reports the drive as unavailable, which is a different result from "not found".
- Add `backend/library/` with three operations:
  - list the configured drives;
  - list one directory of a drive by its relative path, returning each entry's name and whether it is a directory;
  - resolve one file by drive, relative directory path and file name to its real path for reading.
- A file resolves only if its name appears in that directory's live listing. Entries whose real location is outside the drive after following symlinks are left out of listings and never resolve. Relative paths containing `..`, a leading `/` or a NUL character are rejected.
- Relative paths are internal: they come from configuration or the directory table, never from a request. HTTP routes reach files only through directory IDs (next feature).
- Add a small `sample-library/` with one drive, a few nested directories (one with a non-English name) and a couple of small, safe image files. Point the dev scripts at it. Add a read-only drive mount and `PI_GALLERY_DRIVES` to the Compose example.

Directory IDs, the directory table, hiding non-media files, browsing endpoints and UI, and deciding when an empty drive counts as unavailable belong to later features. This change adds no HTTP endpoints and no database tables.

## Guidelines

- `PI_GALLERY_DRIVES` is a JSON list, read with the standard `json` module: `[{"id": "family", "name": "Family Photos", "path": "/drives/family"}]`. No new dependencies.
- Follow [Safe file access](../architecture.md#safe-file-access). `library` uses `db` at most; it never imports `app` or `indexer`.
- Check containment on the real path (`Path.resolve()`), not on the text of the path. A symlink to another place inside the same drive is allowed. A broken symlink or a symlink loop is left out.
- Open drive files read-only. Mount drives with `:ro` in Compose.
- Validate configuration at application startup, next to database initialization, not at import time.
- Add `library` to packaging, the Dockerfile and strict type checking.

## Done when

- Web and Indexer start with a valid configuration. Each invalid case listed above stops startup with a message naming `PI_GALLERY_DRIVES` and the problem.
- A configured drive whose folder is missing doesn't stop startup, and listing it reports it as unavailable.
- Listing a directory returns its files and subdirectories, including names with non-English characters.
- Asking for `..`, an absolute path, a file not in the listing, or a symlink pointing outside the drive never returns a path outside the drive. Outside symlinks don't appear in listings.
- A symlink to another place inside the same drive is listed and resolves.
- Integration tests use real temporary folders and symlinks. `scripts/dev-be.sh` and `scripts/dev-indexer.sh` use `sample-library/`. Existing checks and the image smoke test pass. Update the row in [features.md](../features.md) with the delivered behavior and PR.
