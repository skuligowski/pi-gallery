# Proposal: ui-serving

**Area:** non-core, with one part that protects data: files outside the UI folder must never be served. The user reads that test in full.

## Why

Today only the Vite dev server serves the UI. The Docker image will have no Vite, so the backend must serve the built UI on the same port as the API (docs/architecture.md, "URLs"). This change adds that, so `docker-image` can use it.

## What Changes

**Task:** when the backend is given a folder with the built UI, it serves that folder next to the API.

1. **Setting.** The backend reads the folder from the environment variable `PI_GALLERY_UI_DIR`. Without it, nothing changes: the backend serves only the API, as in development today.
2. **UI files.** A request for a file in the folder gets that file.
3. **UI addresses.** Any other address, such as `/library/abc123`, gets `index.html`, so the UI's own router can show the right page.
4. **API stays API.** An unknown path under `/api` gets a JSON 404, never the UI.
5. **Missing asset.** A missing file under `/assets/` gets 404, not `index.html`. Otherwise a phone with an old cached page would ask for an old script and get HTML.

**Scope in:** the five points above, their tests, one sentence in docs/architecture.md.

**Scope out:** cache headers, the Docker image, the launcher, any change to the UI itself, an e2e test against the built UI (it comes with `docker-image`, the first real user).

### Expected files

| File | Change |
|---|---|
| `backend/app/ui.py` | new, about 20 lines: the file server with the `index.html` fallback |
| `backend/app/main.py` | adds the UI when `PI_GALLERY_UI_DIR` is set |
| `backend/tests/integration/test_ui_serving.py` | new: 5 tests |
| `docs/architecture.md` | the "URLs" sentence: files are served, and a missing asset gets 404 |

### Validation

- `scripts/check.sh full` passes locally and in CI.
- Each of the 5 scenarios has one integration test.
- Checked by hand once: build the UI, start the backend with `PI_GALLERY_UI_DIR=frontend/dist`, open `/` and `/library/x`, and see "Backend connected (version 0.1.0)". The result goes into the PR.

### Submit

Branch `change/ui-serving`, Conventional Commits, one PR.

### Forbidden

- No own code that builds file paths from the request. The framework's file server does that (design.md, decision 1).
- No change to `openapi.json`: the UI is not part of the API contract.
- No change to `.github/`, `.claude/`, `scripts/` or `docs/adr/`.
- No change in `frontend/`.

### New dependencies

None. The file server is part of Starlette, which FastAPI already brings.

## Capabilities

### New Capabilities

- `ui-serving`: how the backend serves the built UI next to the API, without ever serving a file outside the UI folder.

### Modified Capabilities

- `access-control`: the requirement "Routes need an allowed caller unless they are public" now names the UI's files as public too. Its two scenarios stay as they are.

## Impact

- Backend: `app.main` and a new module `app.ui`. No API route, model or response changes.
- Access: the UI's files are public on purpose. The login page must load before anyone has logged in.
- Development and e2e: no change. They run without `PI_GALLERY_UI_DIR`.
- Next changes: `launcher` and `docker-image` set `PI_GALLERY_UI_DIR`.
