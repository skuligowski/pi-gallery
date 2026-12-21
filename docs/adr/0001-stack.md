# ADR-0001: Python backend and React frontend

- **Status:** Accepted
- **Date:** 2026-11-01
- **Area:** non-core

## Decision

Use Python 3.14, FastAPI and Uvicorn for the backend. Use React, TypeScript and Vite for the frontend.

Keep them as separate projects. They communicate only through the HTTP API described in [ADR-0003](0003-api-contract.md).

Use CSS Modules written in LESS, without CSS-in-JS. Choose a compatible UI component library when the first feature needs one.

## Why

The owner prefers Python. FastAPI provides request validation and an API description from the same code. Python also fits media processing and possible future tagging work.

Using Node everywhere would save one toolchain, but does not fit the owner's preference. Go and Rust add complexity we do not need for a family gallery.

## Trade-offs

We maintain Python and Node tooling. Use uv, Ruff, Pyright and pytest for Python; TypeScript, Biome and Vitest for the frontend. Check real memory and processing costs on the Pi rather than assuming they will fit.
