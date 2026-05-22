# GUI Feature Sprint Orchestration
_Pattern from GX-GeoShare Sprints 18-20 (2026-05-19)_

## Context
Sprints sourced from a **pre-written GUI improvement plan** (e.g. `docs/plans/2026-05-18-geoshare-gui-improvement-plan.md`)
rather than from an ad-hoc scope discussion. The plan already has tasks, acceptance criteria,
and a priority matrix. Hermes reads it and translates directly into crew scripts.

## Pre-flight: Read the prior sprint verdict before writing new crews

Before writing Sprint N crew, check if Sprint N-1 was approved:
```bash
tail -20 dev-output/review-notes-sprint17.md
# Look for: VERDICT: APPROVED
```
If the prior sprint was blocked or unknown, resolve that first — don't proceed to N blindly.

Also read the existing code to understand what's already built:
- Key pages/components that will be modified
- Existing hooks/APIs the new sprint builds on
- Current Docker compose setup and build flags

## Crew Structure for Feature Sprints (from a plan doc)

Feature sprints from a plan document **drop the PM agent** — the plan IS the spec.
Use 3-agent crews: **dev → qa → reviewer**.

```
agents = [dev, qa, reviewer]
tasks  = [dev_task, qa_task, review_task]
```

PM agent only needed when scope is ambiguous or must be derived from scratch.

## Dev Agent: Multi-Call Pattern

For feature sprints with frontend + backend changes, use **3 Claude Code calls**:

```
CALL 1 — Backend changes (model + migration + router)
  --allowedTools Bash,Read,Write,Edit --max-turns 40
  
CALL 2 — Frontend changes (types + components + pages)
  --allowedTools Bash,Read,Write,Edit --max-turns 30
  
CALL 3 — Rebuild + integrity (NOT via Claude Code)
  bash(command='docker compose up --build --build-arg VITE_API_URL=<URL> -d ...')
  bash(command='sleep 15 && curl -s -o /dev/null -w "%{http_code}" <URL>')
  bash(command='bash scripts/check_integrity.sh 2>&1 | tee <INTEGRITY_LOG>')
```

**Key rule:** Docker rebuild is always CALL 3, executed by the dev agent directly via bash tool,
NOT inside a Claude Code call. Claude Code's bash timeout is shorter and Docker output is verbose.

## QA Agent: Simplified for Feature Sprints

