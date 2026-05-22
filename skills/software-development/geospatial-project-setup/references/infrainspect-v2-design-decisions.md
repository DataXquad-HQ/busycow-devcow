# InfraInspect v2 — Design Decisions & Architecture

## Project Context
- **Product:** Drone-based water aqueduct bridge inspection platform for Taiwan Water Corporation (TWC)
- **Live:** http://YOUR_VM_IP/infra/
- **Stack:** React 19 + Vite + TypeScript + Tailwind + CesiumJS 1.141 + Resium 1.21 + react-zoom-pan-pinch 4.0 + FastAPI + PostgreSQL + MinIO

---

## Geo/Viewer Library Decisions (final)

| Library | Decision | Reason |
|---------|----------|--------|
| **CesiumJS 1.141 + Resium 1.21** | ✅ USE | Bridge location map + GeoTIFF overlay + future 3D mesh. Replaces all other geo libs. |
| **react-zoom-pan-pinch 4.0** | ✅ USE | 2D ortho photo viewer only. Cesium cannot do 2D photo annotation. |
| **Leaflet 1.9.x** | ❌ SKIP | Outdated — v1.9 frozen since 2022, v2.0 still alpha. Cesium replaces it. |
| **OpenLayers (ol) 10.x** | ❌ SKIP | Only needed for COG raster streaming; not in MVP scope. |
| **OpenSeadragon 6.x** | ❌ SKIP | Overkill — designed for gigapixel pathology slides. Plain zoom-pan-pinch is sufficient for drone JPEGs. |
| **Potree 0.1.0 on npm** | ❌ SKIP | Dead on npm (real Potree is GitHub-only). LiDAR deferred to v1.1 per PRD. |
| **MapLibre GL 5.x** | ❌ SKIP | Cesium replaces it. |

## Cesium White-Theme for TWC (Government Aesthetic)
```typescript
const initWhiteScene = (viewer: Cesium.Viewer) => {
  viewer.scene.backgroundColor = Cesium.Color.fromCssColorString('#F0F5FA');
  viewer.scene.skyBox.show = false;
  viewer.scene.skyAtmosphere.show = false;
  viewer.scene.sun.show = false;
  viewer.scene.moon.show = false;
  viewer.scene.fog.enabled = false;
  viewer.imageryLayers.removeAll();
  viewer.imageryLayers.addImageryProvider(
    new Cesium.OpenStreetMapImageryProvider({ url: 'https://tile.openstreetmap.org/' })
  );
  (viewer.cesiumWidget.creditContainer as HTMLElement).style.display = 'none';
};
```
- NO Cesium Ion token required — OSM-only, works air-gapped
- Anti-patterns forbidden by TWC design: dark backgrounds, glassmorphism, animations

## Screen Inventory (v2 — 13 routes)

| Route | Page | Status |
|-------|------|--------|
| `/infra/login` | LoginPage | ✅ Built S1-8 |
| `/infra/` | DashboardPage | ✅ Built S1-8 |
| `/infra/map` | CesiumGlobePage | 🆕 S9 |
| `/infra/bridges` | BridgeListPage | ✅ Built |
| `/infra/bridges/:id` | BridgeDetailPage | 🔧 S10 (was mock) |
| `/infra/inspections` | InspectionListPage | 🆕 S13 (was placeholder) |
| `/infra/inspections/new` | NewInspectionPage | 🔧 S10 (fix submission) |
| `/infra/inspections/:id` | InspectionDetailPage | 🔧 S10-S11 (was mock) |
| `/infra/inspections/:id/review` | DefectReviewPage | 🆕 S12 |
| `/infra/inspections/:id/compare` | ComparisonPage | 🆕 S13 |
| `/infra/defects` | DefectListPage | 🆕 S12 (was placeholder) |
| `/infra/reports` | ReportsPage | 🆕 S14 (was placeholder) |
| `/infra/settings` | SettingsPage | Future |

## User Journeys (v2)

**Inspector:** Login → /infra/map → click bridge pin → New Inspection → upload 4 ortho photos → submit
**Reviewer:** Login → DefectListPage queue → /infra/inspections/:id/review (full-screen split) → J/K/Y/N keyboard triage → approve
**Manager:** Login → Dashboard → /infra/map (140 bridges colour-coded) → filter critical → compare → generate report
**Auditor:** Login → /infra/reports → bulk CSV export

## Key Component Architecture

**CesiumGlobePage:** Full-screen Cesium globe, bridge Entity pins (teardrop SVG, health-colour coded), click pin → 420px right-side BridgeDetailSidepanel (not popup). MapFilterPanel floats top-left. Camera init: lon=121.0, lat=23.5, alt=400_000m.

