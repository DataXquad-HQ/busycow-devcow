---
name: dify-self-hosted
description: Deploy and operate Dify self-hosted (Docker Compose) behind a Caddy reverse proxy — first-run setup, browser accessibility, CORS, DB migration, and JS bundle URL fixes.
tags: [dify, docker, caddy, reverse-proxy, llm, self-hosted]
---

# Dify Self-Hosted Deployment

## When to load this skill
- Setting up Dify via Docker Compose on a GCP/cloud VM
- Dify UI shows spinning loader / blank page / "refused to connect"
- Need to configure Caddy routing for Dify + Baserow together
- Post-deploy first-run setup (DB migration, admin account, LLM provider)

---

## Stack layout (台水 AI reference)

```
~/projects/twwater-ai/
├── docker-compose.yml
├── Caddyfile
└── .env
```

| Container | Image | Internal port |
|---|---|---|
| dify-api | langgenius/dify-api:0.10.2 | 5001 |
| dify-web | langgenius/dify-web:0.10.2 | 3000 |
| dify-worker | langgenius/dify-api:0.10.2 | — |
| baserow | baserow/baserow | 80 |
| caddy | caddy:2-alpine | **8088→80** (external) |
| db | postgres:15 | 5432 |
| redis | redis:7 | 6379 |
| qdrant | qdrant/qdrant | 6333 |

Caddy is the **only** external entry point — port 8088 maps to Caddy :80.

---

## Pre-deployment: URL Configuration Checklist (do this BEFORE `docker compose up`)

These 4 env vars are the #1 cause of blank pages and broken admin flows. Set all of them to the **public-facing URL** that browsers will actually use — NOT loopback, NOT service names:

```yaml
# docker-compose.yml → dify-api environment
CONSOLE_API_URL: http://YOUR_VM_IP:8088        # ← public IP:port, through Caddy
CONSOLE_WEB_URL: http://YOUR_VM_IP:8088        # ← same
SERVICE_API_URL: http://YOUR_VM_IP:8088        # ← same
APP_WEB_URL: http://YOUR_VM_IP:8088            # ← same

# docker-compose.yml → dify-web environment
NEXT_PUBLIC_API_PREFIX: http://YOUR_VM_IP:8088/console/api
NEXT_PUBLIC_PUBLIC_API_PREFIX: http://YOUR_VM_IP:8088/api
```

**Why 127.0.0.1 is fatal:** `dify-api` embeds `CONSOLE_API_URL` and `CONSOLE_WEB_URL` in every post-install redirect, login link, file download token, and published app URL it generates. If these point to `127.0.0.1`, every one of those links sends the browser to Kevin's own laptop → `ERR_CONNECTION_REFUSED`. The install wizard appears to fail even though the DB write succeeded — Kevin retries, gets "setup already complete", and is stuck in a loop.

**Note on dify-web port:** `dify-web` is mapped to host port `3001:3000` (not `3000:3000`) to avoid conflict with gx-frontend. Do NOT use `127.0.0.1:3000` anywhere — even the port is wrong.

---

## Step 1 — Caddyfile: always use `http://` prefix

```caddyfile
# WRONG — Caddy will 308-redirect everything to https (which breaks)
dify.localhost { ... }

# CORRECT
http://dify.localhost { ... }
http://baserow.localhost { ... }
```

Also: `handle` blocks must be multi-line; inline `handle /path { directive }` causes parse error.

---

## Step 2 — DB migration (MUST do before first browser visit)

The official Dify image does NOT auto-migrate on startup. Run manually after first `docker compose up`:

```bash
cd ~/projects/twwater-ai
sudo docker compose exec dify-api flask db upgrade
```

Without this, every API call returns `500 — relation "dify_setups" does not exist`.

---

## Step 3 — CORS headers (required for bare-IP access)

Dify API defaults to blocking cross-origin requests unless `CONSOLE_CORS_ALLOW_ORIGINS` is set. Add to `dify-api` environment in `docker-compose.yml`:

```yaml
CONSOLE_CORS_ALLOW_ORIGINS: "*"
WEB_API_CORS_ALLOW_ORIGINS: "*"
```

Then recreate the container (restart alone is not enough):
```bash
sudo docker compose rm -sf dify-api
sudo docker compose create dify-api
sudo docker compose start dify-api
```

---

## Step 4 — ⚠️ CRITICAL: dify-web image hardcodes CONSOLE_API_URL at container start

**Root cause (validated 2026-05-19):** The official `langgenius/dify-web` image sets default env vars inside the image itself (`CONSOLE_API_URL=http://127.0.0.1:5001`). The `entrypoint.sh` runs:
```sh
export NEXT_PUBLIC_API_PREFIX=${CONSOLE_API_URL}/console/api
export NEXT_PUBLIC_PUBLIC_API_PREFIX=${APP_API_URL}/api
pm2 start ./pm2.json --no-daemon
```
pm2 forks child processes **before** Docker's compose env vars are fully inherited, so `CONSOLE_API_URL` stays as `127.0.0.1:5001` in every pm2 process environment, regardless of what `docker-compose.yml` sets.

