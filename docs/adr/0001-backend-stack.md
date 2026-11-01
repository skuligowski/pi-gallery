# ADR-0001: Python + FastAPI backend, React + TypeScript (Vite) UI

- **Status:** Proposed
- **Date:** 2026-11-01
- **Area:** non-core

## Context

The vision fixes the UI as a React web app used in mobile browsers and leaves the backend technology open. The backend runs 24/7 on a Raspberry Pi 4 with 4 GB RAM next to other home services, serves directory listings, thumbnails and preview images, and runs the indexer (image decoding/encoding with libvips, video frames with ffmpeg). The roadmap includes AI auto-tagging, which may run on another machine. One person directs and agents implement, so strong static checks and fast feedback matter more than raw performance.

## Decision

The backend is Python 3.12 with FastAPI, served by uvicorn. Python tooling: uv (environments, dependencies, running), ruff (lint and format), pyright in strict mode (typecheck), pytest (tests). The UI is React + TypeScript built with Vite, tested with vitest. Backend and UI are separate projects (`backend/`, `frontend/`) joined only by the HTTP API contract ([ADR-0002](0002-api-contract-code-first-openapi.md)).

## Alternatives considered

- **TypeScript/Node everywhere:** one toolchain and language, and sharp is a good libvips binding. Rejected because the user prefers Python, values a clean backend/UI separation so the UI can be rewritten later without touching the backend, Python fits the AI roadmap (tagging models and libraries are Python-first), and FastAPI gives typed request/response models and a generated OpenAPI contract out of the box.
- **Go:** low memory and a single static binary. Rejected because libvips bindings go through cgo, which makes cross-building for Linux ARM64 painful.
- **Rust:** best resource use. Rejected as overkill for a handful of concurrent users; slower iteration for agent-implemented changes.

## Consequences

- Two toolchains (Python via uv, Node for the UI) must be set up in `scripts/check.sh`, CI and the Dockerfile; the walking skeleton wires both.
- pyright strict and TypeScript give agents fast, mechanical feedback after every edit (`check.sh fast`).
- Python processes cost more idle memory than Go or Rust; acceptable at this scale, to be confirmed by the Pi spike ([ADR-0006](0006-image-and-video-processing.md)).
- An AI worker in Python can later reuse the queue ([ADR-0004](0004-generic-task-queue-on-sqlite.md)).
