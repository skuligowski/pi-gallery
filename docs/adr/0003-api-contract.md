# ADR-0003: Generate the API contract from Python

- **Status:** Accepted
- **Date:** 2026-11-01
- **Area:** non-core

## Decision

FastAPI routes and named Pydantic models or Enums define the API. Generate and commit:

- `openapi.json`: the API description.
- `frontend/src/api/schema.d.ts`: TypeScript types generated with openapi-typescript.

After an API change, run `scripts/contract.sh`. The contract check regenerates both files and fails if they changed. Generation must be repeatable.

## Why

The UI needs to match what the backend actually returns. Generated files make API changes visible in review and let us replace the UI without depending on Python code.

Writing a separate API specification by hand would add another source to keep in sync. Named types avoid duplicated or unnamed request and response structures.

## Trade-offs

Every API change includes regenerated files. An approved proposal is still required for a public contract change; generated types do not replace runtime validation or tests.
