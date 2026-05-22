# Drone / Geospatial Data Platform Stack Reference

Researched 2026-05-16 for GX-GeoShare (CesiumJS drone data management and sharing platform).

## Core OSS Engine: DroneDB

- **Repo:** https://github.com/DroneDB/DroneDB (v1.7.4, MPL-2.0)
- **Registry (server):** https://github.com/DroneDB/Registry (v2.3.1, .NET 9)
- **Docs:** https://docs.dronedb.app

### What DroneDB provides out-of-the-box (do NOT rebuild these)
- File ingest: GeoTIFF, LAS/LAZ, E57, OBJ, glTF, JPEG+EXIF, GeoJSON, SHP, KML, MP4
- Auto metadata extraction: EXIF, GDAL (rasters), PDAL (point clouds), checksums
- COG (Cloud Optimized GeoTIFF) generation
- EPT / COPC point cloud tiling (via PDAL/Untwine)
- Nexus tiles for 3D meshes
- Thumbnail generation
- STAC catalog export
- JWT auth + user/org/quota management
- REST API + Hangfire background jobs
- XYZ/TMS tile serving for rasters
- Role-based ACL (Owner/Editor/Viewer at org level)

### What DroneDB does NOT provide (our differentiators)
- Custom CesiumJS UI (Registry ships a basic Vue UI — replace entirely)
- Geo-anchored annotations with CRDT real-time sync
- Threaded comments anchored to 3D coordinates
- Public share links with expiry + password + embed mode
- Project-workflow wrapper around Registry datasets

---

## Chosen Stack (Phase 1, locked)

| Layer | Choice | Version | Justification |
|-------|--------|---------|---------------|
| Data engine | DroneDB Core | 1.7.4 | C++ + GDAL/PDAL — saves 6+ months |
| Data server | DroneDB Registry | 2.3.1 | JWT + REST + tiles + Hangfire |
| 3D Viewer | CesiumJS | 1.141 | Industry standard browser 3D geo |
| React bindings | Resium | 1.21.1 | Idiomatic React wrapper (ReEarth) |
| Frontend build | Vite + React 18 + TypeScript | latest | Fast dev loop; SSR useless for map SPA |
| UI components | shadcn/ui + Tailwind CSS | latest | MIT, no lock-in, composable |
| Frontend state | Zustand + React-Query | latest | Minimal; React-Query owns server cache |
| Backend (GX layer) | FastAPI (Python 3.12) | latest | Async, OpenAPI, PostGIS-friendly |
| GX database | PostgreSQL 16 + PostGIS 3.4 | latest | Annotations + comments are geospatial-relational |
| File storage | MinIO | RELEASE.2025-10-15 | S3-compatible OSS backing Registry |
| Real-time | FastAPI WebSocket + Yjs | Yjs 14 | Native WS presence; Yjs CRDT for annotation collab |
| Auth (Phase 1) | DroneDB Registry JWT | 2.3.1 | Reuse Registry JWTs; Keycloak deferred |
| Reverse proxy | Caddy 2 | latest | Auto-TLS; simpler than Nginx |
| Containers | Docker Compose | v2 | Single-host Phase 1 |
| CI | GitHub Actions | — | Repo on GitHub |
| Logs | Loki + Grafana + Promtail | latest | Structured log aggregation |

## Explicitly Rejected (and why)

| Rejected | Reason |
|----------|--------|
| titiler | Registry already serves COG tiles |
| py3dtiles / Entwine standalone | DroneDB wraps PDAL/Untwine already |
| Keycloak | Overkill for <50-user Phase 1 teams |
| Supabase | Conflicts with self-host-first principle |
| Next.js | SSR adds nothing for a Cesium SPA |
| Socket.io | Yjs over native WS is leaner + CRDT-native |
| Redux | Zustand + React-Query covers all state needs |
| MongoDB | Annotations need PostGIS |
| GraphQL | Registry exposes REST/STAC; mixing schemas = drag |

---

## Architecture Pattern: Thin GX Layer over DroneDB

```
Browser (React + Resium + CesiumJS + Yjs client)
        │ HTTPS REST + WS      │ TMS / 3D Tiles (signed URLs)
        ▼                      ▼
   Caddy (TLS / proxy)
        │                      │
   FastAPI (GX layer)    DroneDB Registry (.NET 9)
   /api/v1/*              /registry/*
   Yjs WS hub             ─────────────────────
        │                 MinIO (S3 object store)
   PostgreSQL + PostGIS   DroneDB Core (ddb CLI)
   (annotations, comments,
    share links, projects)
```

**GX FastAPI owns only:** share links, annotations CRUD, comments CRUD, project metadata, JWT validation (validates Registry-issued tokens with shared signing key), Yjs WS hub.

**Registry owns:** everything file-related. GX is a thin adapter.

---

## Data Model Note

A **GX Project** is a thin wrapper over one or more DroneDB Registry datasets:
- FK to Registry organisation (no dual-write of file data)
- Annotations table: `geometry(GeometryZ, 4326)` + `dataset_id` + `created_by`
- Comments table: `geometry(PointZ, 4326)` + `parent_id` for threading
- ShareLinks: 128-bit random token + optional expiry + optional bcrypt password hash
- Separate Postgres DB from Registry (same instance, different databases)

---

## Old Codebase Assessment: gx-geoshare-vue

Inspected 2026-05-16. Verdict: **build fresh, use 3 files as reference**.

The old codebase (`dataxquad/gx-geoshare-vue`, 68 commits, last active Sept 2024) was **not** a standalone drone platform. It was a plugin/widget overlay on a proprietary closed-source SDK called **Vasat/Mapsender** (`vasat-gms` from `correllink` private repo). Almost all heavy lifting (auth, projects, file storage, map viewer, WebSocket) was inside that SDK. Framework: Vue 3 + Quasar + Leaflet + vue-cesium.

### 3 files worth keeping as reference

| File | What to port |
|------|-------------|
| `sdk/chunked-uploader.ts` | XHR chunked upload with retry + progress + abort — solid logic, just swap Vasat auth for DroneDB JWT |
| `sdk/socket.service.ts` | WS reconnect pattern + command dispatch with RxJS — worth replicating in new WS service |
| `widgets/three-d/renderer.vue` | `Cesium3DTileStyle` application pattern — `applyStyle()` with alpha, vertical offset, point size translates directly to Resium |

Everything else (Vasat SDK, Quasar UI, vue-cesium, Leaflet browse, AMO inspection, hbase.js) is irrelevant to the new stack and should be discarded.

### Key lesson: identify proprietary SDK dependency first

The single most important early question when assessing an old frontend codebase: **is it a standalone app or a plugin on a proprietary/private SDK?** Check `package.json` for `git+ssh://` or `git+https://` private repo dependencies. If present, all the value those SDKs provided is lost when switching stacks — only the product-specific logic above that SDK layer is potentially salvageable.
