# Proposal: trim-skeleton

**Area:** non-core, with one core part: the access check wiring. The user reads the access-control test in full.

## Why

The walking skeleton has about 500 lines of tests and 130 lines of gate scripts for about 100 lines of behaviour a user can notice. That is too much to review and too much to build on. This change cuts it down to a small base, following CLAUDE.md, "Keep it small".

## What Changes

**Task:** remove the low-priority code, tests and checks from the walking skeleton, without changing what the app does for a user.

1. **Route wiring.** `add_routes` (70 lines) and `PUBLIC_ROUTES` go. Routes are added with FastAPI's own `include_router`, and the routes that need a caller sit under one router that carries the access check. The access test finds the routes in the generated contract.
2. **Contract check.** The `--check` and `--path` options of `app.contract`, the script `frontend/scripts/check-api-types.mjs` and their 7 tests go. The `contract` gate regenerates both files and fails when that changes either of them.
3. **Browser tests.** One stays: the happy path. The 4 failure and waiting tests go.
4. **UI tests.** One vitest test stays for "Backend unreachable". The response guard `isHealth` goes.
5. **Setup stamp.** `check.sh` no longer compares lock file hashes, and no longer scans the Playwright output for a missing browser. When dependencies are missing, the tool's own error shows.
6. **Type checking.** Pyright stays strict for `app/` and becomes standard for `tests/`, so the test helper `conftest.py` can go.

**This change deletes tests on purpose.** CLAUDE.md forbids deleting tests to get green. Here the user asks for it, by approving this proposal. Only the tests listed under "Expected files" may be deleted or shortened.

**Scope out:** the `ui-serving` draft (it is rewritten later, under the new limits), CI (`.github/`), the hooks, the archived `walking-skeleton` files, new features.

**Result:** 21 scenarios become 6. 35 test runs become 7 (3 pytest, 2 vitest cases, 1 browser test in 2 browsers).

### Expected files

| File | Change |
|---|---|
| `backend/app/main.py` | `add_routes` removed; plain `include_router` |
| `backend/app/access.py` | `PUBLIC_ROUTES` removed |
| `backend/app/contract.py` | only writes the file |
| `backend/pyproject.toml` | pyright: strict for `app`, standard for `tests` |
| `backend/tests/conftest.py` | deleted |
| `backend/tests/integration/test_access_control.py` | 5 tests become 2 |
| `backend/tests/integration/test_health_check.py` | 2 tests become 1 |
| `backend/tests/integration/test_api_contract.py` | deleted |
| `backend/tests/unit/test_api_contract_generation.py` | deleted |
| `frontend/src/api/client.ts` | `isHealth` removed |
| `frontend/src/pages/StartPage.test.tsx` | 7 cases become 2 |
| `frontend/e2e/health-check.e2e.ts` | 5 tests become 1 |
| `frontend/scripts/check-api-types.mjs`, `check-api-types.test.ts` | deleted |
| `frontend/tsconfig.node.json` | the entries that existed only for `check-api-types.mjs` removed |
| `scripts/check.sh` | `contract` gate rewritten; stamp check and browser hint removed |
| `scripts/setup.sh` | stamp files no longer written |
| `CLAUDE.md` | the sentence about gates naming `setup.sh` |
| `docs/architecture.md` | the two sentences about the contract check |

The changes to `scripts/check.sh` and `CLAUDE.md` are requested by the user through this proposal.

### Validation

- `scripts/check.sh full` passes locally and in CI.
- Each of the 6 scenarios has one test, or for the contract gate, the output in the PR.

### Submit

Branch `change/trim-skeleton`, Conventional Commits, one PR. Almost all of the diff is deleted lines.

### Forbidden

- No change to `openapi.json`, to what `GET /api/health` returns, or to what the start page shows.
- No change to `.github/`, `.claude/` or `docs/adr/`.
- No test may be deleted or shortened unless it is in the table above.

### New dependencies

None.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `access-control`: one requirement stays, with 2 scenarios. The refusal's exact shape and the explicit public list are removed.
- `api-contract`: one requirement stays, with 1 scenario, and now covers the UI types too. Five requirements about the checker and the file format are removed.
- `health-check`: the "only the documented fields" requirement is removed, and the UI requirement goes from 5 scenarios to 2.

## Impact

- Backend: `app.main`, `app.access`, `app.contract`. No route, model or response changes.
- Frontend: `client.ts` loses a guard. The page shows the same texts.
- Gates: `contract` now rewrites `openapi.json` and the UI types when they are stale, then fails. Missing dependencies give the tool's own error.
- `ui-serving` draft: it still mentions the public-route list. It is fixed when that draft is rewritten.
