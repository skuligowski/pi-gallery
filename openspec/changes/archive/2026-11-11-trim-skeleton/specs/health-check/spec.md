# Spec Delta

## ADDED Requirements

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

## REMOVED Requirements

### Requirement: UI shows whether the backend answers
**Reason**: Replaced by a shorter requirement with 2 scenarios instead of 5. The page shows the same texts.
**Migration**: See the added requirement "Start page shows whether the backend answers".

### Requirement: Health response reveals no internals
**Reason**: The scenario "App is running" already asserts the whole body, `{"status": "ok", "version": "0.1.0"}`. A second test of the same body adds nothing.
**Migration**: None.
