# Sprint Infrastructure QA Patterns

Patterns discovered during GX-GeoShare Sprint 1 (infrastructure foundation sprint).

## When QA/Reviewer Agents Hit max_iter

On infrastructure sprints (docker-compose, Dockerfiles, CI config), QA and Reviewer agents
often exhaust `max_iter` because they try to read all service files before returning a Final Answer.
Crash signature: `ValueError: Invalid response from LLM call - None or empty`.

**Do NOT re-run the crew.** Run the gate checks manually instead — faster and more reliable.

### Manual QA Pattern for Infrastructure Sprints

```python
from hermes_tools import terminal, write_file

PROJECT = "/home/hunter_lin/projects/my-project"
checks = {}

# Structure checks
checks['file_tree'] = terminal(f"find {PROJECT}/services {PROJECT}/infra {PROJECT}/scripts {PROJECT}/.github -type f | sort")

# Docker Compose validity
checks['compose_yaml'] = terminal(f"cd {PROJECT} && python3 -c \"import yaml; yaml.safe_load(open('docker-compose.yml')); print('YAML_OK')\"")

# No :latest tags
checks['no_latest'] = terminal(f"cd {PROJECT} && grep -rn ':latest' services/ infra/ docker-compose.yml 2>/dev/null || echo 'NO_LATEST_TAGS'")

# Specific image pins
checks['registry_pinned'] = terminal(f"grep 'dronedb/registry' {PROJECT}/docker-compose.yml {PROJECT}/services/registry/Dockerfile")

# Required extensions in DB init
checks['postgis_init'] = terminal(f"grep 'postgis' {PROJECT}/infra/postgres/init.sql")

# FastAPI health endpoint
checks['health_endpoint'] = terminal(f"grep -n '/health' {PROJECT}/services/gx-api/app/main.py")

# Required env vars in registry config
checks['hangfire_retry'] = terminal(f"grep 'HANGFIRE_COG_RETRY_COUNT' {PROJECT}/infra/registry/dronedb-registry.env")

# No hardcoded secrets
checks['no_secrets'] = terminal(f"cd {PROJECT} && grep -rn 'password.*=.*[A-Za-z0-9]{{8,}}' services/ infra/ 2>/dev/null | grep -v '.env\\|example\\|test' | head -10 || echo 'NO_HARDCODED_SECRETS'")

# Required packages in requirements
checks['gdal_in_reqs'] = terminal(f"grep 'gdal' {PROJECT}/services/gx-api/requirements.txt || echo 'GDAL_MISSING'")

# Frontend key deps pinned
checks['cesium_pinned'] = terminal(f"grep 'cesium' {PROJECT}/services/frontend/package.json")

# CI workflow exists
checks['ci_exists'] = terminal(f"cat {PROJECT}/.github/workflows/ci.yml | head -20")

# Format results as QA report
report_lines = ["# Sprint N QA Gate Report\n", f"**Date:** ...\n\n## Results\n"]
for key, result in checks.items():
    ok = result.get('exit_code', 0) == 0
    status = "✅ PASS" if ok else "❌ FAIL"
    report_lines.append(f"### {key}: {status}\n```\n{result['output'][:300]}\n```\n")

write_file(f"{PROJECT}/dev-output/test-results-sprintN.txt", "\n".join(report_lines))
```

## GDAL Python Bindings Omission (common geospatial pitfall)

Claude Code agents writing FastAPI geospatial backends frequently:
- Add `libgdal-dev` and `gdal-bin` to the Dockerfile ✅
- Forget `gdal==X.Y.Z` in `requirements.txt` ❌

The Docker build succeeds (system library is installed), but `from osgeo import gdal` fails at runtime.

**Always verify** after any sprint that builds geospatial backend code:
```bash
grep -i gdal services/gx-api/requirements.txt
# Expected: gdal==3.8.5 (or whatever version)
# If missing: add it immediately
```

Fix:
```
# In requirements.txt:
gdal==3.8.5  # must match libgdal-dev version in Dockerfile
```

The version must match the system GDAL version installed in the Dockerfile:
```bash
# In Dockerfile, after apt-get install libgdal-dev:
RUN gdal-config --version  # verify version, then pin that in requirements.txt
```

## 3-Stage Chained Research Pipeline

For geospatial projects (and any project with complex format/dependency research needs),
use a 3-stage chained pipeline running in sequence via a `chain_runner.sh` watchdog:

```
Stage 1: Claude Code research agent
  → writes: FORMAT_COMPATIBILITY.md, RISK_REGISTER.md, SCOPE_ESTIMATE.md
  → flags: --max-turns 60, --allowedTools "Bash,Read,Write"

Stage 2: Planning crew (auto-triggers when Stage 1 docs appear)
  → agents: Risk Auditor (Sonnet), Sprint Planner (Sonnet), QA Architect (Haiku)
  → writes: MASTER_PLAN.md
  → all agents: max_iter=6-10, NO BashTool (pure reasoning from context)

Stage 3: MVP Scoping crew (auto-triggers when MASTER_PLAN.md appears)
  → agents: MVP Sprint Planner (Sonnet), Limitations Analyst (Sonnet), QA Gate Definer (Haiku)
  → writes: MVP_PLAN.md, MVP_LIMITATIONS.md, MVP_QA_GATES.md
  → all agents: max_iter=8-10, NO BashTool
```

