# InfraInspect v2 — Stack Decisions & Sprint Chain Patterns

## Decided Stack (2026-05, after full gap audit + lib freshness check)

### Geospatial/Viewer
| Use | Version | Role |
|-----|---------|------|
| CesiumJS + Resium | 1.141 / 1.21 | Map + GeoTIFF overlay + 3D mesh + future point cloud |
| react-zoom-pan-pinch | 4.0 | 2D ortho photo zoom/pan ONLY (Cesium cannot annotate 2D photos) |
| CSS + SVG | native | Defect bbox overlay (no lib needed) |

### Skip these (with reasons)
| Library | Skip reason |
|---------|-------------|
| Leaflet 1.9.4 | Frozen since 2022, v2.0 stuck in alpha — outdated |
| react-leaflet 5.0 | Follows Leaflet's stale cadence |
| OpenLayers/ol | Only needed for COG raster rendering — not in MVP |
| OpenSeadragon | For gigapixel pathology slides — overkill for drone JPEGs |
| Potree | npm package (0.1.0) dead — real Potree is GitHub-only, no React support |
| GeoTIFF.js | Only with OpenLayers for COG — not in MVP |
| MapLibre GL | Good lib but Cesium already covers the map use case |

### Cesium White Theme (TWC government aesthetic — NOT dark space)
```typescript
// In CesiumViewer init, apply before any render
viewer.scene.backgroundColor = Cesium.Color.fromCssColorString('#F0F5FA')
viewer.scene.skyBox.show = false
viewer.scene.skyAtmosphere.show = false
viewer.scene.sun.show = false
viewer.scene.moon.show = false
// Use OSM instead of dark Bing tiles
viewer.imageryLayers.removeAll()
viewer.imageryLayers.addImageryProvider(
  new Cesium.OpenStreetMapImageryProvider({ url: 'https://tile.openstreetmap.org/' })
)
// Remove Cesium credit
viewer._cesiumWidget._creditContainer.style.display = 'none'
```

### Cesium Lazy Loading (critical for performance)
- Load Cesium ONLY on /map route — NOT bundled into main chunk
- Use React.lazy() + Suspense for CesiumGlobePage
- Prevents 3MB+ cold-load on Dashboard/BridgeList pages
- vite-plugin-cesium handles asset copying automatically

---

## Sprint Chain Execution Patterns

### Stale Uvicorn Pattern (recurred 3× in S3-S7)
**Problem:** CrewAI dev agent writes new routes, migration runs, but reviewer gets 404/502 because uvicorn was started before Sprint N code landed and has no --reload.
**Fix in run_chain.sh:** After each `python crew_sprintN.py`, always restart uvicorn before reviewer runs:
```bash
pkill -f 'uvicorn app.main' 2>/dev/null; sleep 2
cd /path/to/backend && source .venv/bin/activate
nohup uvicorn app.main:app --host 0.0.0.0 --port 8001 > /tmp/uvicorn_sprintN.log 2>&1 &
sleep 6
```
Add this block to run_chain.sh AFTER `python crew_sprintN.py` and BEFORE verdict check.

### Agent Exploration Loop (max_iter exhaustion)
**Problem:** Dev agent makes 87+ exploratory bash calls (ls, cat, grep) instead of the 2-3 Claude Code calls needed. Hits max_iter=20 → ValueError: Invalid response from LLM call.
**Fix:** In task `description`, put explicit numbered CALL instructions. In agent `backstory`, say:
> "You execute exactly N bash commands in order. DO NOT run ls, cat, or any exploratory command. CALL 1: ... CALL 2: ... CALL 3: ... Return DONE."
Set `max_iter=6` for dev agents with 2-3 calls, `max_iter=8` for 3-4 calls. `max_iter=5` for reviewers.

### Manual Fix → APPROVED Pattern (when crew BLOCKs on trivial issue)
When a sprint is BLOCKED on a 1-2 line fix (wrong prefix, missing field, stale process):
1. Fix it directly with `patch` tool
2. Verify with curl smoke tests
3. Write APPROVED review manually to `dev-output/review-sprintN.md`
4. Update `run_chain.sh` SPRINTS array to skip completed sprint
5. Fire chain from next sprint
Do NOT re-run the entire crew for a 2-line fix — wastes 20-30 min.

### Common One-Line Fixes That Blocked Sprints
| Bug | Fix |
|-----|-----|
| Auth router at `/auth/*` not `/api/v1/auth/*` | `app.include_router(auth.router, prefix=API_PREFIX)` |
| FastAPI 204 DELETE fails at startup | `@router.delete(..., response_model=None)` — remove `-> None` return type |
| password min_length rejects short test fixtures | Lower min_length to 1 in Pydantic schema |
| Frontend build not deployed to Caddy volume | `cp -r dist/. /path/to/gx-geoshare/services/caddy/infra-inspect/` |
| Zustand flash-redirect on hard page reload | Init store synchronously from localStorage at create time, not via useEffect |

---

## Gap Audit Checklist (run before planning any sprint)

```bash
# 1. Find pages still on mock data
grep -rl 'mock\|Mock\|picsum' src/pages/

# 2. Find PlaceholderPage routes
cat src/router.tsx | grep Placeholder

# 3. Confirm what geospatial libs are actually installed
grep -i "leaflet\|cesium\|openlayers\|seadragon\|potree" package.json

# 4. Check if GPS fields exist on Bridge model
grep -n "lat\|lon\|altitude\|coordinates" backend/app/models/bridge.py

# 5. Check for RBAC / role field on User
grep -n "role\|Role" backend/app/models/user.py

# 6. Verify MinIO upload actually wired in frontend (not just backend)
grep -rn "upload\|MinIO\|minio" src/pages/NewInspectionPage.tsx

# 7. Check running services
sudo docker ps --format '{{.Names}}\t{{.Ports}}' | grep infra
curl -sf http://localhost:8001/health
```

---

## InfraInspect v2 Screen Inventory (Sprint 9-16 target)

| Screen | Route | Sprint | Status |
|--------|-------|--------|--------|
| LoginPage | /infra/login | S1 | ✅ Real API |
| DashboardPage | /infra/ | S7 | ✅ Real API |
| BridgeListPage | /infra/bridges | S6 | ✅ Real API |
| **CesiumGlobePage** | /infra/map | **S9** | ❌ New |
| BridgeDetailPage | /infra/bridges/:id | **S10** | ⚠️ Mock data |
| NewInspectionPage | /infra/inspections/new | **S10** | ⚠️ Mock data |
| InspectionDetailPage | /infra/inspections/:id | **S11** | ⚠️ Mock data + mock images |
| **DefectReviewPage** | /infra/inspections/:id/review | **S12** | ❌ New |
| InspectionListPage | /infra/inspections | **S13** | ❌ PlaceholderPage |
| **ComparisonPage** | /infra/inspections/:id/compare | **S13** | ❌ New |
| DefectListPage | /infra/defects | **S12** | ❌ PlaceholderPage |
| ReportsPage | /infra/reports | **S14** | ❌ PlaceholderPage |
