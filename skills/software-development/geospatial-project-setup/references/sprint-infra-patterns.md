# Geospatial Sprint Infrastructure Patterns

## CRITICAL: Update check_integrity.sh baselines after every sprint

`check_integrity.sh` hardcodes Pyrefly and Biome error baselines. They go stale immediately.
Before writing a new sprint's QA script, run the tools manually and get the real current counts:

```bash
# Get real current baselines (run from project root):
cd services/gx-api && /home/hunter_lin/.hermes/hermes-agent/venv/bin/pyrefly check 2>&1 | grep 'INFO.*errors' | tail -1
cd ~/projects/gx-geoshare && ./node_modules/.bin/biome check services/frontend/src/ 2>&1 | grep 'Found.*errors' | head -1
```

Then update `check_integrity.sh` threshold comparisons to match. Stale baselines cause every
sprint to show ❌ REGRESSION DETECTED even when the code is clean — wastes developer cycles
and breaks the QA gate signal. As of Sprint 15-17 (2026-05-18): Pyrefly=24, Biome=25.

---



The first sprint of any geospatial platform should de-risk infrastructure and integration
before any format pipeline work. These are the minimum deliverables:

### Required Files
```
docker-compose.yml          # All services, ALL images pinned to exact versions (not :latest)
services/gx-api/Dockerfile  # Python 3.12 + GDAL (apt: libgdal-dev + pip: gdal==X.X.X must match)
services/frontend/Dockerfile # Node 22 + Vite build
services/caddy/Caddyfile    # Routes: / → frontend, /api/* → gx-api, /registry/* → registry
infra/postgres/init.sql     # CREATE EXTENSION IF NOT EXISTS postgis; CREATE DATABASE gx;
infra/minio/init.sh         # Create buckets: gx-datasets, gx-thumbnails, gx-exports
infra/registry/dronedb-registry.env  # HANGFIRE_COG_RETRY_COUNT=0 (Risk-06)
scripts/healthcheck.sh      # Polls all services, exits 0 only when all healthy
scripts/verify-jwt-algo.sh  # curl /.well-known/jwks.json → print alg (RS256 or HS256)
.github/workflows/ci.yml    # lint + typecheck + pytest + docker build
docs/INSTALL.md             # docker compose up guide
```

### Sprint 1 QA Gate (Binary)
```bash
# Must ALL pass before Sprint 2 starts:
python3 -c "import yaml; yaml.safe_load(open('docker-compose.yml')); print('YAML OK')"
grep ':latest' docker-compose.yml services/*/Dockerfile || echo "NO_LATEST OK"
grep 'dronedb/registry:2.3.1' docker-compose.yml
grep 'postgis' infra/postgres/init.sql
grep 'HANGFIRE_COG_RETRY_COUNT=0' infra/registry/dronedb-registry.env
curl -s http://localhost:5000/.well-known/jwks.json | jq '.keys[0].alg'  # document RS256 or HS256
```

### Security Blocker: No Credentials in Committed Files
All passwords/keys must use `${VAR}` interpolation from `.env` (gitignored).
In `docker-compose.yml`:
```yaml
# ❌ Wrong — gets committed to git
MINIO_ROOT_PASSWORD: minioadmin

# ✅ Correct — reads from .env at runtime
MINIO_ROOT_PASSWORD: ${MINIO_ROOT_PASSWORD}
```
Same for `infra/registry/dronedb-registry.env` — use `${MINIO_ROOT_USER}` not `minioadmin`.

### GDAL Apt vs Pip Version Mismatch
The `apt-get install libgdal-dev` on Debian Bookworm installs GDAL ≈ 3.6, but
`requirements.txt` may pin `gdal==3.8.5`. The pip wheel builds against the installed libgdal
and will fail if versions mismatch.

Solutions (pick one):
- Use `ghcr.io/osgeo/gdal:ubuntu-small-3.8.5` as base image (pre-built with matching version)
- Or pin `gdal==3.6.x` in requirements.txt to match apt-installed version
- Never use `gdal-bin` apt + mismatched pip gdal simultaneously

### pushing `.github/workflows/` Requires `workflow` PAT Scope
The classic PAT needs `repo` + `workflow` scopes to push CI files.
If only `repo` scope: push succeeds for all other files but fails for workflow files.
Workaround: push everything else first, add `workflow` scope to token, then push CI.

---

## Assessing an Existing Codebase (Legacy Migration Decision)

When the user has an old codebase and asks "is it useful or should we start fresh?", run:

```bash
# 1. Clone it
git clone <url> ~/projects/legacy-code && cd ~/projects/legacy-code

# 2. Check age and activity
git log --oneline --format='%ad %s' --date=short | head -20
git log --oneline | wc -l   # total commits

# 3. Check dependencies
cat package.json || cat requirements.txt

# 4. LOC breakdown
pygount --format=summary --folders-to-skip='.git,node_modules,dist' .

# 5. Read key source files
cat src/main.* | head -100
cat src/services/* | head -50
```

**Decision framework:**
- If the codebase is built on a proprietary/closed SDK (like `vasat-gms`, `mapsender`):
  **Start fresh.** The SDK is the load-bearing wall; you cannot swap it out without rewriting everything.
- Check for salvageable components: chunked uploaders, WebSocket reconnect patterns, 3D Tiles
  styling code. These port in 2-4 hours as reference implementations, not migrations.
- Tell the user clearly: "X is salvageable as reference, Y gets replaced entirely."

---

## Old Codebase → New Stack Migration Note (GX-GeoShare)

From `gx-geoshare-vue` (2024, Vue 3 + Quasar + vasat-gms proprietary SDK):

| Old | New | Reason |
|-----|-----|--------|
| `vasat-gms` SDK | DroneDB Registry | Proprietary → OSS |
| `vue-cesium` | Resium | Vue → React |
| Quasar | shadcn/ui + Tailwind | Framework swap |
| Vasat JWT auth | DroneDB Registry JWT | SDK gone |
| Leaflet browse map | Cesium (full 3D) | Purpose-built |
| `ChunkedFileUploader.ts` | Port logic, swap auth | Chunked logic is good |
| `socket.service.ts` | Port reconnect pattern | WS reconnect is good |
| `widgets/three-d/renderer.vue` | Port applyStyle() | 3D Tiles styling is good |

**Verdict:** Build fresh. Use old code as reference for 3 files only.
