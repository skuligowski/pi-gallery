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

if [ -n "${CI:-}" ]; then
  npx --prefix frontend playwright install --with-deps chromium webkit
else
  npx --prefix frontend playwright install chromium webkit
fi

# Downloads pyright's Node runtime now, so the first after-edit hook doesn't have to.
uv run --frozen --no-sync --project backend pyright --version

echo "setup: done"
