#!/usr/bin/env bash
# Smoke test for the Docker image. Starts the image `pi-gallery` with
# docker-compose.example.yml and checks that it becomes healthy, serves the API
# and UI, processes photos and videos on request, and stops cleanly.
# It is not part of scripts/check.sh, because the gates must run without Docker.
#
#   docker build -t pi-gallery .
#   scripts/image-smoke.sh
set -euo pipefail
cd "$(dirname "$0")/.."

# Its own project, so that it starts empty and never touches the data of another one.
COMPOSE=(docker compose -p pi-gallery-smoke -f docker-compose.example.yml)
URL=http://127.0.0.1:8000

fail() { echo "image-smoke: FAILED: $*" >&2; exit 1; }

docker info >/dev/null 2>&1 || fail "the Docker engine is not reachable. Start Docker and try again."
docker image inspect pi-gallery >/dev/null 2>&1 || fail "no image called pi-gallery. Run: docker build -t pi-gallery ."

# On any exit: when a step failed, print the container logs; always remove the containers and their data.
cleanup() {
  status=$?
  if [ "$status" -ne 0 ]; then "${COMPOSE[@]}" logs || true; fi
  "${COMPOSE[@]}" down --volumes || true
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

# Scenario: A request to the API makes the Indexer service process the samples
curl -fsS -X POST "$URL/api/indexing" || fail "the API did not accept the request for indexing"
for _ in $(seq 120); do
  indexed=$("${COMPOSE[@]}" logs indexer)
  # The counts are printed when all tasks are done.
  echo "$indexed" | grep -q "photo: .* done" && echo "$indexed" | grep -q "video: .* done" && break
  sleep 1
done
echo "$indexed" | grep "photo: 2 done, 0 failed" || fail "the Indexer did not process 2 photos"
echo "$indexed" | grep "video: 1 done, 0 failed" || fail "the Indexer did not process 1 video"
echo "image-smoke: ok - the Indexer processes photos and videos"

# Scenario: Stopping the containers (137 means Docker had to kill it)
indexer=$("${COMPOSE[@]}" ps -q indexer)
"${COMPOSE[@]}" stop
code=$(docker inspect --format '{{.State.ExitCode}}' "$container")
[ "$code" = 0 ] || [ "$code" = 143 ] || fail "unexpected shutdown exit code $code"
code=$(docker inspect --format '{{.State.ExitCode}}' "$indexer")
[ "$code" = 130 ] || fail "unexpected shutdown exit code $code of the Indexer"
echo "image-smoke: ok - the containers stop by themselves"

echo "image-smoke: passed"
