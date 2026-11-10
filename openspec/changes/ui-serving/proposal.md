# Proposal: ui-serving

> **Draft, not approved.** This material was moved out of `walking-skeleton` to keep that change within one day. Finish it with `/opsx:propose ui-serving` (scope, files, validation, forbidden list, tasks) before anyone implements it.

**Area:** non-core, with one security rule that gets core-level review: path containment when serving UI files. The user reads those tests in full.

## Why

After `walking-skeleton`, the UI is served only by the Vite dev server. The Docker image has no Vite: the backend must serve the built UI on the same port as the API (docs/architecture.md, "URLs"). Addresses such as `/library/{dirId}` must get `index.html`, so the UI's router can handle them, and no request may ever read a file outside the UI directory.

## What Changes

- `create_app` takes a UI directory. When it is given, every non-API `GET` and `HEAD` gets a file from that directory or its `index.html`.
- A not-found route for unknown `/api` paths, so they get a JSON 404 and never the UI.
- `create_app_from_env`, which reads `PI_GALLERY_UI_DIR`.
- The public-route list gains the UI route and the API not-found route.

## Capabilities

### New Capabilities

- `ui-serving`: how the web process splits paths between the API and the UI, and how it serves the built UI without ever serving files outside it.

### Modified Capabilities

- `access-control`: the requirement "Public routes are listed explicitly" gains the API's not-found answer and the UI's files and `index.html`. Its scenario gains a built UI and the calls `GET /` and `GET /library/abc123`, which both get 200 with `index.html` while the check refuses every caller. The delta spec for this is still to be written.

## Open points for the full proposal

- Where it sits in the order: before `launcher` (which reads the UI directory from the environment) and before `docker-image` (the first user of the built UI).
- A missing file under `/assets/` currently gets `index.html` with status 200. After an upgrade, a phone with a cached `index.html` would ask for an old script and get HTML. Decide whether such paths get 404, and which cache headers `index.html` and the hashed assets get.
- By-hand check from the old task: build the UI, start the backend with `PI_GALLERY_UI_DIR=frontend/dist`, open `/library/x`, and see "Backend connected".
