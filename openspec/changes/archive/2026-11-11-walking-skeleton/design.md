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
- The security rule that every later route depends on (the access check) is in place, with tests that would fail if it were missing.

**Non-Goals:**
- Process supervision, signals, configuration from environment variables, logging setup (`launcher`).
- Serving the built UI from the backend (`ui-serving`).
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
- **`all`** = `lint`, `typecheck`, `test`, `contract`, `spec`, cheapest first. The stop hook runs it. It does not include `e2e`.
- **`full`** = `all` + `e2e`. CI runs these gates, and a change is done only when `full` passes locally too.
- **Why e2e is not in `all`:** the stop hook runs `all` every time an agent stops, even after a question that changed nothing. With e2e in it, every stop would start two servers and two browsers. And two sessions stopping at the same time would fail on each other's ports (decision 9). The hook files don't change: they keep calling `check.sh all`.
- **`check.sh` never installs or downloads anything.** It runs in the after-edit hook (120 s limit), which `.claude/settings.json` allows without asking. Installing there could leave `node_modules` half-deleted when the hook is killed, break a running Vite server, and run package install scripts without the permission prompt that installs normally get. Instead:
  - Backend commands use `uv run --frozen --no-sync --directory backend`, which never syncs. `--directory` also runs them inside `backend/`, so tools find their config there.
  - `scripts/setup.sh` writes the SHA-256 of `backend/uv.lock` to `backend/.venv/.setup-stamp`, and of `frontend/package-lock.json` to `frontend/node_modules/.setup-stamp`.
  - Before a gate runs, `check.sh` compares these stamps with the lock files. If a stamp is missing or different, it exits 1 with "Dependencies are not installed or are out of date: run scripts/setup.sh".
  - If Playwright reports missing browsers, the `e2e` gate prints the same instruction.
- **CI and `full` must list the same gates.** CI runs one step per gate, so the failing gate is visible in the job list. A comment in both `check.sh` and `ci.yml` says the two lists must match, and the reviewer agent checks it.

Rejected:
- Putting the contract checks inside `test`: a contract failure would look like a broken test and could tempt an agent to "fix the test".
- Keeping e2e in `all`: see above. The cost is that an agent can stop while an e2e test is red. CI still catches it, the Definition of Done names `full`, and task 8.1 runs it.
- Changing the stop hook to call another target: it would mean editing `.claude/hooks/`. Leaving e2e out of `all` gives the same result without touching the hooks.
- Running `npm ci` or `uv sync` inside `check.sh`: see above.

### 3. Biome for frontend lint and format

One development dependency and one config file do both linting and formatting, and it is fast enough for the after-edit hook. It has the React hooks rules (`useExhaustiveDependencies`, `useHookAtTopLevel`). It mirrors ruff on the backend.

`biome.json` ignores the generated `src/api/schema.d.ts`, `dist/`, `playwright-report/` and `test-results/`. Otherwise Biome would reformat the generated types, and the contract check would then fail on the reformatted file.

Rejected: ESLint + Prettier + typescript-eslint + eslint-plugin-react-hooks (four or more packages, two configs, slower in the after-edit hook).

Accepted limitation: Biome doesn't lint LESS files. Vite's LESS compiler still fails the build on syntax errors.

### 4. App factory and routes

`app.main.create_app() -> FastAPI` builds the app with `FastAPI(title="pi-gallery", version=<the app version>, docs_url=None, redoc_url=None, openapi_url=None)`. The version is read once from package metadata when `app.health` is imported, and both the contract and the health route use it; `app.openapi()` still works for the contract script. There is no protected router object. Routes are added to the app one by one through `add_routes(app, router, *, public=False)`, which copies every setting `app.add_api_route` accepts from each route. Routes are locked by default: `add_routes` adds `Depends(require_caller)` to every route unless the caller passes `public=True`.

1. **Public:** `GET /api/health`, added with `public=True`. It is the only such caller, and it matches `PUBLIC_ROUTES`.
2. **Protected:** the routers in `extra_protected_routers`, added with the default `public=False`. The list is empty in production in this change.

Why not `include_router`: this FastAPI keeps an included router as one hidden entry in `app.routes`, so the coverage test (decision 6) can't look inside it to check each route. `add_routes` puts every route in `app.routes` itself. `add_api_route` does not accept `callbacks` or `strict_content_type`, so `add_routes` does not copy those two.

Paths that no route matches get FastAPI's default answer, 404 `{"detail": "Not Found"}`. The e2e tests start it with `uvicorn app.main:create_app --factory`.

