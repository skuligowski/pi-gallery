# Video playback

## Goal

Let people watch a video in the viewer, straight from the original file and without converting it. Today the viewer shows only a small square picture of it.

## What to implement

**In the viewer**

1. A video opens like a photo: its whole, uncropped picture fills the screen, with a large play button in the middle. A video without a picture shows its icon and name, with the same button. Nothing of the video is loaded yet, so swiping past videos uses little data.
2. Tapping the button starts the video with sound, in the same place and shape as the picture.
3. The browser's own controls are used: pause, move to another moment, sound and full screen.
4. Moving to another file or closing the viewer stops the video and its loading. Coming back shows the picture again.
5. When the browser cannot play the video, it shows "This browser cannot play this video". Moving to the next file still works.

The left and right arrow keys still move between files, also while a video plays. In the grid, tapping a video opens the viewer, as today.

**In the Indexer**

The `video` task also makes a preview, as the `photo` task does: uncropped, at most 1600 pixels, never enlarged, WebP. It comes from the same frame as the thumbnail, so the video is still read only once. `previewUrl` is then set for videos too.

**In the API**

1. A new address sends the original file, unchanged: `/api/directories/{directoryId}/files/{name}/original`. It works for photos and videos.
2. The browser can ask for any part of the file. This is needed to start quickly and to move to another moment, because phones write the index of a video at its end.
3. Every file in a directory gets a new field, `originalUrl`, with this complete address. It does not depend on the Indexer, so a new video can be played at once. The viewer uses it only to play videos; downloading will use it later.

**Tried with real phone videos on a Mac**

| | Safari's engine (WebKit) | Chrome's engine (Chromium) |
| --- | --- | --- |
| H.264 in MOV and MP4 | Plays and seeks | Plays and seeks |
| HEVC in MOV | Plays and seeks | Sound only, no picture |

These parts wait for later proposals: a download button, smaller versions of videos for slow connections, and showing the length.

## Guidelines

- No new dependencies and no database change. FastAPI's `FileResponse` already sends parts of a file, and the player is the browser's own `<video>`.
- Find the file with `library.resolve_file`, which accepts only files listed in the directory. A file that is not listed gives 404. Errors never contain a path.
- Videos processed before this change have no preview. Development databases are not upgraded: delete the app data and run the Indexer again.
- The preview of a video uses the same code in the viewer as the preview of a photo.
- The address contains the version of the file, as for thumbnails.
- Sound without a picture counts as "cannot play": check that the video has a width when its details have loaded.
- Do not guess from the file name or format whether a video can be played. Let the browser try.
- Originals are only read. They contain everything the camera saved, including the location, so anyone who can open the gallery can get it. Login comes with its own proposal, so until then keep the gallery on the home network.
- Regenerate `openapi.json` and the UI types. Update [architecture.md](../architecture.md), where video seeking is listed as not decided.

## Done when

- After `enqueue` and `run`, a video has an upright, uncropped preview that is never enlarged and contains no location.
- In the viewer, moving from a photo to a video shows both in their full shape, and the video has a play button.
- In a browser test, a user opens the sample video, plays it, and its picture and time move.
- The API sends the whole original of a photo and a video, and a requested part of it. An unknown file, a hidden file and an unknown directory give 404.
- No video data is requested before the play button is tapped.
- Moving to another file stops the video.
- A video that cannot be played, or has only sound, shows the message, and next and previous still work.
- Swiping, turning the phone, and closing with one step back work as before.
- Existing checks pass. Update the row in [features.md](../features.md) with the delivered behavior and PR.
