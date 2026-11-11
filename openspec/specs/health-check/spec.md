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

### Requirement: Start page shows whether the backend answers
The UI's start page SHALL show the heading "pi-gallery" and one backend status line: "Checking backend…" while the health request is pending, "Backend connected (version <version>)" when it answered, and "Backend unreachable" when the request failed or answered with an error status.

#### Scenario: Backend is up
- **WHEN** a user opens `/` in the browser while the backend is running
- **THEN** the page shows the heading "pi-gallery" and the text "Backend connected (version 0.1.0)"
- **AND** the test is an e2e test (Playwright, Chromium and WebKit)

#### Scenario: Backend does not answer
- **WHEN** a user opens `/` and the request to `/api/health` fails with a network error, or answers with status 500
- **THEN** the page shows "Backend unreachable" and no version
- **AND** the test is a unit test (vitest, `fetch` mocked, one test with both cases)
