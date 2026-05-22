# GX-GeoShare: CrewAI UX Review Crew Pattern

## Overview

A 3-agent CrewAI crew for end-to-end user journey testing of GX-GeoShare.
Acts as a combined human review team + automated Playwright tester.

Validated architecture: `crew_ux_review.py` (2026-05-18)

---

## Auth Discovery (Critical for Test Setup)

**AUTH_PROVIDER=dronedb** (default in gx-api). This means:
- `/auth/register` returns `{"detail": "Not Found"}` — local registration is **disabled**
- `/auth/login` returns `{"detail": "Local auth is not enabled."}`
- Test users MUST be created via DroneDB Registry admin API before Playwright runs

### Create test user via DroneDB Registry:
```bash
# Step 1: Get admin token (Registry runs at localhost:5000)
ADMIN_TOKEN=$(curl -s -X POST http://localhost:5000/users/authenticate \
  -F 'Username=admin' \
  -F 'Password=password123' \
  | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('token',''))")

# Step 2: Check if test user already exists
curl -s -X POST http://localhost:5000/users/authenticate \
  -F 'Username=ux_tester' -F 'Password=UxTest123!'

# Step 3: Create user if needed (check Registry Swagger for exact endpoint)
# Registry Swagger: http://localhost:5000/swagger/v1/swagger.json
# Typical: POST /users with Bearer token auth
```

### Enable local auth temporarily (alternative):
```bash
# Option B: temporarily switch to dual auth mode
sudo docker exec gx-api env AUTH_PROVIDER=dual
# OR edit .env: AUTH_PROVIDER=dual and docker compose restart gx-api
# Then use: curl -X POST http://localhost:8000/auth/register ...
```

---

## GX-GeoShare Full API Route Map (Sprint 14, 2026-05-18)

All routes confirmed from `/openapi.json`:

### Auth (no /api/v1 prefix)
```
POST /auth/register      — disabled when AUTH_PROVIDER=dronedb
POST /auth/login         — form-encoded: username + password
POST /auth/refresh
POST /auth/logout
GET  /auth/me
POST /auth/password-reset-request
POST /auth/password-reset
```

### Projects & Datasets (/api/v1 prefix)
```
GET/POST /api/v1/projects
GET/PUT/DELETE /api/v1/projects/{project_id}
GET/POST /api/v1/projects/{project_id}/datasets
GET/PUT/DELETE /api/v1/datasets/{dataset_id}
POST /api/v1/datasets/{dataset_id}/upload
GET  /api/v1/datasets/{dataset_id}/tiles/{z}/{x}/{y}
GET  /api/v1/datasets/{dataset_id}/info
POST /api/v1/datasets/{dataset_id}/process-obj
GET  /api/v1/datasets/{dataset_id}/mesh-status
GET  /api/v1/datasets/{dataset_id}/3dtiles/tileset.json
GET  /api/v1/datasets/{dataset_id}/3dtiles/{path}
POST /api/v1/datasets/{dataset_id}/process-las
GET  /api/v1/datasets/{dataset_id}/pointcloud-status
GET  /api/v1/datasets/{dataset_id}/pointcloud/{path}
GET  /api/v1/datasets/{dataset_id}/vectors
GET  /api/v1/datasets/{dataset_id}/vectors/info
GET  /api/v1/datasets/{dataset_id}/photos
GET  /api/v1/datasets/{dataset_id}/photos/{photo_id}/thumbnail
GET  /api/v1/datasets/{dataset_id}/photos/{photo_id}/full
```

### Annotations (fixed Sprint 16)
```
GET/POST /api/v1/datasets/{dataset_id}/annotations
DELETE   /api/v1/datasets/{dataset_id}/annotations/{annotation_id}
```
Sprint 16 fixed the double-prefix bug: `annotations.py` router prefix changed from
`/api/v1/datasets` to `/datasets` (main.py already provides `/api/v1`).

### Sharing
```
POST   /api/v1/projects/{project_id}/share          — create share link
GET    /api/v1/share/{token}                        — resolve (public, no auth)
DELETE /api/v1/projects/{project_id}/share/{token}  — revoke
GET    /api/v1/projects/{project_id}/shares         — list all
```

### Users & Orgs (no /api/v1 prefix)
```
GET  /users/me
GET/POST /orgs/{org_id}/members
POST /orgs/{org_id}/invite
DELETE /orgs/{org_id}/members/{user_id}
```

### Misc
```
GET  /health
GET  /
```

---

## Frontend Pages Map (Sprint 14, 2026-05-18)

