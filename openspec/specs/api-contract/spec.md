# api-contract Specification

## Purpose

Keeps the committed API contract (`openapi.json`) and the UI's generated types in step with the backend code, so every change to the API is visible in a PR and the UI can't drift from what the backend returns.

## Requirements

### Requirement: Committed openapi.json matches the code
The contract check SHALL fail when the committed `openapi.json` differs from the contract generated from the backend code, and its message SHALL name the file and `scripts/contract.sh` as the command that regenerates it.

#### Scenario: Contract is up to date
- **WHEN** the committed `openapi.json` equals the contract generated from the code
- **THEN** the contract check exits 0
- **AND** the test is an integration test (pytest, checking the real committed file)

#### Scenario: Contract is out of date
- **WHEN** the file being checked differs from the generated contract (for example a copy with one field removed)
- **THEN** the contract check exits 1, and its message names the file and `scripts/contract.sh`
- **AND** the test is a unit test (pytest, checking a modified copy in a temporary directory)

#### Scenario: Contract file is missing
- **WHEN** the file being checked does not exist
- **THEN** the contract check exits 1, and its message names the file and `scripts/contract.sh`
- **AND** the test is a unit test (pytest, with a path in an empty temporary directory)

### Requirement: Committed UI types match openapi.json
The types check SHALL fail when the UI's committed TypeScript types differ from the types generated from the committed `openapi.json`, and its message SHALL name the types file and `scripts/contract.sh`.

#### Scenario: Types are up to date
- **WHEN** the committed types equal the types generated from `openapi.json`
- **THEN** the types check exits 0
- **AND** the test is an integration test (vitest, checking the real committed file)

#### Scenario: Types are out of date
- **WHEN** the types file being checked differs from the types generated from `openapi.json`
- **THEN** the types check fails, and its message names the types file and `scripts/contract.sh`
- **AND** the test is a unit test (vitest, checking a modified copy in a temporary directory)

### Requirement: Generating the contract is repeatable
Generating `openapi.json` twice from the same code SHALL give byte-identical output, so the check never fails at random.

#### Scenario: Two generations
- **WHEN** the contract is generated twice from the same code
- **THEN** both outputs are byte-identical, with keys in a stable order and a trailing newline
- **AND** the test is a unit test (pytest)

### Requirement: Every API type is named in the contract
Every request and response body in `openapi.json` SHALL refer to a named schema under `components/schemas`; no body schema is written in place.

#### Scenario: All bodies use named schemas
- **WHEN** the test walks every operation's request and response bodies in the generated contract
- **THEN** each JSON body schema is a reference to `components/schemas`, and the `GET /api/health` 200 response refers to a schema named `Health`
- **AND** the test is a unit test (pytest, on the generated contract)

### Requirement: The contract contains only real API routes
The contract SHALL list only the API's own operations: no UI routes, no not-found catch-all, no documentation routes.

#### Scenario: Paths in the contract
- **WHEN** the contract is generated
- **THEN** its `paths` contain exactly `/api/health`
- **AND** the test is a unit test (pytest, on the generated contract)

### Requirement: Built-in API documentation routes are switched off
The app SHALL NOT serve the framework's interactive documentation or a live API description (`/docs`, `/docs/oauth2-redirect`, `/redoc`, `/openapi.json`). The contract is the committed `openapi.json` file.

#### Scenario: Documentation paths
- **WHEN** a client sends `GET /docs`, `GET /redoc` and `GET /openapi.json`
- **THEN** each response has status 404
- **AND** the test is an integration test (pytest, against the app)
