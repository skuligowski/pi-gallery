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
- [ ] 2.2 User reviews the uncommitted diff on `arch_refactoring` and accepts the proposed ADR; leave commit control with the user.

## Workflow follow-up

- Before a PR, run `scripts/check.sh full`, `/opsx:verify` and `/code-review`; include validation evidence (no new runtime scenarios in this change). PR creation is deferred at the user's request.
- Archive only after merge; current behavior specs remain unchanged by this documentation change.
