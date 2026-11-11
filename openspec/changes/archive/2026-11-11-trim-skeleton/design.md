# Design

## Context

See proposal.md for why. The app's behaviour does not change: same route, same page, same `openapi.json`. This design only says what replaces the removed parts. It relies on ADR-0002 (code-first contract) and ADR-0007 (test levels). No new ADR is needed.

## Goals / Non-Goals

**Goals:** less code and fewer tests, with the two rules that matter still enforced: every non-public route goes through the access check, and the committed contract matches the code.

**Non-Goals:** new behaviour, changes to CI or the hooks, rewriting the `ui-serving` draft.

## Decisions

### 1. Routes: `include_router`, with one router that carries the check

1. `create_app` adds the health router straight to the app. That makes it public.
2. It creates one router with `dependencies=[Depends(require_caller)]`.
3. Every other router is included into that one, and that one into the app.
4. `create_app` keeps its parameter `extra_protected_routers`. The access test uses it to add a route the way production routes are added.

Tried in a scratch script against this FastAPI version: with a refusing check, `GET /api/health` answers 200, and a GET and a POST route under the router both answer 401.

Rejected:
- Keeping `add_routes`: 70 lines that copy 20 route settings, only so a test could read `app.routes`.
- Removing `extra_protected_routers` too: no non-public route exists yet, so the access test would check nothing until the first one arrives.

### 2. The access test reads the routes from the contract

`create_app(...).openapi()["paths"]` lists every path and method. The test calls each one except `GET /api/health`, with path parameters replaced by a sample value, and expects 401. It needs no special shape in the production code.

The catch: a route hidden from the contract (`include_in_schema=False`) is not seen by the test. No such route exists. The `ui-serving` change, which adds the first ones, must say how they are covered.

### 3. Contract gate: regenerate, and fail if a file changed

1. `scripts/check.sh contract` takes a checksum of `openapi.json` and `frontend/src/api/schema.d.ts`.
2. It runs `scripts/contract.sh`, which writes both files.
3. It takes the checksum again. If it changed, the files were out of date: the gate says so, names `scripts/contract.sh`, and fails.

`app.contract` shrinks to "write the file": no `--check`, no `--path`, no argument parsing.

The catch: when the files are stale, the gate rewrites them in the working tree. That is the fix the message asks for anyway, so the next run passes. In CI the run fails, which is the point.

Rejected:
- Keeping the two checker scripts and their 7 tests. They test the tooling, not the app.
- Comparing with `git diff`. It fails for files that are correct but not committed yet, so the stop hook would block an agent with a wrong message.

### 4. Start page: no response guard

`getHealth()` returns "unreachable" when `fetch` throws, when the status is not OK, or when the body is not JSON (that throws too). Otherwise it trusts the generated `Health` type. The `isHealth` guard, which checked each field at run time, goes.

Rejected: keeping the guard. It protects against a proxy that answers 200 with other JSON, which is not a case this app has.

### 5. Gates: no stamp check

`require_setup`, the stamp files in `setup.sh` and the scan for "Executable doesn't exist" in the `e2e` gate go. The gates still never install anything (`uv run --frozen --no-sync`). With missing dependencies, uv, npm or Playwright print their own error.

Rejected: keeping the stamp. It gives a nicer message for a mistake that the tools already report.

### 6. Pyright: strict for `app`, standard for `tests`

`typeCheckingMode = "standard"` with `strict = ["app"]`. `conftest.py` existed only to give `TestClient` a strict type. The tests then use `TestClient` directly.

## Risks / Trade-offs

- [The test deletions hide a real bug] → the behaviour tests that stay cover every scenario, and `openapi.json` must not change in this PR.
- [A stale contract gets rewritten locally without the agent noticing] → the gate still fails that run and says so. CI fails on a stale commit.
- [The diff is larger than 400 lines] → almost all of it is deleted lines. The added and changed lines stay well under the limit.
