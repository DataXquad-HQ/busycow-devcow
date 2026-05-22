# DroneDB Registry v2.3.1 — Verified API Reference

Confirmed working against `gx-registry` container (`dronedb/registry:v2.3.1`) on 2026-05-18.

**CRITICAL:** ALL endpoints use form-encoded bodies. JSON bodies return 400.

## Auth

```bash
# Form-encoded only — JSON returns 400 "field is required"
curl -s -X POST http://YOUR_VM_IP:5000/users/authenticate \
  -d 'userName=admin&password=password123'
# Response: {"token":"Bearer eyJ...", "user": {...}}
# Note: "userName" camelCase, not "username"
# Strip "Bearer " prefix when using token in subsequent requests
```

## Dataset Create

```bash
TOKEN="eyJ..."
# 201 on success, 400 "Dataset with this slug already exists" on collision (treat as 409)
curl -s -X POST http://YOUR_VM_IP:5000/orgs/public/ds \
  -H "Authorization: Bearer $TOKEN" \
  -d "Slug=my-dataset&Name=My Dataset"
# Response 201: {"slug": "my-dataset", "name": "My Dataset", ...}
# Response 400: {"error": "Dataset with this slug already exists", "noRetry": false}
```

Slug derivation: `name.lower().replace(" ", "-").replace("/", "-")[:64]`

## File Upload

```bash
TOKEN="eyJ..."
SLUG="my-dataset"
# "path" field is REQUIRED — missing it returns 400 silently
curl -s -X POST http://YOUR_VM_IP:5000/orgs/public/ds/$SLUG/obj \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@/path/to/file.tif" \
  -F "path=file.tif"
# Response 201: {"jobId": "...", ...} or {} on some versions
```

## Dataset Status

```bash
TOKEN="eyJ..."
curl -s -H "Authorization: Bearer $TOKEN" \
  http://YOUR_VM_IP:5000/orgs/public/ds/my-dataset
# Response: {"slug": "...", "status": "ready", "size": 12345, "entries": 1, ...}
```

## Tile Serving

```
GET /orgs/public/ds/{slug}/tiles/{z}/{x}/{y}.png
Authorization: Bearer {token}
```

Note: tile proxy in `app/routers/tiles.py` must use `"public"` as org slug hardcoded — NOT `org_id` (which is `""` for single-tenant users).

## RegistryClient Python Pattern

```python
# Correct: form-encoded auth
r = await c.post("/users/authenticate", data={"userName": username, "password": password})
token = r.json().get("token", "").removeprefix("Bearer ").strip()

# Correct: form-encoded dataset create
r = await client.post("/orgs/public/ds", data={"Slug": slug, "Name": name})

# Correct: multipart upload with path field
r = await client.post(
    f"/orgs/public/ds/{slug}/obj",
    files={"file": (filename, file_content, content_type)},
    data={"path": filename},  # REQUIRED
)
```

## Known Behaviours

- Registry runs as API-only binary — `/index.html` returns 500 (no SPA frontend)
- Single-instance mode: only `public` org pre-created
- 400 "Dataset with this slug already exists" = treat as 409, reuse slug
- `noRetry: false` in error body means client should retry (but DroneDB slugs are idempotent — reuse is fine)
- Token expiry: unknown; `RegistryClient._token` is reset on container restart (singleton is recreated)
- DroneDB stores files in its own internal MinIO bucket, not `gx-minio`
