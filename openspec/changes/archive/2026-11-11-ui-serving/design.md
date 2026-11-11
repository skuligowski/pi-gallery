# Design

## Context

See proposal.md for why. `create_app` adds the health router and one protected router with `include_router`. This design relies on ADR-0007 (the image holds the built UI and one backend process) and ADR-0002 (the UI is not part of the API contract). No new ADR is needed.

## Goals / Non-Goals

**Goals:** the backend serves the built UI with as little own code as possible, and can never serve a file outside the UI folder.

**Non-Goals:** cache headers, checking the rest of the configuration, an e2e test against the built UI.

## Decisions

### 1. Use Starlette's file server, with a fallback to `index.html`

1. `app/ui.py` holds one small class, `UiFiles`, built on Starlette's `StaticFiles`.
2. `StaticFiles` finds the file for a request and refuses any path that leaves its folder. That includes `..` in the path and links that point outside.
3. When it finds no file, it answers "not found". `UiFiles` catches that and answers with `index.html` instead.
4. One exception keeps the "not found" answer: paths under `assets/`.

The file server accepts only GET and HEAD, which is all a browser needs to load the UI.

Tried in a scratch script against this Starlette version (1.10.0), with a secret file next to the UI folder:

| Request | Answer |
|---|---|
| `/`, `/library/abc123` | 200, `index.html` |
| `/assets/app.js` | 200, the file |
| `/assets/old.js` (missing) | 404 |
| `/api/nope` | 404, JSON |
| `/api/health` | 200, the health answer |
| `/api/health/` | redirect to `/api/health`, as without the UI |
| a POST-only API route called with GET | 405, as without the UI |
| `/..%2fsecret.txt`, a raw `/assets/../../secret.txt` | 200, `index.html` |
| `/assets/link.txt` (a link to the secret file) | 404 |

Rejected:
- Our own route that builds the file path and checks it in three steps. It is the kind of code that is easy to get wrong, and its tests needed hand-built raw requests.
- `StaticFiles` plus an app-wide "not found" handler that returns `index.html`. That handler would also catch unknown `/api` paths.

### 2. The UI is added last, and only when the setting is there

1. `create_app` reads `PI_GALLERY_UI_DIR` from the environment.
2. When it is set, `create_app` adds `UiFiles` for that folder at `/`, through a small class `UiMount` that never takes a path under `/api`. So every `/api` request is answered by the API router alone, exactly as without the UI: an unknown path gets a JSON 404, a wrong method gets 405.
3. When it is not set, nothing is added.

A folder that does not exist makes `StaticFiles` fail at start-up with an error that names the folder. We add no check of our own.

Rejected: a second factory function (`create_app_from_env`) next to a `ui_dir` parameter. Two ways to start the app for one setting.

### 3. Access: the UI's files are public

The UI is added outside the protected router, so its files need no caller. That is wanted: the login page must load first.

The access test finds routes in the generated contract. The UI is not in the contract, so the test does not see it. That is fine for this one case, because the UI serves only files from its own folder and never runs a handler of ours. Every API route still has to be in the contract.

### 4. Tests

All 5 scenarios are integration tests in pytest: a temporary UI folder, `PI_GALLERY_UI_DIR` set with pytest's `monkeypatch`, and FastAPI's `TestClient`.

No e2e test is added. The existing one covers the journey "open the start page" through Vite. An e2e test against the built UI would need a UI build inside the gate. It comes with `docker-image`. Until then the by-hand check in the proposal covers it.

## Risks / Trade-offs

- [We trust Starlette to keep requests inside the folder] → scenario "A path that leads outside the UI folder" tests it with our own setup, and `/security-review` runs on the PR because the change serves files from disk.
- [A UI address that starts with `assets/` or `api/` would get 404] → the UI has no such addresses (docs/architecture.md, "URLs").
- [`index.html` gets no cache headers yet] → listed as out of scope. It matters first when the image is used from a phone.
