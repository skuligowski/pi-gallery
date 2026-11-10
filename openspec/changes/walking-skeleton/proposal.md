# Proposal: walking-skeleton

**Area:** non-core (scaffolding, gates, CI), with one security rule that gets core-level review: the access check (`access-control`). The user reads its tests in full, not just a skim.

## Why

The architecture is accepted (ADR-0001 to ADR-0007), but nothing runs yet, and `scripts/check.sh` still passes on stubs, so the hooks and CI prove nothing. Every later change needs a backend, a UI, a contract between them and gates that really check them. This change builds the thinnest slice that runs end to end, so the next changes only add behaviour.

## Task

Create an empty pi-gallery whose backend and UI run end to end in tests and CI. The FastAPI app answers `GET /api/health`, the React page shows whether it can reach the backend, and `scripts/check.sh` and CI run real lint, typecheck, test, contract and e2e gates.

### Split

The playbook's walking skeleton (step 1.4: "app shell, CI, one e2e test, deploy") doesn't fit in one day, so it is four changes:

1. **`walking-skeleton` (this change):** backend and UI projects, health check, access check, the API contract and its check, real gates in `scripts/check.sh` and CI, e2e tests. The e2e tests start the backend with plain uvicorn.
2. **`ui-serving` (next):** the backend serves the built UI and `index.html` for every non-API path, and never a file outside the UI directory. A draft is in `openspec/changes/ui-serving/`.
3. **`launcher`:** `pi-gallery run` (ADR-0005), with signal handling, process-group cleanup, logs (`LOG_LEVEL`), configuration from environment variables (host, port, UI directory), automatic reload, and `scripts/dev.sh`. The e2e setup then switches from plain uvicorn to the launcher.
4. **`docker-image`:** `Dockerfile`, `docker-compose.example.yml` with a health check, the ARM64 build in CI and the image smoke test.

### Scope in

- `backend/`: a uv project. It holds only the module this change needs, `app` (`backend/app/`), laid out as in ADR-0007. It contains the health check, the access check and exporting the contract.
- `GET /api/health`, returning a named Pydantic model with the status and the app version.
- The "locked by default" rule from docs/architecture.md (Access control): one app-wide access check with an explicit list of public routes, and a test that every other route refuses a caller when the check refuses. In M1 the check lets everyone in; M2 login changes only that one function.
- FastAPI's built-in documentation routes (`/docs`, `/redoc`, `/openapi.json`) are switched off. The contract is the committed `openapi.json`, not a live route.
- `openapi.json` at the repository root and the UI's generated TypeScript types, both committed, and a check that fails when either is out of date (ADR-0002).
- `frontend/`: a Vite + React + TypeScript project in the layout of docs/architecture.md. It has one page that shows the app name and the backend's status. Styles are CSS Modules in LESS.
- `scripts/setup.sh`: installs the locked dependencies (uv, npm), the Playwright browsers and pyright's runtime. `scripts/check.sh` never installs anything; when something is missing it fails and names this script.
- `scripts/contract.sh`: regenerates `openapi.json` and the UI types in one step.
- `scripts/check.sh`: replace the lint, typecheck and test stubs with real commands, and add `contract` and `e2e` gates and a `full` target (design.md, decision 2). `all` stays the stop hook's target and does not run e2e; `full` is `all` plus e2e. **The user requests this gate change by approving this proposal.**
- `.github/workflows/ci.yml`: run `scripts/setup.sh` (uv, Python 3.14, Node 22 and caches are set up before it), then the same gates. **The user requests this CI change by approving this proposal.**
- `.gitignore`: build output, virtual environments, `node_modules/`, test reports.
- `docs/architecture.md`: remove the "Not decided yet" items this change settles, and correct the lines that still give the walking skeleton the Docker image, the ARM64 build and logs (design.md, "Docs updated").
- `CLAUDE.md`: the status line, the Commands table (`contract`, `e2e`, `full`, `setup.sh`, `contract.sh`), the sentence about stub gates, and the Definition of Done's first line (`check.sh full` in place of `all`). Add `ci` to the Conventional Commit types. **The user requests these edits by approving this proposal.**

### Scope out

- Serving the built UI from the backend: the `ui-serving` change. Until then the UI is served only by the Vite dev server.
- `pi-gallery run`, `scripts/dev.sh`, logging configuration, environment-variable configuration: the `launcher` change.
- Docker image, compose file, ARM64 build, image smoke test and the compose health check: the `docker-image` change.
- The modules `db`, `taskqueue`, `library`, `media`, `indexer`: their own changes.
- SQLite, app data, the installation secret, the sample library, ffmpeg and pyvips.
- Login, the library and Viewer screens, routing beyond one page, a component library.

### Expected files

