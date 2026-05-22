#!/usr/bin/env bash
# BusyCow DevCow — Post-Setup Verification
# Run after setup.sh to confirm all tools are working.
#
# Usage: bash verify.sh

set -uo pipefail

GREEN='\033[0;32m'; RED='\033[0;31m'; YELLOW='\033[1;33m'; NC='\033[0m'

PASS=0; FAIL=0

ok()   { echo -e "${GREEN}  ✅ $1${NC}"; ((PASS++)); }
fail() { echo -e "${RED}  ❌ $1${NC}"; ((FAIL++)); }
skip() { echo -e "${YELLOW}  ⚠️  $1 (skipped)${NC}"; }
section() { echo -e "\n${YELLOW}─── $1 ───${NC}"; }

# Load .env
[ -f .env ] && { set -a; source .env; set +a; }
export PATH="$PATH:$HOME/.bun/bin:$HOME/.local/bin"

section "Core Environment"
command -v python3.11 &>/dev/null && ok "Python 3.11: $(python3.11 --version)" || fail "Python 3.11 not found"
command -v python3.12 &>/dev/null && ok "Python 3.12: $(python3.12 --version)" || fail "Python 3.12 not found"
command -v node &>/dev/null && ok "Node: $(node --version)" || fail "Node not found"
command -v npm &>/dev/null && ok "npm: $(npm --version)" || fail "npm not found"
~/.bun/bin/bun --version &>/dev/null && ok "Bun: $(~/.bun/bin/bun --version)" || fail "Bun not found"

section "AI Tools"
# CrewAI
"$HOME/.hermes/hermes-agent/venv/bin/python" -c "import crewai; print(crewai.__version__)" &>/dev/null \
  && ok "CrewAI: $("$HOME/.hermes/hermes-agent/venv/bin/python" -c 'import crewai; print(crewai.__version__)')" \
  || fail "CrewAI not importable"

# Graphify
"$HOME/.hermes/hermes-agent/venv/bin/python" -c "import graphify" &>/dev/null \
  && ok "Graphify: installed" || fail "Graphify not importable"

# OpenHands
"$HOME/openhands-venv/bin/python" -c "import openhands; print(openhands.__version__)" &>/dev/null \
  && ok "OpenHands: $("$HOME/openhands-venv/bin/python" -c 'import openhands; print(openhands.__version__)')" \
  || fail "OpenHands not importable"

# Claude Code CLI
claude --version &>/dev/null && ok "Claude Code: $(claude --version)" || fail "Claude Code not found"

# GitNexus
gitnexus --version &>/dev/null && ok "GitNexus: $(gitnexus --version)" || fail "GitNexus not found"

# GBrain
~/.local/bin/gbrain --version &>/dev/null && ok "GBrain: $(~/.local/bin/gbrain --version)" || fail "GBrain not found"

section "API Keys"
[ -n "${ANTHROPIC_API_KEY:-}" ] && ok "ANTHROPIC_API_KEY set" || fail "ANTHROPIC_API_KEY not set"
[ -n "${OPENAI_API_KEY:-}" ] && ok "OPENAI_API_KEY set (GBrain vectors enabled)" || skip "OPENAI_API_KEY not set (GBrain keyword-only mode)"
[ -n "${GITHUB_TOKEN:-}" ] && ok "GITHUB_TOKEN set" || skip "GITHUB_TOKEN not set (public repos only)"

section "Hermes Skills"
SKILL_COUNT=$(find "$HOME/.hermes/skills" -name "SKILL.md" 2>/dev/null | wc -l)
[ "$SKILL_COUNT" -gt 10 ] && ok "$SKILL_COUNT skills installed in ~/.hermes/skills/" || fail "Expected >10 skills, found $SKILL_COUNT"

section "Claude Code API Test"
if [ -n "${ANTHROPIC_API_KEY:-}" ]; then
  RESULT=$(claude -p "Say exactly: devcow-ready" --max-turns 1 2>/dev/null || echo "")
  echo "$RESULT" | grep -q "devcow-ready" && ok "Claude Code API: working" || fail "Claude Code API test failed"
else
  skip "Skipping Claude Code API test (no key)"
fi

echo ""
echo "─────────────────────────────"
echo -e "  ${GREEN}PASS: $PASS${NC}  ${RED}FAIL: $FAIL${NC}"
echo "─────────────────────────────"
[ "$FAIL" -eq 0 ] && echo -e "${GREEN}All checks passed! 🐄${NC}" && exit 0 \
  || echo -e "${RED}Some checks failed. Review above.${NC}" && exit 1
