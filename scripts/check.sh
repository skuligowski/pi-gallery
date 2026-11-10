#!/usr/bin/env bash
# Single entry point for every quality gate. Claude Code hooks, CI and humans
# all call this script, so a gate can never pass in one place and fail in another.
#
#   scripts/check.sh lint | typecheck | test | spec
#   scripts/check.sh fast    # lint + typecheck   (run after every edit)
#   scripts/check.sh all     # everything         (run on stop and in CI)
#
# lint and typecheck run ruff and pyright (backend) and Biome and tsc (frontend).
# The test gate is still a stub until the walking-skeleton tests pass.
#
# This script never installs anything. scripts/setup.sh installs the locked
# dependencies and writes a stamp (the SHA-256 of each lock file). When a stamp
# is missing or differs from its lock file, the gates stop and name setup.sh.
set -euo pipefail
cd "$(dirname "$0")/.."

not_configured() {
  echo "check: '$1' gate not configured yet (stack TBD, see ADR-0001)" >&2
}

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

tests()     { not_configured test; }

spec() {
  if ! command -v openspec >/dev/null 2>&1; then
    echo "check: openspec not on PATH, skipping spec validation" >&2
    return 0
  fi
  openspec validate --all --strict --no-interactive
}

case "${1:-all}" in
  lint)      lint ;;
  typecheck) typecheck ;;
  test)      tests ;;
  spec)      spec ;;
  fast)      lint && typecheck ;;
  all)       lint && typecheck && tests && spec ;;
  *)         echo "usage: $0 {lint|typecheck|test|spec|fast|all}" >&2; exit 64 ;;
esac