QA agent for feature sprints doesn't need a separate QA script. Just:
1. Re-run integrity check (in case dev didn't finish it)
2. HTTP smoke test (`curl -o /dev/null -w "%{http_code}"`)
3. Read the integrity log file

```python
qa = Agent(
    role="Sprint N QA",
    backstory=(
        "Exactly 3 actions:\n"
        f"1. bash(command='bash {PROJECT_ROOT}/scripts/check_integrity.sh 2>&1 | tee {TEST_RESULTS}')\n"
        f"2. bash(command='curl -s -o /dev/null -w \"%{{http_code}}\" {APP_URL}')\n"
        f"3. file_read(command='{INTEGRITY_LOG}')\n"
        "Return QA_STATUS=PASS if integrity passed, FAIL otherwise."
    ),
    llm=haiku, verbose=True, max_iter=6, allow_delegation=False,
    tools=[bash, file_read],
)
```

## Reviewer Agent: 6-Point Checklist

Use Claude Code for review (READ-only, `--max-turns 20`). Checklist:
1. Integrity log (no regression above baseline)
2. New files exist (migration, component, etc.)
3. Key code patterns present (grep-based spot checks)
4. Backend endpoint added (grep routers)
5. Frontend integration present (grep pages/components)
6. Docker services running (`docker compose ps`)

## Chain Shell Script Pattern (bash orchestrator)

For chaining N sprints sequentially with pass/fail gate, use a **bash script** (not Python):

```bash
#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="/home/hunter_lin/projects/gx-geoshare"
CHAIN_LOG="$PROJECT_ROOT/dev-output/sprint18-20-chain.log"

echo "🚀 [1/N] Starting Sprint 18..." | tee -a "$CHAIN_LOG"
python3 crew_sprint18.py 2>&1 | tee -a "$CHAIN_LOG"

S18_REVIEW="$PROJECT_ROOT/dev-output/review-notes-sprint18.md"
if grep -q "VERDICT: APPROVED" "$S18_REVIEW" 2>/dev/null; then
    echo "✅ Sprint 18 APPROVED — proceeding to Sprint 19" | tee -a "$CHAIN_LOG"
else
    echo "❌ Sprint 18 NOT APPROVED — aborting chain" | tee -a "$CHAIN_LOG"
    cat "$S18_REVIEW" | tail -20
    exit 1
fi

# Repeat for Sprint 19, Sprint 20...
```

Key differences from Python orchestrator:
- `set -euo pipefail` catches any subprocess failure
- `exit 1` / `exit 2` / `exit 3` for per-sprint abort codes (aids debugging)
- No Feishu notification needed for interactive sessions — Hermes notifies when complete
- `tee -a "$CHAIN_LOG"` on every step preserves full audit trail
- `python3 crew_sprintN.py` — run directly, CrewAI venv is the system Python3 here

## E2E Test After Last Sprint

After all sprints pass, run the Playwright E2E suite:
```bash
SPEC_FILE="$PROJECT_ROOT/tests/ux_journey/journey.spec.ts"
if [ -f "$SPEC_FILE" ]; then
    cd "$PROJECT_ROOT" && npx playwright test tests/ux_journey/journey.spec.ts --reporter=list 2>&1 | tee "$E2E_RESULTS"
else
    # Fallback: HTTP smoke test
    curl -s -o /dev/null -w "%{http_code}" "$APP_URL"
fi
```

## Plan Document → Crew Script Translation

When translating a GUI improvement plan doc into crew scripts:
1. **Read the plan's priority matrix** — maps features → sprints (e.g. "Sprint 18: Fly-To + Metadata")
2. **Read existing code files** (pages, components, routers) to understand current state
3. **Embed code snippets in dev agent backstory** — exact field names, class structure, API shape
4. **Be specific about WHERE to add code**: "after the Copy/Revoke buttons div", "inside the shares.map() list item"
5. **State what NOT to change** — prevents Claude Code from refactoring unrelated code
6. **Mention existing hooks/utilities** the new code should reuse (e.g. `useDatasetTiles`, `useCesiumViewer`)

## Docker Rebuild Args (GX-GeoShare)

Always include `caddy` when rebuilding — leaving it out stops the reverse proxy:
```bash
# WRONG — stops Caddy:
docker compose up --build --build-arg VITE_API_URL=http://YOUR_VM_IP -d gx-api frontend

# RIGHT:
docker compose up --build --build-arg VITE_API_URL=http://YOUR_VM_IP -d gx-api frontend caddy
```

**`--no-cache` is mandatory when changing `VITE_API_URL`** — Docker layer caching ignores
changed build-arg values when the Dockerfile layer hasn't changed. Without `--no-cache`,
the frontend will silently rebuild with the OLD URL baked in.

Detect the actual URL baked into a running container:
```bash
sudo docker exec gx-frontend grep -o '"http://[^"]*"' /app/dist/assets/*.js | head -5
```

## E2E: Caddy Proxy Is Required for Auth

GX-GeoShare's `authClient.ts` uses `baseURL: ""` (relative URLs). Auth calls go to
**the same origin as the page**. If Playwright hits `localhost:3000` (raw Vite), 
`/auth/login` returns the SPA HTML → login silently fails → stays on /login.

**Fix: point Playwright at Caddy (`:80`), not the raw frontend (`:3000`)**:
```typescript
// playwright.config.ts
use: {
  baseURL: 'http://localhost:80',  // through Caddy proxy
}
```

Verify Caddy is running before E2E: `sudo docker ps | grep caddy`.
If absent: `cd ~/projects/gx-geoshare && sudo docker compose up -d caddy`.

Confirm the proxy chain works:
```bash
curl -s -X POST http://localhost:80/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"TestPass!"}' | python3 -c "import sys,json; d=json.load(sys.stdin); print('OK' if 'access_token' in d else d)"
# Should print: OK
```

## Alembic Migration Naming Convention (GX-GeoShare)

Sprint-prefixed: `sprint{N}_001_{description}.py`
```bash
# WRONG:
services/gx-api/alembic/versions/2026_05_18_add_spatial_metadata.py

# RIGHT (matches existing naming pattern):
services/gx-api/alembic/versions/sprint18_001_spatial_metadata.py
```

Always check `ls services/gx-api/alembic/versions/` before writing migration to match convention.

## Column Naming Pitfall: Avoid Collisions

When adding columns to an existing model, check for name collisions with computed properties
or existing columns. In GX-GeoShare dataset_info.py, `resolution_m` is already a local variable
name — name the stored column `resolution_m_stored` to avoid ORM/column confusion.

## Resium Viewer Inside a Component (not full-page)

When embedding a Resium `<Viewer>` inside a component (not the full DatasetPage):
- Use `full={false}` — otherwise it takes the full screen height
- Use `style={{ height: '100%', width: '100%' }}` inside a sized parent div
- Do NOT use `CesiumViewerContext` or `useCesiumViewer` — those are for the main viewer
- Each embedded viewer is independent; it gets its own EllipsoidTerrainProvider instance
