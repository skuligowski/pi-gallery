# pi-gallery — Vision

> Owner: the user (Phase 1.1). Agents read this file but do not edit it.

## Problem

Our family takes a lot of photos and videos on our phones. More than 15,000 of them are already stored on a drive attached to a Raspberry Pi at home, organised in folders by year, month and event. The drive is backed up, so storage and safety are solved.

What hurts is access: **we can't browse those photos from our phones when we're away from home.** Today the only way to see a picture is to be on the home network and open the original file, which is slow and awkward on a phone.

The immediate goal is simple: open a browser on a phone, anywhere in the world, and browse the family photo archive quickly, as thumbnails first, without waiting for full-size originals to download.

pi-gallery is built for our setup first (see [Reference setup](#reference-setup)), but for any family that keeps its photos on a drive attached to a Raspberry Pi and wants the same thing.

## Users

- **Who:** members of one family. Nobody else. There are two roles:
  - **Family member:** browses, previews and downloads. Uses the shared family password.
  - **Admin:** everything a family member can do, plus running the gallery: triggering indexing and watching its progress. Uses a separate admin password.
- **Where:** mostly on phones (iPhone and Android), on mobile data or someone else's Wi-Fi, away from home. Sometimes on a laptop at home.
- **What they do:** browse an event ("Holidays 2023 / August / Croatia"), scroll through thumbnails, open photos full screen, swipe through them, watch a video, check when or with which phone a photo was taken, download an original to share or keep, and send each other links to a folder or a photo.
- **Who runs it:** the admin (one family member) installs and maintains it on the Raspberry Pi and triggers indexing.

## Key capabilities

Grouped into three milestones, in delivery order. Each milestone ends with something the family can actually use; each capability becomes one or more ≤1-day changes. **Nothing is exposed to the internet before M2 is done.**

### M1: Browse at home

Usable on the home network. There is no login yet, so every M1 user can do everything, including indexing; the admin-only rules apply from M2.

1. **Virtual drives.** A virtual drive is a name for a physical location where photos are stored (for example "Family Photos" → the host's photo folder). Each drive is mounted into the app as a Docker volume. Users see the list of all virtual drives and pick one.
   - **Unavailable drive.** If a drive disappears (e.g. the USB drive is disconnected, so its folder is missing or empty while the index still has files for it), it is shown as unavailable instead of empty. Indexing skips it and deletes nothing from the index; thumbnails and preview images are kept. When the drive is back, everything works again without re-indexing.
2. **Folder navigation.** Inside a drive, the structure mirrors the real directories exactly, whatever they are; the app assumes no particular layout (such as year/month folders). Users move down into folders and back up. A folder view is built when it is opened, from two sources: the live folder contents on disk and the index. New folders and files therefore appear as soon as they are on the drive; items the indexer hasn't processed yet show a default icon instead of a thumbnail. Navigation never requires indexing: a freshly installed gallery can be browsed before the indexer has ever run.
3. **Links to any place.** Every folder and every file opened in the preview has a meaningful URL, e.g. `/library/{dirId}` for a folder and `/library/{dirId}/IMG_2212.jpg` for a file in the preview. Pasting a link opens exactly that place: the folder, with that file's preview open (once the preview exists in M3). From M2, a user who isn't logged in logs in first and then lands on the link. `{dirId}` is a unique id of a directory rather than its path. It is opaque: it reveals nothing about the folder's path or name, and nobody can guess it or work out a folder's id from its path. The same folder always has the same id, also after an upgrade or after the app's data has been rebuilt, so saved links keep working. A folder that is moved or renamed on disk is treated as a new folder and gets a new id, so old links to it stop working. Like any new folder, it shows up at its new place right away, with default icons until the next indexing run creates its thumbnails.
4. **Thumbnail grid.** A folder shows its subfolders and its photos and videos as a grid of square thumbnails, cropped like the iPhone Photos grid and shown the right way up (the rotation flag in the file is respected). Thumbnails come from the index, never from the originals on the fly. The grid loads thumbnails lazily as the user scrolls, so folders with hundreds or thousands of items stay fast. Users can sort by creation date (the default: date taken from the camera data, or the file date when that is missing) or by name.
5. **Indexer, triggered manually.** Indexing is started from the app (by the admin, from M2). For every supported photo and video it reads the metadata and creates a square thumbnail and, for photos, a medium-size preview image; for videos the thumbnail comes from a frame of the video.
   - **Background:** indexing can take hours, so it runs in the background. Closing the app or logging out doesn't stop it, and browsing stays responsive while it works.
   - **Survives restarts:** if the Pi reboots or the process is killed, indexing continues from where it stopped once the app is back, without being started again and without redoing finished work.
   - **Incremental:** a new run only does work for new and changed files, and removes index entries for files that were deleted.
6. **Indexer progress.** The whole indexing queue is visible at any time, including after logging back in: how much work is waiting, running, done and failed, what is being processed now, and overall progress. A file that fails (e.g. a corrupt file) is not retried automatically: it is marked as failed and listed with the file and the reason, and can be retried manually.

### M2: Safe to open to the internet

After M2, the gallery can be exposed through the reverse proxy.

7. **Login with two roles.** The whole gallery is behind a login. The shared family password gives the family member role; a separate admin password gives the admin role. Admin-only actions (indexing and its progress, capabilities 5 and 6) are hidden from and refused to family members. The login must withstand the public internet: protection against password guessing, and sessions that keep the family logged in on their phones.
8. **Safe file access.** No request can read anything outside the virtual drives (e.g. through `../` in a path or a link), and nothing can write to the drives. Every file, thumbnail and preview image is served only to a logged-in user.

### M3: Nice to use

The everyday gallery.

9. **Full-screen preview.** Tapping a thumbnail opens the item full screen without losing the scroll position of the grid. Photos are shown as the medium-size preview image: sized for phone screens, uncropped, right way up, and much smaller than the original. In the preview, users move to the next and previous item. Closing the preview (X) returns to the grid, scrolled to the item that was last shown.
10. **Photo details, on demand.** The preview shows the photo itself, not its details. When users ask for them (e.g. by tapping an info icon), they see the camera information stored in the file (date taken, camera/phone model, exposure, dimensions, location if present). The preview screen's exact layout and controls are worked out in their own change.
11. **Video playback.** Videos from iPhones (MOV) and Android phones (MP4) play in the browser, streamed from the original without conversion.
12. **Download original.** From the preview, users can download the original, unmodified file.
13. **Unsupported files.** Unsupported media gets its placeholder tile and "Preview not available" screen with a download button, as described under Supported media.

### Supported media

Supported means a browser can show it natively, without conversion on the Pi.

- Photos: JPG.
- Videos: MOV and MP4 with H.264 video.
- **Unsupported media** (HEIC, HEVC video, RAW, other formats) still appears, so a folder always shows everything in it. In the grid it is a placeholder tile with a file-type icon and the file name. Opening it shows "Preview not available" with a download button for the original; next/previous move past it as usual. The indexer records these files without a thumbnail and counts them as unsupported, not failed. Whether a video is supported depends on its codec, not its extension.
- **Non-media files** (e.g. iPhone `.AAE` edit files, `.DS_Store`, `Thumbs.db`) are hidden.

iPhones record HEIC and HEVC by default; families who want everything previewable set their iPhones to "Most Compatible" (Settings → Camera → Formats).

## Non-goals

- **Not a multi-user or multi-tenant system.** There is one owner, the family. Only two fixed roles (family member, admin), with no individual user accounts and no per-user permissions.
- **Not another personal cloud.** No endless options, plugins or settings. It does one thing: browse the archive.
- **Not a general media server.** It does not try to support every device, format or way of deploying. It targets a Raspberry Pi behind a reverse proxy, and the formats listed above.
- **Not a photo manager.** The app never modifies, moves, renames, uploads or deletes files on the drives. Access to the photo drives is read-only.
- **Not a backup solution.** Backing up the drives is the owner's job, outside this app (until the roadmap item below).
- **No format conversion.** The app does not transcode videos or convert photos; it only serves formats browsers play natively (see Supported media).
- **Not a phone sync tool.** Getting photos from phones onto the drive happens outside the app.

## Constraints

- **Hardware:** the minimum target is a Raspberry Pi 4 with 4 GB RAM, running 24/7 alongside other home services. The app must be lightweight in CPU and memory when idle and must not starve the Pi while indexing. Faster hardware just makes it faster.
- **Storage:** photos live on a drive attached to the Pi, typically a USB drive. The app's own data (index, thumbnails, preview images) is stored in a separate volume, never on the photo drives. Thumbnails and preview images are spread over many subfolders (named by the first characters of a hash), so that no single folder holds tens of thousands of files.
- **Network:** remote users come in over the home internet connection, whose upload speed can be much lower than the home network on other setups. On the phone side, mobile data is often slow. Thumbnails and preview images must be small enough to feel fast on mobile data.
- **Exposure:** the gallery is reachable from the public internet over HTTPS. Security of the login and of file access (no way to read files outside the virtual drives) is a hard requirement.
- **Browsers:** Brave is the primary browser and is used daily. The gallery also works in current Safari on iPhone and Chrome on Android.
- **Language:** the UI is in English only.
- **Packaging:** one Docker image for ARM64 (Raspberry Pi), easy to install with docker-compose. Other architectures are out of scope for now.
- **Configuration:** everything is set at install time, without changing code: each mounted volume becomes a virtual drive with a name, and the family and admin passwords are provided to the container (e.g. via environment variables).
- **Upgrades:** upgrading means pulling a new image version and restarting; no manual steps. The app's data volume is kept, saved links keep working, and if a new version needs thumbnails, preview images or metadata regenerated, it does that in the background while the gallery stays usable.
- **Hosting:** the app runs behind a reverse proxy that terminates HTTPS (nginx, Caddy, Traefik, …). The gallery image serves plain HTTP and knows nothing about SSL or certificates. It must work correctly behind the proxy, e.g. use the forwarded client address when limiting login attempts.
- **Scale:** built for tens of thousands of photos and videos on a home drive, and a handful of concurrent users at most.
- **Stack:** the UI is a React web app used in mobile browsers. The backend technology is open and is decided in ADR-0001.

## Success criteria

Measured on the [reference setup](#reference-setup), from a phone on a mobile connection.

- **Opening a folder of 200 items:** the first screen of thumbnails is visible within 2 seconds; the rest load as the user scrolls.
- **Opening the full-screen preview:** the preview image is visible within 2 seconds.
- **While indexing:** both targets above still hold, and the Pi's other services keep running normally.

## Reference setup

The setup pi-gallery is built and tested against. Performance and behaviour are measured on it.

- **Hardware:** Raspberry Pi 4 with 4 GB RAM, running 24/7 as the home media centre.
- **Storage:** 2 TB USB drive, backed up, with photos under `/media/photos/[year]/[month]/[event_name]/`.
- **Library:** more than 15,000 photos and videos, growing by a few thousand a year.
- **Phones:** iPhones set to "Most Compatible" (JPG + H.264); Android phones (JPG + MP4).
- **Hosting:** services run with docker-compose behind an nginx container that proxies traffic and terminates SSL with Let's Encrypt certificates. pi-gallery is one more service behind it.
- **Network:** 1 Gbps home network; 1 Gbps internet connection in both directions, so the uplink is not the bottleneck for remote access.

## Future roadmap

Not part of the first version; listed so early decisions don't block them.

1. **Albums with share links.** The admin selects photos, from any folders on any drive, and creates an album: a new entity that collects the selected photos under a secret link. Anyone who knows the link (e.g. `/album/{token}`) can view the album without a password, for a limited time (default 2–3 days, configurable). The admin can order the album's photos manually.
   - _For the architecture now:_ access isn't only "family password or admin password". A link token that grants access to a specific set of photos must fit into the design later without reworking login.
   - _Security (hard requirement):_ an album link grants access only to the photos in that album, including their thumbnails, preview images and downloads, never to other files, even in the same folder.
2. **AI auto-tagging.** Recognise people in photos and tag them automatically. This may need more computing power than a Pi 4 with 4 GB provides.
3. **Cloud backup.** Automatic backup to Microsoft (OneDrive) or Google cloud storage.

## Open questions

- **Folder sorting.** Subfolders are sorted by name for now. Should they follow the chosen sort too (e.g. newest first by the dates of the photos inside)?
- **To decide later:**
  - **Sessions:** how long they last, logout, and what happens to sessions when a password changes.
  - **Operations:** logs, a health check for docker-compose.
  - **Starting indexing twice:** what happens when the admin starts indexing while it is already running.
  - **Test media:** the sample photos and videos that e2e tests run against.

## Notes for the architecture step

Implementation ideas that came up while writing this vision. They are input for step 1.2 (`docs/architecture.md` and ADRs) and are moved there, then removed from here.

- **`{dirId}` is calculated, not random.** It is a keyed hash (HMAC) of a fixed per-drive key plus the folder's normalised relative path (Unicode normalised, so the same visible name always gives the same id). The key is generated automatically on first start and kept in the data volume; no admin setup. Same path + same key → same id, which is why ids survive rebuilds.
- **`dirId → path` lookup.** A hash can't be reversed, so the index keeps a persistent `dirId → path` table. Browsing fills it live: listing a folder calculates and stores the ids of its subfolders, so any link a user could have copied is resolvable. The scan task fills it for every folder it walks. An in-memory cache on top is fine.
- **Indexer queue (the owner's preferred design).** Indexing is a persistent queue of tasks, processed one at a time. A **scan task** walks the virtual drives for new, changed and deleted folders and files; for each new or changed photo or video it enqueues a **thumbnail task**, and it removes entries for deleted files. A thumbnail task (one per file) reads the metadata and creates the thumbnail and preview image. The progress view shows these tasks. The architect may change details (e.g. processing two thumbnail tasks at once if the Pi 4 handles it) as long as capabilities 5 and 6 hold.
- **Upgrades.** In the first version all app data is derived (rebuildable from the drives plus the key), so a version that changes the data format may simply rebuild it through the indexing queue. Once albums exist, they are data that can't be rebuilt and need automatic migrations, with a backup taken before migrating. Images are published with version tags.
