# Spec Delta

## Purpose

Makes every route require an allowed caller unless it is explicitly listed as public, so that adding login later changes one check instead of every route, and no route is ever left open by accident.

## ADDED Requirements

### Requirement: Every non-public route goes through one access check
Every route SHALL pass through one app-wide access check, except the routes on an explicit list of public routes. Routes added later SHALL be covered without naming any access rule. In this version the check allows every caller; login replaces it later.

#### Scenario: Every non-public route refuses when the check refuses
- **WHEN** the access check is replaced in a test by one that refuses every caller, and the test calls every registered route that is not public (path parameters filled with sample values)
- **THEN** every one of those calls gets the refusal response, and no route handler runs
- **AND** the test is an integration test (pytest, iterating over the app's routes; it also asserts structurally that each such route carries the check, and fails if the list of non-public routes is empty without a route added by the test)

#### Scenario: A new route is protected without extra work
- **WHEN** a test adds a new API route the same way production routes are added, without naming any access rule, and the access check refuses every caller
- **THEN** a call to that route gets the refusal response and its handler does not run
- **AND** the test is an integration test (pytest, with a route added in the test)

#### Scenario: The check allows everyone in this version
- **WHEN** a test adds a new API route the same way production routes are added, and calls it with the real access check
- **THEN** the route's handler runs and its response is returned
- **AND** the test is an integration test (pytest, with a route added in the test)

### Requirement: Refusal response
A refused request SHALL get HTTP 401 with the JSON body `{"detail": "Not authenticated"}` and no `WWW-Authenticate` header (login will use a session cookie, not HTTP authentication).

#### Scenario: Shape of a refusal
- **WHEN** the access check refuses a caller of a non-public route
- **THEN** the response has status 401, the JSON body `{"detail": "Not authenticated"}` and no `WWW-Authenticate` header
- **AND** the test is an integration test (pytest, with the check overridden)

### Requirement: Public routes are listed explicitly
The public routes SHALL be exactly: `GET /api/health`, the API's not-found answer for unknown `/api` paths, and the UI's files and `index.html` (every non-API `GET` and `HEAD`). They SHALL stay reachable even when the access check refuses every caller.

#### Scenario: Public routes with a refusing check
- **WHEN** the access check is replaced in a test by one that refuses every caller, a built UI is present, and a client sends `GET /api/health`, `GET /`, `GET /library/abc123` and `GET /api/does-not-exist`
- **THEN** they get 200 with the health body, 200 with `index.html`, 200 with `index.html`, and 404 with `{"detail": "Not Found"}`
- **AND** the test is an integration test (pytest, with the check overridden and a temporary UI directory)
