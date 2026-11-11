# Tasks

All work happens on branch `change/ui-serving`.

## 1. Failing tests (tester)

- [x] 1.1 Write `backend/tests/integration/test_ui_serving.py` with one test per scenario of the `ui-serving` spec (5 tests), set up as in design.md, decision 4. Verify: `scripts/check.sh test` shows the 5 new tests failing and the 3 old ones passing.
- [x] 1.2 The user reads the test for "A path that leads outside the UI folder" in full. Verify: the user says yes in the conversation.

## 2. Code (implementer)

- [x] 2.1 Add `backend/app/ui.py` with `UiFiles` (design.md, decision 1) and add it in `create_app` when `PI_GALLERY_UI_DIR` is set (decision 2). Verify: `scripts/check.sh all` passes with 8 pytest tests, and `openapi.json` is unchanged.
- [x] 2.2 Update the "URLs" sentence in `docs/architecture.md`: files of the UI are served, and a missing file under `/assets/` gets 404. Verify: the sentence matches the spec.

## 3. Review and PR

- [x] 3.1 Check by hand: build the UI, start the backend with `PI_GALLERY_UI_DIR=frontend/dist`, open `/` and `/library/x`. Verify: both show "Backend connected (version 0.1.0)"; a screenshot goes into the PR.
- [x] 3.2 Run `scripts/check.sh full`, `/opsx:verify`, `/code-review` and `/security-review` (the change serves files from disk). Fix what is a bug today; list the rest under "Later". Verify: `full` exits 0.
- [x] 3.3 Open one PR from `change/ui-serving` with evidence per scenario. Verify: CI is green on the PR.

## Workflow follow-up

- After the user merges the PR: `/opsx:archive ui-serving`.
