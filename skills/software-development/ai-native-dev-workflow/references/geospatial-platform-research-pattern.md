# Geospatial Platform Research Pattern

Used when starting a new geospatial data platform project (CesiumJS, DroneDB, GDAL/PDAL stack).
Captures the 3-stage pipeline that surfaced during GX-GeoShare project setup.

## When to Use

Before writing any Sprint 1 code for a geospatial platform, run this pipeline to:
- Map every input format to its DroneDB/GDAL pipeline and CesiumJS rendering capability
- Produce a risk register before agents write a single line of code
- Scope the MVP to only formats the full pipeline can support end-to-end

## 3-Stage Pipeline

### Stage 1 — Claude Code Research Agent (~15 min)
Produces three documents via `--allowedTools "Bash,Read,Write" --max-turns 60`:

- `docs/FORMAT_COMPATIBILITY.md` — every drone/GIS format × DroneDB support × CesiumJS renderability × conversion pipeline
- `docs/RISK_REGISTER.md` — risks with likelihood/impact/affected sprint/mitigation/detection test
- `docs/SCOPE_ESTIMATE.md` — revised sprint plan with format complexity baked in

Key research areas to cover in the prompt:
1. DroneDB Core: check `https://api.github.com/repos/DroneDB/DroneDB/issues?state=open&labels=bug`
2. Registry: check `https://api.github.com/repos/DroneDB/Registry/issues?state=open`
3. CesiumJS: check `https://api.github.com/repos/CesiumGS/cesium/releases?per_page=5`
4. For each format: Does DroneDB ingest it? What does it output? Can CesiumJS render that output directly? What conversion is needed? What fails silently?

### Stage 2 — Planning Crew (~8 min)
Three agents in sequence (all `max_iter=6-8`, no tools except file_read):
- **Geospatial Risk Auditor** — ranks top-10 risks by impact×likelihood, finds silent failure gaps
- **AI-Native Sprint Planner** — produces revised sprint plan with format conversion tasks per sprint
- **QA Test Architect** — writes exact test cases per sprint, every risk gets a detection test

Output: `docs/MASTER_PLAN.md`

### Stage 3 — MVP Scoping Crew (~6 min)
Three agents scoped to the agreed MVP format set:
- **MVP Sprint Planner** — rewrites plan for MVP formats only
- **Technical Limitations Analyst** — writes honest limitations doc (what's IN/OUT + workarounds)
- **MVP QA Gate Definer** — binary go/no-go gates per sprint

Output: `docs/MVP_PLAN.md`, `docs/MVP_LIMITATIONS.md`, `docs/MVP_QA_GATES.md`

## MVP Format Decision Framework

When scoping formats for MVP, apply this test to each format:
> Can the FULL pipeline (upload → DroneDB process → serve → CesiumJS render) be implemented in 1 sprint with zero silent failures?

- **GeoTIFF**: ✅ DroneDB → COG → TMS → CesiumJS UrlTemplateImageryProvider
- **OBJ+MTL**: ✅ obj2gltf → GLB → Cesium.Model (but: single texture only, backslash paths must be normalised)
- **3D Tiles (B3DM/PNTS)**: ✅ Direct serve → Cesium3DTileset (only 1.0 spec — not 1.1)
- **GeoJSON**: ✅ FastAPI → CesiumJS GeoJsonDataSource (but: all features in memory, no server tiling)
- **DXF**: ✅ ezdxf → GeoJSON → Cesium (but: 2D only, no CRS metadata — assumes WGS84)
- **LAS/LAZ**: ⚠️ PDAL → py3dtiles → PNTS → Cesium3DTileset (complex pipeline, ~1 full sprint)
- **COPC**: ❌ CesiumJS 1.141 has no native COPC reader — needs external bridge
- **glTF/GLB direct**: ❌ Needs separate validation pipeline — OBJ covers mesh MVP

## Critical Silent Failure Risks (must be in every sprint plan)

1. **Vertical CRS corruption (RISK-03)**: DEM uploads without vertical datum declaration cause up to 70m height errors globally. Mitigation: mandatory VerticalDatumDialog blocks every single-band Float32 GeoTIFF upload.
2. **JWT algorithm mismatch (RISK-09)**: DroneDB Registry may use RS256 (asymmetric). FastAPI auth middleware must fetch JWKS and validate against public key, NOT share an HMAC secret. Verify before writing any auth code: `curl http://localhost:5000/.well-known/jwks.json | jq '.keys[0].alg'`
3. **DroneDB COG mask regression (RISK-04)**: GDAL 3.11.x regression produces opaque black borders on orthophoto edges. Pin Registry to 2.3.1. Detection test: fetch tile at known-nodata pixel, assert alpha=0 not RGB=0.
4. **OBJ Windows path separators (SC-3)**: MTL files from Windows software use backslash paths. Must normalise before obj2gltf conversion.
5. **OBJ multi-texture (SC-2)**: obj2gltf fails silently on OBJ with >16 materials or multiple texture files. Pre-flight must validate and reject with clear error.
6. **GeoJSON coordinate system**: GeoJSON spec requires WGS84 but this is not validated. DXF also has no CRS metadata. Both silently render in wrong location if coordinates are not WGS84.

## Chain Runner Template

```bash
#!/bin/bash
set -a; source ~/.hermes/.env; set +a
PROJECT=/path/to/project
VENV=/home/hunter_lin/.hermes/hermes-agent/venv/bin/python3

# Stage 2: wait for research docs
while true; do
    if [ -f "$PROJECT/docs/FORMAT_COMPATIBILITY.md" ] && \
       [ $(wc -l < "$PROJECT/docs/FORMAT_COMPATIBILITY.md") -gt 50 ]; then break; fi
    sleep 30
done
$VENV $PROJECT/dev-output/planning_crew.py > $PROJECT/dev-output/planning-crew.log 2>&1

# Stage 3: wait for master plan
while true; do
    if [ -f "$PROJECT/docs/MASTER_PLAN.md" ] && \
       [ $(wc -l < "$PROJECT/docs/MASTER_PLAN.md") -gt 50 ]; then break; fi
    sleep 20
done
$VENV $PROJECT/dev-output/mvp_scoping_crew.py > $PROJECT/dev-output/mvp-crew.log 2>&1
```

## Infrastructure Security Checklist (Sprint 1)

Every `docker-compose.yml` and env file must be reviewed for:
- [ ] No hardcoded passwords — all credentials use `${VAR}` interpolation from `.env`
- [ ] `.env` is in `.gitignore` — `.env.example` committed instead
- [ ] All Docker images pinned to specific versions (not `:latest`)
- [ ] DroneDB Registry pinned to exact version (e.g. `2.3.1`)
- [ ] `dronedb-registry.env` committed to git — must contain NO literal credentials
- [ ] `HANGFIRE_COG_RETRY_COUNT=0` set (prevents Registry retrying jobs owned by gx-worker)
- [ ] `scripts/verify-jwt-algo.sh` exists and curls `/.well-known/jwks.json`
- [ ] PostGIS extension in `infra/postgres/init.sql`
- [ ] `docker-compose.override.yml` in `.gitignore` (local-only, auto-applied by compose)
- [ ] Dead Dockerfiles removed (if compose uses `image:` directly, `services/X/Dockerfile` is dead weight)
