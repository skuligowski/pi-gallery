# Agentic Development Workflow — One Person Directing

Reference playbook: you act as stakeholder/director, AI agents do the implementation. Control comes from three places the agents can't skip: **approved specs (OpenSpec)**, **deterministic quality gates (hooks + CI)**, and **PRs you accept or reject**.

**Legend:** 👤 you · 🤖 agent · 🚦 gate (work stops until you approve)

---

## Principles (backed by evidence)

1. **Gates must be deterministic.** Hooks and CI verify; an agent saying "I verified it" is not evidence.
2. **Spec quality determines output quality.** Vague specs → unusable output.
3. **FORBIDDEN ACTIONS** are explicit — in `CLAUDE.md` and in every proposal.
4. **Autonomy per area:** _core_ (domain logic) = you review design + PR closely; _non-core_ (scaffolding, config, plumbing) = more autonomous. Demote an area to core if it needs repeated fixes.
5. **Sprint 1 delivers setup, not features.** That's normal.
6. **No parallel agents until ~Sprint 3**, when the loop is stable (parallel agents can fail silently).
7. **Small changes (≤1 day), small modules, specs kept current** — quality drops as the codebase grows otherwise.
8. **Every repeated mistake becomes a rule, hook, or test** (retro each sprint).

---

## Tooling

| Tool              | Purpose                                                                 | Install                                                                          |
| ----------------- | ----------------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| Claude Code       | Agents, plan mode, hooks, subagents, `/code-review`, `/security-review` | VS Code extension / CLI                                                          |
| `gh` (GitHub CLI) | Agents open PRs, read comments, check CI                                | `brew install gh` → `gh auth login`                                              |
| OpenSpec          | Spec-driven changes: proposal → apply → archive                         | `brew install openspec` or `npm i -g @fission-ai/openspec@latest` (Node ≥ 22.12) |

**OpenSpec commands (Claude Code):**

- `/opsx:explore` — think through / read code before planning
- `/opsx:propose <name>` — creates `openspec/changes/<name>/` with `proposal.md`, `specs/` (deltas, WHEN/THEN scenarios), `design.md`, `tasks.md`
- `/opsx:apply` — implements tasks, checks them off
- `/opsx:verify` — verifies implementation vs spec _(expanded profile: `openspec config profile` → `openspec update`)_
- `/opsx:archive` — merges deltas into `openspec/specs/`, moves change to `changes/archive/`

