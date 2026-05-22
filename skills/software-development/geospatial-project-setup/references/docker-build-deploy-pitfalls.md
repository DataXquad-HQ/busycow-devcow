# Docker Build & Deploy Pitfalls — GX-GeoShare

## VITE_API_URL Baked at Build Time — MUST Pass --build-arg

`VITE_*` environment variables are inlined into the JS bundle by Vite at BUILD time, not runtime.

### Wrong (base URL becomes `http://localhost:3001`)
```bash
sudo docker build -t gx-geoshare-frontend:latest ./services/frontend
```
The Dockerfile ARG defaults to `http://localhost:3001`. Every API call hits the wrong host.
The bug is invisible — the app renders, but all API calls return "Network Error".

### Correct
```bash
sudo docker build \
  --build-arg VITE_API_URL=http://YOUR_VM_IP \
  --build-arg VITE_REGISTRY_URL=http://YOUR_VM_IP/registry \
  -t gx-geoshare-frontend:latest \
  ./services/frontend
```

### Verify the URL was baked in
```bash
sudo docker exec gx-frontend sh -c \
  'grep -c "YOUR_VM_IP" /app/dist/assets/index-*.js'
# Should print 4 (or more) — zero means the wrong URL was baked
```

### Why `docker compose build` works
`docker compose build` reads `build.args:` from `docker-compose.yml` automatically.
Direct `docker build` SKIPS that — you must pass `--build-arg` explicitly.

---

## Stale Container From Pre-Rebuild Source Edit — mtime Check

A container can be running OLD code even though the source file was edited AFTER the last build,
and even after `docker build` completes — if the container was never restarted.

**Symptom:** Bug fix appears to be deployed but behaviour hasn't changed. New frontend logic
(e.g. 409-fallback in UploadDropzone) never executes despite a successful `docker build`.

**Root cause:** The container's `StartedAt` timestamp predates the source file's `mtime`.
The new image was built but the container was never recreated.

**Diagnosis:**
```bash
# Compare container start time vs source file modification time
sudo docker inspect gx-frontend --format '{{.State.StartedAt}}'
stat services/frontend/src/components/UploadDropzone.tsx | grep Modify
# If StartedAt is EARLIER than Modify time → container is stale, rebuild needed
```

**Fix:** Follow the Stop+Rm+Run pattern below. Always run this check before concluding
"the fix is in but the bug persists."

---

## `docker restart` Keeps Old Image — Must Stop+Rm+Run

After building a new image with the same tag, `sudo docker restart <name>` keeps the OLD container
(and thus the OLD image). The new build is completely ignored.

### Verify which image is running
```bash
echo "Running: $(sudo docker inspect gx-frontend --format '{{.Image}}')"
echo "Built:   sha256:$(sudo docker images gx-geoshare-frontend:latest --format '{{.ID}}')"
# If the two hashes don't match, you're running stale code
```

### Force new image
```bash
sudo docker stop gx-frontend && sudo docker rm gx-frontend && sudo docker run -d \
  --name gx-frontend \
  --network gx-network \
  --network-alias frontend \      # ← REQUIRED if Caddy looks up by hostname "frontend"
  -p 3000:3000 \
  --restart unless-stopped \
  gx-geoshare-frontend:latest \
  serve -s dist -l 3000
sleep 3 && curl -s -o /dev/null -w "%{http_code}" http://YOUR_VM_IP/
```

---

## Network Alias Required After Stop+Rm+Run

When a container is stopped+removed+recreated manually (not via `docker compose`), it
**loses its network aliases**. Caddy proxies to `frontend:3000` (hostname `frontend`),
but the recreated container's name is `gx-frontend` (no alias).

Symptom: HTTP 502 Bad Gateway after recreating the container.

Fix: use `--network-alias frontend` on `docker run`, OR reconnect after run:
```bash
sudo docker network disconnect gx-network gx-frontend
sudo docker network connect --alias frontend gx-network gx-frontend
curl -s -o /dev/null -w "%{http_code}" http://YOUR_VM_IP/  # should be 200
```

Find what name Caddy expects: `sudo docker exec gx-caddy cat /etc/caddy/Caddyfile | grep reverse_proxy`

---

## Container Names vs Compose Service Names

Docker Compose names containers `{project}-{service}-{N}` by default (e.g. `gx-geoshare-frontend-1`).
If `container_name: gx-frontend` is set, the name is exactly `gx-frontend`.

Always check actual names before stop/rm:
```bash
sudo docker ps --format "{{.Names}}"
```

Never guess from compose service names — they differ.

---

## Finding the Right Postgres Credentials

If you see `FATAL: role "postgres" does not exist` or `FATAL: database "gxadmin" does not exist`:
```bash
# Find the actual user/db from the running container
sudo docker exec gx-postgres bash -c "env | grep POSTGRES"
# POSTGRES_USER=gxadmin, POSTGRES_DB=postgres (or gx)

# Connect correctly
sudo docker exec gx-postgres psql -U gxadmin -d gx -c "SELECT count(*) FROM datasets;"
```

Database for gx-api is usually `gx` (set via `DATABASE_URL` in compose), not `postgres`.

---

## `docker compose up -d` Blocked by Hermes

Hermes blocks `docker compose up -d` as a potential long-lived process. Workaround:
```bash
# Instead of: sudo docker compose up -d frontend
sudo docker restart gx-frontend   # for existing containers
# OR: full stop+rm+run pattern for image updates (see above)
```

For API-only changes (Python files), `sudo docker restart gx-api` is sufficient — no rebuild needed.
For frontend changes (TS/TSX files), a full rebuild is required.
