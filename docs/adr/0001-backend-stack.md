# ADR-0001: Python + FastAPI backend, React + TypeScript (Vite) UI

- **Status:** Accepted
- **Date:** 2026-11-01
- **Amended:** 2026-11-04, before any code was written: Python 3.12 → 3.14, so the project starts on a version with full bug-fix support. The user approved editing this accepted ADR as a one-time exception.
- **Area:** non-core

## Context

The vision says the UI is a React web app used in mobile browsers. It leaves the backend technology open. The backend runs all the time on a Raspberry Pi 4 with 4 GB RAM, next to other home services. It serves directory listings, thumbnails and preview images, and it runs the indexer (decoding and encoding images with libvips, taking video frames with ffmpeg). The roadmap includes AI tagging, which may run on another machine. One person directs and agents write the code, so strong automatic checks and fast feedback matter more than top speed.

## Decision

The backend is Python 3.14 with FastAPI, run by uvicorn. Python tools: uv (environments, dependencies, running), ruff (lint and format), pyright in strict mode (type checks), pytest (tests). The UI is React and TypeScript, built with Vite and tested with vitest. UI styles are CSS Modules written in LESS (`*.module.less`, with `less` as a development dependency), without CSS-in-JS. The UI component library is chosen in the first UI change and must work with that styling. Backend and UI are separate projects (`backend/`, `frontend/`), connected only by the HTTP API contract ([ADR-0002](0002-api-contract-code-first-openapi.md)).

## Alternatives considered

- **TypeScript/Node for everything:** one language and one set of tools, and sharp is a good libvips library for Node. Rejected because:
  - the user prefers Python;
  - the user wants a clean split between backend and UI, so the UI can be rewritten later without touching the backend;
  - Python fits the AI roadmap, because most tagging models and libraries are made for Python first;
  - FastAPI gives typed request and response models and generates an OpenAPI contract without extra work.
- **Go:** low memory use and a single program file. Rejected because the libvips libraries for Go need cgo (calling C from Go), which makes building for Linux ARM64 from another machine painful.
- **Rust:** the best use of CPU and memory. Rejected as more than a handful of users needs, and agents make changes more slowly in it.

## Consequences

- Two sets of tools (Python with uv, Node for the UI) must be set up in `scripts/check.sh`, CI and the Dockerfile. The walking skeleton (the first, smallest change that runs end to end) sets up both.
- pyright strict and TypeScript give agents fast, automatic feedback after every edit (`check.sh fast`).
- Python processes use more memory while idle than Go or Rust would. That is acceptable at this scale; the Pi spike, a short performance test on the Pi, will confirm it ([ADR-0006](0006-image-and-video-processing.md)).
- A future AI worker written in Python can use the same queue ([ADR-0004](0004-generic-task-queue-on-sqlite.md)).
