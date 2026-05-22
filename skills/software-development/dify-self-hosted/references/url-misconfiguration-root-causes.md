# Dify + Baserow URL Misconfiguration — Root Cause Reference

Captured from 台水 AI stack investigation, 2026-05-19.
Root causes found by 3-agent CrewAI investigation crew after Claude Code automated setup.

---

## The 7 Root Causes (ranked)

### RC-1 🔴 CRITICAL — `dify-api` URL vars point to `127.0.0.1`

Automated setup (Claude Code) set these to loopback:
```
CONSOLE_API_URL=http://127.0.0.1:5001
CONSOLE_WEB_URL=http://127.0.0.1:3000
SERVICE_API_URL=http://127.0.0.1:5001
APP_WEB_URL=http://127.0.0.1:3000
```

**Causal chain:**
- `dify-api` embeds these in every redirect, link, and generated URL
- Browser follows redirect → hits its own machine → `ERR_CONNECTION_REFUSED`
- Install wizard: DB write succeeds, but browser redirect goes to 127.0.0.1 → user stuck
- Retrying: gets "setup already complete" but still can't reach login page
- Additional: `dify-web` mapped to host :3001, not :3000 — wrong port too

**Fix:** Set all 4 to `http://<PUBLIC_IP>:<CADDY_PORT>` before first `docker compose up`.

---

### RC-2 🔴 CRITICAL — Caddyfile routes by `.localhost` domains; external browsers can't resolve them

```caddyfile
http://{$DIFY_DOMAIN:dify.localhost}     { ... }    # only matches Host: dify.localhost
http://{$BASEROW_DOMAIN:baserow.localhost} { ... }   # only matches Host: baserow.localhost
```

External browser sends `Host: YOUR_VM_IP:8088` → no Caddy block matches → falls through.
VM `curl` tests PASS because `/etc/hosts` resolves `.localhost` locally — **false positive**.

**Baserow impact:** Zero fallback route for Baserow. 100% unreachable externally regardless of path.

**Fix options:**
- A: Replace domain blocks with `http://<IP>:8088 { ... }` + `http://<IP>:8089 { ... }` (separate ports for Dify and Baserow)
- B: Set `DIFY_DOMAIN=YOUR_VM_IP:8088` and `BASEROW_DOMAIN=YOUR_VM_IP:8089` in `.env`
- C: Real DNS if project gets a domain

---

### RC-3 🔴 CRITICAL — Caddyfile syntax error; Caddy crashed 3+ times at startup

Claude Code added a bare-IP fallback `http://:80 { ... }` block with inline `handle` syntax:
```
Error: adapting config using caddyfile: Unexpected next token after '{' on same line, at /etc/caddy/Caddyfile:38
```

Caddy crashed and restarted 3+ times before eventually loading in a degraded state.
The bare-IP fallback block (the only external route for Dify) was added with a syntax error.

**Fix:** Always expand Caddy `handle` blocks to multi-line. Never `handle /path { directive }` inline.

---

### RC-4 🟠 HIGH — `NEXT_PUBLIC_API_PREFIX` baked into JS bundle bypasses Caddy

Claude Code overrode the `docker-compose.yml` value:
```
Running container:    NEXT_PUBLIC_API_PREFIX=http://YOUR_VM_IP:5001/console/api
docker-compose.yml:   NEXT_PUBLIC_API_PREFIX=https://${DIFY_DOMAIN:-dify.localhost}/console/api
```

- Browser JS calls dify-api directly on port 5001, bypassing Caddy (no proxy hardening)
- compose.yml and running container are inconsistent — next `docker compose up` changes behaviour
- Port 5001 publicly exposed raw without proxy

**Fix:** Set `NEXT_PUBLIC_*` to go through Caddy (`http://<IP>:8088/...`), not directly to :5001. Set port 5001 back to internal-only (no host port mapping) after initial debug period.

---

### RC-5 🟠 HIGH — Pre-existing `gx-caddy` owns host port 80; stack forced to :8088

Existing gx-caddy: `0.0.0.0:80→80/tcp`
twwater-ai-caddy forced to: `0.0.0.0:8088→80/tcp`

