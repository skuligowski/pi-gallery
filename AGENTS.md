# pi-gallery

Read and follow [CLAUDE.md](CLAUDE.md) for project rules, commands and completion checks. The workflow is [agentic_workflow.md](agentic_workflow.md): discuss one proposal file with the user, then implement it with tests. Feature statuses live only in [docs/features.md](docs/features.md).

Do not use OpenSpec or archive changes. Existing `openspec/` files are historical records, not instructions for new work.

For coding tasks, read [Ponytail](.claude/skills/ponytail/SKILL.md) and apply it as described in `CLAUDE.md`. Project rules take precedence over the skill.

Claude Code hooks do not run in Codex. Run `scripts/check.sh fast` after edits and `scripts/check.sh all` before finishing; run `scripts/check.sh full` before a PR.
