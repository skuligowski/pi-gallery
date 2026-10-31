#!/usr/bin/env bash
# PostToolUse hook (Edit|Write|MultiEdit): lint + typecheck after every edit.
# Exit 2 feeds stderr back to Claude so it fixes the problem before moving on.
set -uo pipefail
cd "${CLAUDE_PROJECT_DIR:-$(dirname "$0")/../..}"

if ! output=$(scripts/check.sh fast 2>&1); then
  {
    echo "Lint/typecheck failed after your edit. Fix it before continuing:"
    echo "$output" | tail -n 60
  } >&2
  exit 2
fi
exit 0
