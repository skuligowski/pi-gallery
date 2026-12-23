# Tasks

## 1. Architecture documentation

No runtime scenarios change, so no failing behavior tests are needed for this documentation-only change.

- [x] 1.1 Review existing implementation, specs and decisions; capture the target design and implementation boundaries.
- [x] 1.2 Draft ADR-0002 with independent services, failed interruptions, selected retries and stale-attempt protection; verify that no automatic requeue policy remains.
- [x] 1.3 Update architecture.md to distinguish the proposed target from the implemented launcher; preserve current specs and owner-controlled vision.
- [x] 1.4 Record small follow-up changes and specification transitions in design.md; no runtime implementation or placeholder Indexer.

- [x] 1.5 Rewrite architecture, the ADR template and all decisions in plain English as explicitly requested; preserve key safety rules, exact directory-ID format, links and current/target distinction.

- [x] 1.6 Remove the Launcher ADR, renumber the seven remaining decisions in logical order, simplify the template and update ADR references.

## 2. Validation and handoff

- [x] 2.1 Recheck documentation consistency, scope and links after the rewrite; `scripts/check.sh fast` and `scripts/check.sh all` passed (11 backend tests, 2 frontend tests, contract and 7 OpenSpec items). Local file links and section anchors resolve.
- [x] 2.2 User reviewed and merged the architecture documentation in PR #18 on 2026-12-21. ADR-0002 remains Proposed; formal acceptance is not part of this archive.

## Workflow follow-up

- PR #18 merged with both CI jobs passing. Full local checks passed before the PR; separate `/opsx:verify` and `/code-review` runs were not recorded.
- Archived after merge on 2026-12-23. This documentation change has no runtime spec deltas; the companion `web-cli` change updates current behavior specs.
