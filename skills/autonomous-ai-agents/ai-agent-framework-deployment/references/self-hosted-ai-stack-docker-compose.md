# Self-Hosted AI Stack — docker-compose Reference

Validated stack for projects combining Hermes Agent + Dify + Baserow + Qdrant.
Used in: 台水 AI 韌性工程管控系統 (2026-05-19).

## Stack Overview

| Service | Image | Role | Port (host) |
|---------|-------|------|-------------|
| caddy | caddy:2-alpine | HTTPS reverse proxy | 8088→80, 8543→443 |
| db | postgres:15-alpine | Shared DB (Dify + Baserow) | internal |
| redis | redis:7-alpine | Queue + cache | internal |
| qdrant | qdrant/qdrant:latest | Vector DB (RAG) | internal |
| dify-api | langgenius/dify-api:0.10.2 | Workflow engine API | internal |
| dify-worker | langgenius/dify-api:0.10.2 | Celery async tasks | internal |
| dify-web | langgenius/dify-web:0.10.2 | Next.js frontend | internal |
| baserow | baserow/baserow:1.35.3 | Structured DB + UI | internal |
| hermes | custom build | AI agent | internal |

**All services on internal Docker network. Only Caddy exposes ports to host.**

## Key Design Decisions

### Single PostgreSQL for Dify + Baserow
Use `POSTGRES_MULTIPLE_DATABASES=dify,baserow` + init script to create both DBs in one PG container. Saves RAM vs two separate PG containers.

Init script (`scripts/init-multi-db.sh`):
```bash
#!/bin/bash
set -e
function create_database() {
    psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" -c "CREATE DATABASE $1; GRANT ALL PRIVILEGES ON DATABASE $1 TO $POSTGRES_USER;"
}
if [ -n "$POSTGRES_MULTIPLE_DATABASES" ]; then
    for db in $(echo $POSTGRES_MULTIPLE_DATABASES | tr ',' ' '); do create_database $db; done
fi
```

### Qdrant — internal only, no host port exposure
Qdrant binds to internal network via `expose:` not `ports:`. This is correct — Qdrant should not be host-accessible. Dify and Hermes reach it via `http://qdrant:6333` on the Docker network.

### Dify LLM Provider → 台智雲 (OpenAI-compatible)
Dify uses `OPENAI_API_BASE` + `OPENAI_API_KEY` env vars to point at any OpenAI-compatible endpoint:
```yaml
OPENAI_API_BASE: ${TWCLOUD_API_BASE}   # e.g. https://api.twcc.ai/v1
OPENAI_API_KEY: ${TWCLOUD_API_KEY}
```
After startup: Settings → Model Providers → Add OpenAI-Compatible provider in Dify UI.

### Baserow — latest image tag
`baserow/baserow:1.28` in original compose was bumped to `1.35.3` by Claude Code during pull (latest at time of setup). Pin to a specific version after first successful deployment.

### Hermes — custom build
Built from `./hermes-agent/Dockerfile`. This is also the OpenHands sandbox image — `sandbox.base_container_image = "twwater-ai-hermes:latest"` in `.openhands/config.toml`.

## .env Keys Required

```bash
POSTGRES_USER=postgres
POSTGRES_PASSWORD=<generated>
REDIS_PASSWORD=<generated>
QDRANT_API_KEY=<generated>
DIFY_SECRET_KEY=<generated>
DIFY_DOMAIN=dify.localhost
DIFY_API_KEY=<from Dify UI after setup>
BASEROW_SECRET_KEY=<generated>
BASEROW_DOMAIN=baserow.localhost
BASEROW_API_TOKEN=<from Baserow UI after setup>
TWCLOUD_API_BASE=https://api.twcc.ai/v1
TWCLOUD_API_KEY=<from twcloud.ai>
TWCLOUD_MODEL=Meta-Llama-3.1-70B-Instruct
GITHUB_TOKEN=<PAT from kevinchan3322>
GITHUB_AUDIT_REPO=<org/repo>
```

## Secret Generation (Python)
Claude Code uses this pattern to generate secrets during `crew_setup.py` execution:
```python
import secrets
passwords = {
    "POSTGRES_PASSWORD": secrets.token_hex(16),
    "REDIS_PASSWORD": secrets.token_hex(12),
    "QDRANT_API_KEY": secrets.token_hex(16),
    "DIFY_SECRET_KEY": secrets.token_hex(32),
    "BASEROW_SECRET_KEY": secrets.token_hex(32),
}
```

