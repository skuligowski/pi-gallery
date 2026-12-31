# Video thumbnails

## Goal

Show videos in the grid as a picture from the video, with a small play icon, instead of a grey tile. Also read when each video was taken, so a copied video no longer lands on the day of the copy.

## What to implement

**In the grid**

- A video with a thumbnail looks like a photo, with a small play icon in the corner.
- A video without a thumbnail keeps today's tile: an icon and its name.
- The viewer shows the same square picture with the play icon. Playing the video waits for its own proposal.

**In the Indexer**

1. A scan queues a `video` task for every video that is new, changed or failed before.
2. The task reads the date from the video with `ffprobe`.
3. `ffmpeg` takes the frame at 1 second, because the first frame is often dark or blurred. A shorter video uses its first frame.
4. The frame is turned upright and cropped to a 400 × 400 WebP, the same as a photo's thumbnail.
5. The thumbnail is saved first. Then the video is marked as processed, together with its date.

A video that cannot be read, or takes longer than 60 seconds, fails alone with a reason. The next scan tries it again, as with photos.

**Which videos**

Every video that `ffmpeg` can read gets a thumbnail, including HEVC, which newer iPhones record by default and some browsers cannot play. Whether a video can be played is decided in the playback proposal.

**The date**

- iPhones save the time on the phone's clock. It is stored like a photo's: `2024-07-12T14:03:22`.
- Many other phones save only UTC. It is stored with `Z`: `2024-07-12T12:03:22Z`. The page already sorts both forms correctly.
- A missing or senseless date, such as 1904 or 1970, stays empty, and the file date is used.

These parts wait for later proposals: playing videos, showing their length, a large preview, and their camera and location.

## Guidelines

- `ffmpeg`, which includes `ffprobe`, is the only new dependency. Install it in the Docker image and, in `scripts/setup.sh`, on CI. On a Mac, the script only says how to install it when it is missing. Report how much the Docker image grows.
- `ffmpeg` and `ffprobe` are already separate processes, so the Indexer runs them directly with the time limit. They may read only local files, never network addresses.
- Reuse the photo task's way of saving: temporary file, move into place, flush, then the database.
- No database or API contract change. `previewUrl` must stay empty for videos, because they have no preview.
- Videos are never changed or converted.
- Location inside videos is not read, saved or logged.
- HDR videos, which newer iPhones record, may get paler colours in the thumbnail. Accept this for now.
- ADR-0006 says that unsupported videos, such as HEVC, are skipped. Change that sentence to match this proposal. The same wording in the vision is for its owner to change.
- Update [architecture.md](../architecture.md). Tests make their own short videos with `ffmpeg`.

## Done when

- After `enqueue` and `run`, H.264 and HEVC videos have an upright, square thumbnail in the grid, with a play icon.
- A video shorter than 1 second gets a thumbnail too.
- A video with a date inside is sorted by it, for both forms of date. One without a date uses the file date.
- A damaged video fails alone, keeps its icon and name, and is tried again by the next scan.
- An unchanged video is not processed again; a changed one is.
- The thumbnail contains no camera data or location, and the original is unchanged.
- The Docker image can run `ffmpeg` and `ffprobe`.
- Existing checks pass. Update the row in [features.md](../features.md) with the delivered behavior and PR.
