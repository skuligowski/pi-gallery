# Design: walking-skeleton

## Context

Nothing is built. The repository has docs, OpenSpec, Claude Code hooks, `scripts/check.sh` (lint, typecheck and test are stubs that pass) and a CI job that only installs OpenSpec. The stack and layout are fixed by:

- ADR-0001: Python 3.14 + FastAPI; React + TypeScript + Vite; CSS Modules in LESS.
- ADR-0002: code-first contract; committed `openapi.json` and TypeScript types.
- ADR-0007: layout `backend/<module>/`, development mode, test levels. ADR-0004 and ADR-0007 name the queue module `taskqueue` (PR #6, which this change assumes is merged).

docs/architecture.md leaves three things to this change: the frontend lint tool, where the e2e and contract checks run in `scripts/check.sh`, and the health check. Logs move to the `launcher` change, and the compose health check to `docker-image` (proposal, "Split").

## Goals / Non-Goals

**Goals:**
- Every later change can add a route, a page or a module and get real feedback from the hooks and CI without touching the gates again.
- The two security rules that every later route depends on (the access check and path containment for UI files) are in place, with tests that would fail if they were missing.

**Non-Goals:**
- Process supervision, signals, configuration from environment variables, logging setup (`launcher`).
- Production packaging (`docker-image`).
- Any decision about routing, data fetching or a component library in the UI.

## Decisions

### 1. Backend layout: top-level module packages, installed with hatchling

`backend/` is a uv project named `pi-gallery`, version 0.1.0, `requires-python = ">=3.14,<3.15"`. Its modules are top-level packages as in ADR-0007; this change adds only `backend/app/`. The project is built with hatchling (`[tool.hatch.build.targets.wheel] packages = ["app"]`) and installed into `backend/.venv` in editable mode by `uv sync`. Each later module change adds its package to that list.

Why installed rather than run from the source directory: the health check reads the version from package metadata (`importlib.metadata.version("pi-gallery")`), and the tests, uvicorn and the contract script import `app` the same way from any working directory.

Rejected: a `pi_gallery` parent package under `src/` (the user prefers renaming the one module that clashed with the standard library, `queue` → `taskqueue`); a non-packaged uv project (no package metadata for the version, and imports would depend on the working directory).

Accepted risk: `app` is a generic top-level name. A dependency that ships its own top-level `app` package would clash. That's unlikely, and it would show up at once as an import error in the tests.

### 2. Gates in `scripts/check.sh`

| Gate | Backend | Frontend |
| --- | --- | --- |
| `lint` | `ruff check`, `ruff format --check` | `biome ci` |
| `typecheck` | `pyright` (strict) | `tsc --noEmit` (strict) |
| `test` | `pytest` | `vitest run` |
| `contract` | `python -m app.contract --check` | `node scripts/check-api-types.mjs` |
| `spec` | `openspec validate --all --strict` (unchanged) | |
| `e2e` | | `playwright test` (Chromium and WebKit) |

- **`fast`** stays `lint` + `typecheck`. It runs after every edit, so it must be fast and must not fail just because an edit is half done.
- **`contract` is not in `fast`.** While a model is being edited, `openapi.json` is out of date until it is regenerated, and the after-edit hook would fail on every intermediate step.
- **`all`** = `lint`, `typecheck`, `test`, `contract`, `spec`, `e2e`, cheapest first. CI and the stop hook run it.
- **`check.sh` never installs or downloads anything.** It runs in the after-edit hook (120 s limit), which `.claude/settings.json` allows without asking. Installing there could leave `node_modules` half-deleted when the hook is killed, break a running Vite server, and run package install scripts without the permission prompt that installs normally get. Instead:
  - Backend commands use `uv run --frozen --no-sync --project backend`, which never syncs.
  - `scripts/setup.sh` writes the SHA-256 of `backend/uv.lock` to `backend/.venv/.setup-stamp`, and of `frontend/package-lock.json` to `frontend/node_modules/.setup-stamp`.
  - Before a gate runs, `check.sh` compares these stamps with the lock files. If a stamp is missing or different, it exits 1 with "Dependencies are not installed or are out of date: run scripts/setup.sh".
  - If Playwright reports missing browsers, the `e2e` gate prints the same instruction.
- **CI and `all` must list the same gates.** CI runs one step per gate, so the failing gate is visible in the job list. A comment in both `check.sh` and `ci.yml` says the two lists must match, and the reviewer agent checks it.

Rejected:
- Putting the contract checks inside `test`: a contract failure would look like a broken test and could tempt an agent to "fix the test".
- Leaving e2e out of `all`: CLAUDE.md requires an e2e test for every user-facing scenario, and the Definition of Done says `all` is the full gate.
- Running `npm ci` or `uv sync` inside `check.sh`: see above.

### 3. Biome for frontend lint and format

One development dependency and one config file do both linting and formatting, and it is fast enough for the after-edit hook. It has the React hooks rules (`useExhaustiveDependencies`, `useHookAtTopLevel`). It mirrors ruff on the backend.

`biome.json` ignores the generated `src/api/schema.d.ts`, `dist/`, `playwright-report/` and `test-results/`. Otherwise Biome would reformat the generated types, and the contract check would then fail on the reformatted file.

Rejected: ESLint + Prettier + typescript-eslint + eslint-plugin-react-hooks (four or more packages, two configs, slower in the after-edit hook).

Accepted limitation: Biome doesn't lint LESS files. Vite's LESS compiler still fails the build on syntax errors.

### 4. App factory and route order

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

### 6. Access check: a dependency on the protected router

`app.access.require_caller` is the one access check. In M1 it allows everyone; M2 replaces its body. Refusing raises `HTTPException(401, "Not authenticated")` without headers, so there is no `WWW-Authenticate` header.

`app.access.PUBLIC_ROUTES` lists the public routes as (methods, path) pairs: the health route, the API not-found route and the UI route.

For tests, `create_app` takes `extra_protected_routers`, a list of routers to include under the protected router the same way production feature routers are. That's how the scenarios add a route.

The coverage test (spec: access-control) does two things:
- **Behaviour:** it overrides `require_caller` with a refusing version through `app.dependency_overrides`, calls every route not in `PUBLIC_ROUTES` with sample path parameters, and asserts 401 and that no handler ran.
- **Structure:** it asserts that each such route has `require_caller` in its dependencies.

The test fails if there are no non-public routes to call, so it can never pass without checking anything. In this change, its own added route guarantees there is one.

Rejected: a middleware (it runs for UI files too, doesn't show per route, and can't be swapped with `dependency_overrides` in tests); a dependency on each route (easy to forget, which is exactly what the rule prevents).

### 7. Contract generation and check

- **Backend:** `python -m app.contract [--check] [--path FILE]`. `FILE` defaults to `openapi.json` at the repository root. The script writes `create_app().openapi()` as JSON with `indent=2`, `sort_keys=True`, `ensure_ascii=False` and a trailing newline, so the output is byte-stable. `--check` compares instead of writing. On a difference or a missing file it exits 1 with "<file> is out of date: run scripts/contract.sh". The `app` module owns this script, because the contract is the app's routes and models. `--path` lets the unit tests check a modified copy in a temporary directory.
- **Frontend:** the types are generated with `openapi-typescript ../openapi.json -o src/api/schema.d.ts`. `scripts/check-api-types.mjs [--file FILE]` generates into memory and compares with the file. It exports `compareTypes(expected, actualPath)` for the vitest tests.
- **`scripts/contract.sh`** regenerates both files in one step. It is the command named in both failure messages.
- **Models:** `Health { status: HealthStatus, version: str }`, and `HealthStatus`, an Enum whose only value is `ok`.

### 8. Frontend

- **Page:** `src/main.tsx` renders `pages/StartPage.tsx`. The page shows the heading "pi-gallery" and `components/BackendStatus/` (with `BackendStatus.module.less`). The visible texts are exactly the ones in spec: health-check.
- **API client:** `src/api/client.ts` has `getHealth(): Promise<HealthResult>`. It uses `fetch('/api/health')` and the generated type `components["schemas"]["Health"]`. A type guard checks the body at runtime, because the type alone proves nothing about what a proxy returns. Network errors, non-200 statuses and invalid bodies all become `{ kind: "unreachable" }`. No API client library and no router.
- **Vite:** `vite.config.ts` forwards `/api` to `PI_GALLERY_API_URL`, by default `http://127.0.0.1:8000`, and binds the dev server to `127.0.0.1`. On Node 18 and later, `localhost` can resolve to `::1` while a server listens only on IPv4.
- **TypeScript:** strict, with `noUncheckedIndexedAccess`, `noUnusedLocals` and `noUnusedParameters`.
- **Node:** `.nvmrc` (22) and `engines.node: ">=22.12"`, which Vite needs.
- **Styles:** `styles/variables.less` and `styles/reset.less`.

### 9. E2E setup

`playwright.config.ts` starts two `webServer`s:
- **Backend:** `../backend/.venv/bin/uvicorn app.main:create_app --factory --host 127.0.0.1 --port 18000`, readiness URL `http://127.0.0.1:18000/api/health`.
- **Vite:** `npm run dev -- --host 127.0.0.1 --port 15173 --strictPort`, with `PI_GALLERY_API_URL=http://127.0.0.1:18000`, readiness URL `http://127.0.0.1:15173/`.

Both have `reuseExistingServer: false` and `gracefulShutdown: { signal: "SIGTERM", timeout: 5000 }`.
- **No reuse:** a test run never talks to a server left over from another run, which could be serving old code. A leftover server makes the run fail with "port in use" instead of passing silently.
- **Graceful shutdown:** Playwright otherwise ends its servers with SIGKILL. The backend is started directly from the virtual environment, not through `uv run`, so the signal reaches uvicorn itself.
- **Ports** differ from development mode's (8000, 5173).

Projects: `chromium` and `webkit`. The "Backend request fails" and "error status" scenarios use `page.route("**/api/health", …)` to abort the request or answer it with 500. In CI, the HTML report is uploaded as an artifact when a test fails.

The `launcher` change replaces the backend command with `pi-gallery run` and takes over process-group cleanup.

### 10. Setup and CI

`scripts/setup.sh` is idempotent and runs, in order:
1. `uv sync --locked --project backend`;
2. `npm ci --prefix frontend`;
3. `npx playwright install chromium webkit`, adding `--with-deps` when `CI` is set;
4. `uv run --frozen --no-sync --project backend pyright --version`, which downloads pyright's Node runtime so the first after-edit hook doesn't have to;
5. writing the stamps (decision 2).

CI's `check` job:
- `astral-sh/setup-uv` with Python 3.14 and the uv cache;
- `actions/setup-node` with `node-version-file: frontend/.nvmrc` and the npm cache on `frontend/package-lock.json`;
- the existing OpenSpec install;
- `scripts/setup.sh`;
- one step per gate (`lint`, `typecheck`, `test`, `contract`, `spec`, `e2e`);
- uploading the Playwright report on failure.

The time limit stays at 20 minutes.

### 11. Test naming

Following CLAUDE.md (`<capability>: WHEN … THEN …`):
- **vitest and Playwright:** `describe("<capability>")` with `it("WHEN … THEN …")`.
- **pytest:** one file per capability and level (`tests/integration/test_ui_serving.py`), with test functions named `test_when_…_then_…`. pytest can't put spaces in names, so the docstring holds the scenario's exact WHEN/THEN text.

### 12. Order of work: fast gates and stubs first, the other gates last

The gates are turned on in two steps:

1. **Right after scaffolding (tasks, group 1):** `scripts/setup.sh`, the `lint` and `typecheck` gates with the stamp check, the toolchain setup in CI, and interface stubs for everything the tests import. A stub has the final signature and a body that raises `NotImplementedError` (backend) or throws or renders nothing (frontend).
2. **After the implementation (tasks, group 7):** the `test`, `contract` and `e2e` gates, and `all` extended to run them.

Why: the after-edit hook runs `check.sh fast`. With the fast gates on from the start, the tester and the implementer get ruff, pyright, Biome and `tsc` feedback on every edit. The stubs let the tests typecheck and fail on behaviour instead of on imports. The tests the user reviews in task 2.6 are already lint-clean and type-correct, so nobody has to touch them afterwards. The `test` gate stays a stub until the tests pass, so the stop hook doesn't block the tester while its tests are meant to fail.

Rejected:
- Turning all gates on at the end: nothing is checked while the code and tests are written. Every lint and type error then arrives at once, some of them in reviewed test files that the implementer must not edit.
- Turning all gates on at the start: the stop hook would block the tester on its own failing tests.
- Letting the tester write the stubs (its agent definition allows minimal stubs): the first test edit would fail the typecheck hook before any stub exists, and the signatures are already fixed by decisions 4, 6, 7 and 8.

### Docs updated

- **docs/architecture.md:**
  - The Status line (:5) no longer says the walking skeleton builds the Docker image.
  - The ARM64 line in Deployment (:252) refers to `docker-image`.
  - "Testing strategy → Gates" (:269–:275) describes the gates as built.
  - In "Not decided yet", the frontend lint tool and gate placement are removed. The ARM64 item moves to `docker-image`. "Health check and logs" becomes: logs, the `launcher` change; the compose health check, `docker-image`.
  - Development mode notes that the UI is served by Vite and the backend by uvicorn until the `launcher` change.
- **CLAUDE.md:**
  - The status line.
  - The Commands table: setup (`scripts/setup.sh`), `contract`, `e2e`, regenerate the contract (`scripts/contract.sh`), and development mode (`scripts/dev.sh`, from the `launcher` change).
  - The "until the walking skeleton lands" sentence is removed.
  - `ci` is added to the Conventional Commit types.
- **Accepted ADRs** are not edited. Their consequences that name the walking skeleton (for example ffmpeg in CI in ADR-0007) describe work that now happens in later changes. That's a matter of timing, not a contradiction.

## Risks / Trade-offs

- [The e2e gate makes every stop slower, including for read-only agents (two servers, two browsers)] → One file of tests today, about 20–40 s. If `all` grows beyond about 2 minutes, a later change can move e2e out of the stop hook. That's the user's decision.
- [On a machine without `scripts/setup.sh`, every agent stop is blocked three times by the stop hook] → The message names `scripts/setup.sh`, and CLAUDE.md lists it as the first command.
- [The UI route is security-relevant (path traversal)] → Decision 5, scenarios that send raw paths, user review of those tests in full, and `/security-review` on the PR.
- [`openapi.json` contains the app version, so every version bump changes it] → Accepted: a version bump is a deliberate commit, and `scripts/contract.sh` updates it.
- [Each later module must be added to hatchling's `packages` list] → Forgetting it fails the first import in that change's tests, so it can't go unnoticed.
- [The existing stop hook blocks the tester while its tests are meant to fail] → Not in this change: the `test` gate stays a stub until the tests pass (decision 12). It affects every later change. Fixing it means changing the hooks, which only the user can request.
- [uvicorn's access log will record every docker-compose health probe] → A note for the `launcher` and `docker-image` changes (log the health route at DEBUG, or filter it).
- [Biome doesn't check LESS] → Accepted (decision 3).

## Migration Plan

None: nothing exists yet. Rollback is reverting the PR.

## Open Questions

- None that would change the specs or tasks. Whether `all` stays fast enough with e2e is watched at the sprint review.