**Proof:** `sudo docker exec <dify-web> pm2 env 0 | grep CONSOLE_API_URL` returns `http://127.0.0.1:5001` even when docker-compose.yml has `CONSOLE_API_URL: http://YOUR_VM_IP:8088`.

**The fix — entrypoint override in docker-compose.yml (REQUIRED):**
```yaml
dify-web:
  image: langgenius/dify-web:0.10.2
  environment:
    CONSOLE_API_URL: http://YOUR_VM_IP:8088
    APP_API_URL: http://YOUR_VM_IP:8088
    DEPLOY_ENV: PRODUCTION
    EDITION: SELF_HOSTED
  # Must override entrypoint — compose env vars alone are insufficient
  # The image has no /bin/bash; use /bin/sh
  entrypoint: >
    /bin/sh -c "
      export CONSOLE_API_URL=http://YOUR_VM_IP:8088 &&
      export APP_API_URL=http://YOUR_VM_IP:8088 &&
      sh /app/web/entrypoint.sh
    "
```

**Verify it worked:**
```bash
sudo docker exec twwater-ai-dify-web-1 pm2 env 0 | grep -E "CONSOLE_API_URL|NEXT_PUBLIC_API"
# Should show: CONSOLE_API_URL: http://YOUR_VM_IP:8088
# NOT: CONSOLE_API_URL: http://127.0.0.1:5001
```

**Important:** `restart` is not enough — you must `rm -f` + `up` to apply a new `entrypoint:`. Also: the image uses `/bin/sh` not `/bin/bash` — using `bash` in the entrypoint causes `OCI runtime create failed: exec: "/bin/bash": no such file or directory`.

---

## Step 4b — Fix hardcoded `localhost:5001` in JS bundle

**Root cause**: The official `langgenius/dify-web` image has `http://localhost:5001/console/api` hardcoded in the compiled JS bundle. `NEXT_PUBLIC_*` env vars only override at build time for this image — the bundle URL always wins at runtime.

> ⚠️ **CRITICAL**: There are MULTIPLE bundle files that contain the hardcoded URL. Patching only one will not fix the problem. Always use `grep -rl` to find ALL files.

**Fix A (preferred) — SSH Tunnel**: Bypass the hardcoded URL entirely by tunneling so the browser's `localhost:5001` resolves to the VM's actual service. No bundle patching needed.

```bash
# Expose dify-web and dify-api ports from VM host first (docker-compose.yml):
# dify-web ports: ["3001:3000"]   ← 3001 to avoid conflict with other stacks
# dify-api ports: ["5001:5001"]

# Then on the USER'S LOCAL MACHINE:
ssh -L 3001:localhost:3001 -L 5001:localhost:5001 -N hunter_lin@YOUR_VM_IP

# Browser: http://localhost:3001/install
# The JS's hardcoded localhost:5001 calls work automatically through the tunnel.
```

> ⚠️ Port 3000 may be occupied by other stacks (e.g. gx-frontend). Use 3001 for dify-web.

**Fix B (GCP preferred) — expose dify-api port 5001 directly + env vars**

This is the cleanest fix for cloud VMs. Sidesteps bundle patching entirely.

1. Expose dify-api in `docker-compose.yml`:
```yaml
dify-api:
  ports:
    - "5001:5001"
```

2. Set `NEXT_PUBLIC_*` to point directly at port 5001 (NOT via Caddy):
```yaml
dify-web:
  environment:
    NEXT_PUBLIC_API_PREFIX: http://YOUR_VM_IP:5001/console/api
    NEXT_PUBLIC_PUBLIC_API_PREFIX: http://YOUR_VM_IP:5001/api
```

3. Add to `.env`:
```
CONSOLE_API_URL=http://YOUR_VM_IP:5001
SERVICE_API_URL=http://YOUR_VM_IP:5001
APP_API_URL=http://YOUR_VM_IP:5001
```

4. Open GCP firewall port **5001** (TCP, Ingress, `0.0.0.0/0`)

5. Recreate dify-web and dify-api:
```bash
sudo docker compose rm -sf dify-web dify-api
sudo docker compose create dify-web dify-api
sudo docker compose start dify-api dify-web
```

Why this works: `NEXT_PUBLIC_*` env vars are read at **server-side render time** by Next.js 14 when set as runtime env (not just build-time), so the browser receives the correct URL in the page's `<script>` initialisation block — no bundle patching needed.

**Fix C (in-place bundle patch)** — last resort if SSH tunnel and Fix B are not viable:

