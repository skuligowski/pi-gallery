# ui-serving Specification

## Purpose
Lets the backend serve the built UI next to the API on one port, so the Docker image needs no second server, and no request can ever read a file outside the UI folder.

## Requirements

### Requirement: The backend serves the built UI
When the backend is given a folder with the built UI, it SHALL answer a request for a file in that folder with the file, and any other address outside `/api` with the folder's `index.html`. A missing file under `/assets/` SHALL get HTTP 404.

#### Scenario: A file of the UI
- **WHEN** the UI folder contains `assets/app.js` and a client sends `GET /assets/app.js`
- **THEN** the response has status 200 and the file's content
- **AND** the test is an integration test (pytest, with a temporary UI folder)

#### Scenario: An address of the UI
- **WHEN** a client sends `GET /` and `GET /library/abc123`
- **THEN** both responses have status 200 and the content of `index.html`
- **AND** the test is an integration test (pytest, with a temporary UI folder)

#### Scenario: A missing asset
- **WHEN** a client sends `GET /assets/old.js`, and the UI folder has no such file
- **THEN** the response has status 404
- **AND** the test is an integration test (pytest, with a temporary UI folder)

### Requirement: API paths are never answered with the UI
A path under `/api` that no API route matches SHALL get HTTP 404 with a JSON body, also when a UI folder is given.

#### Scenario: Unknown API path
- **WHEN** a UI folder is given and a client sends `GET /api/does-not-exist`
- **THEN** the response has status 404 and a JSON body, and `GET /api/health` still answers 200
- **AND** the test is an integration test (pytest, with a temporary UI folder)

### Requirement: Only files inside the UI folder are served
A request SHALL never be answered with the content of a file outside the UI folder, whatever its path contains.

#### Scenario: A path that leads outside the UI folder
- **WHEN** `secret.txt` exists next to the UI folder, the UI folder holds a link `assets/link.txt` to it, and a client sends `GET /..%2fsecret.txt`, `GET /%2e%2e/secret.txt` and `GET /assets/link.txt`
- **THEN** no response contains the content of `secret.txt`
- **AND** the test is an integration test (pytest, with a temporary UI folder and a file outside it)
