#!/bin/bash
# Deploy only this independent service at an explicitly pinned, reviewed source revision.
set -euo pipefail
revision="${1:?Pass the exact 40-character Git commit to deploy}"
[[ "$revision" =~ ^[a-f0-9]{40}$ ]] || { echo 'Use a full Git commit ID'; exit 1; }
[[ "$(git rev-parse HEAD)" = "$revision" ]] || { echo 'Checkout differs from revision'; exit 1; }
git diff --quiet
[[ -f .env.browser-display ]] || { echo 'Create private .env.browser-display first'; exit 1; }
export BIRD_DISPLAY_IMAGE="backyard-bird-display:$revision"
docker compose -p backyard-bird-display --env-file .env.browser-display \
  -f compose.browser-display.yaml config -q
docker compose -p backyard-bird-display --env-file .env.browser-display \
  -f compose.browser-display.yaml up -d --build
# No commands target the gift container, its compose project, or Terminus.