```bash
# 1. Find ALL bundle files with the hardcoded URL (don't assume filenames)
sudo docker exec twwater-ai-dify-web-1 \
  grep -rl "localhost:5001" /app/web/.next/static/chunks/

# 2. Patch each file found (example for two known files in Dify 0.10.2):
for f in \
  "/app/web/.next/static/chunks/9409-18f7dacad3a909de.js" \
  "/app/web/.next/static/chunks/app/layout-aac7916c401ef48b.js"; do
  sudo docker exec twwater-ai-dify-web-1 cp "$f" "$f.bak"
  sudo docker exec twwater-ai-dify-web-1 sed -i \
    's|http://localhost:5001/console/api|http://<YOUR_IP>:<PORT>/console/api|g;
     s|http://localhost:5001/api|http://<YOUR_IP>:<PORT>/api|g' "$f"
done

# 3. Verify all patched correctly
sudo docker exec twwater-ai-dify-web-1 \
  grep -rl "localhost:5001" /app/web/.next/static/chunks/
# Should only list .bak files now
```

> ⚠️ These patches are lost if the container is recreated. Re-apply after any `docker compose rm -sf dify-web`.

> ⚠️ Even after patching, browser cache can serve the old JS. Use DevTools → right-click reload → "Empty Cache and Hard Reload". Regular Ctrl+Shift+R is NOT sufficient for Next.js immutable static chunks.

---

## Step 5 — dify-web env var (runtime, not build-time)

Despite the bundle issue above, set these anyway for the server-side render path:

```yaml
# docker-compose.yml → dify-web environment
NEXT_PUBLIC_API_PREFIX: http://<YOUR_IP>:8088/console/api
NEXT_PUBLIC_PUBLIC_API_PREFIX: http://<YOUR_IP>:8088/api
```

Recreate after changing:
```bash
sudo docker compose rm -sf dify-web
sudo docker compose create dify-web
sudo docker compose start dify-web
```

---

## Step 6 — GCP firewall

Open required ports in GCP Console → VPC Network → Firewall:
- Port 8088 (Dify via Caddy): Ingress, TCP, `0.0.0.0/0`
- Port 8089 (Baserow via Caddy): Ingress, TCP, `0.0.0.0/0`

**⚠️ VM service account scope limitation:** The default GCP Compute service account does NOT have `compute` scope. `gcloud compute firewall-rules create ...` from the VM will return:

```
ERROR: (gcloud.compute.firewall-rules.create) Could not fetch resource:
 - Request had insufficient authentication scopes.
```

**You cannot open firewall rules from the VM itself.** Kevin must open them manually from GCP Console, or the project owner must grant `roles/compute.securityAdmin` to the service account. This is a project-level decision, not a fix Hermes can apply.

Verify current scopes:
```bash
curl -s "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/scopes" \
  -H "Metadata-Flavor: Google"
# Shows: logging.write, monitoring.write, devstorage.read_only — NO compute scope
```

---

## Step 7 — User's local `/etc/hosts` (for subdomain routing)

If using subdomain-based routing (`dify.localhost`, `baserow.localhost`):
```bash
# On user's LOCAL machine (Mac/Linux):
echo "YOUR_VM_IP dify.localhost baserow.localhost" | sudo tee -a /etc/hosts
```

Then access via `http://dify.localhost:8088` and `http://baserow.localhost:8088`.

If using bare IP, the Caddy fallback block routes to Dify by default.

---

## Step 7b — Bootstrap admin account via API (no browser required)

If the `/install` page is accessible but the browser UI is broken (or you want to automate), complete setup via curl:

```bash
# 1. Check if setup is needed
curl -s http://localhost:8088/console/api/setup
# {"step": "not_started"} → proceed below
# {"step": "finished"} → skip to login

# 2. Create admin account
curl -s -X POST http://localhost:8088/console/api/setup \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@twwater.ai","name":"Admin","password":"YourPassword123!"}' \
  -w '\nHTTP:%{http_code}'
# → {"result": "success"} HTTP:201

# 3. Login and get token
curl -s -X POST http://localhost:8088/console/api/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@twwater.ai","password":"YourPassword123!"}'
# → {"result":"success","data":{"access_token":"eyJ..."}}
```

The token is short-lived — generate a fresh one per session. Use it for API calls:
```bash
TOKEN=$(curl -s -X POST http://localhost:8088/console/api/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@twwater.ai","password":"Twwater2026!"}' | \
  python3 -c "import sys,json; print(json.load(sys.stdin)['data']['access_token'])")

curl -s "http://localhost:8088/console/api/workspaces/current" \
  -H "Authorization: Bearer $TOKEN"
```

**Configure LLM provider (e.g. Google Gemini) via API:**
```bash
# List providers (52 available in 0.10.2, includes 'google' natively)
curl -s "http://localhost:8088/console/api/workspaces/current/model-providers" \
  -H "Authorization: Bearer $TOKEN" | python3 -c "
import sys,json; d=json.load(sys.stdin)
for p in d.get('data',[]): print(p.get('provider'))"
```

