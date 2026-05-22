# InfraInspect — Taiwan Water Corporation Domain Notes

Generated: 2026-05-19. Project: `/home/hunter_lin/projects/infra-inspect-prd/`

## Client

**Taiwan Water Corporation (台灣自來水公司, TWC)**
- Public water utility, founded 1974
- Serves 20M+ people across ~64% of Taiwan
- Managing 140+ water aqueduct bridges (水管橋) for annual drone inspection

## Infrastructure Type: Water Aqueduct Bridges (水管橋)

NOT road bridges. Key differences:
- Carries pressurized water pipelines across rivers/valleys
- Failure = water supply disruption + environmental damage
- Different failure modes: joint leakage, pipe corrosion, scour at foundations
- Pipeline-specific fields: diameter, water_pressure_rating, crossing_river

## Applicable Standards

| Standard | Scope | Relevance |
|----------|-------|-----------|
| **ISO 13822:2010** | Assessment of existing structures | PRIMARY for drone-visual survey (Level 1-2) |
| **UK PAS 125:2021** | UAS survey quality spec | Drone GSD, overlap, georeferencing requirements |
| **CNS 12891** | 混凝土結構評估補強 | TRIGGERED at V3+ (requires physical inspection) — does NOT apply to drone survey |
| ISO 9001:2015 | Quality management | Inspection process QMS |
| AWWA M9/M11/M28 | Concrete + steel pipe, rehabilitation | Water pipeline materials |
| ACI 318 / ACI 201 | Concrete inspection & durability | Structural assessment |
| Taiwan WRA | 水利署 inspection requirements | Regulatory compliance |

**CRITICAL — Standard Scope:**
CNS 12891 requires physical contact methods (hammer sounding, Schmidt rebound, core sampling).
It does NOT apply to drone-only visual survey. Drone surveys follow ISO 13822 Level 1-2.
CNS 12891 is triggered when InfraInspect flags V3+ → dispatch a physical inspection team.
See `references/drone-inspection-standards.md` for the full framework.

## Recommended 5-Level VISUAL-ONLY Severity Scale (V1-V5)

Criteria are observable from drone imagery — no physical contact required.

| Level | zh-TW | English | Colour | Visual Criteria | Action | Re-inspect |
|-------|-------|---------|--------|----------------|--------|------------|
| V1 | 輕微 | Negligible | `#52B788` green | Hairline cracks <0.1mm, surface staining | Monitor | Annual |
| V2 | 輕度 | Minor | `#F9C74F` yellow | Cracks 0.1–0.3mm, spalling <100cm² | Next inspection | Annual |
| V3 | 中度 | Moderate | `#F8961E` orange | Cracks 0.3–1mm, spalling >100cm², rebar staining | Physical insp. 6mo | 6 months |
| V4 | 重度 | Serious | `#F3722C` red-orange | Cracks >1mm, active spalling, rebar exposure | Physical insp. 1mo | 1 month |
| V5 | 緊急 | Critical | `#D62828` red | Structural displacement, active leakage, multiple large cracks | Immediate + shutdown | 72 hours |

## Defect Type Taxonomy (Water Aqueduct Specific)

| Category | zh | Defect Types |
|---|---|---|
| STRUCTURAL | 結構 | 裂縫 Crack, 剝落 Spalling, 蜂窩 Honeycombing, 鋼筋外露 Rebar Exposure |
| COATING | 塗層 | 塗層劣化 Coating Degradation, 鏽蝕 Corrosion Staining |
| JOINT | 接縫 | 接縫滲漏 Joint Leakage, 接縫張開 Joint Opening, 白華 Efflorescence |
| FOUNDATION | 基礎 | 沖刷 Scour, 基礎裸露 Foundation Exposure, 沉陷 Settlement |
| GEOMETRIC | 幾何 | 撓曲變形 Deflection, 傾斜 Tilt |

## Brand & Design System

- **Primary:** `#0066B3` (TWC corporate blue)
- **Accent:** `#F5A623` (amber/yellow — alerts & safety)
- **Background:** `#FFFFFF` / `#F0F5FA` (white + light blue-grey)
- **Tone:** Professional government utility — NOT startup/dark/moody — bright daytime feel
- **Typography:** Noto Sans TC (Traditional Chinese) + Inter (Latin/numbers)
- **Bilingual:** Chinese first, English secondary — `"巡查案件 Inspections"`

## Four Orthographic Views

Standard per-inspection views:
- 俯視圖 Top-Down View
- 仰視圖 Bottom-Up View
- 左側視圖 Left Elevation
- 右側視圖 Right Elevation

Each shows the full bridge span. Defects displayed as:
- **Bounding boxes (bbox)** — coloured rectangles, severity colour
- **Segmentation masks** — semi-transparent polygons for area defects
- Click any defect → opens original raw drone photo in lightbox

## GeoShare → InfraInspect Architecture Delta

Base codebase: `/home/hunter_lin/projects/gx-geoshare`
New product: `/home/hunter_lin/projects/infra-inspect`

Key entity mappings:
- `Project` → `Bridge` (new: code, pipeline specs, location, criticality, health_score)
- `Dataset` → `Inspection` + `InspectionDataset` (split)
- `Annotation` → `Defect` (typed, severity V1-V5, bbox, segmentation, review_status)
- `Photo` → `DefectEvidence` (linked to specific defects with bbox)
- NEW: `OrthographicView`, `DefectHistory`, `InspectionReport`, `HealthScoreLog`

GeoShare routers kept as-is: tiles, threedtiles, pointcloud, pointcloud_tiles, mesh, vectors.

Storage: MinIO bucket hierarchy:
- `twc-infra-raw/{bridge_id}/{inspection_id}/photos/`
- `twc-infra-processed/{bridge_id}/{inspection_id}/{type}/`
- `twc-infra-ai/{bridge_id}/{inspection_id}/detections/{model_version}/`
- `twc-infra-exports/{org_id}/{export_id}/` (TTL 7 days)

Storage estimate: ~1.9TB/year (raw photos dominant: 140 × 2000 photos × 5MB)

## Output Files

```
/home/hunter_lin/projects/infra-inspect-prd/output/
├── research_report.md          # Competitive analysis (8 platforms)
├── features_list.md            # MoSCoW features + 20 user stories
├── standards_research.md       # ISO/CNS/AWWA standards research
├── prd_twc.md                  # TWC-specific PRD (draft)
├── uxui_twc.md                 # TWC-specific UXUI (draft)
├── architecture_migration.md   # GeoShare gap analysis + microservices + DDL
├── FINAL_PRD.md                # Complete engineering-handoff PRD
├── FINAL_UXUI.md               # Complete UXUI implementation spec
├── twinspect_analysis.md       # Competitive analysis vs Twinspect
├── prd.md                      # Base PRD (generic, not TWC)
└── uxui_design.md              # Base UXUI (generic, not TWC)
```

## Frontend Dev Project

Scaffold at: `/home/hunter_lin/projects/infra-inspect`
Stack: Vite + React 18 + TypeScript + Tailwind CSS (TWC tokens) + Recharts + Leaflet + Zustand
Sprint 1 approach: **frontend-first with mock data** — validate UX before building backend.
