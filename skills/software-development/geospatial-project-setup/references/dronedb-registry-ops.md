# DroneDB Registry v2.3.1 — Operational Reference

## Auth Endpoints (ALL form-encoded, NOT JSON)

DroneDB Hub uses `multipart/form-data` or `application/x-www-form-urlencoded` for ALL write endpoints.
JSON bodies return `{"error": "Value cannot be null."}` silently.

### Authenticate (get bearer token)
```bash
curl -X POST http://registry:5000/users/authenticate \
  -F "userName=admin" \
  -F "password=password123"
# Returns: {"username":"admin","token":"eyJ...","type":"Bearer"}
```
- Field names: `userName` (camelCase) and `password` (lowercase) — NOT `username`, NOT `Username`
- Default admin: `admin` / `password123` (seeded from `appsettings.json DefaultAdmin.Password`)
- WRONG: `curl -H "Content-Type: application/json" -d '{"username":"admin"}'` → 500 empty body

### Create Dataset
```bash
TOKEN=$(curl -sf -X POST http://registry:5000/users/authenticate \
  -F "userName=admin" -F "password=password123" | python3 -c "import sys,json; print(json.load(sys.stdin)['token'])")

curl -X POST http://registry:5000/orgs/public/ds \
  -H "Authorization: Bearer $TOKEN" \
  -F "Slug=my-dataset" \
  -F "Name=My Dataset"
# Returns: {"slug":"my-dataset","creationDate":"...","properties":{"entries":0,...}}
```
- Slug = URL-safe lowercase identifier, max 64 chars, required
- JSON body returns `{"error":"The Slug field is required.","noRetry":false}` → 400

### Upload File to Dataset
```bash
curl -X POST "http://registry:5000/orgs/public/ds/my-dataset/obj" \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@orthophoto.tif;type=image/tiff" \
  -F "path=orthophoto.tif"
# Returns: {"path":"orthophoto.tif","hash":"...","type":6,"size":...}
```
- `path` field is REQUIRED — omitting it returns `{"error":"Path cannot be empty. (Parameter 'path')","noRetry":false}` → 400
- `path` value = the filename within the dataset (can be same as filename)

### List Datasets
```bash
curl http://registry:5000/orgs/public/ds -H "Authorization: Bearer $TOKEN"
```

---

## Default Credentials
- Admin username: `admin`
- Admin email: `admin@example.com`  
- Admin password: `password123` (from `appsettings.json DefaultAdmin.Password`)
- Read from container: `sudo docker cp gx-registry:/data/appsettings.json /tmp/ && grep -A5 DefaultAdmin /tmp/appsettings.json`

## User Database Location
- `/data/identity.db` — SQLite, ASP.NET Identity schema
- Tables: `AspNetUsers`, `AspNetRoles`, `AspNetUserRoles`
- To inspect: `sudo docker cp gx-registry:/data/identity.db /tmp/ && python3 -c "import sqlite3; ..."` 
- Modify: copy out → `sudo chmod 666 /tmp/identity.db` → edit → copy back → restart container

## SPA Fallback = 500
The Registry container ships WITHOUT its Hub frontend (`index.html` missing in production builds).
Any route that falls through to the SPA handler raises:
```
System.InvalidOperationException: The SPA default page middleware could not return 
the default page '/index.html' because it was not found
```
This is **normal** for API calls. The API endpoints themselves work fine.
The SPA error manifests as HTTP 500 only when hitting unmapped routes.

## API Route Prefixes
- `/users/authenticate` — auth (form-encoded)
- `/orgs/{org}/ds` — list/create datasets
- `/orgs/{org}/ds/{slug}` — get dataset
- `/orgs/{org}/ds/{slug}/obj` — upload file (form-encoded + path field)
- `/orgs/{org}/ds/{slug}/tiles/{z}/{x}/{y}.png` — tile serving
- `/.well-known/jwks.json` — JWKS (JWT public keys)
- `/sys/features` — JSON feature flags (works without auth)
- `/version` — version string (plain text)
- Swagger: `/swagger/v1/swagger.json`

## Default Org
Single-instance deployments use `public` org. Check with:
```bash
curl http://registry:5000/orgs/public
# Returns: [{"slug":"public","name":"Public","isPublic":true,...}]
```

## Caddy Proxy Config
```
# Correct: strip /registry prefix before forwarding
handle_path /registry/* {
    reverse_proxy registry:5000
}
```
After Caddy strips `/registry`, the Registry receives the path without the prefix.
So frontend URL `http://HOST/registry/orgs/public/ds` → Registry gets `/orgs/public/ds`.

## Tiles URL Pattern (from gx-api tiles router)
```python
# WRONG — uses org_id from JWT (empty string for no-org users)
f"{REGISTRY_URL}/api/orgs/{org_id}/ds/{registry_ds_id}/tiles/{z}/{x}/{y}.png"

# CORRECT — hardcode "public" org
f"{REGISTRY_URL}/orgs/public/ds/{registry_ds_id}/tiles/{z}/{x}/{y}.png"
```

## RegistryClient Python Pattern
```python
# Auth: form-encoded, NOT json=
r = await client.post("/users/authenticate",
    data={"userName": username, "password": password})
token = r.json()["token"]

# Create dataset: form-encoded with Slug + Name
r = await client.post("/orgs/public/ds",
    data={"Slug": slug, "Name": name})

# Upload file: multipart + required path field
files = {"file": (filename, file_content, content_type)}
r = await client.post(f"/orgs/public/ds/{slug}/obj",
    files=files,
    data={"path": filename})
```

## Dataset Status Transition
The Registry does NOT push status updates back. The gx-api must explicitly set
`dataset.status = DatasetStatus.completed` after a successful non-DEM upload.
For DEM uploads (requires_vertical_datum=True), status stays `pending` until
the vertical datum is confirmed via PATCH endpoint.

## INSTANCE_TYPE Modes
- `INSTANCE_TYPE=0` — single-instance (no multi-tenancy), default public org, no registration
- `INSTANCE_TYPE=1` — multi-tenant (organizations, user registration)
