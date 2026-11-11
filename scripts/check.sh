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
# test runs pytest and vitest. contract regenerates openapi.json and the UI's
# types, and fails when that changes a file (the files were out of date).
# e2e runs Playwright in Chromium and WebKit; it starts two servers, so it is not
# part of `all`.
#
# The gate list of `full` must match the steps in .github/workflows/ci.yml.
#
# This script never installs anything. When a gate fails because a tool or package
# is missing, run scripts/setup.sh.
set -euo pipefail
cd "$(dirname "$0")/.."

backend() { uv run --frozen --no-sync --directory backend "$@"; }

lint() {
  backend ruff check .
  backend ruff format --check .
  npm --prefix frontend run --silent lint
}

typecheck() {
  backend pyright
  npm --prefix frontend run --silent typecheck
}

tests() {
  backend pytest
  npm --prefix frontend run --silent test
}

contract() {
  local files="openapi.json frontend/src/api/schema.d.ts" before after
  before="$(cat $files | shasum)"
  scripts/contract.sh
  after="$(cat $files | shasum)"
  if [ "$before" != "$after" ]; then
    echo "check: The API contract was out of date. scripts/contract.sh has regenerated it: review and commit the result" >&2
    return 1
  fi
}

e2e() {
  npm --prefix frontend run --silent e2e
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
