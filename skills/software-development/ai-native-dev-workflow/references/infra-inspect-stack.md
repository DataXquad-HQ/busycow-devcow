# InfraInspect Stack Reference
## Status: Sprints 1–20 COMPLETE (May 2026)

## Critical Runtime Notes
- **System pip required** — `sudo python3.10 -m pip install sse-starlette mlflow ultralytics` (NOT `--user`, which fails in venv context)
- **Admin user** — `admin@infra.tw / Admin1234!` must be registered + role-elevated after any DB wipe (not in default seed)
- **Caddy sync** — ALWAYS two-step: `rsync dist/` then `rsync dist/infra/` to caddy/infra-inspect/ (Cesium subdir fix)
- **MLflow** — runs on port 5001 via nohup (SQLite backend: `infra-inspect/mlflow.db`, artifacts: `infra-inspect/mlruns/`)

---

# InfraInspect Stack Reference (original)

Built during May 2026 sprint chain. Reference for future sessions.

## Project Paths
- Project root: `/home/hunter_lin/projects/infra-inspect/`
- Backend: `/home/hunter_lin/projects/infra-inspect/backend/` (FastAPI, port 8001)
- Frontend: `/home/hunter_lin/projects/infra-inspect/src/` (Vite+React+TS+Tailwind)
- PRD dir: `/home/hunter_lin/projects/infra-inspect-prd/`
- Crew scripts: `/home/hunter_lin/projects/infra-inspect-prd/crew_sprint{2-8}.py`
- Dev output: `/home/hunter_lin/projects/infra-inspect-prd/dev-output/`
- Caddy static: `/home/hunter_lin/projects/gx-geoshare/services/caddy/infra-inspect/`
- App URL: `http://YOUR_VM_IP/infra/` (served via GeoShare Caddy)

## Docker Services (docker-compose.yml at project root)
- `infra-postgres`: postgres:15-alpine, DB=infra_inspect, user=infra_user, pass=infra_pass
  **mapped port: 5433** (not 5432 — conflicts with GeoShare postgres on 5432)
- `infra-redis`: redis:7-alpine
- `infra-minio`: minio/minio, console port 9001
- `infra-api`: FastAPI backend (build ./backend), port 8001

## Local Dev (outside docker)
```bash
# Start infra-postgres/redis/minio
sudo docker compose up -d infra-postgres infra-redis infra-minio

# Source backend env (localhost URLs, correct port)
source /home/hunter_lin/projects/infra-inspect/backend/.env

# Run migration
cd /home/hunter_lin/projects/infra-inspect/backend
alembic upgrade head

# Start API
uvicorn app.main:app --host 0.0.0.0 --port 8001
```

## Backend .env (at backend/.env)
```
DATABASE_URL=postgresql+asyncpg://infra_user:infra_pass@localhost:5433/infra_inspect
MINIO_ENDPOINT=localhost:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin
SECRET_KEY=infra-inspect-dev-secret
```
**Always source this before running alembic or uvicorn from the host.**

## Caddy Proxy Config (added to GeoShare Caddyfile)
```
# InfraInspect API proxy (add BEFORE handle_path /infra/*)
handle /infra/api/* {
    uri strip_prefix /infra/api
    reverse_proxy host.docker.internal:8001
}

# InfraInspect static files
handle_path /infra/* {
    root * /srv/infra-inspect
    file_server
    try_files {path} /index.html
}
```

## Frontend Build & Deploy
```bash
cd /home/hunter_lin/projects/infra-inspect
npm run build
cp -r dist/. /home/hunter_lin/projects/gx-geoshare/services/caddy/infra-inspect/
```

## Vite Config (base path critical)
```ts
// vite.config.ts
export default defineConfig({ plugins: [react()], base: '/infra/' })

// src/router.tsx — basename must match (no trailing slash)
createBrowserRouter([...], { basename: '/infra' })
```

## API Client Base URL
```ts
// src/api/infraClient.ts
baseURL: '/infra/api/v1'  // relative — works via Caddy proxy
```

## Sprint Status (as of May 2026)
- Sprint 1: ✅ Frontend mock (5 pages, 10 mock bridges, live at /infra/)
- Sprint 2: ✅ Backend foundation (7 models, Alembic, stubs, docker-compose)
- Sprints 3-8: 🔄 Chain running

## Models (7 SQLAlchemy models)
bridges, inspections, orthographic_views, defects, defect_history, inspection_reports, health_score_logs

## Health Score Formula
```python
penalty = v1*2 + v2*5 + v3*12 + v4*22 + v5*40
score = max(0.0, min(100.0, 100.0 - penalty))
status = "healthy" if score >= 75 else "warning" if score >= 50 else "critical"
```

## Test Credentials
- Email: twc.inspector@example.com
- Password: TWCtest2026!
