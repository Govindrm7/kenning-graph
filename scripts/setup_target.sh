#!/usr/bin/env bash
# Fetch an eval target at the commit pinned in its questions file.
# Usage: bash scripts/setup_target.sh [suite]   (default: online-boutique)
set -euo pipefail
cd "$(dirname "$0")/.."
uv run kenning --suite "${1:-online-boutique}" fetch
