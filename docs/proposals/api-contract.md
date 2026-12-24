# API contract

## Goal

Keep frontend API types and the committed API description consistent with the backend.

## What to implement

- Define API responses with named Pydantic models and generate `openapi.json` from the FastAPI application.
- Generate `frontend/src/api/schema.d.ts` from that JSON. Commit both generated files so API changes are visible in review.
- Provide `scripts/contract.sh` to regenerate both files.
- Make `scripts/check.sh contract` regenerate the files and fail if either changes. Its failure message points to the regeneration command; generated updates remain available for review.
- Run the contract check with the other local checks and in CI. Disable FastAPI's built-in documentation endpoints; export the contract offline.

## Guidelines

- Follow [ADR-0003](../adr/0003-api-contract.md). Backend models and routes are the source; do not maintain a second handwritten API definition.
- Use the existing [contract exporter](../../backend/app/contract.py), `openapi-typescript` and generated types in the [frontend API client](../../frontend/src/api/client.ts).
- Keep generation and checking simple: no separate contract checker framework or duplicate API models.

## Done when

- `scripts/contract.sh` generates both files from the current backend.
- `scripts/check.sh contract` passes when the generated files already match.
- After a model or route changes without regeneration, the check reports the difference with a nonzero exit and names `scripts/contract.sh`.
- Frontend type checking uses the generated types. The contract check runs as part of `all`, `full` and CI.