## First-Time Setup After `docker compose up -d`

### Step 0 — Run DB Migration (REQUIRED, do this first)
Dify's tables are NOT created by just starting the container. Without this, the `/install` page spins forever with `500 Internal Server Error: relation "dify_setups" does not exist`.

```bash
cd ~/projects/twwater-ai
sudo docker compose exec dify-api flask db upgrade
```

Takes ~30 seconds. Runs ~100 Alembic migrations. Verify it worked:
```bash
curl -s http://localhost:8088/console/api/setup
# ✅ Expected: {"step": "not_started"}
# ❌ If still 500: check dify-api logs for DB connection errors
```

### Step 1 — Set `NEXT_PUBLIC_API_PREFIX` to match how you'll access Dify
Dify's Next.js frontend bakes the API URL into the browser-side JavaScript at container start time. The URL must be resolvable **from the user's browser**, not from inside Docker.

```yaml
# docker-compose.yml — dify-web environment:
# Option A: access via /etc/hosts subdomain (add dify.localhost to local machine's hosts file)
NEXT_PUBLIC_API_PREFIX: http://dify.localhost:8088/console/api
NEXT_PUBLIC_PUBLIC_API_PREFIX: http://dify.localhost:8088/api

# Option B: access via bare IP (simpler, no /etc/hosts needed)
NEXT_PUBLIC_API_PREFIX: http://YOUR_VM_IP:8088/console/api
NEXT_PUBLIC_PUBLIC_API_PREFIX: http://YOUR_VM_IP:8088/api
```

**Mismatch = spinning/blank page.** If you access via IP but the env vars say `dify.localhost`, the browser can't resolve the API calls → infinite spinner.

After changing these env vars, you MUST recreate (not just restart) the container:
```bash
sudo docker compose rm -sf dify-web
sudo docker compose create dify-web
sudo docker compose start dify-web
# Verify:
sudo docker exec twwater-ai-dify-web-1 env | grep NEXT_PUBLIC
```

### Step 2 — Dify UI setup
Go to `http://<YOUR_IP_OR_DOMAIN>:8088/install` → create admin account → Settings → Model Providers → OpenAI-Compatible (point to 台智雲: `https://api.twcc.ai/v1`) → Settings → API Keys → create → add to `.env` as `DIFY_API_KEY`

### Step 3 — Baserow UI setup
Go to `http://<YOUR_IP_OR_DOMAIN>:8088` (Baserow subdomain if using /etc/hosts) → create admin → Account → API Tokens → create with Read+Create+Update (**NO Delete** per security spec) → add to `.env` as `BASEROW_API_TOKEN`

### Step 4 — Restart Hermes
```bash
sudo docker compose restart hermes
```
to pick up `DIFY_API_KEY` and `BASEROW_API_TOKEN`.

## Port Conflict Notes (GCP VM with existing gx stack)

Existing gx stack uses: :80 (caddy), :5432 (postgres), :6379 (redis), :8000 (api).
Twwater stack uses: :8088 (caddy), :8543 (https). Everything else is internal only.
Do NOT try to put both stacks on the same postgres/redis — separate containers.

## Caddyfile Pattern

**VALIDATED WORKING PATTERN (2026-05-19) — Split-port, bare-IP routing:**

```caddyfile
# Caddy Caddyfile for twwater-ai stack
# CRITICAL: Use :80 and :8089 (container ports), NOT http://IP:8088 (host ports)
# Docker maps host:8088→container:80 and host:8089→container:8089

# Dify on host port 8088 (Caddy listens on :80 inside container)
:80 {
    handle /console/api/* {
        reverse_proxy dify-api:5001
    }
    handle /api/* {
        reverse_proxy dify-api:5001
    }
    handle /v1/* {
        reverse_proxy dify-api:5001
    }
    handle /files/* {
        reverse_proxy dify-api:5001
    }
    handle {
        reverse_proxy dify-web:3000
    }
}

# Baserow on host port 8089 (Caddy listens on :8089 inside container)
# header_up required: Baserow's internal Caddy only responds to Host matching BASEROW_PUBLIC_URL
:8089 {
    reverse_proxy baserow:80 {
        header_up Host "YOUR_VM_IP:8089"
    }
}
```

