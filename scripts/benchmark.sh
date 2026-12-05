#!/usr/bin/env bash
# Run the detection benchmark inside the backend image (has apktool + jadx).
# Mounts the local backend code, so rule changes are tested without a rebuild.
# Usage: ./scripts/benchmark.sh [--app OVAA] [--min-recall 0.9]
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose run --rm --no-deps \
  -v "$PWD/backend:/srv/backend" \
  backend python -m benchmark.run --samples /srv/samples "$@"
