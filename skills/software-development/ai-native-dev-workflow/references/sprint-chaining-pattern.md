# Sequential Sprint Chaining Pattern

When Kevin says "kick off sprint N, if it passes continue to N+1, then N+2, then E2E",
wrap the individual crew scripts in a bash chain that gates on each VERDICT.

## Shell Pattern

```bash
#!/usr/bin/env bash
# run_sprints_18_20.sh
set -euo pipefail

PROJECT_ROOT="/home/hunter_lin/projects/gx-geoshare"
DEV_OUTPUT="$PROJECT_ROOT/dev-output"
CHAIN_LOG="$DEV_OUTPUT/sprint18-20-chain.log"

cd "$PROJECT_ROOT"

# --- Sprint 18 ---
echo "🚀 Starting Sprint 18..." | tee "$CHAIN_LOG"
python3 crew_sprint18.py 2>&1 | tee -a "$CHAIN_LOG"

if grep -q "VERDICT: APPROVED" "$DEV_OUTPUT/review-notes-sprint18.md" 2>/dev/null; then
    echo "✅ Sprint 18 APPROVED — proceeding" | tee -a "$CHAIN_LOG"
else
    echo "❌ Sprint 18 NOT APPROVED — aborting" | tee -a "$CHAIN_LOG"
    exit 1  # distinct exit codes: 1=S18, 2=S19, 3=S20
fi

# --- Sprint 19 ---
python3 crew_sprint19.py 2>&1 | tee -a "$CHAIN_LOG"
if grep -q "VERDICT: APPROVED" "$DEV_OUTPUT/review-notes-sprint19.md" 2>/dev/null; then
    echo "✅ Sprint 19 APPROVED" | tee -a "$CHAIN_LOG"
else
    echo "❌ Sprint 19 NOT APPROVED — aborting" | tee -a "$CHAIN_LOG"
    exit 2
fi

# --- Sprint 20 ---
python3 crew_sprint20.py 2>&1 | tee -a "$CHAIN_LOG"
if grep -q "VERDICT: APPROVED" "$DEV_OUTPUT/review-notes-sprint20.md" 2>/dev/null; then
    echo "✅ Sprint 20 APPROVED — running E2E" | tee -a "$CHAIN_LOG"
else
    echo "❌ Sprint 20 NOT APPROVED" | tee -a "$CHAIN_LOG"
    exit 3
fi

# --- E2E ---
cd "$PROJECT_ROOT"
npx playwright test tests/ux_journey/journey.spec.ts \
    --reporter=list 2>&1 | tee "$DEV_OUTPUT/e2e-results.txt"
```

## Key Rules

1. **Gate on grep, not Python exit code** — `grep "VERDICT: APPROVED" review-notes-sprintN.md`. 
   Crew scripts always exit 0; the reviewer writes the verdict to the file.

2. **Distinct exit codes** — use 1/2/3 for S18/S19/S20 so failure attribution is immediate.

3. **Single chain log** — use `tee -a "$CHAIN_LOG"` to append all sprint output. Makes 
   post-run inspection easy: `grep -E "VERDICT:|APPROVED|NOT APPROVED" $CHAIN_LOG`

4. **Run as background process with `notify_on_complete=True`** — chains take 60-120 min.
   The session_id lets you poll/log while waiting.

5. **E2E after all sprints pass** — run the existing `journey.spec.ts`, NOT a new spec.
   If the spec file is missing/corrupted, write it fresh with `write_file` (never 
   `read_file` → `write_file` round-trip — that embeds line-number prefixes).

## Common Failures in Chains

- **`VERDICT: APPROVED` grep misfires on intermediate log lines** — filter with 
  `| grep -v "│"` to strip boxed CrewAI output that echoes the verdict mid-run.
  Better: grep only the review notes file, not the chain log itself.

