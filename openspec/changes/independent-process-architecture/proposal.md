# Proposal

## Why

The planned Launcher duplicates service supervision already available in Docker Compose. Decide on independent Web and Indexer applications before building the queue, with failed interruptions and selected manual retries instead of automatic recovery.

## What Changes

- **Area: core** (architecture and task failure policy; documentation only).
- Draft ADR-0008 and update the target architecture, including ownership, publication and deployment boundaries.
- **Future breaking behavior:** interrupted tasks fail and require manual retry; only untouched waiting tasks continue automatically after restart. The future Web command replaces `pi-gallery run`.
- Record the implementation order and required specification changes. No runtime changes in this change.

## Capabilities

### New Capabilities

None in this documentation change; `skip_specs: true`.

### Modified Capabilities

None yet. The later Web change replaces `launcher` and updates `container-image`. Queue, recovery, Indexer CLI and selected retry specifications accompany their implementations.

## Impact

- Files: `docs/architecture.md`, new `docs/adr/0008-independent-web-and-indexer.md`, and this change's metadata, proposal, design and tasks.
- Scope out: application code, current specs, historical ADR bodies, user-owned vision, CI, gates, dependencies, schemas and API contracts. The new ADR records which earlier decisions it supersedes on acceptance.
- New dependencies: none.
- Validation: documentation review, OpenSpec strict validation, `scripts/check.sh fast` and `scripts/check.sh all`; no invented behavior tests for documentation. Full checks and CI remain required before a later PR is complete.
- Submission: user explicitly requested current branch `arch_refactoring`, an uncommitted diff, and manual review/commit. Do not create a branch, commit or PR. This overrides the normal submission sequence for this session.
