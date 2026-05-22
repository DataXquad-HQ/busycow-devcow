#!/usr/bin/env bash
# BusyCow DevCow — Bootstrap Script
# Sets up the full AI agent development stack on a fresh Ubuntu 22.04 VM.
#
# Usage:
#   cp .env.example .env && vim .env  # fill in your API keys first
#   bash setup.sh
#
# Last verified: 2026-05-22 on GCP Ubuntu 22.04, Python 3.11/3.12, Node 22

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'

ok()   { echo -e "${GREEN}✅ $1${NC}"; }
warn() { echo -e "${YELLOW}⚠️  $1${NC}"; }
fail() { echo -e "${RED}❌ $1${NC}"; exit 1; }
step() { echo -e "\n${YELLOW}── $1 ──${NC}"; }

# ── 0. Load .env ────────────────────────────────────────────────────────────
if [ ! -f "$REPO_DIR/.env" ]; then
  fail ".env not found. Run: cp .env.example .env && fill in your API keys"
fi
set -a; source "$REPO_DIR/.env"; set +a
[ -n "${ANTHROPIC_API_KEY:-}" ] || fail "ANTHROPIC_API_KEY is required in .env"
ok "Environment loaded"

# ── 1. System dependencies ──────────────────────────────────────────────────
step "System dependencies"
sudo apt-get update -q
sudo apt-get install -y \
  python3.11 python3.11-venv python3.12 python3.12-venv python3.12-dev \
  git curl unzip build-essential
ok "System packages installed"

# Node 22 (if not present or < 20)
NODE_VER=$(node --version 2>/dev/null | sed 's/v//' | cut -d. -f1 || echo 0)
if [ "$NODE_VER" -lt 20 ]; then
  step "Node.js 22"
  curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
  sudo apt-get install -y nodejs
  ok "Node.js $(node --version) installed"
else
  ok "Node.js $(node --version) already present"
fi

# uv (fast Python package installer)
if ! command -v uv &>/dev/null; then
  step "uv"
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.cargo/bin:$PATH"
  ok "uv installed"
else
  ok "uv already present"
fi

# ── 2. Hermes venv — CrewAI + Graphify (Python 3.11) ───────────────────────
step "CrewAI + Graphify (Python 3.11 venv)"
if [ ! -d "$HOME/.hermes/hermes-agent/venv" ]; then
  python3.11 -m venv "$HOME/.hermes/hermes-agent/venv"
fi
"$HOME/.hermes/hermes-agent/venv/bin/pip" install --upgrade pip -q
"$HOME/.hermes/hermes-agent/venv/bin/pip" install crewai crewai-tools graphifyy -q
ok "CrewAI $("$HOME/.hermes/hermes-agent/venv/bin/python" -c 'import crewai; print(crewai.__version__)') + Graphify installed"

# Graphify: install skill into Hermes
"$HOME/.hermes/hermes-agent/venv/bin/graphify" install --platform hermes 2>/dev/null || true
"$HOME/.hermes/hermes-agent/venv/bin/graphify" install --platform claude 2>/dev/null || true
ok "Graphify skills installed"

# ── 3. OpenHands SDK (Python 3.12) ─────────────────────────────────────────
step "OpenHands SDK (Python 3.12 venv)"
if [ ! -d "$HOME/openhands-venv" ]; then
  python3.12 -m venv "$HOME/openhands-venv"
fi
"$HOME/openhands-venv/bin/pip" install --upgrade pip -q
"$HOME/openhands-venv/bin/pip" install openhands-ai -q
ok "OpenHands $("$HOME/openhands-venv/bin/python" -c 'import openhands; print(openhands.__version__)') installed"

# OpenHands settings
mkdir -p "$HOME/.openhands"
python3 - <<PYEOF
import json, os
cfg = {
    "agent_settings": {
        "llm": {
            "model": "anthropic/claude-sonnet-4-5-20250929",
            "api_key": os.environ["ANTHROPIC_API_KEY"]
        }
    }
}
json.dump(cfg, open(os.path.expanduser("~/.openhands/settings.json"), "w"), indent=2)
print("  settings.json written")
PYEOF
ok "OpenHands configured"

# ── 4. Claude Code CLI ──────────────────────────────────────────────────────
step "Claude Code CLI"
npm install -g @anthropic-ai/claude-code 2>/dev/null | tail -1
CLAUDE_BIN=$(npm root -g 2>/dev/null)/../bin/claude
ok "Claude Code $(claude --version 2>/dev/null || echo 'installed') ready"