- **E2E all tests fail with ERR_CONNECTION_REFUSED** — baseURL in `playwright.config.ts`
  points to the external IP (e.g. `http://YOUR_VM_IP`) which the VM can't reach as 
  loopback. Patch it to `http://localhost:80` (Caddy port) before running E2E from the VM.
  Do NOT use `:3000` (raw Vite) — authClient uses relative URLs and needs a proxy.
  See "Caddy proxy requirement" below.

- **Frontend built with wrong VITE_API_URL** — if the JS bundle has `YOUR_VM_IP` but
  Playwright connects to `localhost:80`, login calls go to the unreachable external IP.
  Detect: `sudo docker exec <container> grep -o '"http://[^"]*"' /app/dist/assets/*.js | head -5`
  If result shows `YOUR_VM_IP`, rebuild is needed.
  Fix: rebuild with `--build-arg VITE_API_URL=http://localhost --no-cache`
  NOTE: `--no-cache` is MANDATORY — Docker layer caching ignores changed build-arg values
  when the Dockerfile layer itself hasn't changed. Without `--no-cache`, the old baked
  URL survives silently even after a successful `docker build`.
  Verify after build: `grep -c "localhost" /tmp/built-index.js` — should be > 0.

- **TEST_PASSWORD redacted to `'***'` by CrewAI** — passwords embedded in crew script 
  string literals get redacted in the output spec. Always patch the spec password manually
  after generation, or load it from an env var in the spec's `beforeAll`.
  Fix with Python (not sed — asterisks break shell escaping):
  ```python
  content = open(spec).read().replace("const TEST_PASSWORD='***';", "const TEST_PASSWORD='RealPass!';")
  open(spec, 'w').write(content)
  ```

- **CRITICAL: Caddy proxy requirement for auth** — GX-GeoShare's `authClient.ts` uses
  `baseURL: ""` (relative URLs). This means auth calls (`/auth/login`, `/auth/me`) go to
  the same origin as the page. When Playwright hits `localhost:3000` (raw Vite server),
  `/auth/login` returns the SPA HTML (200, not API). Login silently fails → stays on /login.
  **Fix:** E2E MUST target the Caddy port (`:80`), not the raw frontend port (`:3000`).
  Playwright config: `baseURL: 'http://localhost:80'`. Ensure Caddy container is running.
  The full compose stack (including `caddy` service) must be up before E2E.
  Check: `sudo docker ps | grep caddy` — if absent, run `sudo docker compose up -d caddy`.

- **Sprint rebuild must include Caddy** — when running `docker compose up --build -d gx-api frontend`,
  Caddy is left stopped. Always include caddy: `docker compose up --build -d gx-api frontend caddy`
  Or restart the full stack: `sudo docker compose up -d`

- **Manual `docker run` loses the `frontend` DNS alias — Caddy returns 502** — `docker compose up`
  sets both the container name (`gx-frontend`) AND the service DNS alias (`frontend`) inside the
  compose network. A bare `docker run --name gx-frontend` only sets the container name.
  Caddy's Caddyfile does `reverse_proxy frontend:3000` — it resolves `frontend` by DNS, NOT by
  container name. Result: Caddy returns 502. Symptom: E2E regressions — previously passing tests
  now all fail with `locator('#login-email') timeout`.
  **Fix — always add `--network-alias frontend`:**
  ```bash
  sudo docker run -d \
    --name gx-frontend \
    --network gx-network \
    --network-alias frontend \   # REQUIRED — Caddy uses this DNS name
    -p 3000:3000 \
    gx-frontend-local2
  ```
  **Verify:** `sudo docker exec gx-caddy wget -q -O- http://frontend:3000/ 2>/dev/null | head -2`
  Should return `<!doctype html>`. If it times out, the alias is missing.
  **Recovery without recreating:**
  ```bash
  sudo docker network disconnect gx-network gx-frontend
  sudo docker network connect --alias frontend gx-network gx-frontend
  ```

