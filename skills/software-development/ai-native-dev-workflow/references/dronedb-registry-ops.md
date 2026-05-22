# DroneDB Registry — Ops Reference

Collected from GX-GeoShare deploy (May 2026). Applies to any project using
`dronedb/registry:v2.3.1` (ASP.NET Core + SQLite identity + MinIO backend).

---

## Image Tag

- `dronedb/registry:v2.3.1` ← correct (semver `v` prefix required)
- `dronedb/registry:2.3.1` ← NOT found on Docker Hub

---

## Authentication API

DroneDB Registry does NOT expose a `/api/login` endpoint.
The real endpoint is:

```
POST /users/authenticate
Content-Type: multipart/form-data
Fields: Username (capital U), Password (capital P)
```

**curl example:**
```bash
curl -s -X POST http://localhost:5000/users/authenticate \
  -F 'Username=admin' \
  -F 'Password=password123'
# Returns: {"username":"admin","token":"eyJ...","expires":1779588860}
```

**Swagger:** Available at `/swagger/v1/swagger.json` — use this to discover the
actual API shape if anything is unclear.

### Pitfall: JSON body doesn't work
Sending `{"username": "admin", "password": "..."}` as JSON returns:
```json
{"error":"Value cannot be null. (Parameter 'userName')","noRetry":false}
```
The field name in JSON is `userName` (camelCase), but the documented form uses
`Username` (capitalised). **Always use multipart/form-data — it's the only
format confirmed to work.**

### Pitfall: Email vs Username
DroneDB authenticates by **username string**, not email.
- `Username=admin` → ✅ token returned
- `Username=admin@example.com` → `{"error":"Unauthorized"}`

If your login UI labels the field "Email" but sends the value as `Username` to
DroneDB, users who type their email will get 401. The field must be labelled
"Username" and typed as `type="text"` (not `type="email"`).

**Double-pitfall — browser blocks username input when type="email":** If the crew
generates `<input type="email" ...>`, the browser enforces email format validation at
the input level — typing a plain username like `admin` shows a browser error before
the form even submits. Fix both the label AND the input type:
```tsx
// Wrong (crew often generates this):
<input type="email" autoComplete="username" ... />

// Correct for DroneDB:
<input type="text" autoComplete="username" ... />
```
Crew agents generate `type="email"` because the component state variable is often
named `email`. Always audit login page input types when integrating with any auth
backend that uses username (not email) as the primary login key.

### Pitfall: Shell variable expansion mangles JWT tokens
When extracting a token via command substitution and immediately using it in a
`curl -H "Authorization: Bearer $TOKEN"` call, shell expansion can truncate or
corrupt the token string (especially in long pipelines). This causes:
```
HS256 JWT validation failed: Invalid header string: Unterminated string starting at: line 1 column 2
```

**Fix:** Use Python for any API call that embeds a JWT token:
```python
import subprocess, json, urllib.request

result = subprocess.run(
    ['sudo','docker','exec','gx-registry','curl','-s','-X','POST',
     'http://localhost:5000/users/authenticate','-F','Username=admin','-F','Password=password123'],
    capture_output=True, text=True
)
token = json.loads(result.stdout)['token']

req = urllib.request.Request(
    'http://localhost/api/v1/projects',
    headers={'Authorization': f'Bearer {token}'}
)
with urllib.request.urlopen(req) as resp:
    print(json.loads(resp.read().decode()))
```

---

## Default Admin Account

DroneDB Registry seeds a default admin on first startup from `appsettings.json`:

| Field | Value |
|-------|-------|
| Username | `admin` |
| Email | `admin@example.com` |
| Password | `password123` |

The config lives inside the container at `/data/appsettings.json`.
Extract the actual default password (masked by `docker exec env`):

```bash
sudo docker cp gx-registry:/data/appsettings.json /tmp/appsettings.json
python3 -c "import json; d=json.load(open('/tmp/appsettings.json')); \
  print(d['AppSettings']['DefaultAdmin']['Password'])"
```

**Security:** Change this password immediately in production via the DroneDB
Hub UI at `http://<host>/registry/` → Account Settings.

---

## Identity Database

DroneDB uses **ASP.NET Identity** backed by SQLite (`/data/identity.db`):

- Users table: `AspNetUsers` (columns: `Id`, `UserName`, `Email`, `EmailConfirmed`, `PasswordHash`, ...)
- Roles: `AspNetRoles`, `AspNetUserRoles`

To inspect users (no sqlite3 inside container — copy to host first):
```bash
sudo docker cp gx-registry:/data/identity.db /tmp/identity.db
# ensure sqlite3 is installed: sudo apt-get install -y sqlite3
sqlite3 /tmp/identity.db 'SELECT Id, UserName, Email FROM AspNetUsers;'
```

---

## Caddy Proxy Configuration

When Caddy fronts DroneDB Registry, strip the path prefix so DroneDB sees its
own URL scheme:

```
# Caddyfile
handle_path /registry/* {
    reverse_proxy registry:5000
}
```

`handle_path` strips `/registry` before proxying (Caddy built-in behaviour).
So a frontend call to `/registry/users/authenticate` reaches DroneDB as
`/users/authenticate` — which is the correct endpoint path.

**Do NOT use `handle` (without `_path`)** for the registry block — it preserves
the prefix and DroneDB returns 404 on all API calls.

---

## JWT Integration with FastAPI (HS256 shared-secret)

DroneDB Registry signs JWTs with **HS256** using a randomly-generated shared secret
stored in `/data/appsettings.json` → `AppSettings.Secret`.

