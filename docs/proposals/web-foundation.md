# Web foundation

## Goal

Run a small Web application that serves the API and built frontend on one port, with a start page showing whether the backend answers.

## What to implement

- `GET /api/health` returns HTTP 200 with `status: "ok"` and the installed application's version. This reports that Web is running; it does not check drives or indexing.
- The start page shows `pi-gallery` and `Checking backend…` while its request is pending, `Backend connected (version <version>)` on success, or `Backend unreachable` after a network error or unsuccessful HTTP response.
- With `PI_GALLERY_UI_DIR` set, serve built frontend files from that directory. Other non-API paths fall back to `index.html`, except missing `/assets/` files, which return 404.
- Unknown `/api` paths return JSON 404, never the frontend page. Without a UI directory, Web serves only the API.
- Keep served files inside the configured UI directory, including when a request uses encoded parent paths or a symlink points outside it.

Gallery browsing, thumbnails and the viewer are separate features. Returning `index.html` for `/library/abc123` does not mean directory browsing exists.

## Guidelines

- Use FastAPI and its Starlette file server; do not build filesystem paths from request strings yourself. See [app/main.py](../../backend/app/main.py) and [app/ui.py](../../backend/app/ui.py).
- Keep the frontend in React and TypeScript with LESS CSS Modules. During development, Vite serves it and forwards `/api` to Web.
- Read backend response types from the generated [API contract](api-contract.md). Command startup belongs to [application entrypoints](application-entrypoints.md).

## Done when

- [Health integration tests](../../backend/tests/integration/test_health_check.py) verify the response and package version.
- [Frontend tests](../../frontend/src/pages/StartPage.test.tsx) cover network failure and HTTP 500 without displaying a version.
- [Browser tests](../../frontend/e2e/health-check.e2e.ts) show the connected start page in Chromium and WebKit.
- [UI-serving integration tests](../../backend/tests/integration/test_ui_serving.py) cover real assets, page fallback, missing assets, API 404 responses and protection of files outside the UI directory.
