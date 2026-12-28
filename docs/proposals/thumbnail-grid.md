# Thumbnail grid

## Goal

Show the photos of a directory as a grid of thumbnails, inspired by the iPhone Photos app. This is the first time the family sees pictures in the gallery. Opening a photo full screen is a separate feature.

## What to implement

**The directory page**

```text
┌──────────────────────────┐
│ Drives / Photos / 2024   │
│                          │
│ 📁 07 Summer           › │
│ 📁 08 Holidays in        │
│    Croatia with Grandma› │
│                          │
│ ┌──────┐┌──────┐┌──────┐ │
│ │photo ││photo ││photo │ │
│ └──────┘└──────┘└──────┘ │
│ ┌──────┐┌──────┐┌──────┐ │
│ │photo ││  ▶   ││  ▢   │ │
│ │      ││clip… ││scan… │ │
│ └──────┘└──────┘└──────┘ │
└──────────────────────────┘
```

- Subdirectories stay as full-width rows at the top, so long names have space and wrap. The path, "Loading…", the messages and the sorting by name stay as they are.
- Photos and videos follow as a grid of squares with a 2-pixel gap. A phone shows three in a row, from one edge of the screen to the other. A wider window shows more in a row, at about the same size.
- A photo with a thumbnail shows only the picture, without its name.
- A video, or a photo without a thumbnail, shows an icon and its name. A long name is shortened. If a thumbnail cannot be loaded, its square shows the same icon and name.
- The squares cannot be opened yet.

**The API**

- Each file in `GET /api/directories/{directoryId}` gets a new field, `thumbnailUrl`: the address of its thumbnail, or `null` when there is no up-to-date one.
- A new route sends the image: `GET /api/directories/{directoryId}/files/{name}/thumbnail`. When there is no thumbnail, it answers `404`.

**Keeping it fast**

1. The browser loads only the thumbnails on or near the screen, and the others while scrolling.
2. The address contains the photo's modification time, for example `…/thumbnail?v=1735400000`. The browser may therefore keep a thumbnail for a year. When the photo changes, the address changes and the new thumbnail is loaded.
3. Every square has its final size before its picture arrives, so the page does not jump.

A new or changed photo shows the icon until the Indexer has made its thumbnail and the page is opened again.

These parts wait for later proposals: opening a photo full screen, dark mode, returning to the old scroll position after Back, sorting by date taken, cover photos for directories, and thumbnails for videos.

## Guidelines

- The backend builds the complete address. The UI uses `thumbnailUrl` as it is and never builds one.
- Compare the size and modification time from the live listing with the ones in `media_files`. Give an address only when they are equal and the thumbnail is ready. Read the thumbnails of a whole directory with one query.
- The image route finds the file with `thumbnail_path()` from `media`. It does not read the drive or the database, so hundreds of requests stay cheap.
- Register the route on the protected router. The browser may keep the image, but shared caches may not (`Cache-Control: private`), because login comes later. A `404` is not kept.
- File names can contain any character, such as `#`, `?`, `%` or Polish letters. Encode them in the address.
- Use the browser's own `loading="lazy"` and CSS grid. No new dependencies.
- Give each picture its file name as alternative text for screen readers.
- Regenerate `openapi.json` and the TypeScript types. No database change.
- The browser tests run the Indexer on the sample library before they start.

## Done when

- A browser test opens `07 Summer` and sees the thumbnail of `beach.jpg` loaded as a picture.
- At a phone's width, three squares fit in a row and the page does not scroll sideways. At a laptop's width there are more in a row.
- Subdirectories come before the grid, and a directory with only subdirectories or only photos shows just that part.
- A video, a HEIC photo and a photo that was not indexed yet show an icon and their name. So does a photo whose thumbnail fails to load.
- After a photo changes, its `thumbnailUrl` is `null` until the Indexer has run again, and then it is a different address.
- A file name with special characters gets a working address.
- An unknown directory, an unknown file and a photo without a thumbnail answer `404`. The route refuses callers when the access check refuses.
- Existing checks pass, including the contract check. Update [features.md](../features.md) with the delivered behavior and PR.
- After merging, a directory with 200 photos is opened on a phone from the Pi. The goal from the [vision](../vision.md) is the first screen within 2 seconds.
