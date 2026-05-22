# GX-GeoShare MVP Summary (Reference)

**Project:** GX-GeoShare — Drone data management and sharing platform
**Repo:** kevinchan3322/gx-geoshare (private)
**VM path:** ~/projects/gx-geoshare
**Lark Base:** J0fhbSWLZaXlbgsBmf3jG96HpHf
**Docs committed:** PRD.md, STACK_DECISION.md, FORMAT_COMPATIBILITY.md, RISK_REGISTER.md, SCOPE_ESTIMATE.md, MASTER_PLAN.md, MVP_PLAN.md, MVP_LIMITATIONS.md, MVP_QA_GATES.md

## Sprint Plan (7 sprints / 14 weeks)

| Sprint | Name | Duration | Complexity |
|--------|------|----------|------------|
| S1 | Infrastructure Foundation | 2 weeks | Medium |
| S2 | Auth + Upload Pipeline | 2 weeks | High |
| S3 | CesiumJS Viewer + GeoTIFF Rendering | 2 weeks | High |
| S4 | OBJ Mesh + 3D Tiles Rendering | 2 weeks | High |
| S5 | GeoJSON + DXF Vectors + Annotations | 2 weeks | Medium |
| S6 | Collaboration + Comments + Sharing | 2 weeks | High |
| S7 | E2E Polish + QA Gates + Pilot | 2 weeks | Medium |

## MVP Formats IN
- GeoTIFF (RGB orthophoto, Float32 DEM) — WGS84 only, max 4GB
- OBJ + MTL + single texture atlas (≤4096×4096, ≤16 materials)
- 3D Tiles (B3DM, PNTS) — pre-built ZIP, 1.0 only
- GeoJSON — all features in browser memory, WGS84 assumed
- DXF — 2D entities only, read-only, WGS84 assumed
- Geotagged JPEG — browse/preview/map pins only, no processing

## MVP Formats OUT (with workarounds)
- LAS/LAZ/COPC → pre-convert to 3D Tiles PNTS externally
- Non-WGS84 GeoTIFF → reproject with GDAL/QGIS first
- BigTIFF >4GB → tile with gdal_retile.py
- Multi-band/NIR/thermal → export RGB composite
- glTF/GLB direct → upload source OBJ
- KML/SHP/GPKG → convert to GeoJSON with ogr2ogr
- DWG → export to DXF
- Quantized-mesh terrain → use server-side volume API instead
- LAS/LAZ point cloud 3D view → pre-build 3D Tiles PNTS and upload ZIP

## Key Architecture Decisions
- DroneDB Registry = engine (file storage, COG/EPT/STAC, auth, jobs) — do NOT rebuild
- FastAPI GX layer = thin adapter (annotations, comments, shares, DXF→GeoJSON, Yjs WS)
- PostgreSQL + PostGIS = GX-layer data only (no file blobs)
- Caddy routes: /api/* → FastAPI, /ws/* → Yjs hub, /registry/* → DroneDB Registry, / → React build
- Cesium Ion token: env var VITE_CESIUM_ION_TOKEN; fallback to EllipsoidTerrainProvider

## Top 3 Risks (already mitigated in plan)
1. Vertical CRS silent corruption → mandatory VerticalDatumDialog in Sprint 2
2. JWT algorithm mismatch → verified in Sprint 1 before any auth code written
3. OBJ texture path failures → pre-flight MTL path normalisation in Sprint 4
