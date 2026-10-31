#!/usr/bin/env bash
# Stop hook: the agent may not finish while any gate is red.
#
# To avoid an endless loop when the agent genuinely cannot fix something, it is
# blocked at most MAX_BLOCKS times in a row per session; after that it may stop,
# but must report the failure. CI is the final, non-negotiable gate.
set -uo pipefail
cd "${CLAUDE_PROJECT_DIR:-$(dirname "$0")/../..}"

MAX_BLOCKS=3
input=$(cat)
session=$(printf '%s' "$input" | jq -r '.session_id // "unknown"')
counter="${TMPDIR:-/tmp}/pi-gallery-stop-${session}"

if output=$(scripts/check.sh all 2>&1); then
  rm -f "$counter"
  exit 0
fi

blocks=$(( $(cat "$counter" 2>/dev/null || echo 0) + 1 ))
echo "$blocks" > "$counter"

if (( blocks > MAX_BLOCKS )); then
  rm -f "$counter"
  echo "Gates still red after $MAX_BLOCKS attempts. Stopping; the work is NOT done." >&2
  exit 0
fi

reason="Quality gates are red (attempt $blocks/$MAX_BLOCKS). You cannot finish until scripts/check.sh all passes. Fix the cause; never skip, weaken or delete tests. If you cannot fix it, stop and tell the user exactly what fails and why.

$(echo "$output" | tail -n 60)"
jq -n --arg r "$reason" '{decision: "block", reason: $r}'
