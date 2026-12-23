# web-cli Specification

## Purpose

Starts the Web application independently for local development and container deployment, without application-level process supervision.

## Requirements

### Requirement: Web starts independently
`pi-gallery web` SHALL serve the existing API and UI on PI_GALLERY_HOST and PI_GALLERY_PORT (defaults 0.0.0.0 and 8000), without an Indexer.

#### Scenario: Starting Web
- **WHEN** Web starts on a configured free port
- **THEN** health answers within 10 seconds
- **AND** coverage is an integration test; existing Playwright tests cover the UI happy path

### Requirement: Web stops cleanly
Web SHALL stop on SIGTERM or SIGINT within 10 seconds, without a custom supervisor.

#### Scenario: Stopping Web
- **WHEN** the running command receives SIGTERM or SIGINT
- **THEN** it exits after graceful shutdown and its port stops answering
- **AND** coverage is a parametrized integration test

### Requirement: Web reports startup failure
Web SHALL exit nonzero when it cannot bind its configured port.

#### Scenario: Occupied port
- **WHEN** Web starts on a port already in use
- **THEN** it exits nonzero within 10 seconds
- **AND** coverage is an integration test

### Requirement: Development reload
With PI_GALLERY_RELOAD=1, Web SHALL reload after backend Python source changes.

#### Scenario: Source changes
- **WHEN** a running development server's health response code is changed
- **THEN** subsequent health requests return the changed response without restarting the command manually
- **AND** coverage is an integration test using a temporary copy of the app