# ── 5. GitNexus ─────────────────────────────────────────────────────────────
step "GitNexus"
npm install -g gitnexus 2>/dev/null | tail -1
gitnexus setup 2>/dev/null || true
ok "GitNexus $(gitnexus --version 2>/dev/null || echo 'installed') ready"

# ── 6. Bun runtime ──────────────────────────────────────────────────────────
step "Bun runtime"
if ! command -v ~/.bun/bin/bun &>/dev/null; then
  sudo apt-get install -y unzip -q
  curl -fsSL https://bun.sh/install | bash
fi
export PATH="$PATH:$HOME/.bun/bin"
ok "Bun $(~/.bun/bin/bun --version) ready"

# ── 7. GBrain ───────────────────────────────────────────────────────────────
step "GBrain"
if [ ! -d "$HOME/gbrain" ]; then
  git clone https://github.com/garrytan/gbrain "$HOME/gbrain" -q
fi
cd "$HOME/gbrain" && ~/.bun/bin/bun install -q 2>/dev/null
~/.bun/bin/bun link 2>/dev/null || true

# Create gbrain CLI wrapper
mkdir -p "$HOME/.local/bin"
cat > "$HOME/.local/bin/gbrain" << 'GBRAIN'
#!/bin/bash
exec ~/.bun/bin/bun run --cwd ~/gbrain src/cli.ts "$@"
GBRAIN
chmod +x "$HOME/.local/bin/gbrain"
export PATH="$PATH:$HOME/.local/bin"

# Init GBrain (idempotent)
printf "1\n\n\n" | ~/.local/bin/gbrain init --engine pglite 2>/dev/null || true
~/.local/bin/gbrain config set anthropic_api_key "$ANTHROPIC_API_KEY" 2>/dev/null
~/.local/bin/gbrain config set chat_model "anthropic:claude-sonnet-4-6" 2>/dev/null
~/.local/bin/gbrain config set expansion_model "anthropic:claude-haiku-4-5-20251001" 2>/dev/null
[ -n "${OPENAI_API_KEY:-}" ] && ~/.local/bin/gbrain config set openai_api_key "$OPENAI_API_KEY" 2>/dev/null || true
ok "GBrain ready"

# ── 8. gstack ───────────────────────────────────────────────────────────────
step "gstack"
if [ ! -d "$HOME/.claude/skills/gstack" ]; then
  git clone --single-branch --depth 1 https://github.com/garrytan/gstack.git "$HOME/.claude/skills/gstack" -q
fi
cd "$HOME/.claude/skills/gstack"
PATH="$PATH:$HOME/.bun/bin" ./setup 2>/dev/null | tail -3
ok "gstack ready"

# ── 9. Install Hermes skills from this repo ─────────────────────────────────
step "Hermes skills"
mkdir -p "$HOME/.hermes/skills"
# rsync preserves subdirectory structure (references/, templates/, scripts/)
if command -v rsync &>/dev/null; then
  rsync -a --exclude='*.pyc' --exclude='__pycache__' \
    "$REPO_DIR/skills/" "$HOME/.hermes/skills/"
else
  cp -r "$REPO_DIR/skills/"* "$HOME/.hermes/skills/"
fi
SKILL_COUNT=$(find "$HOME/.hermes/skills" -name "SKILL.md" | wc -l)
ok "$SKILL_COUNT skills installed into ~/.hermes/skills/"

# ── 10. PATH persistence ────────────────────────────────────────────────────
step "PATH persistence"
PROFILE="$HOME/.bashrc"
grep -q "\.bun/bin" "$PROFILE" || echo 'export PATH="$PATH:$HOME/.bun/bin"' >> "$PROFILE"
grep -q "\.local/bin" "$PROFILE" || echo 'export PATH="$PATH:$HOME/.local/bin"' >> "$PROFILE"
[ -n "${ANTHROPIC_API_KEY:-}" ] && grep -q "ANTHROPIC_API_KEY" "$PROFILE" || \
  echo "export ANTHROPIC_API_KEY=$ANTHROPIC_API_KEY" >> "$PROFILE"
ok "PATH configured in $PROFILE"

# ── Done ────────────────────────────────────────────────────────────────────
echo ""
echo -e "${GREEN}══════════════════════════════════════════${NC}"
echo -e "${GREEN}  BusyCow DevCow setup complete! 🐄       ${NC}"
echo -e "${GREEN}══════════════════════════════════════════${NC}"
echo ""
echo "Run: bash verify.sh   ← confirm everything works"
echo ""
echo "Quick test:"
echo "  source ~/.bashrc"
echo "  claude -p 'Say: ready' --max-turns 1"
