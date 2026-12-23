---
description: Summarize delivered features, open work, test health and decisions needed
allowed-tools: Read, Grep, Glob, Bash(git log *), Bash(git diff *), Bash(gh pr list *), Bash(gh issue list *), Bash(gh run list *), Bash(scripts/check.sh *)
argument-hint: "[since, e.g. 2026-12-23; default: 2 weeks ago]"
---

Prepare a short, read-only progress report since `$ARGUMENTS` (default: two weeks ago).

Read `docs/features.md`, relevant proposals, recent commits, merged/open PRs and CI results. Run `scripts/check.sh all` if reporting local check results.

Summarize what was delivered, what is in progress, current bugs or test failures, and decisions needed from the user. Flag feature descriptions that no longer match the code. Do not create files, update statuses, use OpenSpec or request archive work.
