# ADR-0006: Image and video processing with pyvips and ffmpeg

- **Status:** Proposed
- **Date:** 2026-11-01
- **Area:** core

## Context

For every supported media file, the indexer creates a square thumbnail (cut like the iPhone Photos grid and turned the right way up). For photos, it also creates a preview image that is not cut and is sized for phone screens. A video's thumbnail is made from one frame of the video. This must run on a Pi 4 with 4 GB RAM without using up its memory or CPU, and the files must be small enough for mobile data. iPhone photos often use the Display P3 colour space. Supported videos are H.264; HEVC and other formats are unsupported and skipped. The app never converts videos to another format.

## Decision

- **Photos:** pyvips with pyvips-binary, which brings a ready-built libvips for macOS ARM64 and Linux ARM64. The fallback is libvips from apt in the image. The thumbnail is made by one call that decodes the photo at a smaller size straight away, turns it the right way up and cuts out the centre. The preview image is made the same way without cutting. Colours are converted to sRGB. The output is WebP.
- **Videos:** ffprobe decides whether a video is supported (H.264) or unsupported (for example HEVC) by its codec, not by its file extension. For a supported video, ffmpeg takes one frame for the thumbnail. Videos are never converted. ffprobe and ffmpeg always run with a time limit, so a broken file can't block a worker forever.
- **Confirmed by a spike on the Pi** (a short test with about 50 real photos): time and peak memory per photo, WebP encoding time, and 1 versus 2 workers. If WebP encoding is too slow, JPEG is used instead. The output format is one setting. Changing it creates all thumbnails and preview images again in the background, through the queue ([ADR-0004](0004-generic-task-queue-on-sqlite.md)).

## Alternatives considered

- **Pillow:** works, but uses more memory and is slower on large JPEGs. It stays the fallback if pyvips causes problems.
- **ImageMagick:** slower and uses more memory than libvips.
- **AVIF output:** smaller files, but encoding is too slow on a Pi.

## Consequences

- libvips processes an image in pieces and decodes it at a smaller size from the start, so each worker's peak memory stays low. `VIPS_CONCURRENCY=1` per worker ([ADR-0005](0005-process-model-launcher-web-workers.md)) keeps CPU use predictable.
- ffmpeg (with ffprobe) must be installed on the Mac (Homebrew) and in the image (apt) ([ADR-0007](0007-dev-mode-image-and-tests.md)).
- The spike may change the default format (to JPEG) or the default of `INDEXER_WORKERS` (to 2). Changing a default is a small code change; an installation can already choose either value in its settings.
- Thumbnail size and quality targets are set in the thumbnail change, based on the vision's success criteria.
