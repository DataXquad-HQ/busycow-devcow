#!/usr/bin/env bash
# Phase 0 ingestion script — run this before every new dev task
# Usage: ./phase0-ingest.sh ./path/to/repo
# Hermes runs this; agents read the outputs.

set -euo pipefail

REPO="${1:-.}"
REPO=$(realpath "$REPO")

echo "=== Phase 0: Codebase Ingestion ==="
echo "Repo: $REPO"
echo ""

# 0A — GitNexus
echo ">>> Step 0A: GitNexus index..."
cd "$REPO"
gitnexus analyze .
echo "    ✅ GitNexus index complete (.gitnexus/ ready, MCP active)"
echo ""

# 0B — Graphify
echo ">>> Step 0B: Graphify knowledge graph..."
# /graphify is a Claude Code slash command — run via claude -p instead
set -a; source ~/.hermes/.env; set +a
claude -p "/graphify ." --max-turns 30 --allowedTools "Bash,Read,Write,Edit"
echo "    ✅ Graphify complete (graphify-out/ ready)"
echo ""

# 0C — GBrain import
if [ -f "graphify-out/GRAPH_REPORT.md" ]; then
    echo ">>> Step 0C: Importing GRAPH_REPORT.md to GBrain..."
    gbrain import ./graphify-out/GRAPH_REPORT.md
    echo "    ✅ GBrain memory updated"
else
    echo "    ⚠️  graphify-out/GRAPH_REPORT.md not found — skipping GBrain import"
fi

echo ""
echo "=== Ingestion complete. Outputs: ==="
echo "  graphify-out/GRAPH_REPORT.md  ← all agents read this first"
echo "  graphify-out/graph.json       ← queryable by any agent"
echo "  .gitnexus/                    ← auto-queried by Claude Code via MCP"
echo ""
echo "Next: copy templates/crew.py to the repo root and run:"
echo "  python3 crew.py '<your task description>'"
