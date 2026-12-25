#!/usr/bin/env bash
# Indexer on the same .dev-data as scripts/dev-be.sh.
# Installs nothing; run scripts/setup.sh first.
set -euo pipefail
cd "$(dirname "$0")/.."

export PI_GALLERY_DATA_DIR="${PI_GALLERY_DATA_DIR:-$PWD/.dev-data}"
exec backend/.venv/bin/pi-gallery indexer
