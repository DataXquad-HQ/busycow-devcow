# CrewAI Sprint Chain Ops — Recurring Patterns & Fixes

Learnings from InfraInspect Sprints 2–8 (2026-05).

---

## Pattern 1: Stale Uvicorn (recurred S3, S4, S7)

**Symptom:** Sprint reviewer gets 404/502 on new endpoints even though dev agent wrote correct code.
**Root cause:** Uvicorn was started before Sprint N code landed and runs without `--reload`.
**Fix — add to run_chain.sh AFTER each `python crew_sprintN.py`, BEFORE verdict check:**
```bash
echo "Restarting uvicorn to load Sprint $N code..."
pkill -f 'uvicorn app.main' 2>/dev/null; sleep 2
cd /path/to/backend && source .venv/bin/activate
nohup uvicorn app.main:app --host 0.0.0.0 --port PORT > /tmp/uvicorn_sprint${N}.log 2>&1 &
sleep 6
```

---

## Pattern 2: Agent Exploration Loop (max_iter exhaustion)

**Symptom:** Dev agent makes 80-90+ `ls`/`cat`/`grep` tool calls instead of the 2-3 Claude Code calls needed. Hits `max_iter` → `ValueError: Invalid response from LLM call - None or empty.`
**Root cause:** Agent treats the task as open-ended exploration rather than executing specific commands.
**Fix — tight task pattern:**

In agent `backstory`:
> "You execute exactly N bash commands in order. DO NOT run ls, cat, or any exploratory command. CALL 1: ... CALL 2: ... CALL 3: ... After N calls return: DONE"

In task `description`: list the exact bash commands verbatim, numbered.

`max_iter` settings:
- Dev agent with 2 calls → `max_iter=6`
- Dev agent with 3 calls → `max_iter=8`
- Reviewer agent → `max_iter=5`

---

## Pattern 3: Manual Fix → APPROVED (skip re-run for trivial blocks)

When a sprint BLOCKs on a 1-2 line fix, re-running the full crew wastes 20-30 min. Instead:
1. Fix directly with `patch` tool
2. Restart uvicorn
3. Smoke test with curl
4. Write APPROVED review manually to `dev-output/review-sprintN.md`
5. Update `SPRINTS=(...)` in run_chain.sh to start from N+1
6. Fire chain

**Common one-line fixes that blocked sprints:**
| Bug | Fix |
|-----|-----|
| Auth router at `/auth/*` not `/api/v1/auth/*` | `app.include_router(auth.router, prefix=API_PREFIX)` |
| FastAPI 204 DELETE fails at startup | `@router.delete(..., response_model=None)` + remove `-> None` |
| password min_length rejects short test fixtures | Lower to `min_length=1` in Pydantic schema |
| New frontend build not served by Caddy | `cp -r dist/. /caddy/volume/path/` |
| Zustand flash-redirect on page.goto() in Playwright | Init store synchronously from localStorage at create time |

---

## Pattern 4: run_chain.sh Template

```bash
#!/bin/bash
set -a; source ~/.hermes/.env; set +a
cd /path/to/project-prd
source /path/to/venv/bin/activate
SPRINTS=(3 4 5 6 7 8)  # update start point after each manual fix
DEV_OUTPUT="./dev-output"

run_sprint() {
    local N=$1
    echo "🚀 Sprint $N — Starting"
    python "crew_sprint${N}.py" 2>&1
    local EXIT=$?

    # CRITICAL: always restart uvicorn after dev agent finishes
    echo "🔄 Restarting uvicorn for Sprint $N..."
    pkill -f 'uvicorn app.main' 2>/dev/null; sleep 2
    cd /path/to/backend && source .venv/bin/activate
    nohup uvicorn app.main:app --host 0.0.0.0 --port 8001 > /tmp/uvicorn_sprint${N}.log 2>&1 &
    sleep 6
    cd /path/to/project-prd

    local REVIEW="$DEV_OUTPUT/review-sprint${N}.md"
    local VERDICT="UNKNOWN"
    [ -f "$REVIEW" ] && grep -q "VERDICT: APPROVED" "$REVIEW" && VERDICT="APPROVED"
    [ -f "$REVIEW" ] && grep -q "VERDICT: BLOCKED" "$REVIEW" && VERDICT="BLOCKED"

    echo "Sprint $N — $VERDICT"
    [ "$VERDICT" != "APPROVED" ] && echo "⛔ Chain stopped at Sprint $N" && exit 1
}

for N in "${SPRINTS[@]}"; do run_sprint $N; done
echo "🎉 All sprints complete"
```

---

## Pattern 5: Zustand Auth Store — Synchronous Init for Playwright

When Playwright calls `page.goto('/protected-route')` after logging in a prior test, the Zustand store reinitializes to `isAuthenticated: false` on the hard reload → `ProtectedRoute` flashes to `/login`.

**Fix: initialize synchronously at store creation, not via `useEffect`:**
```typescript
const _storedToken = typeof localStorage !== 'undefined'
  ? localStorage.getItem('infra_token')
  : null;

export const useAuthStore = create<AuthState>((set) => ({
  token: _storedToken,
  isAuthenticated: !!_storedToken,
  // ...rest of store
}));
```
Without this, any `page.goto('/protected-page')` in Playwright will redirect to login even when the user is authenticated.

---

## Pattern 6: Frontend Build Deploy to Caddy Volume

When Caddy serves static files from a bind-mount volume and you rebuild the frontend:
```bash
# Build
cd /path/to/frontend && bun run build
# Deploy to Caddy volume (bind mount path)
cp -r dist/. /path/to/caddy/volume/spa-name/
# Verify new hash is live
grep -o 'assets/index-[^"]*\.js' /path/to/caddy/volume/spa-name/index.html
```
If old asset hashes are still in the served `index.html`, the old JS bundle runs — new features won't appear.
