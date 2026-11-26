# container-image Specification

## Purpose
Packages the app as one ARM64 Docker image that is installed on the Pi with docker-compose, serves the API and the UI on one port, and reports its health to Docker.

## Requirements

### Requirement: The image serves the app
A container started from the image with `docker-compose.example.yml` SHALL answer the health check and serve the built UI on port 8000.

#### Scenario: The started image serves the API and the UI
- **WHEN** the ARM64 image is started with `docker-compose.example.yml`
- **THEN** `GET /api/health` answers 200 with the version `0.1.0`, `GET /library/abc123` answers 200 with `index.html`, and the script that `index.html` names answers 200
- **AND** the test is the image smoke test (`scripts/image-smoke.sh`, in the CI job `image`)

### Requirement: Docker sees whether the app is healthy
The compose file SHALL give the service a health check that asks `/api/health`, so `docker compose ps` shows whether the app answers.

#### Scenario: The container becomes healthy
- **WHEN** the image is started with `docker-compose.example.yml`
- **THEN** Docker reports the container as `healthy` within 60 seconds
- **AND** the test is the image smoke test (`scripts/image-smoke.sh`, in the CI job `image`)

### Requirement: The container stops cleanly
On `docker stop`, the app SHALL receive the stop signal and exit by itself, so an upgrade or a restart does not wait for Docker to kill it.

#### Scenario: Stopping the container
- **WHEN** the running container is stopped with `docker compose stop`
- **THEN** it exits with exit code 0, not 137 (the code Docker gives a process it had to kill)
- **AND** the test is the image smoke test (`scripts/image-smoke.sh`, in the CI job `image`)
