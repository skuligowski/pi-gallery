# Tasks

> **Draft.** Written by `/opsx:propose ui-serving`. The points below come from the old `walking-skeleton` tasks.

## 1. Failing tests from the scenarios (tester)

- [ ] 1.1 Write the pytest tests for `ui-serving` (19 scenarios, 2 of them unit). The literal-`..` and absolute-path scenarios call the ASGI app with a hand-built scope and assert the raw path reached the app (design.md, decision 5).
- [ ] 1.2 The user reads the `ui-serving` tests in full.

## 2. UI serving (implementer)

- [ ] 2.1 Implement the UI route and the containment steps (design.md, decision 5), the API not-found route, the `ui_dir` validation and `create_app_from_env`.
