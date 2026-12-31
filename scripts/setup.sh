#!/usr/bin/env bash
# Installs everything the gates need from the lock files. Run it once after
# cloning and again after a dependency change. scripts/check.sh never installs
# anything.
#
#   scripts/setup.sh
set -euo pipefail
cd "$(dirname "$0")/.."

uv sync --locked --project backend
npm ci --prefix frontend

# The Indexer reads videos with ffmpeg, which includes ffprobe.
if ! command -v ffmpeg >/dev/null; then
  if [ -n "${CI:-}" ]; then
    sudo apt-get update && sudo apt-get install -y ffmpeg
  else
    echo "setup: ffmpeg is missing. On a Mac, run: brew install ffmpeg" >&2
    exit 1
  fi
fi

if [ -n "${CI:-}" ]; then
  npx --prefix frontend playwright install --with-deps chromium webkit
else
  npx --prefix frontend playwright install chromium webkit
fi

# Downloads pyright's Node runtime now, so the first after-edit hook doesn't have to.
uv run --frozen --no-sync --project backend pyright --version

echo "setup: done"
