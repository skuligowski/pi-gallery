# Tasks

## 1. Architecture documentation

No runtime scenarios change, so no failing behavior tests are needed for this documentation-only change.

- [x] 1.1 Review existing implementation, specs and ADR-0003 through ADR-0007; identify conflicts in design.md and ADR-0008.
- [x] 1.2 Draft ADR-0008 with independent services, failed interruptions, selected retries and stale-attempt protection; verify that no automatic requeue policy remains.
- [x] 1.3 Update architecture.md to distinguish the proposed target from the implemented launcher; preserve current specs and owner-controlled vision.
- [x] 1.4 Record small follow-up changes and specification transitions in design.md; no runtime implementation or placeholder Indexer.

## 2. Validation and handoff

- [x] 2.1 Check documentation consistency, scope and links; run strict OpenSpec validation and `scripts/check.sh fast` / `scripts/check.sh all` (passed: 11 backend tests, 2 frontend tests, contract and all 7 OpenSpec items).
- [ ] 2.2 User reviews the uncommitted diff on `arch_refactoring` and accepts the proposed ADR; leave commit control with the user.

## Workflow follow-up

- Before a PR, run `scripts/check.sh full`, `/opsx:verify` and `/code-review`; include validation evidence (no new runtime scenarios in this change). PR creation is deferred at the user's request.
- Archive only after merge; current behavior specs remain unchanged by this documentation change.