All pages in `services/frontend/src/pages/`:
```
LoginPage.tsx          — /login
RegisterPage.tsx       — /register (shows form but registration may be disabled)
ForgotPasswordPage.tsx — /forgot-password
PasswordResetPage.tsx  — /password-reset
ProjectListPage.tsx    — /projects
ProjectDetailPage.tsx  — /projects/{id}
DatasetPage.tsx        — /projects/{id}/datasets/{id}
SharedViewPage.tsx     — /share/{token}  (public read-only)
```

Components relevant to user journey:
- `ShareDialog.tsx` — generates share URL, has email field, copy button
- `UploadDropzone.tsx` — drag/drop + file picker for dataset upload
- `UploadProgressPanel.tsx` — shows upload progress
- `CesiumViewer.tsx` — main 3D viewer
- `AppLayout.tsx` — nav bar with logout

---

## 3-Agent UX Review Crew Architecture

```
planner (haiku)   → Reads codebase + pages → writes test plan (max_iter=6)
tester  (sonnet)  → Sets up Playwright + writes journey.spec.ts via Claude Code
                    → runs tests → captures screenshots (max_iter=20)
reviewer (sonnet) → Reads results + source → writes bug report (max_iter=6)
```

### Key tester agent design decisions:
- **User creation FIRST** before any Playwright work — must be Step 1
- **ONE Claude Code call** to write all journey.spec.ts (avoid multiple write-file calls)
- **Playwright config** goes at project root: `playwright.config.ts`
- **Screenshots** named sequentially: `01-register-page.png` through `26-after-logout.png`
- **Soft assertions** (`expect.soft()`) so all tests run even if one step fails
- **try/catch + screenshot on failure** to always get visual evidence

### playwright.config.ts minimal setup for GX-GeoShare:
```typescript
import { defineConfig } from '@playwright/test';
export default defineConfig({
  testDir: './tests',
  use: {
    baseURL: 'http://YOUR_VM_IP',
    headless: true,
    screenshot: 'on',
    video: 'off',
    trace: 'off',
  },
  timeout: 60000,
  retries: 1,
});
```

### Installing Playwright (if not in node_modules):
```bash
# Playwright binary is installed globally at /home/hunter_lin/.local/bin/playwright
# Version 1.59.0, browsers at ~/.cache/ms-playwright/
# To run tests from project root:
npx playwright test   # installs @playwright/test locally if needed
# OR
npm install -D @playwright/test
playwright install chromium  # already installed (chromium-1223)
```

---

## User Journey Steps (Canonical Order for GX-GeoShare)

1. **Setup**: Create test user via Registry admin API
2. **Register page**: Visit `/register` — observe (local auth disabled notice expected)
3. **Login**: `/login` → fill email/password → assert redirect to `/projects`
4. **Create project**: "New Project" button → name form → save
5. **Upload file**: use `tests/fixtures/orthophoto_wgs84.tif` (WGS84 GeoTIFF)
6. **View data**: wait for Cesium `<canvas>` to appear → wait 5s for tile render
7. **Annotate**: annotation tool → click canvas → fill form → submit
8. **Share dialog**: Share button on project page → generate URL
9. **Add email + copy**: email field in ShareDialog → Copy button
10. **Anonymous access**: open share URL in new browser context (no cookies)
11. **Read-only enforcement**: assert no Upload/Delete buttons in SharedViewPage
12. **Logout**: find logout button → assert redirect to `/login`

---

## Pitfalls

- **`AUTH_PROVIDER=dronedb` breaks local registration silently** — `/auth/register` returns 404 not a meaningful error. Fix: set `AUTH_PROVIDER=dual` in `.env` + add `JWT_SECRET_KEY=${JWT_SECRET}` + recreate container. See fastapi-async-pitfalls.md Pitfall 4.
- **Annotations route double prefix** — fixed in Sprint 16. Correct path is `/api/v1/datasets/{id}/annotations`. Always verify with: `curl http://localhost:8000/openapi.json | python3 -c "import sys,json; d=json.load(sys.stdin); [print(p) for p in d['paths'] if 'annot' in p]"`
- **listAnnotations response shape** — backend returns bare JSON array `[]` NOT `{annotations: [...]}`. Frontend must type `gxClient.get<Annotation[]>(...)` and read `response.data` directly, NOT `response.data.annotations`. This is a common mismatch: check every list endpoint against backend return type before writing frontend API methods.
- **Share button wired as of Sprint 15** — `ShareDialog` is now imported and wired into `ProjectDetailPage`. Share button is in the project header. Share URL uses `PUBLIC_BASE_URL` env var (not internal hostname).
- **Annotation panel wired as of Sprint 16** — `AnnotationPanel` in right sidebar of DatasetPage. `📍 Annotate` button in header strip. Cesium `ScreenSpaceEventHandler` captures globe click → lon/lat.