When a FastAPI app validates these JWTs, it must be configured for HS256:

### 1. Extract the secret from the container
```bash
sudo docker cp gx-registry:/data/appsettings.json /tmp/appsettings.json
python3 -c "import json; d=json.load(open('/tmp/appsettings.json')); \
  print(d['AppSettings']['Secret'])"
# Example: snmSGyRqTMW7VM810u7uhvR5oPL3DnJeJPJOR09vY9biqXXCLZd2XoWeRfS16x72
```

### 2. Add to project `.env`
```bash
echo 'JWT_ALGORITHM=HS256' >> .env
echo 'JWT_SECRET=<secret from above>' >> .env
```

### 3. Expose to FastAPI via `docker-compose.yml`
The `.env` file alone is NOT enough — the compose `environment:` block for the API
service must explicitly list the vars:

```yaml
services:
  gx-api:
    environment:
      REGISTRY_URL: http://registry:5000
      JWT_ALGORITHM: HS256          # ← must be explicit here
      JWT_SECRET: ${JWT_SECRET}     # ← reads from .env at compose up time
```

### 4. Force-recreate to pick up env changes
`docker compose up -d` reuses the existing container and does NOT reload env vars.
Only `--force-recreate` rebuilds the container env from scratch:

```bash
sudo docker compose up -d --force-recreate gx-api
```

Verify in API logs:
```
INFO [app.core.auth] Auth mode: HS256 (shared secret from JWT_SECRET env var)
```

### Failure mode: redirect loop after login
Symptom: User logs in successfully, is redirected to `/projects`, which immediately
redirects back to `/login` in an infinite loop.

Root cause chain:
1. FastAPI configured for RS256 → tries JWKS fetch → DroneDB's `/.well-known/jwks.json`
   returns HTML (not real JWKS) → `auth mode: NONE`
2. Every API call returns 401
3. Axios interceptor catches 401 → calls `logout()` → clears `isAuthenticated`
4. React router `RequireAuth` sees `isAuthenticated=false` → redirects to `/login`

Fix: configure FastAPI for HS256 with the DroneDB shared secret (steps 1–4 above).

---

## JWT Claims — No `org_id` in DroneDB Tokens

DroneDB JWTs contain only:
```json
{
  "unique_name": "<user-uuid>",
  "admin": true,
  "nbf": ..., "exp": ..., "iat": ...
}
```

There is **no `org_id` claim**. Any FastAPI endpoint that gates on `org_id` will
return 403 for all DroneDB-authenticated users.

### Pitfall: `_org_id()` guard blocks all requests

Crew-generated FastAPI routers sometimes include an `_org_id()` helper that raises
HTTP 403 if the org claim is empty:

```python
# ⚠️ This breaks with DroneDB JWTs — org_id is always ""
def _org_id(request: Request) -> str:
    org_id = getattr(request.state, "org_id", None) or ""
    if not org_id:
        raise HTTPException(status_code=403, detail="Token does not include an organisation claim")
    return org_id
```

**Symptom:** Project list works (has a permissive version), but dataset endpoints
return HTTP 403 `"Token does not include an organisation claim"`.

**Fix — allow empty org_id (single-tenant / no-org mode):**
```python
def _org_id(request: Request) -> str:
    """Return org_id from token. Empty string allowed (no-org / single-tenant mode)."""
    return getattr(request.state, "org_id", None) or ""
```

**Consistency check:** The `projects.py` router already uses `org_id = request.state.org_id or ""`
without raising — `datasets.py` and any other routers must match this pattern.

---

## Dataset Creation — Registry Call is Optional

When the crew wires `create_dataset` to call DroneDB Registry's `/api/v1/projects/{id}/datasets`
endpoint, this will return HTTP 500 because DroneDB's dataset API uses a completely
different URL pattern (`/orgs/{orgSlug}/ds`).

**Symptom:** `POST /api/v1/projects/{id}/datasets` returns 502:
```json
{"detail": "Registry rejected dataset creation: Registry returned 500: "}
```

**Fix — make the registry call optional (graceful degradation):**
```python
try:
    registry_response = await registry.create_dataset(
        project_id=str(project.id),
        name=body.name,
        description=body.description or "",
    )
except RegistryError:
    # Registry unavailable or doesn't support this call — continue without registry ID
    registry_response = {}
```

The dataset is still created in PostgreSQL with `registry_ds_id=None`. File upload,
Cesium viewer, and annotations all work without a registry-side dataset record.

---

## User Registration

- DroneDB Hub has its own web UI with registration support
- `ShowRegistrationLink: true` in `appsettings.json` exposes the link
- Access via: `http://<host>/registry/` (the Hub SPA)
- GX-GeoShare's own frontend has **no registration page** — users must
  register at the DroneDB Hub URL or be created by an admin

---

## Swagger Discovery

All API endpoints are documented at:
```
GET http://localhost:5000/swagger/v1/swagger.json
```

Quick path listing:
```bash
sudo docker exec gx-registry curl -s http://localhost:5000/swagger/v1/swagger.json \
  | python3 -c "import sys,json; d=json.load(sys.stdin); \
    [print(k) for k in d['paths'].keys()]"
```

---

## Container Name in This Project

```
Container: gx-registry
Internal port: 5000
External port: 5000 (mapped in docker-compose.yml)
Data volume: registry_data:/registry
Identity DB: /data/identity.db  (inside container)
Registry DB: /data/registry.db  (inside container)
Config: /data/appsettings.json  (inside container)
```
