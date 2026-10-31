#!/usr/bin/env bash
# Single entry point for every quality gate. Claude Code hooks, CI and humans
# all call this script, so a gate can never pass in one place and fail in another.
#
#   scripts/check.sh lint | typecheck | test | spec
#   scripts/check.sh fast    # lint + typecheck   (run after every edit)
#   scripts/check.sh all     # everything         (run on stop and in CI)
#
# The stack is not chosen yet (Phase 1, ADR-0001). Until the walking skeleton
# lands, lint/typecheck/test report "not configured" and pass. Replacing those
# stubs with real commands is part of the walking-skeleton change.
set -euo pipefail
cd "$(dirname "$0")/.."

not_configured() {
  echo "check: '$1' gate not configured yet (stack TBD, see ADR-0001)" >&2
}

lint()      { not_configured lint; }
typecheck() { not_configured typecheck; }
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
