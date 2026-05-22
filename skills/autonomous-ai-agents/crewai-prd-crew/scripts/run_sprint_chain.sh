#!/bin/bash
# Sprint chain runner — sequential, stops on BLOCKED verdict.
# Handles: uvicorn restart, Caddy sync (with vite-plugin-cesium two-rsync), MLflow startup.
# Usage: bash run_sprint_chain.sh [SPRINT_START] [SPRINT_END]
# Default: runs all sprints in SPRINTS array

set -a; source ~/.hermes/.env; set +a

PROJECT_DIR="/home/hunter_lin/projects/<product>"
PRD_DIR="/home/hunter_lin/projects/<product>-prd"
CADDY_DIR="/home/hunter_lin/projects/gx-geoshare/services/caddy/<product>"
BACKEND="$PROJECT_DIR/backend"
DEV_OUTPUT="$PRD_DIR/dev-output"

# Edit this array to set sprint range
SPRINTS=(17 18 19 20)

run_sprint() {
    local N=$1
    echo ""
    echo "============================================================"
    echo "🚀 Sprint $N — Starting"
    echo "============================================================"

    cd "$PRD_DIR"
    python "crew_sprint${N}.py" 2>&1

    # Always restart uvicorn after sprint (load new routes/migrations)
    echo "🔄 Restarting uvicorn for Sprint $N..."
    pkill -f 'uvicorn app.main.*8001' 2>/dev/null; sleep 2
    cd "$BACKEND"
    DATABASE_URL='postgresql+asyncpg://infra_user:infra_pass@localhost:5433/infra_inspect' \
    MINIO_ENDPOINT='localhost:9000' \
    MLFLOW_TRACKING_URI='http://localhost:5001' \
    nohup /home/hunter_lin/.local/bin/uvicorn app.main:app --host 0.0.0.0 --port 8001 \
        > /tmp/uvicorn_sprint${N}.log 2>&1 &
    sleep 8
    cd "$PRD_DIR"

    # Rebuild frontend
    echo "🔨 Rebuilding frontend for Sprint $N..."
    /home/hunter_lin/.bun/bin/bun run build --cwd "$PROJECT_DIR" 2>/dev/null

    # TWO-RSYNC for vite-plugin-cesium (must copy both dist/ and dist/infra/)
    rsync -a --delete "$PROJECT_DIR/dist/" "$CADDY_DIR/"
    # Flatten nested infra/ to root (Caddy handle_path strips /infra prefix)
    [ -d "$PROJECT_DIR/dist/infra" ] && rsync -a "$PROJECT_DIR/dist/infra/" "$CADDY_DIR/"

    # Verdict check
    local REVIEW="$DEV_OUTPUT/review-sprint${N}.md"
    local VERDICT="UNKNOWN"
    [ -f "$REVIEW" ] && grep -q "VERDICT: APPROVED" "$REVIEW" && VERDICT="APPROVED"
    [ -f "$REVIEW" ] && grep -q "VERDICT: BLOCKED"  "$REVIEW" && VERDICT="BLOCKED"

    echo ""
    echo "============================================================"
    [ "$VERDICT" = "APPROVED" ] && echo "✅ Sprint $N — APPROVED" || echo "❌ Sprint $N — $VERDICT"
    echo "   Review: $REVIEW"
    echo "============================================================"

    if [ "$VERDICT" != "APPROVED" ]; then
        echo "⛔ Chain stopped at Sprint $N"
        exit 1
    fi
}

# Optional: ensure MLflow is up before chain starts (for MLOps sprints)
if command -v mlflow &>/dev/null || [ -f ~/.local/bin/mlflow ]; then
    if ! curl -s http://localhost:5001/health > /dev/null 2>&1; then
        echo "▶ Starting MLflow..."
        nohup /home/hunter_lin/.local/bin/mlflow server \
            --backend-store-uri "sqlite:///$PROJECT_DIR/mlflow.db" \
            --default-artifact-root "$PROJECT_DIR/mlruns" \
            --host 0.0.0.0 --port 5001 > /tmp/mlflow.log 2>&1 &
        sleep 8
    fi
fi

for N in "${SPRINTS[@]}"; do
    run_sprint "$N"
done

echo ""
echo "============================================================"
echo "🎉 All sprints APPROVED"
echo "============================================================"

# Final regression E2E
echo "🧪 Running E2E regression..."
cd "$PROJECT_DIR"
npx playwright test e2e/ --reporter=list 2>&1 | tail -15