**OrthoPhotoViewer:** react-zoom-pan-pinch TransformWrapper (minScale=0.5, maxScale=8, centerOnInit, no kinetic momentum). SVG DefectBboxOverlay inside TransformComponent — stroke-width = 2/scale (compensated for zoom). Used in: InspectionDetailPage, DefectReviewPage, ComparisonPage.

**DefectReviewPage:** Full-screen no-sidebar split. Left = OrthoPhotoViewer mode=review. Right 380px = MiniDefectList + DefectReviewCard. Keyboard: J/K next/prev, Y confirm, N reject, 1-5 severity, Space toggle bbox, R reset zoom, Esc exit.

**ComparisonPage:** Two OrthoPhotoViewer side-by-side with SHARED transform state (syncZoom). Old defects dimmed, new defects full opacity, resolved ghost-outlined.

## RBAC Roles
- Inspector (巡查員): create inspections, upload photos
- Reviewer (審查員): confirm/reject defects, approve inspections  
- Manager (主管): all write + reports + schedule
- Auditor (稽核員): read-only, export only
- Admin (系統管理員): user management

## Sprint 9-16 Execution Order
- S9: Cesium + bridge GPS (location_alt migration) + CesiumGlobePage
- S10: Wire all 3 mock-data pages to real API (parallel with S9)
- S11: OrthoPhotoViewer + DefectBboxOverlay (core product)
- S12: DefectReviewPage + RBAC + DefectListPage
- S13: InspectionListPage + ComparisonPage + StatusTimeline
- S14: ReportsPage + PDF/CSV download
- S15: GeoTIFF DOM upload + Cesium SingleTileImageryProvider overlay
- S16: React.lazy(Cesium), 20+ E2E, bilingual toggle, DEPLOYMENT.md

Critical path: S9 → S11 → S12 → S13 → S14 → S16
Parallel: S10 alongside S9, S15 alongside S12/S13

## InfraInspect TypeScript Type Schema (src/types/index.ts — authoritative)

These are the EXACT types as of Sprint 12. Do NOT invent fields — TypeScript build will fail.

```typescript
export type ViewDirection = 'top' | 'bottom' | 'left' | 'right';
// NO 'front' or 'back' — map legacy API values: front→top, back→bottom

export interface Defect {
  id: string;
  inspection_id: string;
  view_direction: ViewDirection;
  defect_type: DefectType;
  severity: DefectSeverity;
  ai_confidence: number;
  bbox: { x: number; y: number; w: number; h: number };  // NOT flat bbox_x/y/w/h
  affected_area_m2: number;
  crack_width_mm: number | null;
  location_description: string;
  review_status: 'pending' | 'confirmed' | 'rejected';
  notes: string;
  // NO created_at, NO updated_at, NO image_width, NO image_height
}
```

**OrthoPhotoViewer props** (as of Sprint 11):
```typescript
interface OrthoPhotoViewerProps {
  mode: 'view' | 'review';
  imageUrl: string;
  imageWidth: number;
  imageHeight: number;
  defects: Defect[];
  currentDirection: ViewDirection;
  onDirectionChange: (d: ViewDirection) => void;
  availableDirections?: ViewDirection[];
  selectedDefectId?: string | null;
  onDefectSelect?: (id: string) => void;    // NOT onDefectClick
  filterSeverities: DefectSeverity[];
  onFilterSeveritiesChange?: (s: DefectSeverity[]) => void;
}
```

**listDefects() return shape:**
```typescript
// Returns: { defects: ApiRecord[], total: number, page?, page_size? }
// NOT .items — the field is .defects
const result = await listDefects({ inspection_id: id, limit: 200 });
const rows = result.defects;  // NOT result.items
```

---

## InfraInspect VM Backend Runtime (CRITICAL)

The backend `.venv` at `/home/hunter_lin/projects/infra-inspect/backend/.venv` only contains:
`fpdf2, pillow, pip, setuptools`

All actual FastAPI/SQLAlchemy/asyncpg deps are on **system Python 3.10**:
- uvicorn: `/home/hunter_lin/.local/bin/uvicorn`
- alembic: `/home/hunter_lin/.local/bin/alembic`
- python: `/usr/bin/python3.10`

Chain scripts must use explicit paths, NOT `source .venv/bin/activate && uvicorn`.
Always pass DATABASE_URL and MINIO_ENDPOINT explicitly:
```bash
DATABASE_URL='postgresql+asyncpg://infra_user:infra_pass@localhost:5433/infra_inspect' \
MINIO_ENDPOINT='localhost:9000' \
/home/hunter_lin/.local/bin/uvicorn app.main:app --host 0.0.0.0 --port 8001
```
