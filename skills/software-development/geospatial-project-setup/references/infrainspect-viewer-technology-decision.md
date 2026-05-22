# InfraInspect Viewer Technology Decision
## Validated: May 2026 — InfraInspect MVP post-Sprint 8

---

## Question
Should InfraInspect (TWC drone bridge inspection platform) use CesiumJS for
its photo viewer, GeoTIFF viewer, and 3D model viewer?

## Short Answer
**No — not as the primary viewer.** Use right-tool-per-job. Cesium only for
on-demand 3D modal. See table below.

---

## What the PRD Actually Specified

The FINAL_PRD.md and FINAL_UXUI.md (InfraInspect v1.0 TWC Edition) never
mention CesiumJS. The 12-screen design is:

| Screen | Actual UX intent | Correct viewer |
|--------|-----------------|----------------|
| **Screen A — Four Orthographic Views** | 4-panel photo viewer (Top/Bottom/Left/Right drone passes) with SVG/Canvas **defect bounding box overlays** drawn on photos | OpenSeadragon (deep-zoom) + Canvas overlay |
| **Screen B — Inspection Dashboard** | Table/card list of inspection cases | Standard React UI |
| **Screen C — Bridge Health Dashboard** | Health score gauge, trend charts, KPIs | Recharts / Chart.js |
| **Screen D — Report Generator** | PDF export UI | Standard React UI |
| **Bridge Map** | 140 bridge locations as pins | Leaflet.js (OpenStreetMap) |

**Key insight:** Screen A is a *photo annotation viewer*, not a GIS viewer.
The "orthographic views" are drone photos with detected defect rectangles drawn
on top — not georeferenced rasters requiring terrain rendering.

---

## Why CesiumJS Clashes with TWC Design Language

The FINAL_UXUI.md explicitly bans:
- ❌ "Excessive shadows or 3D effects"
- ❌ Dark mode or moody gradients (too "tech startup")
- ❌ Trendy visual effects (glassmorphism, neumorphism)
- ✅ High-luminance backgrounds (#FFFFFF, #F0F5FA) suitable for office
  fluorescent lighting
- ✅ Government utility aesthetic — "institutional authority, trustworthiness"

CesiumJS default UI:
- Dark space/terrain background — violates every brightness guideline
- WebGL canvas is opaque and difficult to theme to white
- Loads ~3MB of WebWorkers + ~35MB assets → 3-5s cold start on 4G field tablets

---

## Right Tool Per Job

| Feature | Right tool | Rationale |
|---------|-----------|-----------|
| Bridge location map (140 pins) | **Leaflet.js** + OpenStreetMap | 45KB vs 3MB, white-themed, works offline, no Ion dependency |
| 4-view ortho photo viewer + defect bbox | **OpenSeadragon** + Canvas/SVG overlay | Deep-zoom, annotation-friendly, tablet-optimized, zero WebGL |
| GeoTIFF DOM/DSM overlay | **OpenLayers** + geotiff.js | Renders COG directly in browser, white UI, no terrain |
| 3D mesh / point cloud | **Cesium** (lazy-loaded modal) | Only when user clicks "View 3D Model" — not embedded in main layout |

---

## Recommended Architecture

```
InfraInspect Layout (white, TWC design)
├── Sidebar nav (standard React)
├── BridgeListPage → BridgeDetailPage → InspectionDetailPage
│   └── Screen A: OpenSeadragon + Canvas defect overlays
├── DashboardPage
│   └── Recharts trend lines + health gauges
├── BridgeMapPage (optional Sprint 9)
│   └── Leaflet.js with bridge pins
└── [Future] 3D Model Modal (lazy-loaded)
    └── Cesium — only when user explicitly opens it
```

Cesium is **a lazily-loaded modal**, not the page shell. This prevents:
- Cold-start performance hit on every page
- Design pollution from dark WebGL canvas
- Over-engineering MVP for a feature TWC hasn't validated needing yet

---

## GeoTIFF Specifically

If DOM/GeoTIFF is uploaded per inspection (flat image, not georeferenced terrain):
- **OpenLayers + geotiff.js** renders it directly in the browser as a 2D overlay
- No Cesium terrain draping required
- CRS validation still required (reject non-WGS84 — same as GeoShare pitfall #2)

Cesium only wins for GeoTIFF if: (a) you need 3D terrain draping, AND (b) the
file is a full COG with georeferencing. For MVP inspection photo review, plain
2D rendering is sufficient and correct.

---

## Component Port vs Full Merge Decision

Context: GeoShare already has working CesiumJS layers
(GeoTiffLayer.tsx, MeshLayer.tsx, ThreeDTilesLayer.tsx, PhotoLayer.tsx).

**DO NOT merge GeoShare and InfraInspect codebases.** Reasons:
- Different domain models (projects/datasets vs bridges/inspections/defects)
- Different auth systems (DroneDB RS256 vs plain HS256)
- GeoShare has 8/8 E2E passing — merge risks breaking it
- Different brand/compliance requirements (TWC vs generic SaaS)
- Two separate MinIO + Postgres stacks already running

**DO port individual layer components** when Cesium features are needed:
- Copy `GeoTiffLayer.tsx`, `MeshLayer.tsx`, etc. into InfraInspect frontend
- They are small (51–84 LOC each), self-contained, and proven
- Wire them to InfraInspect's inspection/bridge context, not GeoShare's dataset context
- This is "borrowing a library", not "merging products"

---

## Sprint Sequencing If Geospatial Features Are Added

| Sprint | Scope | Tool |
|--------|-------|------|
| S9 | Bridge GPS metadata + Leaflet map showing 140 bridge pins | Leaflet.js |
| S10 | Port GeoTiffLayer, upload DOM/DSM GeoTIFF per inspection → render 2D | OpenLayers or ported GeoTiffLayer |
| S11 | Port MeshLayer/ThreeDTilesLayer, upload OBJ/3D Tiles → lazy Cesium modal | Cesium (modal only) |
| S12 | OpenSeadragon ortho photo viewer + Canvas defect bbox overlay | OpenSeadragon |

Prioritize S12 (photo viewer) over S9–S11 — it is the PRD's stated killer feature
and what TWC inspectors use daily.
