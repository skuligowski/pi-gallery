# pi-gallery

One person directs, agents implement. The full playbook is [agentic_workflow.md](agentic_workflow.md).
Product intent: [docs/vision.md](docs/vision.md) · Shape: [docs/architecture.md](docs/architecture.md) · Decisions: [docs/adr/](docs/adr/) · Current behavior: [openspec/specs/](openspec/specs/)

**Status:** The architecture and ADRs describe the target; the independent Web/Indexer decision is still a draft. The walking skeleton, `ui-serving`, `docker-image` and `launcher` are built. The next changes are the first M1 feature changes.

## Commands

All gates go through one script. Hooks, CI and you run the same thing.

| Purpose              | Command                       |
| -------------------- | ----------------------------- |
| Install dependencies (once, and after lock file changes) | `scripts/setup.sh` |
| Lint                 | `scripts/check.sh lint`       |
| Typecheck            | `scripts/check.sh typecheck`  |
| Tests                | `scripts/check.sh test`       |
| API contract check   | `scripts/check.sh contract`   |
| Validate specs       | `scripts/check.sh spec`       |
| End-to-end tests     | `scripts/check.sh e2e`        |
| Lint + typecheck     | `scripts/check.sh fast`       |
| Everything except e2e (the stop hook) | `scripts/check.sh all` |
| Everything (CI gate) | `scripts/check.sh full`       |
| Regenerate `openapi.json` and the UI types | `scripts/contract.sh` |
| Development mode     | `scripts/dev.sh` (from the `launcher` change, ADR-0007) |
| Run (container)      | `pi-gallery run` (current implementation) |

The gates never install anything. When a gate fails because a tool or package is missing, run `scripts/setup.sh`.

Hooks (`.claude/settings.json`): after every edit `check.sh fast` runs; on stop `check.sh all` runs and blocks
finishing while red.

## How work flows

1. `/opsx:propose <name>` (architect) → user approves the proposal.
2. tester agent writes failing tests from the WHEN/THEN scenarios → user skims them (core changes).
3. `/opsx:apply` (implementer) on branch `change/<name>`.
4. `/opsx:verify` and `/code-review` → fix what is a bug today → open PR with evidence per scenario. `/security-review` runs only when the change touches access, files on disk or user input. The reviewer agent runs only when the user asks.
5. User merges → `/opsx:archive`.

Agents: `architect` (plans, no code) · `tester` (tests only) · `implementer` (code within scope) · `reviewer` (read-only).
No parallel agents until the loop is stable (around Sprint 3).

## Conventions

- Branch per change: `change/<name>`, where `<name>` matches `openspec/changes/<name>/`.
- Conventional Commits: `feat(scope): …`, `fix(scope): …`, `test(scope): …`, `chore: …`, `docs: …`, `ci: …`.
- One change = one PR = ≤1 day of work. Bigger work is split before it starts.
- A PR holds one change and nothing else: no drafts of other changes, no workflow or rule edits.
- Small modules with clear boundaries (see docs/architecture.md). Match the surrounding code's naming, structure and comment density.
- Tests are named after the scenario they prove: `<capability>: WHEN … THEN …`.
- Backend (`backend/`): Python 3.14, managed with uv; ruff for lint and format; pyright, strict for the modules listed under `strict` in `pyproject.toml` (add each new module there) and standard for tests. Module dependencies point one way only: `app, indexer → library, media, taskqueue → db` (docs/architecture.md).
- Frontend (`frontend/`): React + TypeScript (Vite), tested with vitest. Styles are CSS Modules in LESS (`*.module.less`), no CSS-in-JS. Talks to the backend only through types generated from `openapi.json`.
- API contract is code-first: change Pydantic models and routes, then regenerate and commit `openapi.json` and the TypeScript types (ADR-0003).
- Write for a human reader, in replies, proposals, designs and PRs: plain words, short sentences, few of them. Explain how something works as numbered steps, then the catch, then the suggestion. No jargon without explaining it.

## Keep it small

The user reviews every change. A change too big to hold in one's head is a failed change, even when it is green.

For coding tasks, read and apply [Ponytail](.claude/skills/ponytail/SKILL.md) at `full` level by default. It guides implementation choices within the approved scope. This file and the OpenSpec workflow take precedence: keep proposal approval, tests before implementation, scenario coverage, quality gates and user-controlled merges. Ponytail's minimum-test guidance is a floor, not a replacement for the Definition of Done. If a smaller solution changes approved behaviour or scope, propose it before implementing it. Agent roles and the rule against parallel agents still apply.

- At most 8 scenarios per change, and about 400 changed lines (lock files and generated files don't count). More than that: split it.
- A scenario describes behaviour a user would notice or that protects data. Tooling, file formats and cases that cannot happen yet get no scenario.
- Build only what a scenario needs. No options, guards or error handling for a case that does not exist yet.
- Test at the cheapest level that proves the scenario. e2e tests cover one happy path per user journey. Failure cases go to unit or integration tests.
- Tests check behaviour through the public interface. If a test needs the production code to take a special shape, change the test.
- From a review, fix only what is a bug today. List the rest in the PR under "Later" and leave the code alone.

## Definition of Done

A change is done only when all of these hold:

- [ ] `scripts/check.sh full` passes locally **and** CI is green on the PR
- [ ] Every WHEN/THEN scenario has a test that asserts it; every user journey has one e2e test of its happy path
- [ ] Every task in `tasks.md` is checked off
- [ ] Diff stays within the proposal's scope
- [ ] No new dependencies unless approved in the proposal
- [ ] An ADR exists if the architecture changed
- [ ] PR contains evidence per scenario (test name + output/screenshot)
- [ ] After merge: change archived with `/opsx:archive`, so `openspec/specs/` matches reality

## FORBIDDEN ACTIONS

Never do these. If a task seems to require one, **stop and ask the user**.

- Never push to `main`, force-push, or merge PRs. All work goes through a PR the user accepts.
- Never skip, weaken, delete or `.only` tests, and never bypass hooks (`--no-verify`) to get green.
- Never edit an accepted ADR in `docs/adr/`. New ADRs are drafted as `Status: Proposed` only.
- Never read, write or commit secrets (`.env*`, `secrets/`, keys, tokens).
- Never change infrastructure, CI (`.github/`), gates (`scripts/check.sh`, `.claude/settings.json`, `.claude/hooks/`) or this file without the user asking.
- Never add, remove or upgrade dependencies without approval in the proposal.
- Never change a data schema or public contract without an approved proposal that says so.
- Never implement without an approved OpenSpec change, and never work outside its scope.
- Never claim something passed without running it. Hooks and CI are the evidence, not your word.
- Never edit `docs/vision.md`; it belongs to the user.