---

## Step 8 — First-run setup (browser path)

After all the above, visit `http://<IP>:8088/install`:
1. Create admin account
2. Settings → Model Providers → configure LLM (see Step 9)
3. Copy API key → add `DIFY_API_KEY=<key>` to `.env`
4. `sudo docker compose restart hermes` (if Hermes depends on it)

---

## Step 9 — LLM Provider configuration (Dify 0.10.2 quirks)

### General principle: configure via API, not UI
When UI provider setup fails (broken validation), always fall back to the API directly.
The `openai_api_compatible` provider (customizable-model type) accepts any OpenAI-compatible
endpoint and is the most reliable path for both Anthropic and Google models in Dify 0.10.2.

### Google Sheets CSV fetched via requests: double-encoding fix
When using `requests.get(google_sheets_export_url)` the CSV may arrive as mojibake (Chinese
characters appear as `å·¥ç¨`). Fix before parsing:
```python
raw = response.content
fixed_text = raw.decode('utf-8').encode('latin-1').decode('utf-8')
```
This is a double-UTF-8 encoding artifact from how Google Sheets serves the export.

### ⚠️ Google / Gemini provider is BROKEN in Dify 0.10.2

Dify 0.10.2's built-in Google provider validates credentials by calling `models/gemini-pro`, which Google deprecated in 2025. Every attempt returns:

```
404 models/gemini-pro is not found for API version v1beta,
or is not supported for generateContent.
```

**This error fires even if your API key is perfectly valid** and your key can access Gemini 2.x/3.x models.

**Workaround: Use OpenAI-Compatible provider pointing at Google's OpenAI-compatible endpoint**

In Dify UI → Settings → Model Providers → **OpenAI-Compatible**:

| Field | Value |
|---|---|
| Model Name | `gemini-2.5-flash` (or any valid model — see below) |
| API Key | your Gemini API key |
| API Base URL | `https://generativelanguage.googleapis.com/v1beta/openai/` |
| Model Type | LLM |
| Context window | `1000000` |

> Note: Some model names like `gemini-3.1-flash-lite` may return 404 via the OpenAI-compatible endpoint even though they appear in the models list. If you get "not found", try `gemini-2.5-flash` or `gemini-2.0-flash` first — these are most stable.

**Query which models your API key supports:**
```bash
curl -s "https://generativelanguage.googleapis.com/v1beta/models?key=<YOUR_KEY>" | \
  python3 -c "
import sys,json
data = json.load(sys.stdin)
for m in data.get('models', []):
    if 'generateContent' in m.get('supportedGenerationMethods', []):
        print(m['name'].replace('models/',''))
"
```

### Configure LLM provider via API (bypasses broken UI validation)

If the UI provider setup fails, use the API directly after logging in:

```bash
TOKEN=$(curl -s -X POST http://localhost:8088/console/api/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@example.com","password":"YourPassword"}' | \
  python3 -c "import sys,json; print(json.load(sys.stdin)['data']['access_token'])")

# List available providers (google, openai, anthropic, etc.)
curl -s "http://localhost:8088/console/api/workspaces/current/model-providers" \
  -H "Authorization: Bearer $TOKEN" | \
  python3 -c "import sys,json; [print(p.get('provider')) for p in json.load(sys.stdin).get('data',[])]"
```

> ~~The `openai_api_compatible` provider name is NOT valid for the API endpoint~~  
> **CORRECTION (2026-05-19):** `openai_api_compatible` IS valid for the API — but the path is `.../model-providers/openai_api_compatible/models` (POST to the **models** sub-path, not the provider). It uses `customizable-model` configure method, meaning credentials are per-model, not per-provider. See the Anthropic workaround above for the exact payload.

### ⚠️ Anthropic built-in provider BROKEN in Dify 0.10.2

Dify 0.10.2's built-in `anthropic` provider validates credentials by calling `claude-3-opus-20240229`, which was deprecated in 2025. Every attempt to add the Anthropic provider returns:

```
400 {"code": "invalid_param", "message": "Error code: 404 - {'type': 'error', 'error': {'type': 'not_found_error', 'message': 'model: claude-3-opus-20240229'}}"}
```

**This fires even if your API key is perfectly valid.** Fix: use `openai_api_compatible` provider pointing at Anthropic's endpoint.

Required credentials fields (all must be strings):