- **`read_file` → `write_file` round-trip corrupts spec files** — `read_file` returns
  content with line-number prefixes (`"     6|const ..."`). If you pass that directly to
  `write_file`, the prefixes are written verbatim, making the TS file unparseable.
  **Fix:** Never use `read_file` content as input to `write_file`. To patch a spec file,
  use the `patch` tool (targeted replace) or write fresh content from scratch.

- **`/auth/me` returns empty strings for email/name** — GX-GeoShare's JWT tokens only
  embed `sub` (user id) and `org_id` claims — no email/name. The `/me` endpoint reads
  from JWT claims, not the DB. Result: user profile fields are blank in the UI.
  Fix: add `email` + `name` params to `create_access_token()` in `security.py`, pass
  `user.email`/`user.name` from `auth_service.py`, AND add a DB fallback in the `/me`
  handler for old tokens without email/name claims.

- **Playwright project card navigation — use API lookup not DOM traversal** — when cards
  use React Router `<Link>` (rendered as `<a>`), `getByRole('button', {name: 'Open'})`
  always fails. `getByRole('link', {name: 'Open'})` may work, but the most robust pattern
  for "navigate to project X" is fetching the API and using `page.goto('/projects/${id}')`:
  ```typescript
  const token = await page.evaluate(() => {
    for (const k of Object.keys(localStorage)) {
      try { const v = JSON.parse(localStorage.getItem(k)!); if (v?.state?.accessToken) return v.state.accessToken; } catch {}
    }
    return '';
  });
  const resp = await page.evaluate(async (tok) => {
    const r = await fetch('/api/v1/projects', { headers: tok ? { Authorization: `Bearer ${tok}` } : {} });
    return r.ok ? r.json() : { projects: [] };
  }, token);
  const proj = resp.projects?.find((p: any) => p.name === 'Target Project');
  if (proj?.id) await page.goto(`/projects/${proj.id}`);
  ```

- **Playwright duplicate project name → 409 → `waitForURL` timeout** — always check if
  the project already exists before trying to create it. Use the API lookup above to find
  and navigate to the existing project if it's already there. This makes Test 3 idempotent.

## Crew Script Structure for GX-GeoShare Sprints

Each sprint crew follows: PM (spec) → Dev (2-3 Claude Code calls) → QA (integrity) → Reviewer (verdict).

```
CALL 1: Claude Code — implementation (backend + frontend changes)
CALL 2: Claude Code — docker rebuild + alembic migrate (if schema changes)
CALL 3: bash check_integrity.sh → tee integrity-sprintN.txt
```

Reviewer uses ONE Claude Code call: reads integrity log first, then checks 5-6 file-level
criteria, writes VERDICT to review-notes-sprintN.md.

Baselines as of Sprint 20: Pyrefly ≤ 24, Biome ≤ 22.
NOTE: check_integrity.sh has its own hardcoded thresholds — verify with
`cat scripts/check_integrity.sh | grep "gt [0-9]"` before each sprint.

## E2E Setup Checklist (run before `npx playwright test`)

1. `sudo docker ps | grep -E "caddy|frontend|gx-api"` — all three must be running
2. `curl -s -o /dev/null -w "%{http_code}" http://localhost:80/auth/login -X POST -H "Content-Type: application/json" -d "{}"` — must return `422` (API reached, not HTML)
3. `sudo docker exec gx-caddy wget -q -O- http://frontend:3000/ 2>/dev/null | head -1` — must return `<!doctype html>`
4. `grep "baseURL" playwright.config.ts` — must be `http://localhost:80`
5. `sudo docker exec gx-frontend grep -c "localhost" /app/dist/assets/index-*.js` — should be > 0 (VITE_API_URL=http://localhost baked in)
6. Verify test user exists and password works: `curl -s -X POST http://localhost:80/auth/login -H "Content-Type: application/json" -d '{"email":"TESTEMAIL","password":"TESTPASS"}' | python3 -c "import sys,json; print('OK' if 'access_token' in json.load(sys.stdin) else 'FAIL')"`
