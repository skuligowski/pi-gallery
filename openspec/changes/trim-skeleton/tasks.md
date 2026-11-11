# Tasks

All work happens on branch `change/trim-skeleton`. The behaviour does not change, so the rewritten tests pass before and after the code is simplified.

## 1. Type checking (implementer)

- [x] 1.1 In `backend/pyproject.toml`, set pyright to standard mode with `strict = ["app"]` (design.md, decision 6). Verify: `scripts/check.sh typecheck` passes.

## 2. Tests (tester; the deletions are requested by the user through the proposal)

- [x] 2.1 Rewrite `backend/tests/integration/test_access_control.py` as the 2 scenarios of the access-control spec. The first one reads the routes from the generated contract (design.md, decision 2). Verify: both tests pass against the current code, and the first one fails when `require_caller` is temporarily removed from the route wiring.
- [x] 2.2 Reduce `test_health_check.py` to the "App is running" test. Delete `test_api_contract.py`, `test_api_contract_generation.py` and `conftest.py`; the tests use `TestClient` directly. Verify: `scripts/check.sh test` shows 3 pytest tests passing.
- [x] 2.3 Reduce `frontend/src/pages/StartPage.test.tsx` to the "Backend does not answer" scenario (one test, two cases) and `frontend/e2e/health-check.e2e.ts` to the "Backend is up" test. Delete `frontend/scripts/check-api-types.test.ts`. Verify: vitest shows 2 cases passing and `scripts/check.sh e2e` shows 2 passed (Chromium, WebKit).
- [x] 2.4 The user reads `test_access_control.py` in full. Verify: the user says yes in the conversation.

## 3. Code (implementer)

- [x] 3.1 Replace `add_routes` with `include_router` and the router that carries the check, and remove `PUBLIC_ROUTES` (design.md, decision 1). Verify: `scripts/check.sh test` passes and `scripts/contract.sh` leaves `openapi.json` unchanged.
- [x] 3.2 Shrink `backend/app/contract.py` to writing the file, and remove `isHealth` from `frontend/src/api/client.ts` (design.md, decisions 3 and 4). Delete `frontend/scripts/check-api-types.mjs`. Verify: `scripts/check.sh fast` and `scripts/check.sh test` pass.

## 4. Gates and docs (implementer; the changes to check.sh and CLAUDE.md are requested by the user through the proposal)

- [x] 4.1 In `scripts/check.sh`, rewrite the `contract` gate (design.md, decision 3) and remove `require_setup` and the browser hint (decision 5). Remove the stamp files from `scripts/setup.sh`. Update the header comment. Verify: `scripts/check.sh full` passes.
- [x] 4.2 Prove the contract gate fails: add a field to `Health` without regenerating, run `scripts/check.sh contract`, then revert all three files. Verify: it exits non-zero and names `scripts/contract.sh` (output for the PR), and `git status` is clean afterwards.
- [x] 4.3 Update the sentence about missing dependencies in `CLAUDE.md` and the two sentences about the contract check in `docs/architecture.md`. Verify: `grep -n -i "stamp" CLAUDE.md docs/architecture.md scripts/` finds nothing.

## 5. Review and PR

- [x] 5.1 Run `scripts/check.sh full`, `/opsx:verify` and `/code-review`. Fix what is a bug today; list the rest under "Later". Verify: `full` exits 0.
- [ ] 5.2 Open one PR from `change/trim-skeleton` with evidence per scenario and the output from 4.2. Verify: CI is green on the PR.

## Workflow follow-up

- After the user merges the PR: `/opsx:archive trim-skeleton`.
- Next: rewrite the `ui-serving` draft under the new limits with `/opsx:propose ui-serving`.
