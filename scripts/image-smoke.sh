#!/usr/bin/env bash
# Smoke test for the Docker image. Starts the image `pi-gallery` with
# docker-compose.example.yml and checks that it becomes healthy, serves the API
# and UI, processes photos and videos, and stops with exit code 0 or 143.
# It is not part of scripts/check.sh, because the gates must run without Docker.
#
#   docker build -t pi-gallery .
#   scripts/image-smoke.sh
set -euo pipefail
cd "$(dirname "$0")/.."

COMPOSE=(docker compose -f docker-compose.example.yml)
URL=http://127.0.0.1:8000

fail() { echo "image-smoke: FAILED: $*" >&2; exit 1; }

docker info >/dev/null 2>&1 || fail "the Docker engine is not reachable. Start Docker and try again."
docker image inspect pi-gallery >/dev/null 2>&1 || fail "no image called pi-gallery. Run: docker build -t pi-gallery ."

# On any exit: when a step failed, print the container log; always remove the container.
cleanup() {
  status=$?
  if [ "$status" -ne 0 ]; then "${COMPOSE[@]}" logs || true; fi
  "${COMPOSE[@]}" down || true
}
trap cleanup EXIT

"${COMPOSE[@]}" up -d
container=$("${COMPOSE[@]}" ps -q web)

# Scenario: The container becomes healthy
for _ in $(seq 60); do
  health=$(docker inspect --format '{{.State.Health.Status}}' "$container")
  [ "$health" = healthy ] && break
  sleep 1
done
[ "$health" = healthy ] || fail "the container is '$health' after 60 seconds, not 'healthy'"
echo "image-smoke: ok - the container becomes healthy"

# Scenario: The started image serves the API and the UI
curl -fsS "$URL/api/health" | grep -q '"version":"0.1.0"' || fail "/api/health does not show version 0.1.0"
page=$(curl -fsS "$URL/library/abc123")
echo "$page" | grep -q '<div id="root">' || fail "/library/abc123 is not index.html"
script=$(echo "$page" | sed -n 's/.*<script[^>]* src="\([^"]*\.js\)".*/\1/p' | head -n 1)
[ -n "$script" ] || fail "index.html names no script"
curl -fsS -o /dev/null "$URL$script" || fail "the script $script does not answer 200"
echo "image-smoke: ok - the image serves the API and the UI"

# Scenario: The Indexer in the image processes photos and videos
indexed=$(docker run --rm --entrypoint sh -v "$PWD/sample-library/sample:/drives/sample:ro" \
  -e PI_GALLERY_DATA_DIR=/tmp/data \
  -e PI_GALLERY_DRIVES='[{"id": "sample", "name": "Sample", "path": "/drives/sample"}]' \
  pi-gallery -c 'pi=/app/.venv/bin/pi-gallery; $pi indexer enqueue && $pi indexer run') \
  || fail "the Indexer failed: $indexed"
echo "$indexed" | grep "photos: 2 done, 0 failed" || fail "the Indexer did not process 2 photos"
echo "$indexed" | grep "videos: 1 done, 0 failed" || fail "the Indexer did not process 1 video"
echo "image-smoke: ok - the Indexer processes photos and videos"

# Scenario: Stopping the container (137 means Docker had to kill it)
"${COMPOSE[@]}" stop
code=$(docker inspect --format '{{.State.ExitCode}}' "$container")
[ "$code" = 0 ] || [ "$code" = 143 ] || fail "unexpected shutdown exit code $code"
echo "image-smoke: ok - the container stops with exit code 0 or 143"

echo "image-smoke: passed"
