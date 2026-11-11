# Design: ui-serving

> **Draft, not approved.** These decisions were written for `walking-skeleton` and moved here unchanged. The headings keep their old numbers. Check them against the code that `walking-skeleton` actually produced before using them.

## Decisions

### 4. App factory and route order (as designed before the split)

`app.main.create_app(ui_dir: Path | None = None) -> FastAPI` builds the app with `FastAPI(docs_url=None, redoc_url=None, openapi_url=None)`; `app.openapi()` still works for the contract script. Routes are registered in this order:

1. **Public API router:** `GET /api/health`.
2. **Protected API router:** has the access check as a router-wide dependency. It is empty in this change.
3. **API not-found route:** `/api` and `/api/{rest:path}`, for all methods, public, left out of the contract. It answers 404 `{"detail": "Not Found"}`. Because it comes after the API routers, it only catches what they don't match.
4. **UI route** (only when `ui_dir` is given): `/{path:path}`, `GET` and `HEAD`, public, left out of the contract. Because it accepts only `GET` and `HEAD`, Starlette answers other methods on its paths with 405.

`app.main.create_app_from_env()` is a no-argument factory for `uvicorn --factory`. It reads `PI_GALLERY_UI_DIR` and passes it on. Validating the rest of the configuration is the `launcher` change's job.

`ui_dir` is resolved once when the app is created. A directory that doesn't exist or lacks `index.html` raises `ValueError` naming the directory (spec: ui-serving, "An unusable UI directory stops start-up").

### 5. Serving UI files: reject anything that can't be safe, then resolve and check containment

The UI route works on the raw request path (`request.scope["path"]`, which Starlette has already percent-decoded), not on the matched path parameter. It answers with `index.html` unless every step below passes:

1. Strip exactly one leading `/`. Reject the path if what remains is empty, starts with `/` (an absolute path; `Path(root) / "/etc/passwd"` would be `/etc/passwd`), contains a NUL character, or has a `..` segment.
2. `(ui_root / rel).resolve(strict=True)`, catching `OSError`, `ValueError` and `RuntimeError`. This follows symlinks, so a symlinked file or directory that leads outside resolves to a path outside.
3. Accept only if the resolved path `is_relative_to(ui_root)` (the resolved root) and `is_file()`. Then send a `FileResponse`.

Step 1 makes the common attacks cheap to reject and easy to read. Steps 2 and 3 are the real guarantee: even if step 1 missed a case, a path that resolves outside the root is never served.

Testing (spec: ui-serving): httpx, which TestClient uses, removes `.` and `..` segments before sending. So the literal-`..` and absolute-path scenarios call the ASGI app directly with a hand-built HTTP scope. The test also asserts that the raw path still contains `..`, so it can't pass without exercising the check.

Rejected:
- Starlette's `StaticFiles(html=True)`: it serves `index.html` only for directories, so `/library/abc` would get 404.
- `StaticFiles` plus a 404 handler that returns `index.html`: a 404 handler would also catch unknown `/api` paths.
- Containment by string prefix (`str(path).startswith(str(root))`): `/ui-evil` starts with `/ui`.

## Risks / Trade-offs

- [The UI route is security-relevant (path traversal)] → Decision 5, scenarios that send raw paths, user review of those tests in full, and `/security-review` on the PR.
