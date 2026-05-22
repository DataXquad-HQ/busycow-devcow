# Docker First-Deploy Pitfalls

Collected from GX-GeoShare first deploy (May 2026). These are real version mismatches
and package availability issues that block `docker compose up --build` on a fresh VM.
All were discovered iteratively — each fixed one at a time by reading the build error.

---

## 1. Docker Hub image tag format matters

- `dronedb/registry:2.3.1` → **NOT FOUND** on Docker Hub
- `dronedb/registry:v2.3.1` → ✅ correct (semver prefix `v` required)

**Rule:** Check available tags via Docker Hub API before committing any image tag:
```bash
curl -s "https://hub.docker.com/v2/repositories/OWNER/REPO/tags/?page_size=20" \
  | python3 -c "import json,sys; [print(t['name']) for t in json.load(sys.stdin)['results']]"
```

---

## 2. Python package versions must match system GDAL

`python:3.12-slim-bookworm` (Debian 12) ships GDAL **3.6.2** via apt.
Pinning `gdal==3.8.5` in requirements.txt fails because the Python wheel must match
the system `libgdal-dev` version exactly.

**Fix:** Check system GDAL version at image-build time, then pin to match:
```bash
sudo docker run --rm python:3.12-slim-bookworm bash -c \
  'apt-get update -qq && apt-get install -y -qq libgdal-dev && gdal-config --version'
# → 3.6.2  (Debian bookworm)
# → 3.10.x (Debian trixie)
```
Then set `gdal==3.6.2` (or whatever the system version is) in requirements.txt.

---

## 3. npm package versions that do not exist

Crew agents often pin packages to versions that were never published:

| Package | Pinned version | Actual latest | Fix |
|---------|----------------|---------------|-----|
| `vite-plugin-cesium` | `^1.3.0` | `1.2.23` | Change to `^1.2.23` |
| `obj2gltf` | `3.1.10` | `3.2.0` | Change to `3.2.0` |
| `py3dtiles` | `6.0.0` | `12.1.1` | Change to `12.1.1` |

**Rule:** Before committing any pinned version for a new package, verify it exists:
```bash
npm show <package> versions --json | python3 -c "import json,sys; v=json.load(sys.stdin); print('Latest:', v[-1])"
# or
pip index versions <package> 2>/dev/null | head -1
```

---

## 4. `pdal` is not in Debian trixie apt

`apt-get install -y pdal python3-pdal` returns `E: Unable to locate package pdal` on
Debian 13 (trixie). PDAL is available via conda but NOT standard apt on trixie.

**Options:**
1. **Skip for demo deploy** — remove pdal from Dockerfile; LAS/LAZ worker task won't run
   but all other features work. Point cloud upload is still accepted; conversion just queues.
2. **Use PDAL Docker image as base** — `FROM pdal/pdal:latest` instead of `python:3.12-slim`
3. **Build from source** — complex, adds 10+ min to build time

For MVP demo/staging: option 1. For production: option 2.

---

## 5. `pdal` Python bindings require PDAL C++ library at build time

Even `pip install pdal` fails without PDAL C++ headers (`libpdal-dev`):
```
CMake configuration failed
*** CMake configuration failed
ERROR: Failed building wheel for pdal
```

The pip `pdal` package is a thin wrapper that calls CMake to compile against system PDAL.
Without `libpdal-dev` installed first, pip cannot build it.

**Fix for worker Dockerfile (Option A — skip for demo):**
```dockerfile
# Remove entirely for initial deploy:
# RUN pip install --no-cache-dir pdal
```

**Fix for worker Dockerfile (Option B — full PDAL support):**
```dockerfile
FROM pdal/pdal:latest AS pdal-base
FROM python:3.12-slim AS final
COPY --from=pdal-base /usr/lib/libpdal* /usr/lib/
COPY --from=pdal-base /usr/include/pdal /usr/include/pdal
RUN pip install pdal
```

---

## 6. `package-lock.json` must be in the repo for `npm ci` to work

`npm ci` (used in Dockerfiles for reproducible builds) requires `package-lock.json`.
If the file is missing (gitignored or never generated), the Docker build fails:
```
npm error aliases: clean-install, ic, install-clean
npm error Run "npm help ci" for more info
```

**Fix:** Generate `package-lock.json` locally and commit it:
```bash
cd services/frontend
npm install --package-lock-only
git add package-lock.json
git commit -m "chore: add package-lock.json for Docker build"
```

Note: `npm install --package-lock-only` will fail if any dependency version doesn't exist
(see pitfall 3 above) — fix version pins first.

---

## 7. GCP firewall: only tags-based rules open ports

