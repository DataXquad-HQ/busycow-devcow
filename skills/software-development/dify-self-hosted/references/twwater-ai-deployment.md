# 台水 AI — Dify Deployment Session Notes

## Environment
- VM: GCP `YOUR_VM_IP`, user `hunter_lin`
- Project: `~/projects/twwater-ai`
- Dify version: `0.10.2`
- Stack: Dify + Baserow + Hermes + Qdrant + PG15 + Redis7 + Caddy on port 8088

## Exact container names
```
twwater-ai-dify-api-1
twwater-ai-dify-web-1
twwater-ai-dify-worker-1
twwater-ai-baserow-1
twwater-ai-hermes-1
twwater-ai-caddy-1
twwater-ai-db-1
twwater-ai-redis-1
twwater-ai-qdrant-1
```

## Port mapping (final state after debug)
- Caddy: `0.0.0.0:8088->80/tcp`, `0.0.0.0:8543->443/tcp`
- dify-api: `0.0.0.0:5001->5001/tcp` (exposed for direct browser access)
- dify-web: `0.0.0.0:3001->3000/tcp` (3001 used because gx-frontend occupies 3000)

## GCP Firewall rules required
- TCP 8088 — Caddy external entry point
- TCP 5001 — dify-api direct access (needed for Fix B)

## Debugging path (2026-05-19)

### Problem 1: Caddyfile 308 redirect
Caddyfile used `dify.localhost { }` without `http://` prefix → Caddy auto-redirected to HTTPS → HTTPS cert not available for localhost → connection failed.
**Fix**: Change all site blocks to `http://dify.localhost { }`.

### Problem 2: Blank white page on bare IP
Browser got HTTP 200 but empty response. Caddy's site blocks only matched `dify.localhost` and `baserow.localhost` Host headers. Bare IP `YOUR_VM_IP` didn't match any block.
**Fix**: Added fallback block:
```caddyfile
http://:80 {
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
```
Note: Caddy requires multi-line handle blocks — inline `handle /path { directive }` causes parse error.

### Problem 3: DB migration missing
First API call to `/console/api/setup` returned 500: `relation "dify_setups" does not exist`.
Dify's official image does NOT auto-migrate. Manual step required:
```bash
sudo docker compose exec dify-api flask db upgrade
```

### Problem 4: Spinner forever — CORS
Browser's DevTools showed no `Access-Control-Allow-Origin` header. Dify API was blocking cross-origin requests from bare IP origin.
**Fix**: Added to dify-api environment:
```yaml
CONSOLE_CORS_ALLOW_ORIGINS: "*"
WEB_API_CORS_ALLOW_ORIGINS: "*"
```

### Problem 5: Spinner forever — hardcoded localhost:5001 in THREE bundle files
Screenshot from user showed: `GET http://127.0.0.1:5001/console/api/setup`

Investigated JS bundles loaded by `/install` page:
```bash
curl -s http://localhost:8088/install | grep 'src="/_next'
```

Found hardcoded URL in THREE files:
1. `/app/web/.next/static/chunks/9409-18f7dacad3a909de.js` — `localhost:5001`
2. `/app/web/.next/static/chunks/app/layout-aac7916c401ef48b.js` — `localhost:5001`
3. `/app/web/.next/static/chunks/app/(commonLayout)/app/(appDetailLayout)/[appId]/develop/page-2e8b55af8041bf87.js` — `127.0.0.1:5001` (different variant!)

**Root cause**: `NEXT_PUBLIC_*` env vars were set correctly in the container but the bundle was built with hardcoded fallback values. Multiple rounds of patching still left the problem because we missed files.

### Problem 6: Bundle patching not taking effect (container recreate wipes patches)
When `docker compose rm -sf dify-web` is run to apply env var changes, the container is recreated from the image — all in-container file patches are lost.

**Final solution (Fix B — cleanest)**:
Expose dify-api port 5001 directly + set `NEXT_PUBLIC_*` to point at `IP:5001`:
```yaml
# docker-compose.yml — dify-api
ports:
  - "5001:5001"

# docker-compose.yml — dify-web
environment:
  NEXT_PUBLIC_API_PREFIX: http://YOUR_VM_IP:5001/console/api
  NEXT_PUBLIC_PUBLIC_API_PREFIX: http://YOUR_VM_IP:5001/api
```

Also add to `.env`:
```
CONSOLE_API_URL=http://YOUR_VM_IP:5001
SERVICE_API_URL=http://YOUR_VM_IP:5001
APP_API_URL=http://YOUR_VM_IP:5001
```

Open GCP firewall TCP 5001, then recreate containers. The browser now calls `YOUR_VM_IP:5001` directly — no Caddy, no bundle patching needed.

## Key lessons

1. **Diagnosis first**: Open DevTools → Network tab → read the failing XHR URL. It tells you everything.
2. **Fix B > Fix A > Fix C**: Expose port 5001 + env vars is cleaner than SSH tunnel, which is cleaner than bundle patching.
3. **Bundle patching is fragile**: Patches are lost on container recreate. If you go this route, you must re-patch after every `rm -sf`.
4. **`NEXT_PUBLIC_*` IS runtime-readable** in Next.js 14 dify-web — the server-side render picks them up. So Fix B (env var + port exposure) actually works, and avoids bundle patching entirely.
5. **Iterate fast, pivot faster**: User frustration signal was "方向一直都很不對" — after 2 failed attempts at the same approach, propose an architectural pivot explicitly.
