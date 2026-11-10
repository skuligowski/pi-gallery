# Spec Delta

## Purpose

Defines how the web process splits request paths between the API and the UI, and how it serves the built UI, so the browser's own router can handle addresses such as `/library/{dirId}` and no request can ever read a file outside the UI.

## ADDED Requirements

### Requirement: API paths are never answered with the UI
A path whose first segment is `api` (`/api`, `/api/`, `/api/...`) SHALL be handled by the API only. When no API route matches it, the answer SHALL be HTTP 404 with the JSON body `{"detail": "Not Found"}`, for every HTTP method. Paths that only start with the letters `api` (such as `/apifoo`) are not API paths.

#### Scenario: Unknown API path
- **WHEN** a built UI is present and a client sends `GET /api/does-not-exist`
- **THEN** the response has status 404, a JSON content type and the body `{"detail": "Not Found"}`
- **AND** the test is an integration test (pytest, with a temporary UI directory)

#### Scenario: The API prefix on its own
- **WHEN** a built UI is present and a client sends `GET /api`
- **THEN** the response has status 404 and the body `{"detail": "Not Found"}`
- **AND** the test is an integration test (pytest, with a temporary UI directory)

#### Scenario: Unknown API path with another method
- **WHEN** a built UI is present and a client sends `POST /api/does-not-exist`
- **THEN** the response has status 404 and the body `{"detail": "Not Found"}`
- **AND** the test is an integration test (pytest, with a temporary UI directory)

#### Scenario: Path that only starts with the letters api
- **WHEN** a built UI is present and a client sends `GET /apifoo`
- **THEN** the response has status 200 and the content of `index.html`
- **AND** the test is an integration test (pytest, with a temporary UI directory)

### Requirement: UI files are served when a built UI is present
When the app is given a directory with a built UI, it SHALL answer `GET` and `HEAD` requests for a file in it with that file, and every other non-API `GET` or `HEAD` request with that directory's `index.html`. Other methods on non-API paths SHALL get HTTP 405.

#### Scenario: Existing UI file
- **WHEN** the UI directory contains `assets/app.js` and a client sends `GET /assets/app.js`
- **THEN** the response has status 200 and the file's content
- **AND** the test is an integration test (pytest, with a temporary UI directory)

#### Scenario: Address handled by the UI's router
- **WHEN** a client sends `GET /library/abc123/IMG_0001.jpg`, which is not a file in the UI directory
- **THEN** the response has status 200 and the content of `index.html`
- **AND** the test is an integration test (pytest, with a temporary UI directory)

#### Scenario: Root path
- **WHEN** a client sends `GET /`
- **THEN** the response has status 200 and the content of `index.html`
- **AND** the test is an integration test (pytest, with a temporary UI directory)

#### Scenario: Other method on a UI path
- **WHEN** a client sends `POST /library/abc123`
- **THEN** the response has status 405
- **AND** the test is an integration test (pytest, with a temporary UI directory)

### Requirement: UI serving never leaves the UI directory
A request SHALL never be answered with the content of a file outside the UI directory, whatever its path contains. A path that would lead outside, or that can't be a file name at all, SHALL be answered like any other unknown UI path: status 200 with `index.html`. It SHALL never cause a server error.

#### Scenario: Literal dot-dot segments
- **WHEN** `secret.txt` exists next to the UI directory and the app receives the raw path `/assets/../../secret.txt`, not normalised by the client
- **THEN** the response has status 200 and the content of `index.html`
- **AND** the test is an integration test (pytest, calling the app with a hand-built request so the raw path reaches it; the test asserts the path the app received still contains `..`)

#### Scenario: Encoded dot-dot segments
- **WHEN** `secret.txt` exists next to the UI directory and a client sends `GET /..%2f..%2fsecret.txt` and `GET /%2e%2e/secret.txt`
- **THEN** both responses have status 200 and the content of `index.html`
- **AND** the test is an integration test (pytest, with a temporary UI directory and a file outside it)

#### Scenario: Absolute path
- **WHEN** `secret.txt` exists outside the UI directory at the absolute path `<tmp>/secret.txt`, and the app receives the raw path `/` + `<tmp>/secret.txt` (two leading slashes) and `//etc/passwd`
- **THEN** both responses have status 200 and the content of `index.html`
- **AND** the test is an integration test (pytest, calling the app with a hand-built request)

#### Scenario: Path with a NUL character
- **WHEN** a client sends `GET /%00` and `GET /assets/app.js%00.png`
- **THEN** both responses have status 200 and the content of `index.html`, not a server error
- **AND** the test is an integration test (pytest, with a temporary UI directory)

#### Scenario: Symlinked file pointing outside
- **WHEN** the UI directory contains a symlink `assets/link.txt` to a file outside it, and a client sends `GET /assets/link.txt`
- **THEN** the response has status 200 and the content of `index.html`
- **AND** the test is an integration test (pytest, with a temporary UI directory)

#### Scenario: Symlinked directory pointing outside
- **WHEN** the UI directory contains a symlink `outside/` to a directory outside it that holds `secret.txt`, and a client sends `GET /outside/secret.txt`
- **THEN** the response has status 200 and the content of `index.html`
- **AND** the test is an integration test (pytest, with a temporary UI directory)

### Requirement: Built-in API documentation routes are switched off
The app SHALL NOT serve the framework's interactive documentation or a live API description (`/docs`, `/docs/oauth2-redirect`, `/redoc`, `/openapi.json`). These paths SHALL be handled like any other non-API path. The contract is the committed `openapi.json` file.

#### Scenario: Documentation paths with a built UI
- **WHEN** a built UI is present and a client sends `GET /docs`, `GET /redoc` and `GET /openapi.json`
- **THEN** each response has status 200 and the content of `index.html`
- **AND** the test is an integration test (pytest, with a temporary UI directory)

#### Scenario: Documentation paths without a built UI
- **WHEN** no built UI is present and a client sends `GET /docs`, `GET /redoc` and `GET /openapi.json`
- **THEN** each response has status 404
- **AND** the test is an integration test (pytest, against the app)

### Requirement: An unusable UI directory stops start-up
When the app is given a UI directory that does not exist or has no `index.html`, creating the app SHALL fail with an error that names the directory, instead of starting and answering every UI path with an error.

#### Scenario: UI directory does not exist
- **WHEN** the app is created with a UI directory that does not exist
- **THEN** creating the app raises an error whose message contains the directory's path
- **AND** the test is a unit test (pytest)

#### Scenario: UI directory without index.html
- **WHEN** the app is created with an existing UI directory that has no `index.html`
- **THEN** creating the app raises an error whose message contains the directory's path and `index.html`
- **AND** the test is a unit test (pytest, with a temporary directory)

### Requirement: Without a built UI only the API is served
When the app is created without a UI directory (development and e2e, where the Vite dev server serves the UI), non-API paths SHALL get HTTP 404, and the API SHALL work normally.

#### Scenario: No UI directory
- **WHEN** the app runs without a UI directory and a client sends `GET /` and `GET /api/health`
- **THEN** `GET /` gets status 404 and `GET /api/health` gets status 200
- **AND** the test is an integration test (pytest, against the app)
