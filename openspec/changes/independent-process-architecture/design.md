# Design

## Context

See proposal.md for scope. The current launcher starts only Uvicorn. All six existing specs describe implemented foundation behavior; no queue or Indexer specification exists yet.

## Goals / Non-Goals

Record the agreed target in ADR-0002 and architecture.md while keeping implemented behavior explicit. Do not implement the CLI, queue, subprocess helper or schema, and do not rewrite current capability specs as if they were delivered.

## Decisions

- The ADRs cover stack, processes, API, database, queue, media and deployment, in that order. Each decision has one home; the architecture links to it.
- Failed interruptions and selected manual retry replace automatic recovery. Keep five states and attempt ownership; no retry budget or automatic requeueing.
- The user explicitly requested rewriting and renumbering all ADRs and removing the Launcher decision entirely. Keep decision dates and status distinctions, update references, and avoid historical replacement notes in the current design. Keep vision.md untouched and identify its automatic-resumption wording for the owner.
- Avoid runtime spec deltas in this documentation change (`skip_specs: true`). Later changes introduce behavior and its integration scenarios together.
- Rejected alternatives and execution details live in ADR-0002 rather than duplicating them here.

## Risks / Trade-offs

- Documentation could imply implemented functionality → label the architecture as a proposed target and retain the current runtime summary.
- Interruptions require user action → explicitly document manual retry after shutdown, power loss and lost ownership.
- Leases do not stop a hung process → guard every effect and document the need for manual intervention for a hung sole Indexer or broken storage.

## Migration Plan

Each item is a later separately approved change, split further if it exceeds the repository's size/scenario limits:

1. `web-cli`: replace launcher with direct Web startup; update packaging, Compose, dev commands, Playwright and smoke tests; replace `launcher` spec and update `container-image`. Verify graceful signal exit behavior with pinned Uvicorn.
2. `sqlite-bootstrap`: concurrent initialization, connection settings and format checks.
3. `drive-configuration`, then `directory-identity`: shared drive setup and stable lookup; browsing may proceed independently afterward.
4. `persistent-task-queue`, then `task-ownership-failure`: lifecycle, batches, claims, deduplication, expiry-to-failed and stale-write rejection, tested with independent consumers.
5. `scan-discovery`, then `scan-reconciliation`: actual scan work and safe deletion after complete traversal.
6. `indexer-cli`: enqueue and execution modes backed by the real scan handler; add the functional Compose service. No placeholder Indexer.
7. Media processing changes: bounded execution, safe publication, photos and video thumbnails in reviewable slices.
8. Indexing API/progress and selected manual retry through shared Web/CLI operations; retry includes active-run and deduplication checks.

No deployment or data migration occurs now. Reverting these documentation changes restores the previous description. Before any future PR: full gates, verification, review and CI evidence. The user reviews and commits the current diff themselves.
