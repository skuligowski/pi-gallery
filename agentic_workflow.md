# Working with agents

From 2026-12-23, new features use one proposal followed by implementation with tests. The user decides what to build and reviews the result. [CLAUDE.md](CLAUDE.md) holds project rules and check commands.

## 1. Discuss the proposal

Read the relevant code and discuss the feature with the user. Capture the agreed scope in `docs/proposals/<feature>.md`, using four sections:

- **Goal:** the problem and intended result.
- **What to implement:** behavior, boundaries and what is outside this change.
- **Guidelines:** constraints and useful implementation guidance, including any dependency, schema or API changes.
- **Done when:** observable acceptance criteria and how to verify them.

Keep it short and concrete. Put design details in this file when needed; do not create separate design, task or spec files. Proposals have no status field.

Add a link in [docs/features.md](docs/features.md) with status Proposed. Discuss and revise the proposal until the user approves it. Approval in the conversation is sufficient; do not ask for it again. Preparing a proposal alone does not authorize implementation.

Small fixes, documentation and tooling changes can use the user's explicit request as their scope; do not require a proposal just for paperwork.

## 2. Implement with tests

Start a branch from current `main`, unless the user specifies another base or branch. Read the proposal and relevant architecture decisions. Record Approved, then In progress in `docs/features.md` as work proceeds; keep all feature status there.

Implement the approved behavior and relevant tests together. For a bug fix, first reproduce the failure with a test where practical. For new behavior, write tests that would fail without the implementation. Use unit or integration tests for failures and one browser happy path per user journey. Documentation-only changes need checks, not artificial behavior tests.

Work through the proposal's acceptance criteria. No separate tester handoff, test approval, task checklist file or slash command is required. Ask only when scope or behavior needs a new decision; approval already given remains valid. Use extra agents only when the user asks.

Run `scripts/check.sh fast` after edits, `scripts/check.sh all` before handing work back, and `scripts/check.sh full` before opening a PR. These checks cover lint, types, tests and API-contract consistency; `full` also runs browser tests. CI additionally builds and smoke-tests the ARM64 image.

## 3. Review and finish

Review the diff against the proposal. Report what changed, test results and any limitations. Open a PR when requested, with a short description, a proposal link when applicable and validation evidence. The user reviews and merges it.

Update `docs/features.md` in the implementation PR: mark delivered, tested behavior Done, or Partial with its limits, and link the PR. The version on `main` reflects merged features; a feature marked Done on an implementation branch is still awaiting merge. Keep the proposal at its original path. No follow-up archive PR or document move is needed.

## What each document is for

| File | Purpose |
| --- | --- |
| `docs/vision.md` | The user's product goals; agents do not edit it |
| `docs/features.md` | Feature statuses, what works, proposal and PR links |
| `docs/proposals/<feature>.md` | One agreed description of work to implement |
| `docs/architecture.md` and `docs/adr/` | Shared design and important decisions |
| Tests and PRs | Behavior checks and implementation history |

OpenSpec is no longer part of the workflow. Preserve existing `openspec/` records as history; do not create changes, synchronize specs or archive work there. New proposals and tests describe new behavior.

[Ponytail](.claude/skills/ponytail/SKILL.md) guides the smallest complete implementation. The optional architect, tester, implementer and reviewer roles follow this same workflow when explicitly requested; they are not required stages.