On GCP VMs with `http-server` + `https-server` tags:
- Port 80 is open (http-server tag)
- Port 443 is open (https-server tag)
- Port 3001 is NOT open by default

If `gcloud compute firewall-rules create` returns `insufficient authentication scopes`,
the VM's service account lacks firewall edit permission. Workaround: **change Caddy to
listen on port 80** (already open):

```yaml
# docker-compose.yml
caddy:
  ports:
    - "80:80"   # was "3001:3001"
```
```
# Caddyfile
:80 {          # was :3001
```

Access the app at `http://VM_PUBLIC_IP` (no port needed).

---

## 8. `VITE_API_URL` must be baked at Docker build time, not runtime

Vite reads `VITE_*` env vars at **build time** (when `npm run build` runs), not runtime.
Setting them in `docker-compose.yml` under `environment:` only affects the running container's
OS environment — it has NO effect on the already-compiled JS bundle.

**Wrong (silently ignored at runtime):**
```yaml
frontend:
  environment:
    VITE_API_URL: http://YOUR_VM_IP  # ← This does nothing for bundled JS
```

**Correct (baked into the JS bundle):**
```dockerfile
# services/frontend/Dockerfile
ARG VITE_API_URL=http://localhost
ARG VITE_CESIUM_ION_TOKEN=
ENV VITE_API_URL=$VITE_API_URL
ENV VITE_CESIUM_ION_TOKEN=$VITE_CESIUM_ION_TOKEN
RUN npm run build    # ← reads ENV vars HERE
```
```yaml
# docker-compose.yml
frontend:
  build:
    args:
      VITE_API_URL: http://YOUR_VM_IP   # ← passes through ARG → ENV at build
      VITE_CESIUM_ION_TOKEN: ${CESIUM_ION_TOKEN:-}
```

**Rule:** For any Vite app in Docker, always add `ARG`/`ENV` pairs in the Dockerfile
BEFORE `RUN npm run build`. Never rely on runtime `environment:` for `VITE_*` vars.

---

## 9. `VITE_API_URL` must NOT end with `/api`

All `gxClient.ts` calls use full paths like `/api/v1/projects`. If `VITE_API_URL`
ends with `/api`, axios produces double-prefixed URLs like `http://host/api/api/v1/projects`.

```
WRONG:  VITE_API_URL=http://YOUR_VM_IP/api   → /api/api/v1/projects  (404)
RIGHT:  VITE_API_URL=http://YOUR_VM_IP        → /api/v1/projects      (200)
```

Align with `.env.example` (the source of truth), not with whatever the crew put in
`docker-compose.yml` environment block.

---

## 10. Default database must be created before running Alembic migrations

PostgreSQL images create a database matching `POSTGRES_DB` env var, but if that var
is set to `postgres` (the default), the app database (e.g. `gx`) does not exist.

Alembic will fail with:
```
FATAL: database "gx" does not exist
```

**Fix (run after containers start):**
```bash
source .env
sudo docker exec gx-postgres psql -U $POSTGRES_USER -c "CREATE DATABASE gx;"
sudo docker exec -i gx-postgres psql -U $POSTGRES_USER -d gx < infra/postgres/init.sql
sudo docker exec gx-api alembic upgrade head
```

Or set `POSTGRES_DB=gx` in the compose file so PostgreSQL creates it automatically.

---

## 12. PostgreSQL superuser is `POSTGRES_USER`, not `postgres`

When the `postgres:16-alpine` image is configured with `POSTGRES_USER=gxadmin`, the
default `postgres` superuser is **not created**. Connecting as `postgres` returns:
```
FATAL: role "postgres" does not exist
```

Always connect using `$POSTGRES_USER` against the `postgres` maintenance database:
```bash
source .env
# Connect to maintenance DB (always exists):
sudo docker exec -e PGPASSWORD="$POSTGRES_PASSWORD" gx-postgres \
  psql -U "$POSTGRES_USER" -d postgres -c "\l"

# Create app database:
sudo docker exec -e PGPASSWORD="$POSTGRES_PASSWORD" gx-postgres \
  psql -U "$POSTGRES_USER" -d postgres -c "CREATE DATABASE gx;"
```

**Rule:** Never assume the `postgres` role exists. Always use the value of `POSTGRES_USER`.
Also note: `PGPASSWORD` must be set as an env var on the docker exec command, not via bash
variable interpolation in the psql `-c` string.

---

## 13. Alembic migration fails on pre-existing PostgreSQL ENUMs

When an Alembic migration creates a PostgreSQL ENUM type using `sa.Enum(...).create(checkfirst=True)`,
it may still fail with `DuplicateObject: type "dataset_status" already exists` if the migration
was run partially before (e.g. a previous attempt that failed mid-transaction left the type behind).

