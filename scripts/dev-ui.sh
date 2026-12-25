#!/usr/bin/env bash
# Vite development server for the UI; sends /api to scripts/dev-be.sh.
# Installs nothing; run scripts/setup.sh first.
set -euo pipefail
cd "$(dirname "$0")/.."

exec npm --prefix frontend run dev
