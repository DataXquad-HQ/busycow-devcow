#!/usr/bin/env bash
# Run before writing a new sprint's QA script to get the real current
# Pyrefly + Biome error counts. Paste output into the QA script's
# PYREFLY_BASELINE and BIOME_BASELINE variables.
set -euo pipefail

REPO="/home/hunter_lin/projects/gx-geoshare"
PYREFLY="/home/hunter_lin/.hermes/hermes-agent/venv/bin/pyrefly"
BIOME="$REPO/node_modules/.bin/biome"

echo "Measuring current integrity baselines..."

PYREFLY_COUNT=$(cd "$REPO/services/gx-api" && $PYREFLY check 2>&1 | \
  python3 -c "import sys,re; m=re.search(r'INFO (\d+) errors', sys.stdin.read()); print(m.group(1) if m else 'UNKNOWN')")

BIOME_COUNT=$(cd "$REPO" && $BIOME check services/frontend/src/ 2>&1 | \
  python3 -c "import sys,re; m=re.search(r'Found (\d+) errors', sys.stdin.read()); print(m.group(1) if m else 'UNKNOWN')")

echo ""
echo "=== Paste these into the new sprint QA script ==="
echo "PYREFLY_BASELINE=$PYREFLY_COUNT"
echo "BIOME_BASELINE=$BIOME_COUNT"
echo "================================================="
