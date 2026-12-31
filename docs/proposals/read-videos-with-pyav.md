# Read videos with PyAV

## Goal

Make the Docker image much smaller and keep the Raspberry Pi 4 responsive while it indexes videos. We need only one picture and one date from each video, but the `ffmpeg` program for that adds 430 MB to the image.

PyAV is a Python package with the `ffmpeg` libraries built in. It takes 63 MB and is installed like Pillow. Picamera2, the Raspberry Pi camera library, and Home Assistant use it too.

## What to implement

1. The `video` task starts a separate process for each video, `process_video.py`, as the `photo` task does with `process_photo.py`.
2. The process opens the video with PyAV, reads its date and takes the frame at 1 second, or the first frame when the video is shorter.
3. Pillow turns the frame upright, crops it to 400 × 400 and saves it as WebP.
4. The process prints the date. The Indexer moves the thumbnail into place and saves the date, as today.
5. Reading the video and converting the frame use one thread, so three of the four processor cores stay free.
6. Photo and video processes run at the lowest priority. When Web or another service needs the processor, it goes first.
7. The `ffmpeg` program is removed from the Docker image and `scripts/setup.sh`.

What people see does not change: the same videos get a thumbnail, with the same date and play icon. Existing thumbnails stay and are not made again.

**Tried on a Mac with 187 real phone videos, including HEVC and rotated ones**

| | `ffmpeg` today | PyAV |
| --- | --- | --- |
| Thumbnails made | 187 | 187 |
| Dates found | 187 | 187 |
| Memory, average | 144 MB | 80 MB |
| Memory, highest | 192 MB | 103 MB |

Speed on the Pi is not known yet. Reading only key frames, a longer time limit and a hard memory limit wait until we have measured there.

## Guidelines

- One new dependency: `av`, version 19 or later. Versions 17 and 18 have a bug with Python 3.14.
- Use the ready-made package. Nothing is compiled in the Docker build or on the Pi.
- Photos and videos have the same structure. The task finds the file, runs the process, moves the images into place and writes to the database. The process does all the work on the file and prints the result as JSON.

  | | Task | Process |
  | --- | --- | --- |
  | Photo | `photo_task.py`, no change | `process_photo.py`, no change |
  | Video | `video_task.py`, only starts the process | `process_video.py`, new, the only file that uses PyAV |

- A broken video cannot harm the Indexer, because it is opened only in the process. The time limit stays at 60 seconds.
- The process may read only the local file, never network addresses.
- Colours must stay as exact as today; the existing colour test covers this.
- Set the low priority in the one function that runs tools, so photos and videos both get it.
- No database or API change.
- ADR-0006 names `ffmpeg` and `ffprobe`. Change it to name PyAV, and say why.
- Update [architecture.md](../architecture.md). Tests make their videos without the `ffmpeg` program.

## Done when

- The existing video tests pass: H.264 and HEVC, rotated, very short, damaged, too slow, with and without a date.
- A test shows that photo and video processes run at the lowest priority.
- Neither the code, the setup script nor the Docker image needs the `ffmpeg` program.
- The Docker image check on CI still processes the sample video. The PR reports how much smaller the image is.
- The 187 videos are processed again with the finished code, and the PR reports the memory used.
- Existing checks pass. Update the row in [features.md](../features.md) with the delivered behavior and PR.
