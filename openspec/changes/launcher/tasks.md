# Tasks

All work happens on branch `change/launcher`.

## 1. Failing tests (tester)

- [x] 1.1 Write `backend/tests/integration/test_launcher.py` with one test per scenario of the `launcher` spec (3 tests), as in design.md, decision 6. Verify: `scripts/check.sh test` shows the 3 new tests failing and the 8 old ones passing.

## 2. Launcher (implementer)

- [x] 2.1 Add `backend/launcher/` (design.md, decisions 1 to 3), the `pi-gallery` command and the `launcher` package in `backend/pyproject.toml`, and `launcher` in pyright's `strict` list. Run `scripts/setup.sh` so the command is installed. Verify: `scripts/check.sh all` passes with 11 pytest tests.
- [x] 2.2 Start `pi-gallery run` in the `Dockerfile` and in `frontend/playwright.config.ts` (design.md, decision 5). Verify: `scripts/check.sh e2e` passes, and `docker build -t pi-gallery .` then `scripts/image-smoke.sh` pass.
- [x] 2.3 Write `scripts/dev.sh` (design.md, decision 4). Verify: the by-hand check in task 3.1.
- [x] 2.4 Update `docs/architecture.md` (the launcher, development mode, and remove "Logs" from "Not decided yet") and the status line in `CLAUDE.md`. Verify: no sentence says the launcher starts workers today.

## 3. Review and PR

- [x] 3.1 Check by hand: run `scripts/dev.sh`, open the Vite address, change a line in `backend/app`, then press Ctrl+C. Verify: the page shows "Backend connected (version 0.1.0)", the log shows the web process reloading, and Ctrl+C leaves no process behind.
- [x] 3.2 Run `scripts/check.sh full`, `/opsx:verify` and `/code-review`. Fix what is a bug today; list the rest under "Later". Verify: `full` exits 0.
- [ ] 3.3 Open one PR from `change/launcher` with evidence per scenario. Verify: both CI jobs, `check` and `image`, are green on the PR.

## Workflow follow-up

- After the user merges the PR: `/opsx:archive launcher`.
