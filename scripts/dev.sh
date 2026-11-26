#!/usr/bin/env bash
# Development mode: the launcher (the web process reloads when backend code
# changes) and the Vite dev server, which forwards /api to the backend. Ctrl+C
# stops both. It installs nothing: run scripts/setup.sh first.
#
#   scripts/dev.sh
set -euo pipefail
cd "$(dirname "$0")/.."

PI_GALLERY_HOST=127.0.0.1 PI_GALLERY_RELOAD=1 backend/.venv/bin/pi-gallery run &
launcher=$!

stop_launcher() {
  kill -TERM "$launcher" 2>/dev/null || true
  wait "$launcher" 2>/dev/null || true
}
trap stop_launcher EXIT

npm --prefix frontend run dev
