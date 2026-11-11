# Spec Delta

## ADDED Requirements

### Requirement: Routes need an allowed caller unless they are public
Every route SHALL pass through one app-wide access check, except the routes added as public. In this version only `GET /api/health` is public. Routes added later SHALL be covered without naming any access rule. A refused request SHALL get HTTP 401. In this version the check allows every caller; login replaces it later.

#### Scenario: Every non-public route refuses when the check refuses
- **WHEN** a test adds a route the same way production routes are added, replaces the access check by one that refuses every caller, and calls every route in the generated contract except `GET /api/health`
- **THEN** every one of those calls gets status 401, and the added route's handler does not run
- **AND** the test is an integration test (pytest)

#### Scenario: The health route stays open
- **WHEN** the access check is replaced in a test by one that refuses every caller, and a client sends `GET /api/health`
- **THEN** the response has status 200
- **AND** the test is an integration test (pytest)

## REMOVED Requirements

### Requirement: Every non-public route goes through one access check
**Reason**: Replaced by a shorter requirement with 2 scenarios instead of 3. The rule itself is the same.
**Migration**: See the added requirement "Routes need an allowed caller unless they are public".

### Requirement: Refusal response
**Reason**: Nothing refuses a caller until login exists. The exact body and headers of a refusal belong to the login change, which decides them.
**Migration**: The login change (M2) specifies the refusal response. Until then the requirement above only promises status 401.

### Requirement: Public routes are listed explicitly
**Reason**: The list was read only by tests, and a second setting decided what was really public. One place is enough.
**Migration**: A route is public when it is added outside the router that carries the access check. The requirement above names the one public route.
