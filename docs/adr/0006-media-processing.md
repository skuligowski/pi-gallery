# ADR-0006: Process media with pyvips and ffmpeg

- **Status:** Accepted
- **Date:** 2026-11-01
- **Area:** core

## Decision

Use pyvips for photos, ffprobe to inspect video codecs, and ffmpeg to extract video thumbnail frames. Never modify originals or transcode videos.

- Support JPG photos and H.264 video in MOV/MP4 files. Unsupported media is listed but its processing task is skipped.
- Make square, centre-cropped thumbnails and uncropped photo previews sized for phones. Respect rotation and convert output colours to sRGB.
- Start with WebP output and `VIPS_CONCURRENCY=1`. Read metadata while processing.
- Use pyvips-binary where supported; system libvips is the fallback. Add ffmpeg to the image and the Mac development setup when video processing is introduced.
- Run media work in a temporary subprocess with a deadline. The Indexer owns the task and database writes; the subprocess only reads the original and produces temporary output.

## Why

libvips can process images in pieces and decode them at reduced size, which fits the Pi's memory limits. ffmpeg already handles video inspection and frame extraction.

Keep Pillow as a fallback if pyvips causes problems. Do not add ImageMagick or AVIF encoding without a measured need.

## Trade-offs

Measure about 50 representative photos on the Pi: processing time, peak memory, output size and one versus two Indexers. This benchmark is required, not a result we already have. If WebP is too slow, use JPEG; changing output settings queues regeneration.

Choose dimensions, quality and timeouts in the processing changes. Safe output publication is described in the [architecture](../architecture.md#thumbnails-and-preview-images).
