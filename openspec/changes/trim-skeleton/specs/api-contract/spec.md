# Spec Delta

## ADDED Requirements

### Requirement: Committed contract files match the code
The contract gate SHALL fail when the committed `openapi.json`, or the UI's committed TypeScript types, differ from what the backend code generates. Its message SHALL name `scripts/contract.sh` as the command that regenerates them.

#### Scenario: Contract is out of date
- **WHEN** a field is added to an API model and the files are not regenerated, and `scripts/check.sh contract` runs
- **THEN** it exits non-zero and names `scripts/contract.sh`
- **AND** this is checked by hand once in this change (output in the PR); after that the gate itself runs in CI on every PR

## REMOVED Requirements

### Requirement: Committed openapi.json matches the code
**Reason**: Replaced by one requirement that covers both `openapi.json` and the UI types, with 1 scenario instead of 3.
**Migration**: See the added requirement "Committed contract files match the code".

### Requirement: Committed UI types match openapi.json
**Reason**: Merged into "Committed contract files match the code". One gate checks both files.
**Migration**: None. `scripts/check.sh contract` still fails when the types are stale.

### Requirement: Generating the contract is repeatable
**Reason**: A file-format detail, not behaviour a user notices. If generation ever became unstable, the contract gate would fail and show it.
**Migration**: None.

### Requirement: Every API type is named in the contract
**Reason**: A style rule for the contract file. It stays as a convention in CLAUDE.md and docs/architecture.md, without a test.
**Migration**: None.

### Requirement: The contract contains only real API routes
**Reason**: Its test listed the exact paths, so it had to be edited for every new route. The contract is reviewed in every PR that changes it.
**Migration**: None.

### Requirement: Built-in API documentation routes are switched off
**Reason**: One setting, too small to specify. The setting stays in the code.
**Migration**: None. `/docs`, `/redoc` and `/openapi.json` still answer 404.