```python
requests.post(
    "http://localhost:8088/console/api/workspaces/current/model-providers/openai_api_compatible/models",
    headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"},
    json={
        "model": "claude-sonnet-4-5",
        "model_type": "llm",
        "credentials": {
            "api_key": ANTHROPIC_API_KEY,
            "endpoint_url": "https://api.anthropic.com/v1",
            "mode": "chat",
            "context_size": "200000",          # MUST be string, not int
            "max_tokens_to_sample": "8192",     # MUST be string
            "stream_mode_delimiter": "\\n\\n",  # REQUIRED (from provider YAML)
            "function_calling_type": "function_call",
        },
        "load_balancing": {"enabled": False, "configs": []}
    }
)
# → 200 {"result": "success"}
```

**Field discovery:** `sudo docker compose exec dify-api cat /app/api/core/model_runtime/model_providers/openai_api_compatible/openai_api_compatible.yaml` — check every `variable:` with `required: true`.

---

## ⚠️ Caddyfile host binding vs. Docker port mapping — critical distinction

**The single most confusing failure mode:** writing `http://YOUR_VM_IP:8088 { ... }` in the Caddyfile tells Caddy to bind **port 8088 inside the container**. But Docker maps `host:8088 → container:80`. Nothing listens on container port 8088, so every request gets connection refused even though `docker compose ps` shows the container "Up".

```caddyfile
# WRONG — Caddy tries to bind :8088 inside container; nothing maps to it
http://YOUR_VM_IP:8088 {
    reverse_proxy dify-web:3000
}

# CORRECT — Caddy binds :80 inside container; Docker maps host:8088 → container:80
:80 {
    reverse_proxy dify-web:3000
}
```

**Symptom:** `curl http://localhost:8088/` from the VM returns `curl: (56) Recv failure: Connection reset by peer` or `(7) Failed to connect`. `docker compose ps` shows caddy `Up`. `docker compose logs caddy` says `"serving initial configuration"` with no errors — Caddy is happy but on the wrong port.

**Diagnostic:** Check what port Caddy is actually listening on inside the container:
```bash
sudo docker exec twwater-ai-caddy-1 ss -tlnp 2>/dev/null | grep LISTEN
# Should show :80, not :8088
```

---

## Baserow: requires its own Caddy route — no bare-IP fallback inherited from Dify

Baserow's Caddy block only matches requests with `Host: baserow.localhost`. There is **no path-based fallback** for Baserow under the bare-IP block. If the user accesses via bare IP (`YOUR_VM_IP:8088`), Baserow is 100% unreachable — the request falls through to the Dify fallback, not Baserow.

**Fix options:**
- Option A (recommended): Change `BASEROW_DOMAIN` to the bare IP in `.env` and use a separate port (`8089:80`) for Baserow, giving it its own Caddy block on that port
- Option B: Use distinct path prefixes — but Baserow's internal links don't respect path prefixes without extra config
- Option C: Use real DNS subdomains if the project has a domain

**Template — split-port Caddyfile (Option A, validated working):**
```caddyfile
# Caddy binds :80 inside container (mapped to host:8088 by Docker)
# Caddy binds :8089 inside container (mapped to host:8089 by Docker)
# NOTE: Use :80 / :8089 NOT http://IP:8088 / http://IP:8089 — see binding warning above

# Dify on host:8088 (container :80)
:80 {
    handle /console/api/* { reverse_proxy dify-api:5001 }
    handle /api/*          { reverse_proxy dify-api:5001 }
    handle /v1/*           { reverse_proxy dify-api:5001 }
    handle /files/*        { reverse_proxy dify-api:5001 }
    handle                 { reverse_proxy dify-web:3000 }
}

# Baserow on host:8089 (container :8089)
# MUST forward correct Host header — Baserow's internal Caddy only responds to its own BASEROW_PUBLIC_URL host
:8089 {
    reverse_proxy baserow:80 {
        header_up Host "YOUR_VM_IP:8089"
    }
}
```

**Why the Host header is required for Baserow:** Baserow bundles its own internal Caddy instance. When `BASEROW_PUBLIC_URL=http://YOUR_VM_IP:8089` is set, Baserow's internal Caddy only responds to `Host: YOUR_VM_IP:8089`. When our outer Caddy proxies to `baserow:80`, it sends `Host: baserow` by default — no match, Baserow returns 404. Without `header_up`, `curl -H 'Host: YOUR_VM_IP:8089' http://localhost:8089/` returns 302 (correct), but `curl http://localhost:8089/` returns 404.

Also in `docker-compose.yml`, expose Caddy on both ports:
```yaml
caddy:
  ports:
    - "8088:80"    # Dify  (Caddy listens on :80 internally)
    - "8089:8089"  # Baserow (Caddy listens on :8089 internally)
    - "8543:443"
```

And set Baserow's public URL to match:
```yaml
baserow:
  environment:
    BASEROW_PUBLIC_URL: http://YOUR_VM_IP:8089
```

---

## VM-local `curl` tests are false positives — do not use to verify external access

