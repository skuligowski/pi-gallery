# ADR-0002: Code-first API contract with committed openapi.json

- **Status:** Proposed
- **Date:** 2026-11-01
- **Area:** non-core

## Context

The backend (Python, FastAPI) and the UI (React, TypeScript) are separate projects ([ADR-0001](0001-backend-stack.md)). CLAUDE.md forbids changing a public contract without an approved proposal, so every change to the contract must be visible in a PR, where it can be reviewed. The user wants to be able to rewrite the UI later using only the contract. The UI needs types that match what the backend really returns.

## Decision

The Python code is the source of the contract: Pydantic models and FastAPI routes. FastAPI generates `openapi.json` from them, and the file is committed at the root of the repository. The UI's TypeScript types are generated from it with openapi-typescript and committed too. `scripts/check.sh` generates both files again and fails if the committed `openapi.json` or the committed TypeScript types differ from what the code produces.

Every type used in the API is a named Pydantic model or Enum, never an unnamed `dict`, `Literal` or nested structure written in place. FastAPI then defines it once under `components/schemas` and points to that definition everywhere else, and the UI gets one named TypeScript type for it. The reviewer agent checks this.

## Alternatives considered

- **Spec-first:** write `openapi.yaml` by hand and generate the Pydantic models from it. Rejected because generated Pydantic models are harder to work with than hand-written ones, the routes would still need a separate check against the spec, and every change would take more steps (edit the spec, generate the models, adapt the routes).

## Consequences

- Every change to the shape of requests or responses shows up as a change to `openapi.json` in the PR. The reviewer and the user can see it there and compare it with the approved proposal.
- The UI can't get out of step with the backend: out-of-date types fail the gate.
- Adding this check means changing `scripts/check.sh` and CI. The walking skeleton does that at the user's request and decides which gate runs it.
- Generating the files must always give the same output for the same code (stable ordering), so the check doesn't fail at random.
