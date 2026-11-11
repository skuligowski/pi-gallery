## Change

OpenSpec change: `openspec/changes/<name>/` · Area: core / non-core

<!-- One sentence: what this PR does and why. -->

## Evidence per scenario

| Scenario (WHEN / THEN) | Test | Result | Screenshot / output |
| ---------------------- | ---- | ------ | ------------------- |
|                        |      |        |                     |

## Reviews run

- [ ] `/opsx:verify`
- [ ] `/code-review`
- [ ] `/security-review` (only if the change touches access, files on disk or user input)

### Later

<!-- Review findings that are not a bug today. Listed, not fixed. -->

## Acceptance checklist (reviewer: human)

- [ ] CI green (not just "agent says green")
- [ ] Every scenario has evidence (test name + screenshot/output)
- [ ] Diff stays within proposal scope; no surprise deps or files
- [ ] Small enough to review: at most 8 scenarios, about 400 changed lines
- [ ] Tests actually assert behavior (not mocked into meaninglessness)
- [ ] Manually tried the feature in the running app
