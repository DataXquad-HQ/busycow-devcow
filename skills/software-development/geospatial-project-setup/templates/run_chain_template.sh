#!/bin/bash
# InfraInspect Sprint Chain Runner — Template
# Replace: SPRINTS array, PROJECT paths, PORT, DB credentials
#
# RESUME AFTER BLOCK: edit SPRINTS=(N ...) to start from the blocked sprint.
# Example: if Sprint 12 was manually fixed, set SPRINTS=(12 13 14 15 16)
# Also write APPROVED markers for any already-passed sprints that lost their review files:
#   echo "VERDICT: APPROVED" > dev-output/review-sprintN.md

set -a; source ~/.hermes/.env; set +a

cd /home/hunter_lin/projects/YOUR_PROJECT-prd
source /home/hunter_lin/.hermes/hermes-agent/venv/bin/activate

# Edit this array to control which sprints run
SPRINTS=(9 10 11 12 13 14 15 16)
DEV_OUTPUT="./dev-output"

run_sprint() {
    local N=$1
    echo ""
    echo "============================================================"
    echo "🚀 Sprint $N — Starting"
    echo "============================================================"

    python "crew_sprint${N}.py" 2>&1
    local EXIT=$?

    # ── ALWAYS restart uvicorn with CORRECT binary after each sprint ──
    # CRITICAL: never use source .venv/bin/activate — .venv may only have
    # fpdf2/PIL; actual backend deps are on system Python 3.10
    echo "🔄 Restarting uvicorn to load Sprint $N code..."
    pkill -f 'uvicorn app.main.*PORT' 2>/dev/null; sleep 2
    cd /home/hunter_lin/projects/YOUR_PROJECT/backend
    DATABASE_URL='postgresql+asyncpg://USER:PASS@localhost:PORT/DB' \
    MINIO_ENDPOINT='localhost:9000' \
    nohup /home/hunter_lin/.local/bin/uvicorn app.main:app --host 0.0.0.0 --port PORT \
        > /tmp/uvicorn_sprint${N}.log 2>&1 &
    sleep 8  # give it time to start
    cd /home/hunter_lin/projects/YOUR_PROJECT-prd

    # ── ALWAYS rebuild + redeploy frontend ──
    echo "🔨 Rebuilding frontend for Sprint $N..."
    /home/hunter_lin/.bun/bin/bun run build \
        --cwd /home/hunter_lin/projects/YOUR_PROJECT 2>/dev/null
    cp -r /home/hunter_lin/projects/YOUR_PROJECT/dist/. \
        /home/hunter_lin/projects/CADDY_PROJECT/services/caddy/SERVE_DIR/ 2>/dev/null

    # ── Check verdict ──
    local REVIEW="$DEV_OUTPUT/review-sprint${N}.md"
    local VERDICT="UNKNOWN"
    if [ -f "$REVIEW" ]; then
        grep -q "VERDICT: APPROVED" "$REVIEW" && VERDICT="APPROVED"
        grep -q "VERDICT: BLOCKED"  "$REVIEW" && VERDICT="BLOCKED"
    fi

    echo ""
    echo "============================================================"
    if [ "$VERDICT" = "APPROVED" ]; then
        echo "✅ Sprint $N — APPROVED"
    else
        echo "❌ Sprint $N — $VERDICT (exit $EXIT)"
    fi
    echo "   Review: $REVIEW"
    echo "============================================================"

    if [ "$VERDICT" != "APPROVED" ]; then
        echo "⛔ Chain stopped at Sprint $N — verdict: $VERDICT"
        exit 1
    fi
}

for N in "${SPRINTS[@]}"; do
    run_sprint $N
done

echo ""
echo "============================================================"
echo "🎉 All Sprints APPROVED — Complete"
echo "============================================================"
