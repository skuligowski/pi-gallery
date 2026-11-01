# pi-gallery — Vision

> Owner: the user (Phase 1.1). Agents read this file but do not edit it.

## Problem

Our family takes a lot of photos and videos on our phones. More than 15,000 of them are already stored on a drive attached to a Raspberry Pi at home, organised in directories by year, month and event. The drive is backed up, so storage and safety are solved.

What hurts is access: **we can't browse those photos from our phones when we're away from home.** Today the only way to see a picture is to be on the home network and open the original file, which is slow and awkward on a phone.

The immediate goal is simple: open a browser on a phone, anywhere in the world, and browse the family photo archive quickly, as thumbnails first, without waiting for full-size originals to download.

pi-gallery is built for our setup first (see [Reference setup](#reference-setup)), but for any family that keeps its photos on a drive attached to a Raspberry Pi and wants the same thing.

## Glossary

These terms are used with exactly this meaning in the vision, specs, tests and code.

- **Drive:** a named location with photos, mounted into the app as a Docker volume (e.g. "Family Photos"). It has a fixed id and a display name, both set at install time.
- **Library:** all drives together, as browsed in the app (`/library/…`).
- **Directory:** a directory on a drive, mirrored exactly in the library. A directory view is read live from disk and combined with the index.
- **`{dirId}`:** the opaque id of a directory, used in links. Same directory in the same place → same id.
- **Sample library:** the small set of drives with sample media files kept in the repository, used by development mode and tests.
- **Media file:** a photo or video file on a drive. It is either **supported** (shown in the browser as is) or **unsupported** (listed, but not shown). See [Supported media](#supported-media).
- **Non-media file:** any other file (e.g. `.AAE`, `.DS_Store`). Hidden.
- **Thumbnail:** the small square image of a media file, shown in the grid.
- **Preview image:** the medium-size, uncropped image of a photo, shown in the Viewer.
- **Viewer:** the full-screen screen that shows one media file at a time.
- **Date taken:** when a photo or video was taken, read from the camera data in the file. When that is missing, the **file date** is used instead.
- **Index:** what the app knows about media files beyond the directory listing: metadata, thumbnails, preview images. Stored in app data.
- **Indexer:** the component that builds the index. One start of it is an **indexing run**.
- **Queue / task:** the indexer's work is a queue of tasks. A task is **waiting**, **running**, **done**, **failed** or **skipped** (unsupported file).
- **Family member / Admin:** the two roles (see [Users](#users)). **User** means either.
- **App data:** the app's own volume, separate from the drives: index, thumbnails, preview images.

## Users

- **Who:** members of one family. Nobody else. There are two roles:
  - **Family member:** browses, views and downloads. Uses the shared family password.
  - **Admin:** everything a family member can do, plus running the gallery: installing and maintaining it on the Raspberry Pi, starting indexing and watching its progress. Uses a separate admin password.
- **Where:** mostly on phones (iPhone and Android), on mobile data or someone else's Wi-Fi, away from home. Sometimes on a laptop at home.
- **What they do:** browse an event ("Holidays 2023 / August / Croatia"), scroll through thumbnails, open photos full screen, swipe through them, watch a video, check when or with which phone a photo was taken, download an original to share or keep, and send each other links to a directory or a photo.

## Key capabilities

Grouped into three milestones, in delivery order. Each milestone ends with something the family can actually use; each capability becomes one or more ≤1-day changes. **The reverse proxy does not expose pi-gallery to the internet until M2 is done.**

### M1: Browse at home

Usable on the home network. There is no login yet, so every user can do everything, including indexing; the admin-only rules apply from M2.

1. **Drives.** Users see the list of all drives and pick one.
   - **Unavailable drive:** if a drive disappears (e.g. the USB drive is disconnected, so its directory is missing or empty while the index still has files for it), it is shown as unavailable instead of empty. Indexing skips it and deletes nothing from the index. When the drive is back, everything works again without re-indexing.
2. **Directory navigation.** Inside a drive, the structure mirrors the real directories exactly, whatever they are; the app assumes no particular layout (such as year/month directories). Users move down into directories and back up.
   - **Live:** new directories and files appear as soon as they are on the drive. Media files the indexer hasn't processed yet show a default icon instead of a thumbnail.
   - **No indexing required:** a freshly installed gallery can be browsed before the indexer has ever run.
3. **Links to any place.** Every directory and every media file open in the Viewer has its own URL, which can be copied and pasted.
   - **Format:** `/library/{dirId}` for a directory, `/library/{dirId}/IMG_2212.jpg` for a file open in the Viewer.
   - **Opening a link** shows exactly that place: the directory, with that file open in the Viewer. From M2, a user who isn't logged in logs in first and then lands on the link.
   - **`{dirId}`** reveals nothing about the directory's path or name, and can't be guessed or worked out from the path. It stays the same across upgrades and rebuilds of app data, so saved links keep working.
   - **Moved directory:** a directory that is moved or renamed on disk counts as a new directory with a new `{dirId}`; old links to it stop working. It shows up at its new place right away, with default icons until the next indexing run.
4. **Thumbnail grid.** A directory shows its subdirectories (by name) and its media files as a grid of square thumbnails, cropped like the iPhone Photos grid and shown the right way up (the rotation flag in the file is respected). Thumbnails come from the index, never from the originals on the fly. Thumbnails load as the user scrolls, so directories with thousands of media files stay fast. Users can sort media files by date taken (the default) or by name.
5. **Viewer.** Tapping a thumbnail opens the media file in the Viewer without losing the scroll position of the grid. Photos are shown as their preview image: sized for phone screens, uncropped, right way up, much smaller than the original. Users move to the next and previous media file. Closing the Viewer (X) returns to the grid, scrolled to the media file that was last shown. Until M3, videos and unsupported files show their tile image in the Viewer.
6. **Indexer, started manually.** An indexing run is started from the app (by the admin, from M2). For every supported media file it reads the metadata and creates its thumbnail and, for photos, its preview image; a video's thumbnail comes from a frame of the video.
   - **Background:** an indexing run can take hours. Closing the app or logging out doesn't stop it, and browsing stays responsive while it works.
   - **Survives restarts:** if the Pi reboots or the process is killed, the run continues where it stopped once the app is back, without being started again and without redoing done tasks.
   - **Incremental:** a new run only does work for new and changed media files, and removes index entries for deleted ones.
7. **Indexer progress.** The queue is visible at any time, from any device: how many tasks are waiting, running, done, failed and skipped, which task is running now, and overall progress. A failed task (e.g. a corrupt file) is not retried automatically: it is listed with the file and the reason and can be retried manually.

### M2: Safe to open to the internet

After M2, the gallery can be exposed through the reverse proxy. With M1, this fully meets the goal: browsing and viewing photos from anywhere.

8. **Login with two roles.** The whole gallery is behind a login. The family password gives the family member role; the admin password gives the admin role. Admin-only actions (capabilities 6 and 7) are hidden from and refused to family members. The login must withstand the public internet: protection against password guessing, and sessions that keep the family logged in on their phones.
9. **Safe file access.** No request can read anything outside the drives (e.g. through `../` in a path or a link), and nothing can write to the drives. Every media file, thumbnail and preview image is served only to a logged-in user.

### M3: Nice to use

10. **Photo details, on demand.** The Viewer shows the photo, not its details. When users ask for them (e.g. by tapping an info icon), they see the camera information stored in the file: date taken, camera/phone model, exposure, dimensions, location if present.
11. **Video playback.** Supported videos play in the Viewer, streamed from the original without conversion.
12. **Download original.** From the Viewer, users can download the original, unmodified file.
13. **Unsupported files in the Viewer.** An unsupported media file opens as "Preview not available" with a download button for the original.

### Supported media

Supported means a browser can show it as is, without conversion on the Pi.

- **Supported:** JPG photos; MOV and MP4 videos with H.264. Whether a video is supported depends on its codec, not its extension.
- **Unsupported** (HEIC, HEVC video, RAW, other formats): still listed, so a directory always shows everything in it. In the grid it is a placeholder tile with a file-type icon and the file name; the Viewer moves past it with next/previous as usual. The indexer creates no thumbnail for it; its task is skipped, not failed.
- **Non-media files:** hidden.

## Non-goals

- **Not a multi-user or multi-tenant system.** There is one owner, the family. Only two fixed roles, with no individual user accounts and no per-user permissions.
- **Not another personal cloud.** No endless options, plugins or settings. It does one thing: browse the archive.
- **Not a general media server.** It does not try to support every device, format or way of deploying. It targets a Raspberry Pi behind a reverse proxy, and the formats listed above.
- **Not a photo manager.** The app never modifies, moves, renames, uploads or deletes files on the drives.
- **Not a backup solution.** Backing up the drives is the admin's job, outside this app (until the roadmap item below).
- **No format conversion.** The app does not transcode videos or convert photos.
- **Not a phone sync tool.** Getting photos from phones onto the drive happens outside the app.

## Constraints

- **Hardware:** the minimum target is a Raspberry Pi 4 with 4 GB RAM, running 24/7 alongside other home services. The app must be lightweight in CPU and memory when idle and must not starve the Pi during an indexing run.
- **Storage:** drives are typically USB drives attached to the Pi. App data is a separate volume; the app never writes to the drives.
- **Network:** on other setups the home upload speed can be low, and on the phone side mobile data is often slow. Thumbnails and preview images must be small enough to feel fast on mobile data.
- **Exposure:** from M2, the gallery is reachable from the public internet over HTTPS. Capabilities 8 and 9 are hard requirements.
- **Browsers:** Brave is the primary browser and is used daily. The gallery also works in current Safari on iPhone and Chrome on Android.
- **Language:** the UI is in English only.
- **Packaging:** one Docker image for ARM64 (Raspberry Pi), easy to install with docker-compose. Other architectures are out of scope for now.
- **Configuration:** everything is set at install time, without changing code: each mounted volume becomes a drive with a fixed id and a display name (renaming the display name never breaks links), and the family and admin passwords are provided to the container (e.g. via environment variables).
- **Upgrades:** upgrading means pulling a new image version and restarting; no manual steps. App data is kept, saved links keep working, and if a new version needs thumbnails, preview images or metadata regenerated, it does that in the background while the gallery stays usable.
- **Hosting:** the app runs behind a reverse proxy that terminates HTTPS (nginx, Caddy, Traefik, …). The image serves plain HTTP and knows nothing about SSL or certificates. It must work correctly behind the proxy, e.g. use the forwarded client address when limiting login attempts.
- **Scale:** built for tens of thousands of media files on a home drive, and a handful of concurrent users at most.
- **Development:** the app runs locally on a MacBook in a development mode, without building a Docker image or deploying to the Pi. The repository contains a small **sample library**: one or more drives with a few nested directories and a handful of media files. Development mode and the e2e tests use it as their drives. It covers the cases this vision describes (supported and unsupported media, non-media files, a rotated photo, nested directories, names with non-English characters) and is made only of files that are safe to commit: no personal photos, no GPS locations.
- **Stack:** the UI is a React web app used in mobile browsers. The backend technology is open and is decided in ADR-0001.

## Success criteria

Measured on the [reference setup](#reference-setup), from a phone on a mobile connection.

- **Opening a directory of 200 media files:** the first screen of thumbnails is visible within 2 seconds; the rest load as the user scrolls.
- **Opening the Viewer:** the preview image is visible within 2 seconds.
- **During an indexing run:** both targets above still hold, and the Pi's other services keep running normally.

## Reference setup

The setup pi-gallery is built and tested against. Performance and behaviour are measured on it.

- **Hardware:** Raspberry Pi 4 with 4 GB RAM, running 24/7 as the home media centre.
- **Storage:** 2 TB USB drive, backed up, with photos under `/media/photos/[year]/[month]/[event_name]/`.
- **Library:** more than 15,000 media files, growing by a few thousand a year.
- **Phones:** iPhones set to "Most Compatible" (JPG + H.264); Android phones (JPG + MP4).
- **Hosting:** services run with docker-compose behind an nginx container that proxies traffic and terminates SSL with Let's Encrypt certificates. pi-gallery is one more service behind it.
- **Network:** 1 Gbps home network; 1 Gbps internet connection in both directions.

## Future roadmap

Not part of the first version; listed so early decisions don't block them.

1. **Albums with share links.** The admin selects photos, from any directories on any drive, and creates an album: a collection of the selected photos under a secret link. Anyone who knows the link (e.g. `/album/{token}`) can view the album without a password, for a limited time (default 2–3 days, configurable). The admin can order the album's photos manually.
   - _For the architecture now:_ access isn't only "family password or admin password". A link token that grants access to a specific set of photos must fit into the design later without reworking login.
   - _Security (hard requirement):_ an album link grants access only to the photos in that album, including their thumbnails, preview images and downloads, never to other files, even in the same directory.
2. **AI auto-tagging.** Recognise people in photos and tag them automatically. This may need more computing power than a Pi 4 with 4 GB provides.
3. **Cloud backup.** Automatic backup to Microsoft (OneDrive) or Google cloud storage.

## Open questions

To be decided in the change that needs them:

- **Directory sorting:** subdirectories are sorted by name for now; should they follow the chosen sort too? (grid change)
- **Sessions:** how long they last, logout, and what happens to sessions when a password changes. (login change)
- **Starting indexing twice:** what happens when an indexing run is started while one is already running. (indexer change)
- **Operations:** logs, a health check for docker-compose. (walking skeleton)

## Notes for the architecture step

Implementation ideas that came up while writing this vision. They are input for step 1.2 (`docs/architecture.md` and ADRs) and are moved there, then removed from here.

- **`{dirId}` is calculated, not random.** It is a keyed hash (HMAC) of the drive's fixed id plus the directory's normalised relative path (Unicode normalised, so the same visible name always gives the same id). The HMAC key is an **installation secret**, generated automatically on first start and kept in app data; no admin setup. Same drive id + same path + same secret → same `{dirId}`, which is why ids survive rebuilds.
- **`dirId → path` lookup.** A hash can't be reversed, so the index keeps a persistent `dirId → path` table. Browsing fills it live: listing a directory calculates and stores the ids of its subdirectories, so any link a user could have copied is resolvable. The scan task fills it for every directory it walks. An in-memory cache on top is fine.
- **Indexer queue (preferred design of the vision's author).** An indexing run is a persistent queue of tasks, processed one at a time. A **scan task** walks the drives for new, changed and deleted directories and media files; for each new or changed media file it enqueues a **thumbnail task**, and it removes index entries for deleted files. A thumbnail task (one per media file) reads the metadata and creates the thumbnail and preview image. The progress view shows these tasks. The architect may change details (e.g. processing two thumbnail tasks at once if the Pi 4 handles it) as long as capabilities 6 and 7 hold.
- **Thumbnail storage.** Thumbnails and preview images are spread over many subdirectories of app data (named by the first characters of a hash), so that no single directory holds tens of thousands of files.
- **Upgrades.** In the first version all app data is derived (rebuildable from the drives plus the installation secret), so a version that changes the data format may simply rebuild it through the queue. Once albums exist, they are data that can't be rebuilt and need automatic migrations, with a backup taken before migrating. Images are published with version tags.