`/etc/hosts` on the VM maps `dify.localhost` and `baserow.localhost` to `127.0.0.1`. So all `curl http://dify.localhost:8088/` tests from the VM succeed even when external browsers cannot reach the service. Always test external access by:
1. Using `curl` with `Host: YOUR_VM_IP:8088` (bare IP, no hostname override)
2. Actually opening the URL in a browser on an external machine
3. Checking Caddy logs for the external IP (not 127.0.0.1) to confirm the request arrived

---

## Headless screenshot verification (Playwright on GCP VM)

To capture a screenshot of the Dify UI from the VM (useful when browser access is uncertain):

```bash
pip3 install playwright
python3 -m playwright install chromium --with-deps
Xvfb :99 -screen 0 1440x900x24 &  # start virtual display
```

```python
import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True,
            args=["--no-sandbox","--disable-dev-shm-usage","--disable-gpu"])
        page = await browser.new_page(viewport={"width":1440,"height":900})
        # Diagnose: capture failed requests to see what URL the JS is calling
        failed = []
        page.on("requestfailed", lambda r: failed.append(f"{r.url} → {r.failure}"))
        await page.goto("http://localhost:8088/signin", timeout=30000)
        await page.wait_for_load_state("networkidle", timeout=20000)
        await page.wait_for_timeout(8000)  # Next.js hydration needs extra time
        await page.screenshot(path="/tmp/signin.png", full_page=True)
        print("Failed requests:", failed)  # This reveals the actual API URL being called
        await browser.close()

asyncio.run(main())
```

Run with: `DISPLAY=:99 python3 screenshot.py`

**Key diagnostic:** `failed[0]` contains the actual URL the browser JS is trying to reach (e.g. `http://127.0.0.1:5001/console/api/system-features`). This immediately identifies the root cause without needing DevTools.

**Login automation (once form is working):**
```python
# Dify sign-in form uses get_by_role("button", name="Sign in"), not button[type="submit"]
# button[type="submit"] selector FAILS — Dify's submit button has no type attribute
await page.fill('input[placeholder*="mail" i]', email)
await page.fill('input[type="password"]', password)
await page.get_by_role("button", name="Sign in").click()
await page.wait_for_url("**/apps", timeout=15000)  # confirm redirect to apps dashboard
```

**Diagnosing login form missing (showing "Authentication method not configured"):**
If the Dify signin page shows "Authentication method not configured" instead of the email/password form, this is a JS hydration failure — the frontend can't reach the API to query `system-features`. The actual fix is always the `CONSOLE_API_URL` / `NEXT_PUBLIC_API_PREFIX` issue (Fix B or entrypoint override) — NOT an actual config problem with `ENABLE_EMAIL_PASSWORD_LOGIN`. That env var defaults `true` and changing it has no effect. Check `page.on("requestfailed", ...)` in Playwright to see which API URL the JS is trying to reach.

---

## CrewAI Investigation Pattern for Deployment Debugging

When the admin page is inaccessible and root cause is unclear, use a 3-agent investigation crew rather than ad-hoc debugging. Collect evidence first, then run the crew.

**Evidence to collect before launching crew:**
```bash
sudo docker compose ps                                          # container status + ports
sudo docker compose logs caddy 2>&1 | tail -40                # Caddy errors + access log
sudo docker exec <dify-api> env | grep -E 'CONSOLE|APP_WEB|API_URL|API_PREFIX'
sudo docker exec <dify-web> env | grep -E 'NEXT_PUBLIC'
curl -sv http://YOUR_VM_IP:8088/install 2>&1 | head -20     # from VM, bare IP
```

**3-agent crew pattern:**
1. **Network Investigator** — reads evidence, analyses Caddyfile + port mappings + access logs
2. **App Config Investigator** — reads evidence + network findings, analyses env vars + URL mismatches
3. **Root Cause Analyst** — synthesises both, writes structured report with RC list + solution options

Pass all evidence as a Python string constant (not via tool shell calls) so the crew can run without subprocess tools hitting timeouts. See `crew_investigate.py` in the twwater-ai project for the validated implementation.

**Report structure (validated):**
- Executive summary (one sentence root cause)
- Symptom table (what user sees → underlying cause)
- Root causes numbered, ranked Critical/High/Medium, each with causal chain
- What is working ✅
- Solution options (2-3 per root cause, pros/cons, effort estimate)
- Recommended fix order

---

## ⚠️ Escalation rule (hard-learned)

**The correct diagnostic order is:**
1. Open browser DevTools → Network tab → find the failing request URL
2. That URL tells you exactly what the JS thinks the API host is
3. Choose the fix tier: Fix B (expose 5001) → Fix A (SSH tunnel) → Fix C (bundle patch)
4. Do NOT attempt Fix C (bundle patching) without exhausting Fix B first

