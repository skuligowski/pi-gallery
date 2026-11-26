# launcher Specification

## Purpose
Gives the app one start command, `pi-gallery run`, for the container and for development on the Mac. It starts the web process, stops it cleanly, and exits when the web process dies, so Docker can restart the app.

## Requirements

### Requirement: The launcher starts the web process
`pi-gallery run` SHALL start the web process on the host and port set by `PI_GALLERY_HOST` and `PI_GALLERY_PORT` (by default `0.0.0.0` and `8000`), and keep running while the web process runs.

#### Scenario: Starting the app
- **WHEN** `pi-gallery run` is started with `PI_GALLERY_HOST=127.0.0.1` and a free port in `PI_GALLERY_PORT`
- **THEN** `GET /api/health` on that port answers 200 within 10 seconds
- **AND** the test is an integration test (pytest, starting the real command)

### Requirement: The launcher stops cleanly
When the launcher gets SIGTERM (from `docker stop`) or SIGINT (Ctrl+C), it SHALL pass the stop on to the web process, wait for it to end, and exit with code 0.

#### Scenario: Stopping the app
- **WHEN** the running launcher gets SIGTERM
- **THEN** it exits with code 0 within 10 seconds, and the port no longer answers
- **AND** the test is an integration test (pytest, starting the real command)

### Requirement: The launcher exits when the web process dies
When the web process ends without being asked to stop, the launcher SHALL exit with a non-zero code, so Docker's restart policy restarts the app.

#### Scenario: The web process dies
- **WHEN** the web process of a running launcher is killed
- **THEN** the launcher exits with a non-zero code within 10 seconds
- **AND** the test is an integration test (pytest, starting the real command and killing its child process)