```
backend/pyproject.toml, backend/uv.lock, backend/.python-version
backend/app/                       (__init__, FastAPI app factory, health route and models, access check, contract export)
backend/tests/unit/, backend/tests/integration/
frontend/package.json, frontend/package-lock.json, frontend/.nvmrc
frontend/vite.config.ts, frontend/tsconfig*.json, frontend/biome.json
frontend/index.html, frontend/public/
frontend/src/main.tsx, frontend/src/api/, frontend/src/pages/, frontend/src/components/, frontend/src/styles/
frontend/src/**/*.test.ts(x)       (vitest)
frontend/e2e/, frontend/playwright.config.ts, frontend/scripts/check-api-types.mjs
openapi.json
scripts/check.sh, scripts/setup.sh, scripts/contract.sh
.github/workflows/ci.yml
.gitignore, CLAUDE.md, docs/architecture.md
```

## What Changes

- New backend and UI projects that build and are checked by real gates.
- New HTTP endpoint `GET /api/health`: the first entry in the public API contract.
- New scripts `scripts/setup.sh` and `scripts/contract.sh`.
- `scripts/check.sh`: real `lint`, `typecheck` and `test` gates, new `contract` and `e2e` gates; `all` runs everything except e2e, and the new `full` runs everything.
- CI sets up the toolchains and runs the same gates.

## Capabilities

### New Capabilities

- `health-check`: the health endpoint that tells a caller (the UI, later docker-compose) whether the app is up and which version runs, and how the UI shows it.
- `access-control`: which routes need an allowed caller (all of them, by default) and which are public.
- `api-contract`: the committed `openapi.json` and generated UI types, the check that keeps them in step with the code, and the framework's live documentation routes being switched off.

### Modified Capabilities

None (no specs exist yet).

## Impact

- **APIs:** adds `GET /api/health` to the public contract (`openapi.json`).
- **Gates and CI:** `scripts/check.sh` and `.github/workflows/ci.yml` change. Local runs need `scripts/setup.sh` once (and again after dependency changes); `check.sh` says so when needed.
- **Hooks:** the hook files don't change, but `check.sh fast` now runs ruff, pyright, Biome and `tsc` after every edit, and the stop hook's `check.sh all` now runs real tests and the contract check. It does not run the e2e tests; those run in CI and with `check.sh full`.

## Validation

- Every scenario in `specs/` has a test at the level named there (pytest unit or integration, vitest, Playwright e2e), and they all pass.
- `scripts/check.sh full` passes in a fresh clone after `scripts/setup.sh`, and CI is green on the PR.
- The contract gate is shown to fail when `openapi.json` is out of date (output in the PR).
- By hand: the UI in the Vite dev server, with the backend on uvicorn, shows "Backend connected (version 0.1.0)" (screenshot in the PR).

## Submit

Branch `change/walking-skeleton`, Conventional Commits (`chore:`, `feat(app):`, `feat(frontend):`, `test(...):`, `ci:`), one PR with evidence per scenario.

## Forbidden

- No serving of UI files from the backend (the `ui-serving` change).
- No launcher, `dev.sh`, Docker, compose or ARM64 work (next changes).
- No other backend modules than `app`; no SQLite; no files written outside build output and test temporary directories.
- No dependencies beyond the list below. No CSS-in-JS, no component library, no router, no API client library.
- No changes to `.claude/settings.json` or `.claude/hooks/`.
- `scripts/check.sh` never installs or downloads anything.
- The `/api/health` response contains only the status and the version: no configuration, paths, environment variables, host names or error details.
- No `.env` files.

## New dependencies

Backend runtime:
- `fastapi`: the web framework (ADR-0001).
- `pydantic`: the API models are written with it directly (ADR-0002). FastAPI depends on it anyway; declaring it makes the direct use explicit.
- `uvicorn`: runs FastAPI (ADR-0001). The plain package, without the `[standard]` extras; the `launcher` change decides whether automatic reload needs them.

Backend build and development:
- `hatchling`: build backend, so the project is installed and `app`'s version can be read from package metadata.
- `ruff`, `pyright`, `pytest`: lint and format, type checks, tests (ADR-0001).
- `httpx`: needed by FastAPI's `TestClient` for API tests.

Frontend runtime:
- `react`, `react-dom`: the UI (ADR-0001).

Frontend development:
- `vite`, `@vitejs/plugin-react`, `typescript`, `@types/react`, `@types/react-dom`: build and types (ADR-0001).
- `@types/node`: types for `process.env` and Node APIs in `vite.config.ts`, `playwright.config.ts` and `scripts/check-api-types.mjs` under strict `tsc`.
- `less`: compiles `*.module.less` (ADR-0001).
- `vitest`, `jsdom`, `@testing-library/react`, `@testing-library/dom`: component tests (ADR-0001 names vitest; jsdom and Testing Library render React components; `@testing-library/dom` is a required peer of `@testing-library/react`).
- `openapi-typescript`: generates the UI's types from `openapi.json` (ADR-0002).
- `@biomejs/biome`: frontend lint and format (left open in docs/architecture.md; chosen in design.md, decision 3).
- `@playwright/test`: e2e tests (ADR-0007).
