# Proposal

## Why

Keep the architecture small and readable: independent Web and Indexer applications, a SQLite queue, failed interruptions and selected manual retries. Document the decisions before implementing indexing.

## What Changes

- **Area: core** (architecture and task failure policy; documentation only).
- Rewrite the architecture, all ADRs and the ADR template in plain English at the user's explicit request. Keep the important decisions, safety rules and implementation status; remove repetition and speculation.
- **Future breaking behavior:** interrupted tasks fail and require manual retry; only untouched waiting tasks continue automatically after restart. The future Web command replaces `pi-gallery run`.
- Record the implementation order and required specification changes. No runtime changes in this change.

## Capabilities

### New Capabilities

None in this documentation change; `skip_specs: true`.

### Modified Capabilities

None yet. The later Web change replaces `launcher` and updates `container-image`. Queue, recovery, Indexer CLI and selected retry specifications accompany their implementations.

## Impact

- Files: `docs/architecture.md`, the ADR template and seven numbered decisions, this change's proposal, design and tasks, and ADR references in CLAUDE.md. Archived OpenSpec records remain unchanged, including their historical ADR numbers. The user explicitly expanded this documentation pass to include accepted ADRs.
- Scope out: application code, current specs, user-owned vision, CI, gates, dependencies, schemas and API contracts. Remove the Launcher ADR at the user's request. Present the remaining decisions in logical order, with consistent filenames and references. Keep the distinction between accepted decisions and the proposed process design.
- New dependencies: none.
- Validation: documentation review, OpenSpec strict validation, `scripts/check.sh fast` and `scripts/check.sh all`; no invented behavior tests for documentation. Full checks and CI remain required before a later PR is complete.
- Submission: user explicitly requested current branch `arch_refactoring`, an uncommitted diff, and manual review/commit. Do not create a branch, commit or PR. This overrides the normal submission sequence for this session.
