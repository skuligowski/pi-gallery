# api-contract Specification

## Purpose

Keeps the committed API contract (`openapi.json`) and the UI's generated types in step with the backend code, so every change to the API is visible in a PR and the UI can't drift from what the backend returns.

## Requirements

### Requirement: Committed contract files match the code
The contract gate SHALL fail when the committed `openapi.json`, or the UI's committed TypeScript types, differ from what the backend code generates. Its message SHALL name `scripts/contract.sh` as the command that regenerates them.

#### Scenario: Contract is out of date
- **WHEN** a field is added to an API model and the files are not regenerated, and `scripts/check.sh contract` runs
- **THEN** it exits non-zero and names `scripts/contract.sh`
- **AND** this is checked by hand once in this change (output in the PR); after that the gate itself runs in CI on every PR