Root cause: SQLAlchemy 2.0.36 fires a `before_create` event on `op.create_table()` that attempts
to create the ENUM again, even when the column uses `create_type=False`. The `checkfirst=True`
on the separate `.create()` call runs in the same transaction and fails atomically.

**Fix — use `op.execute()` with a PL/pgSQL DO block (idempotent):**
```python
# In the Alembic upgrade() function, BEFORE op.create_table():
op.execute(
    "DO $$ BEGIN "
    "CREATE TYPE dataset_status AS ENUM ('pending','processing','completed','failed'); "
    "EXCEPTION WHEN duplicate_object THEN null; "
    "END $$;"
)
dataset_status = postgresql.ENUM(   # ← use postgresql.ENUM, NOT sa.Enum
    "pending", "processing", "completed", "failed",
    name="dataset_status",
    create_type=False,               # ← critical: prevents the before_create event
)
```

Then use `dataset_status` variable directly in `op.create_table()` for the status column.

**Why `postgresql.ENUM` not `sa.Enum`:** `sa.Enum` fires the `before_create` event even when
`create_type=False`; `postgresql.ENUM` does not. This is a SQLAlchemy 2.0.36 quirk.

**Recovery if migration is stuck:**
```bash
source .env
# Drop the stray type left by partial run:
sudo docker exec -e PGPASSWORD="$POSTGRES_PASSWORD" gx-postgres \
  psql -U "$POSTGRES_USER" -d gx -c "DROP TYPE IF EXISTS dataset_status;"
# Then copy fixed migration into container and retry:
sudo docker cp services/gx-api/alembic/versions/001_initial_schema.py \
  gx-api:/app/alembic/versions/001_initial_schema.py
sudo docker exec gx-api alembic upgrade head
```

---

## 14. FastAPI raises `AssertionError: Status code 204 must not have a response body`

FastAPI 0.115.0 raises this assertion at startup (import time) when a `@router.delete`
endpoint has `status_code=status.HTTP_204_NO_CONTENT` AND either:
- A non-`Response` return type annotation (`-> None` causes the issue in some versions)
- `response_class=Response` combined with `-> None` in certain FastAPI builds

**Quickest fix — change 204 to 200 on delete endpoints:**
```python
# Before (causes AssertionError):
@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item(...) -> None:

# After (works reliably):
@router.delete("/{id}", status_code=status.HTTP_200_OK)
async def delete_item(...) -> None:
    ...
    return {"deleted": True}
```

**Batch-fix all delete endpoints in a router directory:**
```python
import glob, re
for fname in glob.glob("services/gx-api/app/routers/*.py"):
    content = open(fname).read()
    fixed = content.replace(
        "status_code=status.HTTP_204_NO_CONTENT",
        "status_code=status.HTTP_200_OK"
    )
    if fixed != content:
        open(fname, "w").write(fixed)
        print(f"Fixed: {fname}")
```

Then copy fixed files into the running container and restart:
```bash
sudo docker cp services/gx-api/app/routers/. gx-api:/app/app/routers/
sudo docker restart gx-api
```

---

## 15. `docker compose up -d` does NOT reload env vars — use `--force-recreate`

After adding or changing environment variables in `.env` or `docker-compose.yml`,
running `docker compose up -d` reuses the existing container if it is still running.
The container environment is **not updated** — new env vars are silently ignored.

**Symptom:** You add `JWT_SECRET` to `.env`, restart with `docker compose up -d`, check
`docker logs gx-api` and still see the old warning (`JWT_SECRET not set`).

**Fix:** Always use `--force-recreate` when you change env vars:
```bash
sudo docker compose up -d --force-recreate gx-api
```

This stops and recreates the container from scratch, injecting the current env.

**Rule:** After any change to `.env` or a service's `environment:` block in
`docker-compose.yml`, always `--force-recreate` that service. `docker compose restart`
is also insufficient — it does not re-evaluate compose file changes.

---

## 16. `docker-compose.yml` `environment:` block must explicitly list env vars from `.env`

Docker Compose does NOT automatically pass all variables from `.env` into a service's
environment. They are only available for **variable substitution** in the compose file
(`${MY_VAR}`). To actually inject a variable into the container, it must be listed
explicitly in the service's `environment:` block:

```yaml
# .env contains: JWT_SECRET=abc123
services:
  gx-api:
    environment:
      # This WORKS — substituted from .env and set in container env:
      JWT_SECRET: ${JWT_SECRET}
      # This does NOT work — JWT_SECRET is NOT in the container even if it's in .env:
      # (omitting it means the container never sees it)
```

