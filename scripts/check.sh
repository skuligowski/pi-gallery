#!/usr/bin/env bash
# Single entry point for every quality gate. Claude Code hooks, CI and humans
# all call this script, so a gate can never pass in one place and fail in another.
#
#   scripts/check.sh lint | typecheck | test | contract | spec | e2e
#   scripts/check.sh fast    # lint + typecheck                  (run after every edit)
#   scripts/check.sh all     # everything except e2e             (run on stop)
#   scripts/check.sh full    # all + e2e                         (CI, and before a PR)
#
# lint and typecheck run ruff and pyright (backend) and Biome and tsc (frontend).
# test runs pytest and vitest. contract checks that openapi.json and the UI's
# generated types are current. e2e runs Playwright in Chromium and WebKit; it starts
# two servers, so it is not part of `all`.
#
# The gate list of `full` must match the steps in .github/workflows/ci.yml.
#
# This script never installs anything. scripts/setup.sh installs the locked
# dependencies and writes a stamp (the SHA-256 of each lock file). When a stamp
# is missing or differs from its lock file, the gates stop and name setup.sh.
set -euo pipefail
cd "$(dirname "$0")/.."

hash_of() { shasum -a 256 "$1" | cut -d' ' -f1; }

# Fails unless scripts/setup.sh has installed the current lock files.
require_setup() {
  local stamp lock
  for pair in backend/.venv/.setup-stamp:backend/uv.lock \
              frontend/node_modules/.setup-stamp:frontend/package-lock.json; do
    stamp="${pair%%:*}"
    lock="${pair##*:}"
    if [ ! -f "$stamp" ] || [ "$(cat "$stamp")" != "$(hash_of "$lock")" ]; then
      echo "check: Dependencies are not installed or are out of date: run scripts/setup.sh" >&2
      exit 1
    fi
  done
}

backend() { uv run --frozen --no-sync --directory backend "$@"; }

lint() {
  require_setup
  backend ruff check .
  backend ruff format --check .
  npm --prefix frontend run --silent lint
}

typecheck() {
  require_setup
  backend pyright
  npm --prefix frontend run --silent typecheck
}

tests() {
  require_setup
  backend pytest
  npm --prefix frontend run --silent test
}

contract() {
  require_setup
  backend python -m app.contract --check
  (cd frontend && node scripts/check-api-types.mjs)
}

e2e() {
  require_setup
  local log status=0
  log="$(mktemp)"
  npm --prefix frontend run --silent e2e 2>&1 | tee "$log" || status=$?
  if [ "$status" -ne 0 ] && grep -q "Executable doesn't exist" "$log"; then
    echo "check: Playwright browsers are missing: run scripts/setup.sh" >&2
  fi
  rm -f "$log"
  return "$status"
}

spec() {
  if ! command -v openspec >/dev/null 2>&1; then
    echo "check: openspec not on PATH, skipping spec validation" >&2
    return 0
  fi
  openspec validate --all --strict --no-interactive
}

# Gates run as separate statements, not joined with &&: set -e is ignored inside
# a function that runs in an && list, so a failure in the middle of a gate would pass.
case "${1:-all}" in
  lint)      lint ;;
  typecheck) typecheck ;;
  test)      tests ;;
  contract)  contract ;;
  spec)      spec ;;
  e2e)       e2e ;;
  fast)      lint; typecheck ;;
  all)       lint; typecheck; tests; contract; spec ;;
  full)      lint; typecheck; tests; contract; spec; e2e ;;
  *)         echo "usage: $0 {lint|typecheck|test|contract|spec|e2e|fast|all|full}" >&2; exit 64 ;;
esac
