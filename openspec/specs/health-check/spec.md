# health-check Specification

## Purpose

Lets the UI, and later docker-compose, ask the running app whether it is up and which version it is, and shows the answer on the UI's start page.

## Requirements

### Requirement: Health endpoint reports status and version
The web process SHALL answer `GET /api/health` with HTTP 200 and a JSON body that contains the status `ok` and the version of the running app.

#### Scenario: App is running
- **WHEN** a client sends `GET /api/health`
- **THEN** the response has status 200 and the JSON body `{"status": "ok", "version": "0.1.0"}` (0.1.0 is the version in `backend/pyproject.toml`)
- **AND** the test is an integration test (pytest, against the app); it asserts the literal `"0.1.0"`

### Requirement: Health response reveals no internals
The health response SHALL contain only the status and the version: no configuration, file paths, environment variables, host names or error details.

#### Scenario: Only the documented fields are returned
- **WHEN** a client sends `GET /api/health`
- **THEN** the JSON body has exactly the keys `status` and `version`
- **AND** the test is an integration test (pytest, against the app)

### Requirement: UI shows whether the backend answers
The UI's start page SHALL show the heading "pi-gallery" and one backend status line: "Checking backend…" while the health request is pending, "Backend connected (version <version>)" when it answered with a valid health response, and "Backend unreachable" otherwise.

#### Scenario: Backend is up
- **WHEN** a user opens `/` in the browser while the backend is running
- **THEN** the page shows the heading "pi-gallery" and the text "Backend connected (version 0.1.0)"
- **AND** the test is an e2e test (Playwright, Chromium and WebKit)

#### Scenario: Backend request fails
- **WHEN** a user opens `/` and the request to `/api/health` fails with a network error
- **THEN** the page shows "Backend unreachable" and no version
- **AND** the test is an e2e test (Playwright, the request aborted with `page.route`) and a unit test (vitest, `fetch` mocked)

#### Scenario: Backend answers with an error status
- **WHEN** a user opens `/` and `/api/health` answers with status 500
- **THEN** the page shows "Backend unreachable" and no version
- **AND** the test is an e2e test (Playwright, the response replaced with `page.route`) and a unit test (vitest, `fetch` mocked)

#### Scenario: Backend answers with something that is not a health response
- **WHEN** `/api/health` answers with status 200 but the body is not a JSON object with a `status` of `ok` and a string `version` (for example an HTML page from a misconfigured proxy)
- **THEN** the page shows "Backend unreachable" and no version
- **AND** the test is an e2e test (Playwright, the response replaced with an HTML page through `page.route`) and a unit test (vitest, `fetch` mocked)

#### Scenario: Request still pending
- **WHEN** the start page has loaded and the request to `/api/health` has not answered yet
- **THEN** the page shows "Checking backend…"
- **AND** the test is an e2e test (Playwright, the request held unanswered by `page.route`) and a unit test (vitest, `fetch` returning a promise that hasn't resolved)
