#!/usr/bin/env bash
# Regenerates openapi.json and the UI's TypeScript types in one step (ADR-0002).
# Commit both files. scripts/check.sh contract fails when either is out of date.
set -euo pipefail
cd "$(dirname "$0")/.."

uv run --frozen --no-sync --directory backend python -m app.contract
npm --prefix frontend run --silent gen:api-types