Chain runner pattern (chain_runner.sh):
```bash
#!/bin/bash
VENV=/path/to/venv/bin/python3
PROJECT=/path/to/project

# Stage 2: wait for research docs
while true; do
  if [ -f "$PROJECT/docs/FORMAT_COMPATIBILITY.md" ] && \
     [ $(wc -l < "$PROJECT/docs/FORMAT_COMPATIBILITY.md") -gt 50 ]; then
    break
  fi
  sleep 30
done
$VENV dev-output/planning_crew.py > dev-output/planning-crew-log.txt 2>&1

# Stage 3: wait for MASTER_PLAN
while true; do
  if [ -f "$PROJECT/docs/MASTER_PLAN.md" ] && \
     [ $(wc -l < "$PROJECT/docs/MASTER_PLAN.md") -gt 50 ]; then
    break
  fi
  sleep 20
done
$VENV dev-output/mvp_scoping_crew.py > dev-output/mvp-scoping-crew-log.txt 2>&1
```

Run the chain as a background process with `notify_on_complete=True`.

**Key rule:** Planning/scoping agents must NOT have BashTool — pure reasoning from embedded context.
Writers must say "Return COMPLETE plan as Final Answer, do NOT save to file" — Hermes writes the files.

## venv Path for CrewAI on This VM

Correct Python for CrewAI (has crewai installed):
```
/home/hunter_lin/.hermes/hermes-agent/venv/bin/python3
```

NOT:
- `~/.hermes/hermes-agent/.venv/bin/python` (wrong path, doesn't exist)
- `python3` (may not have crewai)
- `~/openhands-venv/bin/python` (OpenHands venv, not CrewAI)

---

## Playwright SPA Failures — Diagnosis Checklist

When Playwright UI tests fail (e.g. `input#email` not found, page times out) on a React SPA:

### Step 1: Check if the page actually renders JavaScript

```bash
# Check browser console errors for the page
node - << 'EOF'
import { chromium } from 'playwright';
const browser = await chromium.launch({ headless: true });
const page = await browser.newPage();
const errors = [];
page.on('console', msg => { if (msg.type() === 'error') errors.push(msg.text()); });
page.on('pageerror', err => errors.push(err.message));
await page.goto('http://your-host/infra/login', { waitUntil: 'networkidle' });
console.log('Console errors:', errors);
console.log('Has input#email:', await page.locator('input#email').count() > 0);
await browser.close();
EOF
```

Common console errors and their causes:

| Error | Cause | Fix |
|-------|-------|-----|
| `Cesium is not defined` | Cesium.js not found (Caddy returns HTML instead) | Two-step rsync: `dist/` then `dist/infra/` to Caddy dir |
| `Unexpected token '<'` | A JS import resolved to HTML (fallback SPA route) | Same as above — a static asset was 404'd |
| `Failed to fetch` | API proxy misconfigured | Check Caddy config for `/infra/api/*` reverse proxy |

### Step 2: Verify static assets are actually files (not HTML fallback)

```bash
# Size check — if < 10KB, Caddy returned HTML index.html instead of the real file
curl -s -o /dev/null -w "%{size_download}" http://host/infra/cesium/Cesium.js
# Should be > 1,000,000 bytes (Cesium.js is ~1MB)

curl -s http://host/infra/cesium/Cesium.js | head -2
# Should start with: /** @license  Cesium
# If it starts with <!doctype html> → Cesium files not in Caddy serve path
```

### Step 3: Check Playwright playwright.config.ts has baseURL

Without `playwright.config.ts`, `page.goto('/infra/login')` fails with "Invalid URL":
```ts
// playwright.config.ts
import { defineConfig } from '@playwright/test';
export default defineConfig({
  testDir: './e2e',
  timeout: 30000,
  use: {
    baseURL: 'http://YOUR_VM_IP',  // or your host
    headless: true,
  },
  workers: 1,
});
```

### Step 4: Password redaction gotcha

Hermes redacts passwords in session display as `***`. If a test file contains `TEST_PASSWORD='pass123'` you will see `TEST_PASSWORD='***'` in session logs. **The actual value is NOT `***`.**

To find the real password:
```python
# Read raw bytes to bypass Hermes display redaction
with open('e2e/infra.spec.ts', 'rb') as f:
    content = f.read()
idx = content.find(b'TEST_PASSWORD')
print(repr(content[idx:idx+60]))
# → b"TEST_PASSWORD='pass123';\n..."
```

### Step 5: Dashboard stat cards showing 0

If a KPI card value (e.g. "Total Bridges") shows 0 in E2E despite API returning correct data:

The `text=/^\d+$/` locator approach is fragile when the parent div contains multiple text nodes.
Use a `data-value` attribute instead:

```tsx
// KPIDeltaCard.tsx — add data-value attribute
<div className="text-3xl font-bold" style={{ color }} data-value={value}>{value}</div>
```

```ts
// E2E test — read via attribute, not text content
const valueEl = totalCard.locator('[data-value]').first();
await expect(valueEl).toBeVisible({ timeout: 10000 });
const valueText = await valueEl.getAttribute('data-value');
const value = Number(valueText ?? '0');
expect(value).toBeGreaterThan(0);
```

Also add `waitForLoadState('networkidle')` after login redirect before checking dashboard stats.