Check the [OpenSpec README](https://github.com/Fission-AI/OpenSpec) for current syntax — command names have changed before.

### Ponytail

The [Ponytail core skill](.claude/skills/ponytail/SKILL.md) is installed in this repository for Claude Code and exposed to Codex through `.agents/skills/ponytail`. `CLAUDE.md` and `AGENTS.md` apply it to coding tasks at `full` level. Use `/ponytail` in Claude Code or `$ponytail` in Codex to invoke it explicitly; `lite`, `full`, `ultra` and `off` select the level for the session.

Ponytail helps choose the smallest complete implementation inside an approved OpenSpec change. Proposal approval, tester-first work, scenario coverage, existing reviews, gates and user merges remain required. This is a core-skill installation; Ponytail's plugin hooks, dashboard and separate review/task-to-PR commands are not installed.

Source: [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail/tree/c01848810e995f356b91dfcf5d1d24fa8c5dda67/skills/ponytail), pinned to `c01848810e995f356b91dfcf5d1d24fa8c5dda67` (MIT). Keep the upstream skill unchanged; project-specific integration rules belong in `CLAUDE.md`.

---

## Repo layout

```
CLAUDE.md                 # rules, commands, Definition of Done, FORBIDDEN ACTIONS
docs/
  vision.md               # problem, users, capabilities, non-goals (yours)
  architecture.md         # stack, module boundaries
  adr/                    # one file per architectural decision
openspec/
  specs/                  # current truth: what the system does
  changes/<name>/         # in-flight change proposals
  changes/archive/        # completed changes
.claude/
  settings.json           # permissions + hooks (the gates)
  agents/                 # architect, tester, implementer, reviewer
  commands/               # /sprint-review etc.
.github/workflows/ci.yml  # same checks as hooks, required on main
```

### Agents (`.claude/agents/`)

- **architect** — read-only; explores, drafts proposals/design/ADRs
- **tester** — writes tests from spec scenarios _before_ implementation
- **implementer** — executes `tasks.md` within the approved scope
- **reviewer** — read-only, fresh context; checks diff vs spec, CLAUDE.md, ADRs

### CLAUDE.md must contain

- Build / test / lint / typecheck commands
- Coding conventions
- **Definition of Done:** tests green, types check, one e2e test per user journey, spec archived, ADR if architecture changed, no new deps without approval
- **FORBIDDEN ACTIONS:** off-limits paths (`docs/adr/`, secrets, infra), schema/dependency changes without escalation, never push to `main`, never weaken or skip tests

### Hooks & permissions (`.claude/settings.json`)

- After each edit: lint + typecheck
- On stop: run test suite — agent can't finish while red
- Allow: test, lint, build. Ask: `git push`, adding dependencies, infra/secrets.

---

## Phase 0 — Setup (once, ≈1 h)

| #   | Where       | Who   | Do                                                                                                                            |
| --- | ----------- | ----- | ----------------------------------------------------------------------------------------------------------------------------- |
| 0.1 | GitHub web  | 👤    | Repo exists/private. **Settings → Branches:** protect `main` — require PR + passing checks                                    |
| 0.2 | Terminal    | 👤    | `brew install gh openspec` → `gh auth login`                                                                                  |
| 0.3 | Claude Code | 🤖    | Scaffold: CLAUDE.md, hooks, permissions, agents, CI, `openspec init` (pick Claude Code), `openspec config profile` (expanded) |
| 0.4 | VS Code     | 👤 🚦 | Read CLAUDE.md, edit **Definition of Done** + **FORBIDDEN ACTIONS**, commit                                                   |

### Existing project (brownfield) — extra steps

| #   | Where       | Who | Do                                                                                                                             |
| --- | ----------- | --- | ------------------------------------------------------------------------------------------------------------------------------ |
| 0.5 | Claude Code | 🤖  | `/init` to draft CLAUDE.md from the codebase; you correct it 🚦                                                                |
| 0.6 | Claude Code | 🤖  | `/opsx:explore` → document existing architecture into `docs/architecture.md` + ADRs for decisions already made                 |
| 0.7 | Claude Code | 🤖  | Make sure lint/typecheck/tests run in CI. Add **characterization tests** around areas you'll change first                      |
| 0.8 | —           | 🤖  | **Don't spec the whole system up front.** Write specs for an area the first time a change touches it (spec grows with changes) |

Undocumented legacy behavior is the #1 source of rework — capture it in specs/tests before changing it.

---

## Phase 1 — Foundation (Sprint 0, ≈2–4 h of your time)

| #   | Where            | Who   | Do                                                                                              |
| --- | ---------------- | ----- | ----------------------------------------------------------------------------------------------- |
| 1.1 | `docs/vision.md` | 👤    | Problem, users, key capabilities, **non-goals** (content is yours)                              |
| 1.2 | Claude Code      | 🤖    | `/opsx:explore` architecture → `docs/architecture.md` + ADRs                                    |
| 1.3 | PR               | 👤 🚦 | Approve stack + ADRs → locked                                                                   |
| 1.4 | Claude Code      | 🤖    | Walking skeleton: app shell, CI, one e2e test, deploy _(greenfield; skip for existing project)_ |
| 1.5 | Claude Code      | 🤖    | Split vision into small changes (≤1 day), tag **core / non-core**                               |
| 1.6 | GitHub Issues    | 👤 🚦 | Prioritize, pick Sprint 1 scope                                                                 |

---

## Phase 2 — Per change (core loop)

| #   | Where       | Who            | Do                                                                                                                                                  |
| --- | ----------- | -------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| 2.1 | Claude Code | 🤖             | `/opsx:propose <change>` → proposal, spec deltas (WHEN/THEN), design, tasks                                                                         |
| 2.2 | VS Code     | 👤 🚦          | **Review proposal:** scope right? scenarios complete? design OK? forbidden actions listed? Reject cheaply here. _(Core: read all. Non-core: skim.)_ |
| 2.3 | Claude Code | 🤖 tester      | Write failing tests from scenarios                                                                                                                  |
| 2.4 | PR draft    | 👤 🚦          | **Skim tests** — do they really assert the scenarios? _(core only)_                                                                                 |
| 2.5 | Claude Code | 🤖 implementer | `/opsx:apply` on branch `change/<name>`; hooks enforce lint/types/tests                                                                             |
| 2.6 | Claude Code | 🤖 reviewer    | `/opsx:verify` + `/code-review` (`/security-review` only for access, files or user input) → fix bugs → open PR with evidence per scenario |
| 2.7 | GitHub PR   | 👤 🚦          | CI green, check evidence, **click through the running app**. Merge, or comment → _"address comments on #N"_                                         |
| 2.8 | Claude Code | 🤖             | `/opsx:archive` → specs reflect reality                                                                                                             |

### Proposal checklist (step 2.2)

- [ ] **Task:** one clear statement, scope in / out, expected files
- [ ] **Scenarios:** at most 8 WHEN/THEN, only what a user would notice or what protects data
- [ ] **Validation:** which tests must pass, which gates apply
- [ ] **Submit:** branch / commit / PR conventions
- [ ] **Forbidden:** paths, deps, schema, security constraints for this change
- [ ] Fits in ≤1 day; otherwise split

### PR acceptance checklist (step 2.7)

- [ ] CI green (not just "agent says green")
- [ ] Every scenario has evidence (test name + screenshot/output)
- [ ] Diff stays within proposal scope; no surprise deps or files
- [ ] Tests actually assert behavior (not mocked into meaninglessness)
- [ ] Manually tried the feature in the running app

---

## Phase 3 — Sprint close (every 1–2 weeks, ≈30–60 min)

| #   | Where         | Who     | Do                                                                         |
| --- | ------------- | ------- | -------------------------------------------------------------------------- |
| 3.1 | Claude Code   | 🤖      | `/sprint-review`: done / open / tech debt / spec drift / questions for you |
| 3.2 | You           | 👤 🚦   | Accept increment, re-prioritize backlog, re-tag core/non-core              |
| 3.3 | CLAUDE.md     | 👤 + 🤖 | **Retro:** each repeated mistake → new rule, hook, or test                 |
| 3.4 | From Sprint 3 | 👤      | If stable: allow 2–3 non-core changes in parallel worktrees                |

---

## Where your time goes

- **Most:** 2.2 proposal review, 2.7 acceptance
- **Some:** 2.4 test skim (core), 3.3 retro
- **Almost none:** 2.5–2.6 (agent work)

---

## Evidence & sources

- **[One Developer Is All You Need](https://arxiv.org/html/2605.18461v1)** (arXiv 2026, Itaú Unibanco): one engineer + 4 agents, spec-driven, brownfield. 25 stories planned for 4 people × 6 sprints delivered by 1 person in 3 sprints; ~92%/90% coverage; 113/113 integration, 65/65 e2e; 1 validation defect, 0 post-release. Sprint 1 delivered zero features (setup). Vague specs → unusable output; undocumented legacy contracts → most rework. Single case, no control group.
- Solo-developer reports (anecdotal): implementer/tester/reviewer subagents; self-verifying subagents didn't work; quality dropped around ~10k LOC without tighter scoping; parallel agents failed silently.
  - [PathQuest — outdoor platform](https://openclawradar.com/article/solo-developer-outdoor-platform-claude-code-lessons)
  - [Production iOS app solo with Claude](https://dev.to/sahil_kat/how-i-shipped-a-production-ios-app-solo-with-claude-26l3)
  - [How I Built a Production App with Claude Code](https://leadershiplighthouse.substack.com/p/how-i-built-a-production-app-with)
  - [Building Developers Digest with Claude Code](https://www.developersdigest.tech/blog/case-study-building-dd-with-ai)
- [Fission-AI/OpenSpec](https://github.com/Fission-AI/OpenSpec)
- [Addy Osmani — My LLM coding workflow going into 2026](https://addyosmani.com/blog/ai-coding-workflow/)