Any URL without `:8088` silently hits the wrong service. Not directly causing blank page but ongoing operational hazard.

---

### RC-6 🟠 HIGH — Browser JS chunks abort mid-stream (cascade of RC-1 + RC-4)

Caddy logs: `"aborting with incomplete response"`, `"context canceled"`, `"connection reset by peer"` on `/_next/static/chunks/*.js`. Root cause: Next.js SSR hits API errors from RC-1 (127.0.0.1 URLs) and closes upstream early. User sees blank white page.

This is a **cascade symptom** — fixing RC-1 and RC-4 fixes this automatically.

---

### RC-7 🟡 MEDIUM — Integration tokens missing; Hermes can't authenticate

`DIFY_API_KEY=` empty, `BASEROW_API_TOKEN` absent from `.env`. These can only be generated via the admin UIs after RC-1 through RC-3 are fixed and first-run setup is complete. Downstream blocker only.

---

## Pre-Deployment Checklist (to prevent all of the above)

Before `docker compose up` on any new VM:

- [ ] Set `CONSOLE_API_URL`, `CONSOLE_WEB_URL`, `SERVICE_API_URL`, `APP_WEB_URL` to `http://<PUBLIC_IP>:<CADDY_PORT>` in `docker-compose.yml` → dify-api environment
- [ ] Set `NEXT_PUBLIC_API_PREFIX` to `http://<PUBLIC_IP>:<CADDY_PORT>/console/api`
- [ ] Set `NEXT_PUBLIC_PUBLIC_API_PREFIX` to `http://<PUBLIC_IP>:<CADDY_PORT>/api`
- [ ] Caddyfile: all `handle` blocks are multi-line (not inline)
- [ ] Caddyfile: domain blocks use `http://` prefix
- [ ] **Caddyfile: site blocks use `:80` (container port), NOT `http://IP:8088` (host port)** ← new
- [ ] Caddyfile: bare-IP block exists for both Dify AND Baserow (separate ports recommended)
- [ ] **Baserow Caddy block includes `header_up Host "IP:PORT"` to match Baserow's internal Caddy** ← new
- [ ] Check for port conflicts with existing containers (`sudo docker ps`)
- [ ] Run `sudo docker compose exec dify-api flask db upgrade` after first `up`
- [ ] Verify from external IP (not VM localhost) before declaring success

---

## Additional Caddy Pitfalls (2026-05-19 session)

### Caddyfile site address vs. Docker port mapping

```
Caddyfile: :80 { ... }           ← Caddy binds :80 INSIDE container
docker-compose.yml: "8088:80"   ← Docker maps host:8088 → container:80
```

If you write `http://YOUR_VM_IP:8088 { ... }` in Caddyfile, Caddy tries to bind `:8088` inside the container. Docker does NOT map anything to container port 8088. Caddy starts ("serving initial configuration") but all requests get connection refused because nothing is listening on :8088 inside the container.

**Diagnostic:** `sudo docker exec <caddy> ss -tlnp` — should show `:80`, not `:8088`.

### Baserow internal Caddy requires correct Host header

Baserow bundles its own Caddy server. When `BASEROW_PUBLIC_URL=http://YOUR_VM_IP:8089`, Baserow's internal Caddy only responds to `Host: YOUR_VM_IP:8089`. Our outer Caddy proxy sends `Host: baserow` by default → 404 from Baserow.

**Fix:** `header_up Host "YOUR_VM_IP:8089"` in the reverse_proxy block.

**Test:** `curl -H 'Host: YOUR_VM_IP:8089' http://localhost:8089/` → should return 302 to /login.
Without the header: `curl http://localhost:8089/` → 404.

---

## What Was Working Correctly (don't break these)

- PostgreSQL, Redis, Qdrant, Baserow container — all healthy, Docker internal health checks pass
- Docker internal networking — service names (`dify-web:3000`, `baserow:80`) resolve correctly within network
- Auto-generated secrets in `.env` — all passwords, keys generated correctly by Claude Code
- `OPENAI_API_BASE` set correctly to `https://api.twcc.ai/v1`
- HTML delivery for `/install` — Caddy successfully proxied the initial HTML to the browser (200 OK)