**Failure pattern (GX-GeoShare):** `JWT_SECRET` was added to `.env` but not to the
`gx-api` `environment:` block → FastAPI never saw it → `auth mode: NONE` → redirect loop.

**Fix:** Add both `JWT_ALGORITHM` and `JWT_SECRET` to the `environment:` block, then
`--force-recreate` the service.

---

## 18. Tailwind CSS config files must be explicitly COPY'd in the Dockerfile

Tailwind v3 requires `tailwind.config.js` and `postcss.config.js` to be present
at build time (`npm run build`). If these files are missing from the Docker build
context, the bundled CSS will contain the raw `@tailwind` directives as literal text
instead of the generated utility classes — the app loads but has **zero styling**.

**Symptom:** App renders with unstyled HTML — all text is black/default, no background
colours, no card shadows, no spacing. The built `.css` file literally starts with:
```
@tailwind base;@tailwind components;@tailwind utilities;
```
instead of minified Tailwind utilities.

**Root cause:** Dockerfile only copies `src/`, `package.json`, `vite.config.ts` and
`index.html` — the Tailwind/PostCSS configs are left out:
```dockerfile
# Missing lines in Dockerfile builder stage:
COPY tailwind.config.js ./    # ← not copied → Vite/PostCSS can't find it
COPY postcss.config.js ./     # ← not copied → PostCSS skips Tailwind plugin
```

**Fix:** Add both COPY lines to the Dockerfile builder stage:
```dockerfile
COPY tsconfig*.json ./
COPY vite.config.ts ./
COPY tailwind.config.js ./    # ← add this
COPY postcss.config.js ./     # ← add this
COPY index.html ./
COPY src ./src
```

**Also verify:** `src/index.css` must contain the three Tailwind directives:
```css
@tailwind base;
@tailwind components;
@tailwind utilities;
```
And `src/main.tsx` (or `main.ts`) must import it:
```ts
import './index.css';
```

**Detection:** After Docker build, check if the compiled CSS is raw directives or
real utilities:
```bash
sudo docker exec <frontend-container> head -c 200 \
  $(sudo docker exec <container> find /app/dist -name '*.css' | head -1)
# Bad:  @tailwind base;@tailwind components;@tailwind utilities;
# Good: *,::after,::before{box-sizing:border-box;...}
```

---

## 17. Post-login redirect loop — JWT algorithm mismatch

**Symptom:** Login succeeds (returns a token), user is redirected to `/projects`, which
immediately redirects back to `/login`. Loop repeats indefinitely.

**Root cause chain:**
1. Frontend auth backend (e.g. DroneDB) signs JWTs with **HS256** using a shared secret
2. FastAPI defaults to RS256 and tries to fetch JWKS from the registry
3. JWKS endpoint returns HTML (not valid JWKS JSON) → FastAPI sets `auth mode: NONE`
4. Every authenticated API call returns 401
5. Axios interceptor catches 401 → calls `logout()` → clears `isAuthenticated`
6. React `RequireAuth` sees unauthenticated → redirects to `/login`

**Diagnosis:** Check FastAPI startup logs:
```bash
sudo docker logs gx-api 2>&1 | grep -i 'auth mode'
# Bad:  Auth mode: NONE — JWKS unavailable and JWT_SECRET not set
# Good: Auth mode: HS256 (shared secret from JWT_SECRET env var)
```

**Fix (DroneDB + FastAPI):**
1. Extract the shared secret from the registry container (see dronedb-registry-ops.md)
2. Add to `.env`: `JWT_ALGORITHM=HS256` and `JWT_SECRET=<secret>`
3. Add both to the FastAPI service `environment:` block in `docker-compose.yml`
4. Force-recreate: `sudo docker compose up -d --force-recreate gx-api`
5. Verify: `sudo docker logs gx-api | grep 'auth mode'` → should show HS256


TypeScript's compiler (`tsc --noEmit`) checks type compatibility but NOT module
resolution at the bundler level. Rollup (used by Vite) is stricter:

- `export default Foo` + `import { Foo } from './Foo'` → **Rollup error**, `tsc` passes
- This is the most common crew-generated import mismatch

**Detection:** Run `npx vite build` locally (not just `tsc --noEmit`) before committing.
Or during Docker build watch for:
```
"Foo" is not exported by "src/viewer/layers/Foo.tsx", imported by "src/pages/Bar.tsx"
```

**Fix options:**
- Add named export: `export { Foo }; export default Foo;` in the source file
- Change import to default: `import Foo from './Foo'` in the consuming file

Prefer adding the named export (backward-compatible) over changing all import sites.
