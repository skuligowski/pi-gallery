# Full-screen photo viewer

## Goal

Tap a photo in the grid, see it full screen, and swipe through the rest of the directory. Photos must open fast on a phone, so the viewer shows a medium-size preview image and never loads the original.

## What to implement

**The viewer**

```text
┌──────────────────────────┐
│                        ✕ │
│                          │
│                          │
│ ┌──────────────────────┐ │
│ │                      │ │
│ │        photo         │ │  ← swipe →
│ │                      │ │
│ └──────────────────────┘ │
│                          │
│                          │
└──────────────────────────┘
```

- Tapping a square opens that file over the grid, on a black background. The whole photo is visible, not cropped.
- Swiping left or right shows the next or previous file, in the same order as the grid. It stops at the first and last file.
- On a laptop, the left and right arrow keys and two arrow buttons do the same. The buttons are hidden on touch screens.
- ✕, the Escape key and the browser's Back button close the viewer. The grid is where the user left it, moved only when needed to show the last viewed file.
- While a preview is loading, its place shows the thumbnail, enlarged.
- Videos, and photos without a preview, show the same icon and name as in the grid.

**Addresses**

- Each open file has its own address: `/library/{directoryId}/IMG_2212.jpg`. Opening a copied link shows that file, with its directory behind it.
- Swiping changes the address but adds nothing to the browser history, so one Back always closes the viewer.
- If the file no longer exists, the viewer says "This file is not available" and can be closed.

**Preview images**

1. The task that makes a thumbnail also makes the preview, from the same reading of the photo.
2. The preview is a WebP image, at most 1600 pixels on its longer side, uncropped and the right way up, in normal screen colours. It contains no camera data or location. A smaller photo is not enlarged.
3. The photo is recorded as ready only when both images are saved. If one fails, the task fails and the next scan tries again.

**The API**

- Each file in `GET /api/directories/{directoryId}` gets a new field, `previewUrl`: the complete address of its preview, or `null` when there is no up-to-date one.
- A new route sends the image: `GET /api/directories/{directoryId}/files/{name}/preview`. It works like the thumbnail route: `404` when there is no preview, and browsers keep the image until the photo changes.

These parts wait for later proposals: zooming with two fingers, photo details, playing videos, downloading originals, sorting by date taken, and dark mode for the other pages.

## Guidelines

- No new dependencies. Swiping uses the browser's own sideways scrolling with snapping, and the viewer is a native `<dialog>`, which handles focus and Escape.
- Load only the open photo and its two neighbours. The next photo is then usually ready before the swipe, and a directory with thousands of photos stays light.
- Opening, swiping and closing must not load the directory again. The directory page stays in place under the viewer.
- 1600 pixels fills the width of an iPhone held upright at full sharpness. Save with WebP quality 75, as for thumbnails.
- Store previews as `previews/3f/3fa2….webp`, next to `thumbnails/` and with the same file name. No database change: `has_thumbnail` now means that both images are ready.
- Update [architecture.md](../architecture.md), which describes one file for each photo.
- Development databases are not upgraded. Delete `.dev-data` after this change, because photos that already have a thumbnail would not get a preview.

## Done when

- After `enqueue` and `run` on the sample library, every photo with a thumbnail also has a preview: uncropped, upright, at most 1600 pixels, without camera data.
- Changing a photo and scanning again replaces both images. A damaged photo gets neither, and fails with a reason.
- Tapping a photo opens its preview. Swiping, the arrow keys and the buttons move through the files in grid order.
- ✕, Escape and Back close the viewer, and the last viewed file is visible in the grid.
- Opening a copied link shows the same file, also when its name has spaces, `#`, `?`, `%` or non-English letters.
- Videos and photos without a preview show their icon and name. A missing file shows the message.
- A browser test covers one journey: open a photo, go to the next one, close, and see the grid again.
- Existing checks pass. Update the row in [features.md](../features.md) with the delivered behavior and PR.
- After merging, about 50 real photos are measured on the Pi: time and memory per photo, preview size, and whether a photo opens within 2 seconds on a phone.
