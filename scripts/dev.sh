#!/usr/bin/env bash
# Web development server with reload. Run Vite separately:
#   npm --prefix frontend run dev
# Installs nothing; run scripts/setup.sh first.
set -euo pipefail
cd "$(dirname "$0")/.."

export PI_GALLERY_HOST=127.0.0.1 PI_GALLERY_RELOAD=1
exec backend/.venv/bin/pi-gallery web
