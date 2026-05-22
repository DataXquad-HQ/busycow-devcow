# Multi-SPA Subpath Serving on Same GCP VM

Proven pattern for hosting a second React/Vite SPA under `/subpath/` on the same GCP VM that already runs GeoShare on port 80 via Caddy. Used for InfraInspect (`/infra/`) alongside GeoShare (`/`).

## Why this pattern

- GCP VM has limited open ports (80 is open; 3001/3002 are not exposed in firewall)
- GeoShare already owns Caddy on port 80
- Adding a new port requires VM service account `compute.firewalls` permission (often absent)
- Cleanest solution: add a subpath route to the existing Caddy and serve the new SPA's built `dist/` as static files

---

## Step 1: Configure Vite `base:` for the subpath

In the new project's `vite.config.ts`:
```ts
export default defineConfig({
  plugins: [react()],
  base: '/infra/',   // MUST match the Caddy route prefix exactly (trailing slash required)
})
```

Without `base: '/infra/'`, all JS/CSS asset paths in `dist/index.html` will be `/assets/...` (absolute from root) — they 404 when served under `/infra/`.

**Rebuild after changing base:**
```bash
cd /home/hunter_lin/projects/infra-inspect && npm run build
```

The built `dist/index.html` should contain `href="/infra/assets/..."` (not `/assets/...`).

---

## Step 2: Copy dist to a location Caddy can mount

```bash
mkdir -p /home/hunter_lin/projects/gx-geoshare/services/caddy/infra-inspect
cp -r /home/hunter_lin/projects/infra-inspect/dist/. \
      /home/hunter_lin/projects/gx-geoshare/services/caddy/infra-inspect/
```

After any rebuild, repeat the `cp` command and `sudo docker restart gx-caddy`.

---

## Step 3: Add volume mount to docker-compose.yml

In `gx-geoshare/docker-compose.yml`, under the `caddy` service:
```yaml
caddy:
  volumes:
    - ./services/caddy/Caddyfile:/etc/caddy/Caddyfile:ro
    - ./services/caddy/infra-inspect:/srv/infra-inspect:ro   # ADD THIS
```

---

## Step 4: Add route to Caddyfile

In `services/caddy/Caddyfile`, BEFORE the catch-all `handle` block:
```caddyfile
# InfraInspect frontend (TWC drone inspection platform)
handle_path /infra/* {
    root * /srv/infra-inspect
    file_server
    try_files {path} /index.html   # SPA fallback — serves index.html for all routes
}

# React frontend (catch-all, must be last)
handle {
    reverse_proxy frontend:3000
}
```

**Why `handle_path` not `handle`:** `handle_path /infra/*` strips the `/infra` prefix before serving from `/srv/infra-inspect`. So `/infra/assets/index.js` is served from `/srv/infra-inspect/assets/index.js`. `try_files {path} /index.html` is the SPA fallback for client-side routing (e.g. `/infra/bridges/b001` serves `index.html`).

---

## Step 5: Recreate the Caddy container

The docker-compose.yml now has a new volume mount — Caddy must be recreated (not just restarted) to pick it up:
```bash
sudo docker compose up -d caddy   # recreates if config changed
# OR if that fails due to permission restrictions:
sudo docker stop gx-caddy && sudo docker rm gx-caddy && sudo docker compose up -d caddy
```

---

## Step 6: Verify

```bash
curl -sL http://localhost/infra/ | grep -o '<title>[^<]*</title>'
# → <title>infra-inspect</title>

# Also check assets load (not 404):
curl -sI http://localhost/infra/assets/index-*.js | head -3
# → HTTP/1.1 200 OK
```

---

## React Router: use createBrowserRouter with basename

If using `createBrowserRouter`, the router implicitly uses the URL base. Since Vite `base` handles the static asset paths, React Router routes like `/bridges` resolve correctly under `/infra/` without any `basename` config needed.

If using `BrowserRouter` directly (legacy): `<BrowserRouter basename="/infra">`.

---

## Deploy workflow after code changes

```bash
# 1. Rebuild with correct base
cd /projects/infra-inspect && npm run build

# 2. Copy new dist to Caddy serve dir
cp -r dist/. /projects/gx-geoshare/services/caddy/infra-inspect/

# 3. Reload Caddy (no restart needed for file changes, only for config/volume changes)
sudo docker exec gx-caddy caddy reload --config /etc/caddy/Caddyfile
# OR for config changes: sudo docker restart gx-caddy
```

---

## Pitfalls

- **Vite `base:` must have trailing slash** — `base: '/infra'` causes asset 404s; `base: '/infra/'` is correct
- **`handle_path` strips prefix; `handle` does not** — use `handle_path /infra/*` for static SPA, use `handle /api/*` for reverse proxy (where prefix must be preserved)
- **New volume mounts require container recreation** — `docker restart` does NOT apply new volumes; must stop+rm+up
- **After `npm run build`, must re-copy dist** — the dist dir in the Caddy volume is a snapshot; it does not auto-update on rebuild
- **Port conflicts on the same VM** — Vite dev server (`npm run dev`) will find port 3001 taken (by Dify) and auto-select 3002 or next free. The dev server is for local dev only; production serving uses the Caddy static route
