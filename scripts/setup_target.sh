#!/usr/bin/env bash
# Fetch the eval target at the commit pinned in eval/questions.yaml.
# Ground truth is only valid at that commit, so never run the eval against a moving branch.
set -euo pipefail

REPO_URL="https://github.com/GoogleCloudPlatform/microservices-demo.git"
COMMIT="bf5eb8237cf98aa42c3c94fd331c038738843646"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="$ROOT/targets/microservices-demo"

mkdir -p "$ROOT/targets"
if [ ! -d "$DEST/.git" ]; then
  git clone --quiet --filter=blob:none "$REPO_URL" "$DEST"
fi
git -C "$DEST" fetch --quiet --depth 1 origin "$COMMIT"
git -C "$DEST" checkout --quiet --detach "$COMMIT"
echo "microservices-demo at $(git -C "$DEST" rev-parse --short HEAD)"
