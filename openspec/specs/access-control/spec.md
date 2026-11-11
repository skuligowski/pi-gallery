# access-control Specification

## Purpose

Makes every route require an allowed caller unless it is explicitly listed as public, so that adding login later changes one check instead of every route, and no route is ever left open by accident.

## Requirements

### Requirement: Routes need an allowed caller unless they are public
Every route SHALL pass through one app-wide access check, except the routes added as public. In this version `GET /api/health` and the UI's files are public. Routes added later SHALL be covered without naming any access rule. A refused request SHALL get HTTP 401. In this version the check allows every caller; login replaces it later.

#### Scenario: Every non-public route refuses when the check refuses
- **WHEN** a test adds a route the same way production routes are added, replaces the access check by one that refuses every caller, and calls every route in the generated contract except `GET /api/health`
- **THEN** every one of those calls gets status 401, and the added route's handler does not run
- **AND** the test is an integration test (pytest)

#### Scenario: The health route stays open
- **WHEN** the access check is replaced in a test by one that refuses every caller, and a client sends `GET /api/health`
- **THEN** the response has status 200
- **AND** the test is an integration test (pytest)
