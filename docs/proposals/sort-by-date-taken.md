# Sort by date taken

## Goal

Show the photos and videos of a directory in the order they were taken, oldest first, so a directory reads like a story. Today they are sorted by file name, which mixes photos from different phones and cameras.

## What to implement

**The order**

1. Each file gets one date: the date taken when we have it, otherwise the file date (when the file was last modified).
2. The grid shows the oldest file first.
3. Files with the same date are sorted by name, as today.
4. The viewer uses the same order for the next and previous file.

The file date is used for videos, screenshots, formats other than JPG, and photos the Indexer has not processed yet. After the Indexer has run, a photo can therefore move to a different place in the grid.

The file date can be wrong: copying files to a drive sometimes sets it to the day of the copy. Those files then appear at that date.

Subdirectories and drives stay sorted by name.

**How it works**

1. The API returns a new field, `takenAt`, for every file in a directory: the date taken, or the file date when there is none. This is how the [vision](../vision.md) defines "date taken".
2. The page sorts the files by it, where it sorts them by name today.

These parts wait for later proposals: choosing between date and name, newest first, date headings in the grid, and reading the date taken of videos.

## Guidelines

- No new dependencies and no database change.
- A camera saves only what its clock showed, such as 14:03, and not the time zone. `takenAt` is then `2024-07-12T14:03:22`.
- A file date is saved in UTC, the world's common time. In Poland in summer, a file saved at 14:03 has 12:03 in UTC. `takenAt` is then `2024-07-12T12:03:22Z`, where `Z` means UTC.
- The browser turns the UTC time into local time before sorting, so both files above land at 14:03. The Pi needs no time zone setting.
- Use a saved date taken only when the file on the drive still has the same size and modification time, the same rule as for thumbnails.
- Sort in the page, not in the API: sorting by name already happens there.
- The API returns only this date. Camera, exposure and location stay in the database.
- Regenerate `openapi.json` and the UI types.
- Update [architecture.md](../architecture.md) where it describes the directory API and the use of date taken.

## Done when

- Photos whose names and dates taken are in a different order appear in the grid by date taken, oldest first.
- A video or a photo without a date taken appears among the others by its file date.
- Files with the same date are in name order.
- Next and previous in the viewer follow the order of the grid.
- A photo changed since the last Indexer run is placed by its file date, not by its old date taken.
- Subdirectories and drives are still in name order.
- Existing checks pass. Update the row in [features.md](../features.md) with the delivered behavior and PR.