**Direction check** — before the 3rd attempt at the same symptom, step back and ask: "Is the approach fundamentally wrong?" This session burned many iterations on bundle patching before discovering the cleaner Fix B (expose port 5001 + env vars). The user explicitly said the direction kept being wrong. Avoid this by reading the DevTools Network tab FIRST, proposing the fix tier explicitly, and pivoting fast if a fix doesn't work after one attempt.

**Validated working solution for GCP (2026-05-19):** Fix B is confirmed working. The sequence that actually got the `/install` page loading:
1. Expose `dify-api` port 5001 in `docker-compose.yml`
2. Open GCP firewall port 5001
3. Set `NEXT_PUBLIC_API_PREFIX=http://<IP>:5001/console/api` and `NEXT_PUBLIC_PUBLIC_API_PREFIX=http://<IP>:5001/api` in dify-web environment
4. Add `CONSOLE_API_URL`, `SERVICE_API_URL`, `APP_API_URL` all pointing to `http://<IP>:5001` in `.env`
5. Run `flask db upgrade` inside dify-api container
6. Recreate dify-web and dify-api containers (`rm -sf` + `create` + `start`)

Do NOT skip step 5 (DB migration) — without it every API call returns 500.

**User preference**: Kevin gets frustrated when the agent iterates on a dead-end path without explicitly acknowledging it and proposing an architectural pivot. When stuck, say so directly and offer a cleaner alternative, don't keep patching the same broken thing.

---

## Pitfalls summary

| Symptom | Cause | Fix |
|---|---|---|
| 308 redirect loop | Caddyfile missing `http://` prefix | Add `http://` to all site blocks |
| Blank white page (Caddy reachable) | No matching site block for bare IP Host header | Add bare-IP block or fix `DIFY_DOMAIN` |
| Blank white page (JS chunks aborting) | `CONSOLE_API_URL` → `127.0.0.1`, Next.js SSR fails mid-stream | Set all 4 URL vars to public IP (pre-deployment checklist above) |
| Install wizard submits → `ERR_CONNECTION_REFUSED` | Post-install redirect uses `CONSOLE_WEB_URL=127.0.0.1` | Set `CONSOLE_WEB_URL` to public URL |
| "Setup already complete" but can't login | Install succeeded in DB but redirect went to `127.0.0.1` | Fix URL vars + `sudo docker compose exec dify-api flask db upgrade` |
| Baserow shows Dify page | No Baserow Caddy route for bare IP | Use separate port (`:8089`) for Baserow |
| Baserow 100% unreachable externally | Only `http://baserow.localhost` block, no IP fallback | Add IP-based Baserow block or separate port |
| Spinner forever (Network tab shows `GET http://127.0.0.1:5001`) | Hardcoded URL in **multiple** JS bundle files | **Preferred: expose port 5001 + set `NEXT_PUBLIC_*` to IP:5001 (Fix B).** Bundle patching is last resort. |
| Spinner forever (CORS) | Missing `CONSOLE_CORS_ALLOW_ORIGINS` | Add env var + recreate dify-api (Step 3) |
| 500 on all API calls | DB tables not created | Run `flask db upgrade` (Step 2) |
| Caddyfile parse error at line N | Inline `handle /path { directive }` syntax | Expand to multi-line block |
| Caddy crash-loops 3+ times | Syntax error in a block Claude Code added | Check exact error line in `docker compose logs caddy`, fix Caddyfile |
| Chrome HSTS loop | Browser cached https redirect | `chrome://net-internals/#hsts` → delete domain, or use Firefox |
| Patched bundle still not loading | Next.js static chunks are immutable-cached | DevTools right-click → "Empty Cache and Hard Reload" (not Ctrl+Shift+R) |
| env var changes not taking effect | `docker compose restart` doesn't recreate | Use `rm -sf` + `create` + `start` |
| Port conflict on dify-web:3000 | gx-frontend occupies port 3000 | Map to `3001:3000` |
| Caddy shows "serving" but all requests get connection reset | `http://IP:8088 { }` in Caddyfile tells Caddy to bind :8088 inside container; Docker maps host:8088→container:80 so nothing is listening on :8088 | Use `:80 { }` not `http://IP:8088 { }` in Caddyfile |
| Baserow returns 404 on all paths even when Caddy proxy is working | Baserow's internal Caddy only responds to `Host: <BASEROW_PUBLIC_URL>`; outer Caddy sends `Host: baserow` by default | Add `header_up Host "YOUR_VM_IP:8089"` to the Baserow reverse_proxy block |
| `pm2 env 0` shows `CONSOLE_API_URL=http://127.0.0.1:5001` even though compose env is correct | dify-web image sets default CONSOLE_API_URL before pm2 forks; compose env reaches container but entrypoint.sh already ran | Use entrypoint override in docker-compose.yml (Step 4) — `rm -f` + `up` required, `restart` not enough |
| `OCI runtime create failed: exec: "/bin/bash": no such file or directory` | dify-web image has no bash, only sh | Use `/bin/sh -c` in entrypoint override; call `sh /app/web/entrypoint.sh` not bash |
| `docker` returns "permission denied" | Docker requires sudo on this VM | Always prefix: `sudo docker`, `sudo docker compose` |

