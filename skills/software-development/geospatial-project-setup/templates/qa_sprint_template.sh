#!/usr/bin/env bash
# GX-GeoShare — Sprint QA Script Template
# =========================================
# Copy as scripts/qa_sprintN.sh for each sprint.
# Before copying: run `bash scripts/check_integrity.sh` to get the CURRENT
# Biome baseline — never blindly copy prior sprint's number.
#
# Section 2 (Pyrefly + Biome) is MANDATORY and must never be removed.
# The crew QA agent runs this as a single bash call.

set -uo pipefail

REPO="/home/hunter_lin/projects/gx-geoshare"
PYREFLY="/home/hunter_lin/.hermes/hermes-agent/venv/bin/pyrefly"
BIOME="$REPO/node_modules/.bin/biome"
SPRINT_NUM="N"   # <-- change per sprint

PASS=0; FAIL=0; WARN=0
GREEN='\033[0;32m'; RED='\033[0;31m'; YELLOW='\033[1;33m'; NC='\033[0m'
pass() { echo -e "${GREEN}PASS${NC}  $1"; PASS=$((PASS+1)); }
fail() { echo -e "${RED}FAIL${NC}  $1"; FAIL=$((FAIL+1)); }
warn() { echo -e "${YELLOW}WARN${NC}  $1"; WARN=$((WARN+1)); }

# IMPORTANT: Use Python regex, NOT bash grep with \| alternation.
# Bash \| in grep patterns produces false negatives in certain shell contexts.
# Also handles Python numeric separators: 5_000 matches "5[_]?000"
check_regex() {
    local label="$1" pattern="$2" text="$3"
    python3 -c "import sys,re; sys.exit(0 if re.search(sys.argv[1], sys.argv[2], re.I|re.S) else 1)" \
        "$pattern" "$text" 2>/dev/null && pass "$label" || fail "$label"
}
check_absent() {
    local label="$1" pattern="$2" text="$3"
    python3 -c "import sys,re; sys.exit(1 if re.search(sys.argv[1], sys.argv[2], re.I|re.S) else 0)" \
        "$pattern" "$text" 2>/dev/null && pass "$label" || fail "$label"
}

echo "=========================================="
echo "  GX-GeoShare Sprint $SPRINT_NUM QA"
echo "=========================================="

# ══════════════════════════════════════════════════════════
# SECTION 1 — Sprint-specific checks (customise per sprint)
# ══════════════════════════════════════════════════════════
echo ""
echo "-- Section 1: Sprint $SPRINT_NUM Functional Checks --"

# File existence checks
# [ -f "$REPO/path/to/file" ] && pass "Exists: file" || fail "Missing: file"

# Content checks — use check_regex, NOT grep directly:
# CONTENT=$(cat "$REPO/path/to/file" 2>/dev/null || echo "")
# check_regex "feature: uses X" "pattern" "$CONTENT"
# check_absent "feature: no hardcoded secret" "minioadmin|mypassword" "$CONTENT"

# Numeric constant check (handles Python 5_000 style):
# check_regex "hook: 5s poll interval" "5[_]?000" "$(cat $REPO/path/to/hook.ts 2>/dev/null)"

# AsyncGenerator annotation check for new FastAPI routers:
# check_regex "router: AsyncGenerator return type" "AsyncGenerator" "$(cat $REPO/path/to/router.py)"

# Router registered in main.py:
# check_regex "main.py: new_router registered" "new_router" "$(cat $REPO/services/gx-api/app/main.py)"

# Python syntax check for all source files
echo "--- Python syntax ---"
SYNTAX_FAIL=0
while IFS= read -r f; do
    python3 -m py_compile "$f" 2>/dev/null || { fail "Syntax error: $f"; SYNTAX_FAIL=1; }
done < <(find "$REPO/services/gx-api/app" "$REPO/services/gx-worker" "$REPO/tests" -name "*.py" 2>/dev/null)
[ "$SYNTAX_FAIL" -eq 0 ] && pass "Python syntax: all files compile"

# TypeScript type check
TSC_OUT=$(cd "$REPO/services/frontend" && npx tsc --noEmit 2>&1 || true)
TSC_ERR=$(echo "$TSC_OUT" | grep -c "error TS" || true)
[ "$TSC_ERR" -eq 0 ] && pass "TypeScript: 0 errors" || warn "TypeScript: $TSC_ERR error(s)"


# ══════════════════════════════════════════════════════════
# SECTION 2 — Static Analysis (MANDATORY — DO NOT REMOVE)
# ══════════════════════════════════════════════════════════
# Baselines: check CURRENT values with `bash scripts/check_integrity.sh`
# before writing a new sprint's QA script. Do NOT copy prior sprint numbers.
# Sprint trajectory: Pyrefly held at 4; Biome: 22->11->11->2 (S2->S3->S4->S5)
echo ""
echo "-- Section 2: Code Integrity (Pyrefly + Biome) --"
echo "  Baselines: Pyrefly<=4, Biome<=CURRENT  (check before setting)"
echo "--------------------------------------------------"

echo ""
echo "--- Pyrefly ---"
PYREFLY_OUT=$($PYREFLY check "$REPO/services/gx-api" 2>&1 || true)
PYREFLY_COUNT=$(echo "$PYREFLY_OUT" | grep -oP '\d+(?= errors)' | head -1 || echo "0")
PYREFLY_COUNT=${PYREFLY_COUNT:-0}
echo "$PYREFLY_OUT" | grep -E "^(ERROR| INFO)" | tail -6 || true
# SET THIS TO CURRENT PYREFLY BASELINE (run check_integrity.sh to find it):
PYREFLY_BASELINE=4
if [ "$PYREFLY_COUNT" -le "$PYREFLY_BASELINE" ]; then
    pass "Pyrefly: $PYREFLY_COUNT (baseline=$PYREFLY_BASELINE OK)"
else
    fail "Pyrefly: $PYREFLY_COUNT (baseline=$PYREFLY_BASELINE -- $((PYREFLY_COUNT-PYREFLY_BASELINE)) NEW)"
fi

echo ""
echo "--- Biome ---"
BIOME_OUT=$("$BIOME" check "$REPO/services/frontend/src/" 2>&1 || true)
BIOME_ERRORS=$(echo "$BIOME_OUT" | grep -oP '\d+(?= errors)' | head -1 || echo "0")
BIOME_ERRORS=${BIOME_ERRORS:-0}
echo "$BIOME_OUT" | grep -E "(Checked|Found|errors)" | tail -3 || true
# SET THIS TO CURRENT BIOME BASELINE (run check_integrity.sh to find it):
BIOME_BASELINE=2
if [ "$BIOME_ERRORS" -le "$BIOME_BASELINE" ]; then
    pass "Biome: $BIOME_ERRORS (baseline=$BIOME_BASELINE OK)"
else
    fail "Biome: $BIOME_ERRORS (baseline=$BIOME_BASELINE -- $((BIOME_ERRORS-BIOME_BASELINE)) NEW)"
fi


# ══════════════════════════════════════════════════════════
# SECTION 3 — Summary
# ══════════════════════════════════════════════════════════
echo ""
echo "=========================================="
echo "  Sprint $SPRINT_NUM QA Summary"
echo "  PASS: $PASS | FAIL: $FAIL | WARN: $WARN"
echo "=========================================="
[ "$FAIL" -eq 0 ] && echo -e "${GREEN}QA GATE: PASS${NC}" && exit 0 || \
    { echo -e "${RED}QA GATE: FAIL -- $FAIL check(s) failed${NC}"; exit 1; }
