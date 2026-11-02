# ADR-0006: Image and video processing with pyvips and ffmpeg

- **Status:** Proposed
- **Date:** 2026-11-01
- **Area:** core

## Context

The indexer creates, for every supported media file, a square thumbnail (cropped like the iPhone Photos grid, right way up) and, for photos, an uncropped preview image sized for phone screens; a video's thumbnail comes from a frame. This must run on a Pi 4 with 4 GB RAM without starving it, and the output must be small enough for mobile data. iPhone photos are often in Display P3. Supported videos are H.264; HEVC and others are unsupported and skipped. The app does no transcoding.

## Decision

- **Photos:** pyvips with pyvips-binary (prebuilt libvips for macOS ARM64 and Linux ARM64; fallback: libvips from apt in the image). The thumbnail is one call doing shrink-on-load, auto-rotate and centre crop. The preview image is the same without crop. Colours are converted to sRGB. Output is WebP.
- **Videos:** ffprobe decides supported (H.264) or unsupported (e.g. HEVC) by codec, not extension; for supported videos ffmpeg extracts one frame for the thumbnail. No transcoding. ffprobe and ffmpeg run with a time limit, so a corrupt file can't hang a worker.
- **To confirm by a spike on the Pi** with about 50 real photos: time and peak memory per photo, WebP encode time, 1 vs 2 workers. JPEG is the fallback if WebP encoding is too slow. The output format is one setting; switching it regenerates thumbnails and preview images in the background through the queue ([ADR-0004](0004-generic-task-queue-on-sqlite.md)).

## Alternatives considered

- **Pillow:** works, but uses more memory and is slower on large JPEGs; remains the fallback if pyvips causes trouble.
- **ImageMagick:** slower and more memory-hungry than libvips.
- **AVIF output:** smaller files, but encoding is too slow on a Pi.

## Consequences

- libvips streams and shrinks on load, keeping peak memory per worker low; `VIPS_CONCURRENCY=1` per worker ([ADR-0005](0005-process-model-launcher-web-workers.md)) keeps CPU use predictable.
- ffmpeg (with ffprobe) is a runtime dependency on the Mac (Homebrew) and in the image (apt) ([ADR-0007](0007-dev-mode-image-and-tests.md)).
- The spike result may change the default format (JPEG) or the default of `INDEXER_WORKERS` (2). Changing a default is a small code change; an installation can already choose either value through its settings.
- Thumbnail size and quality targets are set in the thumbnail change against the vision's success criteria.
