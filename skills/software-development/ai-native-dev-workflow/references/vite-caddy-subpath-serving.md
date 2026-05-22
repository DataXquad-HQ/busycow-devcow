# Vite App on Subpath via Caddy Static Serving

Pattern for serving a secondary Vite/React app (e.g. InfraInspect) at `/infra/`
through the same Caddy reverse proxy that serves the main app at `/`.

## Use Case

You have:
- Main app (GeoShare) served by Caddy at `http://host/` → `frontend:3000`
- New app (InfraInspect) to serve at `http://host/infra/` as static files

Port 3001/3002 may not be exposed on GCP firewall — serving via existing Caddy on port 80
is the cleanest solution.

## Step 1: Vite Config — set `base`

```ts
// vite.config.ts
export default defineConfig({
  plugins: [react()],
  base: '/infra/',  // ALL asset paths will be prefixed with /infra/
})
```

After building, `dist/index.html` will reference `/infra/assets/index-xxxx.js` etc.

## Step 2: Build the App

```bash
cd /path/to/infra-inspect
npm run build
# → dist/ ready with /infra/ prefixed asset URLs
```

## Step 3: Copy dist to a Caddy-accessible location

```bash
mkdir -p /path/to/gx-geoshare/services/caddy/infra-inspect
cp -r /path/to/infra-inspect/dist/. /path/to/gx-geoshare/services/caddy/infra-inspect/
```

## Step 4: Add docker-compose volume mount

```yaml
# docker-compose.yml — caddy service
volumes:
  - ./services/caddy/Caddyfile:/etc/caddy/Caddyfile:ro
  - ./services/caddy/infra-inspect:/srv/infra-inspect:ro   # ← add this
```

## Step 5: Add Caddyfile route (BEFORE the catch-all)

```caddyfile
# IMPORTANT: must appear BEFORE the final catch-all "handle" block
handle_path /infra/* {
    root * /srv/infra-inspect
    file_server
    try_files {path} /index.html   # SPA fallback for client-side routing
}

# React frontend (catch-all, must be last)
handle {
    reverse_proxy frontend:3000
}
```

`handle_path` strips the `/infra` prefix before matching files — so a request to
`/infra/assets/index.js` looks for `/srv/infra-inspect/assets/index.js`. ✅

## Step 6: Recreate Caddy container

```bash
sudo docker compose up -d caddy
# Caddy must be recreated (not just reloaded) to pick up new volume mounts
```

## Step 7: Verify

```bash
curl -sL http://localhost/infra/ | grep '<title>'
# → <title>infra-inspect</title>
```

## Pitfalls

1. **`handle` (not `handle_path`) strips nothing** — use `handle_path /infra/*` to strip the prefix so files resolve correctly under `/srv/infra-inspect/`.

2. **`try_files {path} /index.html` is required for SPAs** — without it, refreshing on a client-side route (e.g. `/infra/bridges/b001`) returns 404.

3. **Caddy must be recreated, not just reloaded** — a new volume mount requires container recreation. `docker compose exec caddy caddy reload` won't see the new mount.

4. **Vite dev server auto-increments port** — if target port (e.g. 3001) is occupied, Vite uses 3002. Check `ss -tlnp | grep ':300'` to find the actual port.

5. **Don't set `VITE_API_URL` to a public IP when serving via Caddy subpath** — Axios relative paths (`/api/...`) route correctly through Caddy. Hardcoded public IP breaks Playwright E2E (cross-origin sandbox restriction).

7. **Caddy volume is live but index.html still references old asset hashes** — Vite produces content-hashed filenames (e.g. `index-D01Z34qc.js`). If you rebuild, the new `index-CRbCj5_W.js` lands in `dist/assets/` but the old `index.html` may still be in the Caddy mount dir referencing the old hash. Always `cp -r dist/. <mount>/` (full dist copy, not just assets/) to atomically update `index.html`. Verify:
   ```bash
   grep -o 'assets/index-[^"]*\.js' /srv/infra-inspect/index.html  # hash in html
   ls /srv/infra-inspect/assets/index-*.js                          # hash on disk
   # Both lines must show the same hash
   ```

8. **Playwright API requests hit Caddy → 502 when backend is down** — `request.get('/infra/api/v1/bridges')` uses `baseURL: http://localhost` and goes through Caddy. If the uvicorn backend died (e.g. after a chain script ended), Caddy returns 502. Always verify `curl http://localhost:8001/health` before running Playwright tests, and ensure the backend is a persistent tracked process (not a `nohup` from a chain script).

6. **React Router `basename` must match Vite `base`** — If Vite's `base: '/infra/'`, React Router's `createBrowserRouter` must receive `{ basename: '/infra' }`. Without this, all routes return 404 after the first page load because the router thinks it owns `/` but the browser URL starts with `/infra/`.

```tsx
// router.tsx
export function createAppRouter(lang, onToggleLang) {
  return createBrowserRouter([
    { path: '/', element: <AppShell />, children: [...] }
  ], { basename: '/infra' });  // ← REQUIRED when Vite base is '/infra/'
}
```

Without `basename`, navigating to `/infra/bridges` hits the React Router `path: '/'` which doesn't match `/infra/bridges` — renders nothing or 404 screen.

## Re-deploy After Code Changes

```bash
cd /path/to/infra-inspect
npm run build
cp -r dist/. /path/to/gx-geoshare/services/caddy/infra-inspect/
# No container restart needed — Caddy serves files from the mounted volume directly
curl -sL http://localhost/infra/ -I | grep HTTP
# → HTTP/2 200
```
