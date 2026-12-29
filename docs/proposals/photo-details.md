# Read and save photo details

## Goal

Save when, where and with which camera each photo was taken, while the Indexer has the photo open anyway. Sorting by date taken needs this next, and an info screen in the viewer later. The pages and the API do not change yet.

## What to implement

**What is saved**

| Detail | Example |
| --- | --- |
| Date taken | `2024-07-12T14:03:22` |
| Camera | `Apple iPhone 13` |
| Exposure time, in seconds | `0.00833` |
| Aperture | `1.6` |
| ISO | `50` |
| Focal length, in millimetres | `5.1` |
| Width and height, as seen the right way up | `3024`, `4032` |
| Location, in degrees | `43.5081`, `16.4402` |

- Date taken is the time shown on the camera's clock, without a time zone. A photo taken at 14:03 on holiday stays at 14:03.
- A detail that is missing or makes no sense, such as the date `0000:00:00`, is left empty. It never stops the photo from getting its thumbnail and preview.
- The file date is not copied into date taken. The sorting feature will use it when date taken is empty.

**How it works**

1. The `photo` task reads the details from the same opening of the photo as the images.
2. The separate process hands the details to the Indexer, which alone writes to the database.
3. The details are saved in the same step that marks the photo as processed.
4. When a scan finds that a photo has changed, its old details are removed. The new ones are saved with the new images.

Videos and formats other than JPG get no details. A damaged photo gets none either: its task fails, as today.

These parts wait for later proposals: sorting by date taken, showing the details in the viewer, and reading the date of videos.

## Guidelines

- No new dependencies. Pillow already reads camera data, and it stays only in the separate process.
- Add two columns to `media_files`: `taken_at`, because whole directories will be sorted by it, and `details`, one JSON text with everything else. The other details are only ever shown for one photo, so they need no columns of their own.
- `media` owns both columns. Nothing reads them yet, so add no function for reading them.
- Location is private. Keep it only in the database: never in logs, thumbnails, previews or the API. Showing it is decided with the info screen.
- Update [architecture.md](../architecture.md), which says that reading metadata is not implemented.
- Tests create their own photos with made-up camera data and location. Development databases are not upgraded: delete `.dev-data` after this change.

## Done when

- After `enqueue` and `run`, a photo with camera data has all the details above in the database, including a location south of the equator or west of Greenwich.
- A rotated photo is saved with the width and height as people see it.
- A photo with no camera data gets its width and height, and the rest stays empty.
- A photo with broken camera data still gets its thumbnail and preview.
- A changed photo gets the details of the new version. Until then it has none.
- The thumbnail and preview still contain no camera data or location, and the originals are unchanged.
- Existing checks pass. Update the row in [features.md](../features.md) with the delivered behavior and PR.
