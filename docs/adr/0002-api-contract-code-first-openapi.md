# ADR-0002: Code-first API contract with committed openapi.json

- **Status:** Proposed
- **Date:** 2026-11-01
- **Area:** non-core

## Context

The backend (Python, FastAPI) and the UI (React, TypeScript) are separate projects ([ADR-0001](0001-backend-stack.md)). CLAUDE.md forbids changing a public contract without an approved proposal, so every contract change must be visible and reviewable in a PR. The user wants the UI to be rewritable later from the contract alone. The UI needs types that match what the backend actually returns.

## Decision

Pydantic models and FastAPI routes are the source of the contract. FastAPI generates `openapi.json`, which is committed at the repository root. The UI's TypeScript types are generated from it with openapi-typescript and committed as well. `scripts/check.sh` regenerates both and fails if the committed `openapi.json` or the generated TypeScript types differ from what the code produces.

Every type that crosses the API is a named Pydantic model or Enum, never an anonymous `dict`, `Literal` or nested inline structure. FastAPI then defines it once under `components/schemas` and refers to it everywhere else, and the UI gets one named TypeScript type for it. The reviewer agent checks this.

## Alternatives considered

- **Spec-first:** a hand-written `openapi.yaml` with Pydantic models generated from it. Rejected because generated Pydantic models are clunkier than hand-written ones, the routes still have to be checked against the spec separately, and every change takes more steps (edit spec, regenerate, adapt routes).

## Consequences

- Any change to request/response shapes shows up as a diff of `openapi.json` in the PR, where the reviewer and the user can see it and match it against the approved proposal.
- The UI cannot drift from the backend: stale types fail the gate.
- Adding the drift check means changing `scripts/check.sh` and CI, which the walking skeleton does at the user's request; which gate hosts it is decided there.
- Generation must be deterministic (stable ordering) so the check does not flap.
