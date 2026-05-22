#!/usr/bin/env bash
# QA template for a "foundation fixes" sprint (wiring, config, UI polish).
# Demonstrates: correct dynamic baseline measurement, curl-based auth verify,
# multi-file check() pattern, and QA_STATUS= exit contract.
#
# Copy to scripts/qa_sprintN.sh and fill in PYREFLY_BASELINE / BIOME_BASELINE
# with the values from: bash scripts/measure_baselines.sh
set -euo pipefail

REPO="/home/hunter_lin/projects/gx-geoshare"
FE="$REPO/services/frontend/src"
API="$REPO/services/gx-api/app"
PYREFLY="/home/hunter_lin/.hermes/hermes-agent/venv/bin/pyrefly"
BIOME="$REPO/node_modules/.bin/biome"

# !! UPDATE THESE before each sprint by running: bash scripts/measure_baselines.sh !!
PYREFLY_BASELINE=24
BIOME_BASELINE=25

PASS=0
FAIL=0

check() {
  local label="$1"
  local cmd="$2"
  local expect="$3"
  local output
  output=$(eval "$cmd" 2>&1) || true
  if echo "$output" | python3 -c "import sys; s=sys.stdin.read(); exit(0 if '$expect' in s else 1)" 2>/dev/null; then
    echo "  ✅  $label"
    PASS=$((PASS+1))
  else
    echo "  ❌  $label  [expected: '$expect', got: '$(echo "$output" | head -1)']"
    FAIL=$((FAIL+1))
  fi
}

echo ""
echo "=================================================="
echo "  Sprint N QA — <Sprint Name>"
echo "=================================================="

# Example section: wiring check
echo ""
echo "--- TASK N.1: Component wired into page ---"
check "MyComponent imported" \
  "grep 'MyComponent' $FE/pages/SomePage.tsx" \
  "MyComponent"
check "state for open/close" \
  "grep 'useState.*false\|setOpen\|setShow' $FE/pages/SomePage.tsx" \
  "false"
check "trigger button rendered" \
  "grep -iE 'onClick.*open|open.*onClick' $FE/pages/SomePage.tsx" \
  "pen"

# Example section: auth verify (runtime)
echo ""
echo "--- TASK N.2: Auth mode active ---"
check "AUTH_PROVIDER in .env" \
  "grep 'AUTH_PROVIDER' $REPO/.env" \
  "dual"
check "register endpoint returns token" \
  "curl -s -X POST http://localhost:8000/auth/register -H 'Content-Type: application/json' -d '{\"email\":\"qaprobe@gx.test\",\"password\":\"QaProbe1!\",\"name\":\"QA\",\"org_id\":null}'" \
  "access_token"

# Example section: config field added
echo ""
echo "--- TASK N.3: Config field present ---"
check "MY_FIELD in config.py" \
  "grep 'MY_FIELD' $API/core/config.py" \
  "MY_FIELD"
check "MY_FIELD in .env" \
  "grep 'MY_FIELD' $REPO/.env" \
  "some_value"

# ------------------------------------------------------------------
echo ""
echo "--- Integrity Check ---"
PYREFLY_COUNT=$(cd "$REPO/services/gx-api" && $PYREFLY check 2>&1 | \
  python3 -c "import sys,re; m=re.search(r'INFO (\d+) errors', sys.stdin.read()); print(m.group(1) if m else '999')")
BIOME_ERRORS=$(cd "$REPO" && $BIOME check services/frontend/src/ 2>&1 | \
  python3 -c "import sys,re; m=re.search(r'Found (\d+) errors', sys.stdin.read()); print(m.group(1) if m else '999')")

if [ "$PYREFLY_COUNT" -le "$PYREFLY_BASELINE" ] 2>/dev/null; then
  echo "  ✅  Pyrefly: $PYREFLY_COUNT errors (baseline=$PYREFLY_BASELINE)"
  PASS=$((PASS+1))
else
  echo "  ❌  Pyrefly: $PYREFLY_COUNT errors (baseline=$PYREFLY_BASELINE, REGRESSION)"
  FAIL=$((FAIL+1))
fi

if [ "$BIOME_ERRORS" -le "$BIOME_BASELINE" ] 2>/dev/null; then
  echo "  ✅  Biome: $BIOME_ERRORS errors (baseline=$BIOME_BASELINE)"
  PASS=$((PASS+1))
else
  echo "  ❌  Biome: $BIOME_ERRORS errors (baseline=$BIOME_BASELINE, REGRESSION)"
  FAIL=$((FAIL+1))
fi

echo ""
echo "Results: $PASS passed, $FAIL failed"
[ $FAIL -eq 0 ] && echo "QA_STATUS=PASS" || echo "QA_STATUS=FAIL"