The `ui-serving` change adds the `ui_dir` parameter, the UI route and the API not-found route that the UI route makes necessary.

### 5. Serving UI files: moved to the `ui-serving` change

Nothing serves the built UI until the Docker image exists: development mode and the e2e tests get the UI from Vite. So this part, with its path-containment rules and 19 scenarios, is its own change (proposal, "Split"). The number is kept so the other decisions keep theirs.

### 6. Access check: a dependency on every route that isn't public

`app.access.require_caller` is the one access check. In M1 it allows everyone; M2 replaces its body. Refusing raises `HTTPException(401, "Not authenticated")` without headers, so there is no `WWW-Authenticate` header.

`app.access.PUBLIC_ROUTES` lists the public routes as (methods, path) pairs. In this change that is the health route only; the `ui-serving` change adds the API not-found route and the UI route.

For tests, `create_app` takes `extra_protected_routers`, a list of routers whose routes are added through `add_routes` the same way production feature routers are, so each one gets the access check. That's how the scenarios add a route. `add_routes` raises a clear error for anything it cannot copy (a nested router, a mounted app, a router with its own start-up or shutdown hooks) instead of failing silently.

The coverage test (spec: access-control) does two things:
- **Behaviour:** it overrides `require_caller` with a refusing version through `app.dependency_overrides`, calls every route not in `PUBLIC_ROUTES` with sample path parameters, and asserts 401 and that no handler ran.
- **Structure:** it asserts that each such route has `require_caller` in its dependencies.

The test fails if there are no non-public routes to call, so it can never pass without checking anything. In this change, its own added route guarantees there is one.

Rejected: a middleware (it would run for UI files too, doesn't show per route, and can't be swapped with `dependency_overrides` in tests); a dependency on each route (easy to forget, which is exactly what the rule prevents).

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
2. **After the implementation (tasks, group 6):** the `test`, `contract` and `e2e` gates, `all` extended with `test` and `contract`, and the new `full`.

Why: the after-edit hook runs `check.sh fast`. With the fast gates on from the start, the tester and the implementer get ruff, pyright, Biome and `tsc` feedback on every edit. The stubs let the tests typecheck and fail on behaviour instead of on imports. The tests the user reviews in task 2.5 are already lint-clean and type-correct, so nobody has to touch them afterwards. The `test` gate stays a stub until the tests pass, so the stop hook doesn't block the tester while its tests are meant to fail.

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
  - The Commands table: setup (`scripts/setup.sh`), `contract`, `e2e`, `all` described as everything except e2e (the stop hook), `full` as everything (the CI gate), regenerate the contract (`scripts/contract.sh`), and development mode (`scripts/dev.sh`, from the `launcher` change).
  - The "until the walking skeleton lands" sentence is removed.
  - The Definition of Done's first line names `scripts/check.sh full` in place of `all`.
  - `ci` is added to the Conventional Commit types.
- **Accepted ADRs** are not edited. Their consequences that name the walking skeleton (for example ffmpeg in CI in ADR-0007) describe work that now happens in later changes. That's a matter of timing, not a contradiction.

## Risks / Trade-offs

- [An agent can stop while an e2e test is red, because the stop hook doesn't run e2e] → CI runs it on every push, the Definition of Done requires `check.sh full`, and task 8.1 runs it before the PR.
- [The implementer's agent definition says to finish with `check.sh all`, not `full`] → Task 8.1 covers this change. Updating the agent definition is the user's call, because agents may not edit `.claude/`.
- [On a machine without `scripts/setup.sh`, every agent stop is blocked three times by the stop hook] → The message names `scripts/setup.sh`, and CLAUDE.md lists it as the first command.
- [`openapi.json` contains the app version, so every version bump changes it] → Accepted: a version bump is a deliberate commit, and `scripts/contract.sh` updates it.
- [Each later module must be added to hatchling's `packages` list] → Forgetting it fails the first import in that change's tests, so it can't go unnoticed.
- [The existing stop hook blocks the tester while its tests are meant to fail] → Not in this change: the `test` gate stays a stub until the tests pass (decision 12). It affects every later change. Fixing it means changing the hooks, which only the user can request.
- [uvicorn's access log will record every docker-compose health probe] → A note for the `launcher` and `docker-image` changes (log the health route at DEBUG, or filter it).
- [Biome doesn't check LESS] → Accepted (decision 3).

## Migration Plan

None: nothing exists yet. Rollback is reverting the PR.

## Open Questions

- None that would change the specs or tasks. How long `all` and `full` take is watched at the sprint review.
