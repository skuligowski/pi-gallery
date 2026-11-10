#!/usr/bin/env bash
# Installs everything the gates need from the lock files. Run it once after
# cloning and again after a dependency change. scripts/check.sh never installs
# anything: it compares the stamps written here with the lock files and tells
# you to run this script when they differ.
#
#   scripts/setup.sh
set -euo pipefail
cd "$(dirname "$0")/.."

hash_of() { shasum -a 256 "$1" | cut -d' ' -f1; }

uv sync --locked --project backend
npm ci --prefix frontend

if [ -n "${CI:-}" ]; then
  npx --prefix frontend playwright install --with-deps chromium webkit
else
  npx --prefix frontend playwright install chromium webkit
fi

# Downloads pyright's Node runtime now, so the first after-edit hook doesn't have to.
uv run --frozen --no-sync --project backend pyright --version

hash_of backend/uv.lock > backend/.venv/.setup-stamp
hash_of frontend/package-lock.json > frontend/node_modules/.setup-stamp
echo "setup: done"