---

## CrewAI `tool` import — correct path for crewai 1.14.4

In crewai 1.14.4 the `tool` decorator moved. Use:
```python
from crewai.tools import tool   # ✅ correct
# NOT: from crewai_tools import tool  → ImportError
```

## Baserow version notes

The `docker-compose.yml` in this project uses `baserow/baserow:1.35.3` (not 1.28 as originally templated). The Baserow API paths are the same but formula functions and some permission defaults differ — see the `baserow-schema-design` skill for formula syntax specific to 1.35.3.

---

## Baserow 1.28 — First-Run API Setup

Baserow 1.28 has different API paths from older docs. All via `http://localhost:8089/api/`.

```python
import requests, re

BASE = "http://localhost:8089"

# 1. Create admin user (POST /api/user/)
r = requests.post(f"{BASE}/api/user/", json={
    "name": "Admin", "email": "admin@twwater.ai",
    "password": "Twwater2026!", "language": "en"   # valid: en,fr,nl,de,es,it,pl,ko
})
# → 200 {"user": {"id": 1, "is_staff": true, ...}}

# 2. Login — JWT token
r = requests.post(f"{BASE}/api/user/token-auth/", json={
    "username": "admin@twwater.ai", "password": "Twwater2026!"})
jwt = r.json()["token"]
H = {"Authorization": f"JWT {jwt}", "Content-Type": "application/json"}

# 3. Create workspace
ws = requests.post(f"{BASE}/api/workspaces/", headers=H, json={"name": "台水 AI 系統"}).json()

# 4. Create database
db = requests.post(f"{BASE}/api/applications/workspace/{ws['id']}/", headers=H,
    json={"type": "database", "name": "TWWater_System"}).json()

# 5. Create table
tbl = requests.post(f"{BASE}/api/database/tables/database/{db['id']}/", headers=H,
    json={"name": "system_config"}).json()

# 6. Add fields (primary field auto-created as "Name" — rename it)
fields = requests.get(f"{BASE}/api/database/fields/table/{tbl['id']}/", headers=H).json()
primary_id = fields[0]["id"]
requests.patch(f"{BASE}/api/database/fields/{primary_id}/", headers=H, json={"name": "config_key"})
for fdef in [
    {"name": "config_value", "type": "long_text"},
    {"name": "category", "type": "single_select"},
    {"name": "updated_by", "type": "text"},
    {"name": "is_active", "type": "boolean"},
]:
    requests.post(f"{BASE}/api/database/fields/table/{tbl['id']}/", headers=H, json=fdef)

# 7. Create API token — MUST fix delete=false after creation (API creates with delete=true by default)
tok = requests.post(f"{BASE}/api/database/tokens/", headers=H,
    json={"name": "hermes-agent", "workspace": ws["id"]}).json()
requests.patch(f"{BASE}/api/database/tokens/{tok['id']}/", headers=H,
    json={"permissions": {"create": True, "read": True, "update": True, "delete": False}})
api_key = tok["key"]  # save as BASEROW_API_TOKEN

# 8. Write to .env
env_path = "/home/hunter_lin/projects/twwater-ai/.env"
content = open(env_path).read()
content = re.sub(r"BASEROW_API_TOKEN=.*", f"BASEROW_API_TOKEN={api_key}", content)
open(env_path, "w").write(content)
```

**Key Baserow 1.28 API quirks:**
- `/api/user/register/` → 404 — does NOT exist; correct path is POST `/api/user/`
- Language must be one of: `en fr nl de es it pl ko` — not `zh-TW` / `zh-Hant`
- API token `delete` permission defaults to `true` even though security spec requires false — always PATCH it immediately
- Primary field is always created as `"Name"` (type `text`) — rename via PATCH to your actual name
- Baserow's internal Caddy requires `Host: <BASEROW_PUBLIC_URL>` header — see Caddy routing section above
- GCP VM service account has no `compute` scope — firewall rules cannot be created from the VM. Must be opened manually from GCP Console (VPC → Firewall → Create Rule). Port 8089 for Baserow is always a manual step.
- Baserow token permissions endpoint: `PATCH /api/database/tokens/{token_id}/` with `{"permissions": {"create": true, "read": true, "update": true, "delete": false}}` — token `id` is in creation response, not `key`.
## References
- `references/twwater-ai-deployment.md` — session transcript notes, exact container names, file paths for 台水 AI project
- `references/url-misconfiguration-root-causes.md` — full 7-RC investigation findings from 2026-05-19; pre-deployment checklist to prevent all known URL misconfiguration failures
