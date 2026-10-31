---
description: Sprint close report - done, open, tech debt, spec drift, questions for the user
allowed-tools: Bash(git log *), Bash(git diff *), Bash(gh pr list *), Bash(gh issue list *), Bash(gh run list *), Bash(openspec list *), Bash(openspec show *), Bash(openspec validate *), Bash(scripts/check.sh *)
argument-hint: "[since, e.g. 2026-10-20 or a tag; default: 2 weeks ago]"
---

Prepare the sprint-close report for pi-gallery. Read-only: do not edit anything.

Period: since `$ARGUMENTS` (default: 2 weeks ago).

Gather:
1. `git log --since=<period> --oneline main` and merged PRs: `gh pr list --state merged --search "merged:>=<date>"`
2. Open PRs and issues: `gh pr list`, `gh issue list`
3. `openspec list` (in-flight changes) and `openspec list --specs`
4. CI health on main: `gh run list --branch main --limit 20`
5. `scripts/check.sh all`

Report these sections, short and factual:

## Done
Changes archived / PRs merged this period, each with core/non-core tag.

## Open
In-flight changes and PRs, with where each is stuck.

## Tech debt
TODOs added this period, skipped or flaky tests, workarounds noticed in diffs.

## Spec drift
Merged changes not yet archived, code that contradicts `openspec/specs/**`, ADRs that no longer match the code.

## Repeated mistakes → retro candidates
Patterns that needed fixing more than once (from PR comments, fix-up commits, reverted commits). For each, propose a concrete rule for CLAUDE.md, a hook, or a test.

## Questions for you
Decisions only the user can make: priorities, core/non-core re-tagging, scope calls.
