#!/usr/bin/env bash
# Web development server on loopback with reload, using .dev-data for app data
# and sample-library/ as the drive.
# Installs nothing; run scripts/setup.sh first.
set -euo pipefail
cd "$(dirname "$0")/.."

sample='[{"id": "sample", "name": "Sample Photos", "path": "'"$PWD"'/sample-library/sample"}]'
export PI_GALLERY_HOST=127.0.0.1 PI_GALLERY_RELOAD=1
export PI_GALLERY_DATA_DIR="${PI_GALLERY_DATA_DIR:-$PWD/.dev-data}"
export PI_GALLERY_DRIVES="${PI_GALLERY_DRIVES:-$sample}"
exec backend/.venv/bin/pi-gallery web
