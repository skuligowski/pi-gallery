# Thumbnails for photos

## Goal

Let the Indexer make a small square image of every JPG photo, so the directory page can later show a grid without loading originals. This is the first half; showing the thumbnails is a separate feature, so the pages do not change yet.

## What to implement

**During a scan**

After saving a directory, the scan queues a `thumbnail` task for each JPG photo in it that has no up-to-date thumbnail. The key is the directory ID and the file name. That covers:

- a new photo;
- a changed photo, meaning its size or modification time is different;
- a photo whose thumbnail failed earlier. Starting a new scan is the way to try again.

Other photo formats and videos get no task. They will show an icon in the grid.

**Making a thumbnail**

1. `pi-gallery indexer run` takes `thumbnail` tasks as well as scans.
2. It starts a short-lived separate process that reads the photo and writes a temporary file. A damaged photo can then crash or hang only that process.
3. The thumbnail is a 400 × 400 WebP image, cropped from the centre and turned the right way up, in normal screen colours. It contains no camera data or location.
4. The finished file is moved to its final place in one step, so a half-written thumbnail is never visible.
5. The database records that the photo has a thumbnail, but only if the photo has not changed since it was scanned. If it has, the next scan makes a new one.

Thumbnails are stored in the app-data directory as `thumbnails/3f/3fa2….webp`. The name is a hash of the directory ID and file name, so a new thumbnail replaces the old one.

**When something goes wrong**

- A damaged or incomplete photo, a missing file, an unavailable drive or a photo that takes longer than 60 seconds fails its own task with a reason. The Indexer continues with the next one.
- Ctrl+C stops the separate process too. The current task fails with `stopped`, and the others stay waiting for the next `run`.

**What `run` prints**

One line for each scan and each failed thumbnail, and at the end how many thumbnails were made and how many failed. It does not print a line for each finished thumbnail.

These parts wait for later proposals:

- Next: showing the thumbnails in a grid.
- Later: date taken and other camera data, thumbnails for videos, the large preview image, deleting thumbnails of deleted photos, and the `skipped` state.

## Guidelines

- Add one dependency, as chosen in [ADR-0006](../adr/0006-media-processing.md): `pillow` (MIT-CMU, a 7 MB download). It works with Python 3.14, and there are ready-made builds for the Raspberry Pi and the Mac.
- Follow ADR-0006: a separate process with a time limit, and sRGB colours. Only the Indexer writes to the database.
- For good quality, read the JPG at reduced size but at least 800 pixels on its shorter side, shrink it with the Lanczos filter, and save it as WebP with quality 75. A smaller photo is read at full size.
- Import Pillow only in the separate process, so Web and the Indexer itself never load it.
- `media` owns the thumbnail's location and whether a photo has one, because Web will need both. Add a column to `media_files`; no new table.
- Add an operation to `taskqueue` that adds many tasks in one transaction. One transaction per photo would be slow on the Pi.
- Flush the thumbnail to disk before recording it in the database, so a power loss cannot leave a recorded but broken file.
- Update [architecture.md](../architecture.md), which now describes a separate file for each attempt and says that a scan does not try failed photos again.
- Tests create their own photos. Development databases are not upgraded: delete `.dev-data` after this change.

## Done when

- After `enqueue` and `run` on the sample library, both photos have a 400 × 400 WebP thumbnail in the app-data directory.
- A photo with a rotation flag gets an upright thumbnail, and the thumbnail contains no camera data.
- Scanning again without changes makes no new thumbnails. Changing one photo replaces only its thumbnail.
- A damaged photo fails with a reason, and the photos after it still get thumbnails. The next scan tries it again.
- A photo that takes too long fails, and its process is stopped.
- After Ctrl+C, the next `run` continues with the waiting photos.
- HEIC photos and videos get no task.
- The originals are unchanged.
- The Docker image can make a thumbnail. Existing checks pass. Update the row in [features.md](../features.md) with the delivered behavior and PR.
- After merging, about 50 real photos are measured on the Pi: time and memory per photo and the size and look of the thumbnails. If they are too slow or look soft, we change the settings in a separate PR.
