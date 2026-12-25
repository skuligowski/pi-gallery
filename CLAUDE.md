# pi-gallery

One person directs, agents implement. The full playbook is [agentic_workflow.md](agentic_workflow.md).
Product intent: [docs/vision.md](docs/vision.md) · Shape: [docs/architecture.md](docs/architecture.md) · Decisions: [docs/adr/](docs/adr/) · Features and status: [docs/features.md](docs/features.md)

The architecture describes the target. Read `docs/features.md` for implemented behavior and limitations; keep feature statuses only there.

## Commands

All gates go through one script. Hooks, CI and you run the same thing.

| Purpose              | Command                       |
| -------------------- | ----------------------------- |
| Install dependencies (once, and after lock file changes) | `scripts/setup.sh` |
| Lint                 | `scripts/check.sh lint`       |
| Typecheck            | `scripts/check.sh typecheck`  |
| Tests                | `scripts/check.sh test`       |
| API contract check   | `scripts/check.sh contract`   |
| End-to-end tests     | `scripts/check.sh e2e`        |
| Lint + typecheck     | `scripts/check.sh fast`       |
| Everything except e2e (the stop hook) | `scripts/check.sh all` |
| Everything (CI gate) | `scripts/check.sh full`       |
| Regenerate `openapi.json` and the UI types | `scripts/contract.sh` |
| Development mode     | `scripts/dev-be.sh` (Web), `scripts/dev-indexer.sh` (Indexer), `scripts/dev-ui.sh` (Vite) |
| Run (container)      | `pi-gallery web` |

The gates never install anything. When a gate fails because a tool or package is missing, run `scripts/setup.sh`.

Hooks (`.claude/settings.json`): after every edit `check.sh fast` runs; on stop `check.sh all` runs and blocks
finishing while red.

## How work flows

1. Discuss the feature with the user and write one `docs/proposals/<feature>.md`: **Goal**, **What to implement**, **Guidelines**, **Done when**. No status field, separate design document or task file.
2. The user approves the proposal in the conversation. Approval already given remains valid; do not ask for it again. A request to prepare a proposal alone is not approval to implement it.
3. Implement the agreed scope with meaningful tests. Track status and delivered behavior only in `docs/features.md`, with proposal and PR links.
4. Review the diff against the acceptance criteria, run the checks, and report results and limitations. Open a PR when requested; the user reviews and merges it.

Small fixes, documentation and tooling changes may use an explicit user request as their scope; do not create a proposal merely for process. Ask before expanding agreed scope, not for routine implementation choices.

No OpenSpec commands, spec synchronization or archiving for new work. Existing `openspec/` records are historical; preserve them. Proposals stay at their original paths after implementation.

The implementing agent normally writes tests too. Architect, tester, implementer and reviewer roles are optional; use extra agents only when the user asks. No mandatory handoffs or review slash commands.

## Conventions

- Start each feature on `change/<feature>` from current `main`, unless the user specifies another base or branch. Use `docs/<name>` for documentation work.
- Conventional Commits: `feat(scope): …`, `fix(scope): …`, `test(scope): …`, `chore: …`, `docs: …`, `ci: …`.
- One change = one PR = ≤1 day of work. Bigger work is split before it starts.
- Keep each PR within the user's agreed scope. Include related documentation and tests; do not bundle unrelated work.
- Small modules with clear boundaries (see docs/architecture.md). Match the surrounding code's naming, structure and comment density.
- Name tests after the behavior they prove; use the proposal's acceptance criteria to choose coverage.
- Backend (`backend/`): Python 3.14, managed with uv; ruff for lint and format; pyright, strict for the modules listed under `strict` in `pyproject.toml` (add each new module there) and standard for tests. Module dependencies point one way only: `app, indexer → library, media, taskqueue → db` (docs/architecture.md).
- Frontend (`frontend/`): React + TypeScript (Vite), tested with vitest. Styles are CSS Modules in LESS (`*.module.less`), no CSS-in-JS. Talks to the backend only through types generated from `openapi.json`.
- API contract is code-first: change Pydantic models and routes, then regenerate and commit `openapi.json` and the TypeScript types (ADR-0003).
- Write for a human reader, in replies, proposals, designs and PRs: plain words, short sentences, few of them. Explain how something works as numbered steps, then the catch, then the suggestion. No jargon without explaining it.

## Keep it small

The user reviews every change. A change too big to hold in one's head is a failed change, even when it is green.

For coding tasks, read and apply [Ponytail](.claude/skills/ponytail/SKILL.md) at `full` level by default. It guides implementation choices within approved scope. Project rules take precedence: keep user approval, acceptance coverage, quality gates and user-controlled merges. If a smaller solution changes agreed behavior or scope, discuss it before implementing it.

- Aim for a change that can be reviewed in one sitting; split larger features into useful pieces with the user.
- Acceptance criteria describe observable behavior or data protection. Avoid speculative features and cases that cannot happen yet.
- Implement with tests that fail without the required behavior. Reproduce bugs before fixing them where practical. Documentation-only edits do not need artificial behavior tests.
- Test at the cheapest useful level. e2e tests cover one happy path per user journey. Failure cases go to unit or integration tests.
- Tests check behaviour through the public interface. If a test needs the production code to take a special shape, change the test.
- From a review, fix only what is a bug today. List the rest in the PR under "Later" and leave the code alone.

## Definition of Done

A change is done only when all of these hold:

- [ ] `scripts/check.sh full` passes locally **and** CI is green on the PR
- [ ] Acceptance criteria are met and verified with relevant tests; new user journeys have a browser happy-path test
- [ ] Diff stays within the proposal's scope
- [ ] No new dependencies unless approved in the proposal
- [ ] An ADR exists if the architecture changed
- [ ] PR briefly describes the result, links the proposal when applicable, and reports tests and limitations
- [ ] `docs/features.md` reflects delivered behavior and links the proposal and PR where applicable; no archive step

## FORBIDDEN ACTIONS

Never do these. If a task seems to require one, **stop and ask the user**.

- Never push to `main`, force-push, or merge PRs. All work goes through a PR the user accepts.
- Never skip, weaken, delete or `.only` tests, and never bypass hooks (`--no-verify`) to get green.
- Never edit an accepted ADR in `docs/adr/`. New ADRs are drafted as `Status: Proposed` only.
- Never read, write or commit secrets (`.env*`, `secrets/`, keys, tokens).
- Never change infrastructure, CI (`.github/`), gates (`scripts/check.sh`, `.claude/settings.json`, `.claude/hooks/`) or this file without the user asking.
- Never add, remove or upgrade dependencies without approval in the proposal.
- Never change a data schema or public contract without an approved proposal that says so.
- Never implement a new feature without an approved proposal, or work outside the user's agreed scope. Explicit requests authorize small fixes, documentation and tooling changes.
- Never claim something passed without running it. Hooks and CI are the evidence, not your word.
- Never edit `docs/vision.md`; it belongs to the user.
