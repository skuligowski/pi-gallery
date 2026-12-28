#!/usr/bin/env bash
# Indexer on the same .dev-data and sample-library/ drive as scripts/dev-be.sh.
#   scripts/dev-indexer.sh enqueue   # queue a scan of every drive
#   scripts/dev-indexer.sh run       # do the queued work
# Installs nothing; run scripts/setup.sh first.
set -euo pipefail
cd "$(dirname "$0")/.."

sample='[{"id": "sample", "name": "Sample Photos", "path": "'"$PWD"'/sample-library/sample"}]'
export PI_GALLERY_DATA_DIR="${PI_GALLERY_DATA_DIR:-$PWD/.dev-data}"
export PI_GALLERY_DRIVES="${PI_GALLERY_DRIVES:-$sample}"
exec backend/.venv/bin/pi-gallery indexer "$@"
