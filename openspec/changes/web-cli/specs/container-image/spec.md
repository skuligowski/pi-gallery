## MODIFIED Requirements

### Requirement: The container stops cleanly
On `docker stop`, the app SHALL receive the stop signal and exit by itself, so an upgrade or a restart does not wait for Docker to kill it.

#### Scenario: Stopping the container
- **WHEN** the running Web container is stopped with `docker compose stop`
- **THEN** it exits with code 0 or 143 (SIGTERM), not 137 (SIGKILL)
- **AND** the test is the image smoke test (`scripts/image-smoke.sh`, in the CI job `image`)
