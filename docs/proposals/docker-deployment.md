# Docker deployment

## Goal

Package the application in one ARM64 image that serves the API and built frontend on a Raspberry Pi.

## What to implement

- Build the frontend with Node and install the backend with uv in separate build stages. Copy the installed Python environment and built UI into the runtime image, without Node, uv or build tools.
- Set `PI_GALLERY_UI_DIR` to the built UI. Use `pi-gallery` as the image entrypoint and `web` as its default command; the Indexer greeting command is packaged too.
- Provide one Compose service named `web`, with port 8000, `init: true`, an `unless-stopped` restart policy and an HTTP health check against `/api/health`.
- Build ARM64 in CI using buildx and QEMU, then run the image smoke test.

There is no functional Indexer service, drive mount, app-data volume or image publishing step yet. Add these when the corresponding features need them.

## Guidelines

- Keep [Dockerfile](../../Dockerfile) and [Compose](../../docker-compose.example.yml) aligned with the [application entrypoints](application-entrypoints.md).
- Pin the build images and install dependencies from lock files. Keep secrets and local build output out of the build context.
- Keep [image smoke tests](../../scripts/image-smoke.sh) separate from normal local checks, so development does not require Docker. CI runs both jobs.

## Done when

- `docker build -t pi-gallery .` creates the image, and the CI image job verifies the ARM64 build.
- The smoke test starts the Compose service and sees it become healthy within sixty seconds.
- The container serves the health response, `index.html` for a frontend path and the JavaScript file named by that page.
- Stopping the container exits with code 0 or 143 (SIGTERM), not 137 (forced SIGKILL).
