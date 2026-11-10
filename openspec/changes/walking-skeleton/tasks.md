# Tasks

All work happens on branch `change/walking-skeleton`, after PR #6 (`queue` → `taskqueue`) is merged. Test levels and scenario texts come from `specs/`, decisions from `design.md`. The tests are written in group 2, while `scripts/check.sh` still has its stubs, so the stop hook doesn't block the tester; the real gates arrive in group 7.

## 1. Scaffolding (implementer)

- [ ] 1.1 Create `backend/` (design.md, decision 1): `pyproject.toml` (`pi-gallery` 0.1.0, `requires-python = ">=3.14,<3.15"`, hatchling with `packages = ["app"]`, the backend dependencies from the proposal, ruff with `target-version = "py314"`, pyright strict with `pythonVersion = "3.14"`, pytest), `.python-version` (3.14), `uv.lock`, an empty `app/__init__.py` and `tests/unit/`, `tests/integration/`. Verify: `uv sync --locked --project backend` succeeds and `backend/.venv/bin/python -c "import app"` exits 0.
- [ ] 1.2 Create `frontend/` (design.md, decision 8): `package.json` (the frontend dependencies from the proposal; scripts `dev`, `build`, `test`, `lint`, `typecheck`, `gen:api-types`, `e2e`; `engines.node`), `package-lock.json`, `.nvmrc`, strict `tsconfig*.json`, `biome.json` with the ignores from decision 3, `vite.config.ts` with the `/api` proxy and host `127.0.0.1`, `index.html`, `public/`, and the empty `src/` folders. Verify: `npm ci` and `npm run build` succeed in `frontend/`.
- [ ] 1.3 Extend `.gitignore` (`.venv/`, `__pycache__/`, `.pytest_cache/`, `node_modules/`, `frontend/dist/`, `playwright-report/`, `test-results/`). Verify: `git status` after 1.1 and 1.2 lists no generated files.

## 2. Failing tests from the scenarios (tester)

- [ ] 2.1 Write the pytest tests for `health-check` (2 backend scenarios) and `access-control` (5 scenarios) with the helpers from design.md, decision 6 (`extra_protected_routers`, overriding `require_caller`). Verify: `backend/.venv/bin/pytest` collects them and they fail, rather than erroring on collection.
- [ ] 2.2 Write the pytest tests for `ui-serving` (19 scenarios, 2 of them unit). The literal-`..` and absolute-path scenarios call the ASGI app with a hand-built scope and assert the raw path reached the app (design.md, decision 5). Verify: collected and failing.
- [ ] 2.3 Write the pytest tests for `api-contract` (backend: up to date, out of date, missing file, repeatable, named schemas, only real routes). Verify: collected and failing.
- [ ] 2.4 Write the vitest tests for `health-check` (request fails, error status, not a health response, pending) and `api-contract` (types up to date, out of date). Verify: `npm test` in `frontend/` runs them and they fail.
- [ ] 2.5 Write `playwright.config.ts` (design.md, decision 9) and the Playwright tests for `health-check` (backend is up, request fails, error status). Verify: `npx playwright test` runs them in Chromium and WebKit and they fail.
- [ ] 2.6 The user reads the `access-control` and `ui-serving` tests in full, and skims the rest. Verify: the user says yes in the conversation or on a draft PR.

## 3. Health check and access check (implementer)

- [ ] 3.1 Implement `Health` and `HealthStatus`, `require_caller`, `PUBLIC_ROUTES`, the public and protected routers, the API not-found route and `create_app` (design.md, decisions 4 and 6). Verify: the `health-check` and `access-control` pytest tests pass.

## 4. UI serving (implementer)

- [ ] 4.1 Implement the UI route and the containment steps (design.md, decision 5), the `ui_dir` validation and `create_app_from_env`. Verify: all `ui-serving` pytest tests pass.

## 5. Contract (implementer)

- [ ] 5.1 Implement `python -m app.contract` with `--check` and `--path`, and generate `openapi.json` at the repository root. Verify: the backend `api-contract` tests pass.
- [ ] 5.2 Generate `frontend/src/api/schema.d.ts`, and implement `frontend/scripts/check-api-types.mjs` and `scripts/contract.sh`. Verify: the vitest `api-contract` tests pass, and running `scripts/contract.sh` twice leaves `git status` clean.

## 6. Start page (implementer)

- [ ] 6.1 Implement `src/api/client.ts` (`getHealth()` with the runtime type guard), `pages/StartPage.tsx`, `components/BackendStatus/` with its `.module.less`, and `styles/`. Verify: the vitest `health-check` tests and the Playwright tests pass in Chromium and WebKit, and `npm run build` succeeds.
- [ ] 6.2 Check by hand with the built UI served by the backend: `npm run build`, then `PI_GALLERY_UI_DIR=frontend/dist backend/.venv/bin/uvicorn app.main:create_app_from_env --factory --host 127.0.0.1 --port 8000`, and open `http://127.0.0.1:8000/library/x`. Verify: the page shows "Backend connected (version 0.1.0)" (screenshot for the PR).

## 7. Setup, gates and CI (implementer; changes to the gates and CI are requested by the user through this proposal)

- [ ] 7.1 Implement `scripts/setup.sh` (design.md, decision 10). Verify: running it twice succeeds both times and writes both stamp files.
- [ ] 7.2 Replace the stubs in `scripts/check.sh` with the gates and the stamp check from design.md, decision 2, and update its header comment. Verify: each gate passes on its own, `scripts/check.sh all` passes, and after a change to `frontend/package-lock.json` without running setup, `scripts/check.sh fast` fails and names `scripts/setup.sh` (output for the PR).
- [ ] 7.3 Prove the contract gate fails: add a field to `Health` without regenerating, run `scripts/check.sh contract`, then revert. Verify: it exits non-zero and names `openapi.json` and `scripts/contract.sh` (output for the PR).
- [ ] 7.4 Update `.github/workflows/ci.yml` (design.md, decision 10), with a comment tying its gate steps to `check.sh all`. Verify: CI is green on the pushed branch.

## 8. Docs (implementer)

- [ ] 8.1 Update docs/architecture.md as listed in design.md, "Docs updated". Verify: `grep -n -i "walking skeleton" docs/architecture.md` leaves no line that assigns it the Docker image, ARM64, logs or a still-open gate decision.
- [ ] 8.2 Update CLAUDE.md as listed in design.md, "Docs updated". Verify: every command in the Commands table that exists after this change runs as written.

## 9. Review and PR

- [ ] 9.1 In a fresh clone of the pushed branch in a temporary directory, run `scripts/setup.sh` and then `scripts/check.sh all`. Verify: both pass.
- [ ] 9.2 Run `/opsx:verify`, `/code-review`, `/security-review` (focus: the UI route's containment and the access check) and the reviewer agent; fix what they find. Verify: no open findings, or each one answered in the PR.
- [ ] 9.3 Open one PR from `change/walking-skeleton` with the template filled in: evidence per scenario (test name and result), the outputs from 7.2 and 7.3, and the screenshot from 6.2. Verify: CI is green on the PR.

## Workflow follow-up

- After the user merges the PR: `/opsx:archive walking-skeleton`, and check that `openspec/specs/` holds `health-check`, `ui-serving`, `access-control` and `api-contract`.
- Next changes: `/opsx:propose launcher`, then `/opsx:propose docker-image`.