**docker-compose.yml Caddy ports section:**
```yaml
caddy:
  ports:
    - "8088:80"    # Dify — maps host:8088 to Caddy container :80
    - "8089:8089"  # Baserow — maps host:8089 to Caddy container :8089
    - "8543:443"
```

**Why `:80` not `http://IP:8088`:** Caddyfile site addresses refer to ports Caddy binds INSIDE the container. Docker does the mapping. `http://IP:8088 { }` tells Caddy to bind :8088 internally — nothing maps to it, so all connections are refused despite Caddy reporting "serving initial configuration".

**Why `header_up` for Baserow:** Baserow bundles its own internal Caddy. When `BASEROW_PUBLIC_URL=http://YOUR_VM_IP:8089`, Baserow's internal Caddy only responds to `Host: YOUR_VM_IP:8089`. Our outer Caddy's default proxy sends `Host: baserow` → 404 from Baserow. Test: `curl -H 'Host: YOUR_VM_IP:8089' http://localhost:8089/` → 302 (correct).

**⚠️ `handle` blocks MUST be multi-line** — `handle /path/* { reverse_proxy x:y }` inline causes `Unexpected next token after '{'`. Always expand to multi-line.

**PREVIOUS PATTERN (domain-based, known issues):**
The original domain-based pattern with `http://{$DIFY_DOMAIN:dify.localhost}` and bare-IP `http://:80` fallback blocks has two known failure modes:
1. External browsers can't resolve `.localhost` domains — Caddy routes by Host header; external requests send bare IP Host header which doesn't match any block
2. Baserow has zero fallback in this pattern — 100% unreachable from external browsers
3. Claude Code tends to add the bare-IP fallback block with inline `handle` syntax → Caddy parse error crash loop

The split-port pattern avoids all three issues.

### Routing Verification
After `docker compose restart caddy`, verify routing is working:
```bash
# Should return 200 (Dify install page) and 302 (Baserow login redirect)
curl -s -o /dev/null -w "Dify /install: %{http_code}\n" http://localhost:8088/install
curl -s -o /dev/null -w "Baserow: %{http_code}\n" http://localhost:8089/
# ✅ 200 = Dify install page reachable
# ✅ 302 → /login = Baserow routing correctly
# ❌ 000 (connection refused) = Caddy binding wrong port (use :80, not :8088)
# ❌ 404 from Baserow = missing header_up Host
```

### GCP Firewall Debugging

If browser shows **"connection refused"** after opening port:
1. Confirm port is listening on VM: `sudo ss -tlnp | grep 8088` — should show `0.0.0.0:8088`
2. Confirm Caddy container is up: `sudo docker compose ps | grep caddy`
3. VM-internal test: `curl -s -o /dev/null -w "%{http_code}" http://localhost:8088` — if 200/307/302, VM is fine
4. GCP firewall: rule must be Ingress, Allow, TCP port, "Apply to all instances" (or matching network tag), priority ≤ 1000
5. Check for conflicting DENY rules at higher priority in the same network

If browser shows **blank white page** (not "connection refused"):
- GCP firewall is open and port is reachable ✅
- Caddy is running but returning empty body for unknown Host header
- Fix: add bare-IP fallback block to Caddyfile (see above) OR use `/etc/hosts` + subdomain URL

If browser shows **spinning/timeout even though `curl` from VM returns 200**:
- Likely Chrome HSTS — Chrome previously saw an HTTPS redirect and remembered it
- Fix: `chrome://net-internals/#hsts` → "Delete domain security policies" → enter IP/domain → Delete
- Alternative: use Firefox (no aggressive HSTS pre-loading) or clear Chrome cache fully

## Hermes Dockerfile (Minimal)

```dockerfile
FROM python:3.11-slim
RUN apt-get update && apt-get install -y git curl build-essential libpq-dev && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV HERMES_HOME=/app/.hermes
RUN mkdir -p /app/.hermes /app/logs
EXPOSE 8000
CMD ["python", "main.py"]
```

## Validation Commands

```bash
# Full status
sudo docker compose ps

# Quick health check
sudo docker compose logs --tail=3 db dify-api baserow qdrant

# Qdrant internal health (from within docker network)
sudo docker compose exec qdrant curl -sf http://localhost:6333/readyz

# Caddy proxy
curl -s -o /dev/null -w "%{http_code}" http://localhost:8088
```
