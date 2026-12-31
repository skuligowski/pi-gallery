# ADR-0006: Process media with Pillow and PyAV

- **Status:** Accepted
- **Date:** 2026-11-01
- **Area:** core

## Decision

Use Pillow for photos. Use PyAV, a Python package with the ffmpeg libraries built in, to read the date and one frame of a video. Never modify originals or transcode videos.

- Support JPG photos, and make a thumbnail of every video that PyAV can read, whether or not browsers can play it. Other photo formats are listed but not processed.
- Make square, centre-cropped thumbnails and uncropped photo previews sized for phones. Respect rotation and convert output colours to sRGB.
- Read JPGs at reduced size, but at least twice the size of the output, then shrink them with the Lanczos filter.
- Start with WebP output. Read metadata while processing.
- Install PyAV and Pillow from their ready-made packages. Do not install the ffmpeg program.
- Run media work in a temporary subprocess with a deadline. The Indexer owns the task and database writes; the subprocess only reads the original and produces temporary output.

## Why

Pillow can decode JPGs at reduced size, which fits the Pi's memory limits. It is one well-known dependency with ready-made builds for the Pi and the Mac. PyAV reads the same videos as ffmpeg and takes 63 MB, while the ffmpeg program from Debian adds 430 MB to the image.

pyvips made JPG thumbnails with the same speed and quality in a test on a Mac, but needs a second package with the libvips library. It is better with large PNG and TIFF files, which we do not support. Use it if Pillow turns out too slow or needs too much memory on the Pi. Do not add ImageMagick or AVIF encoding without a measured need.

## Trade-offs

Measure about 50 representative photos on the Pi: processing time, peak memory, output size and one versus two Indexers. This benchmark is required, not a result we already have. If WebP is too slow, use JPEG; changing output settings queues regeneration.

Choose dimensions, quality and timeouts in the processing changes. Safe output publication is described in the [architecture](../architecture.md#thumbnails-and-preview-images).
