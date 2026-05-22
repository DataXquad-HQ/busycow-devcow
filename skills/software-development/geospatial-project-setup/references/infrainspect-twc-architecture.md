# InfraInspect — TWC Drone Bridge Inspection Platform: Frontend Architecture Reference

## Project Location
- Dev dir: `/home/hunter_lin/projects/infra-inspect/`
- PRD dir: `/home/hunter_lin/projects/infra-inspect-prd/`
- Live URL: `http://YOUR_VM_IP/infra/`
- Built with: Vite + React 18 + TypeScript + Tailwind v3 + Recharts + Lucide React

---

## TWC Brand Design Tokens (Tailwind config)

```js
// tailwind.config.js
colors: {
  primary: {
    50:'#E6F2FF', 100:'#CCE5FF', 200:'#99CCFF', 300:'#66B2FF',
    400:'#3399FF', 500:'#0066B3', 600:'#0052A3', 700:'#003D7A',
    800:'#002952', 900:'#001429',
  },
  accent: { 50:'#FFF8E6', 500:'#F5A623', 600:'#E09000' },
  severity: { v1:'#52B788', v2:'#F9C74F', v3:'#F8961E', v4:'#F3722C', v5:'#D62828' },
},
fontFamily: { sans: ['Inter','Noto Sans TC','sans-serif'] },
```

- Background: `bg-slate-50` (light blue-grey, NOT dark)
- Government style: professional, clean, daytime colours
- **NOT dark mode** — TWC is a public infrastructure org, uses bright/official aesthetic

---

## Severity Scale (V1–V5 Visual Assessment)

Based on ISO 13822 Level 1-2 visual assessment (NOT CNS 12891 which requires physical contact):

| Level | Colour | Hex | Meaning | Action |
|-------|--------|-----|---------|--------|
| V1 | Green | `#52B788` | 輕微 Minor | Monitor |
| V2 | Yellow | `#F9C74F` | 輕度 Low | Schedule repair |
| V3 | Orange | `#F8961E` | 中度 Moderate | Plan repair within 6mo |
| V4 | Red-Orange | `#F3722C` | 重度 Severe | Urgent repair |
| V5 | Red | `#D62828` | 緊急 Critical | Emergency intervention |

**V3+ triggers physical inspection per CNS 12891 (drone-identified, human-confirmed)**

---

## Defect Types (zh-TW / EN)

| Type | zh-TW | Notes |
|------|-------|-------|
| `crack` | 裂縫 | Width in mm |
| `spalling` | 剝落 | Area in m² |
| `rebar_exposure` | 鋼筋外露 | Area in m² |
| `corrosion` | 鏽蝕 | Area in m² |
| `joint_leakage` | 接縫滲漏 | Area in m² |
| `scour` | 沖刷 | Area in m² |
| `deformation` | 變形 | Area in m² |
| `efflorescence` | 白華 | Area in m² |

---

## Orthographic Views (4-Direction Drone Survey)

```
top    → 俯視圖 Top-down
bottom → 仰視圖 Bottom-up (most defects here — bridge underside)
left   → 左側視圖 Left elevation
right  → 右側視圖 Right elevation
```

Each view gets a DOM GeoTIFF file from the drone photogrammetry pipeline.

---

## 10 Mock Bridges (Real Taiwan Rivers)

| ID | Code | Bridge Name (zh) | River | Health |
|----|------|-----------------|-------|--------|
| b001 | TWC-0001 | 大漢溪水管橋第一號 | 大漢溪 | 62 ⚠️ |
| b002 | TWC-0002 | 新店溪水管橋 | 新店溪 | 82 ✅ |
| b003 | TWC-0003 | 濁水溪水管橋 | 濁水溪 | 29 🔴 |
| b004 | TWC-0004 | 淡水河水管橋第三號 | 淡水河 | 91 ✅ |
| b005 | TWC-0005 | 高屏溪水管橋 | 高屏溪 | 48 🔴 |
| b006 | TWC-0006 | 北港溪水管橋 | 北港溪 | 75 ✅ |
| b007 | TWC-0007 | 基隆河水管橋 | 基隆河 | 56 ⚠️ |
| b008 | TWC-0008 | 曾文溪水管橋 | 曾文溪 | 68 ⚠️ |
| b009 | TWC-0009 | 頭前溪水管橋 | 頭前溪 | 88 ✅ |
| b010 | TWC-0010 | 大甲溪水管橋 | 大甲溪 | 41 🔴 |

---

## Pages & Routes

| Page | Route | Description |
|------|-------|-------------|
| DashboardPage | `/infra/` | KPIs, status bar, critical bridges, upcoming inspections |
| BridgeListPage | `/infra/bridges` | Search + filter + sort grid |
| BridgeDetailPage | `/infra/bridges/:bridgeId` | 3 tabs: 概覽/巡查紀錄/橋梁資料 |
| NewInspectionPage | `/infra/inspections/new` | 4-step wizard (info→upload→ortho→confirm) |
| InspectionDetailPage | `/infra/inspections/:inspectionId` | 3 tabs: 儀表板/四向視圖/缺陷清單 |
| PlaceholderPage | `/infra/defects`, `/infra/reports` | 🚧 Coming soon |

---

## Key Components

| Component | Props | Notes |
|-----------|-------|-------|
| `SeverityBadge` | `severity, size, lang` | Coloured pill with V1–V5 label |
| `HealthScoreGauge` | `score, size` | SVG circular ring, colour by score |
| `KPIDeltaCard` | `labelZh, labelEn, value, delta, icon, color` | Metric card with ▲/▼ delta |
| `BridgeCard` | `bridge` | Click→navigate, left border by status |
| `DefectDonutChart` | `defects: DefectCount` | Recharts PieChart, 5 severity segments |
| `HealthTrendLine` | `bridgeName?` | Recharts LineChart, reference lines at 50/75 |
| `TopNav` | `lang, onToggleLang` | TWC blue header, lang toggle, bell badge |
| `Sidebar` | `lang` | 240px→64px collapsible, NavLink active state |

---

## TypeScript Key Types

```ts
type DefectSeverity = 'v1' | 'v2' | 'v3' | 'v4' | 'v5'
type InspectionStatus = 'planned' | 'in_progress' | 'data_uploaded' | 'ai_processing' | 'under_review' | 'approved' | 'closed'
type SurveyType = 'routine' | 'post_flood' | 'post_seismic' | 'special'

interface Bridge {
  id, code (TWC-XXXX), name, name_zh, river_crossing
  pipeline_diameter_mm, pipeline_material, year_built
  criticality_level (1-4), health_score (0-100), status
  last_inspection_date, next_inspection_due
  active_defect_count, defects_by_severity: DefectCount
  region
}

interface Defect {
  bbox: { x, y, w, h }  // 0-1 fractions of image dimensions
  view_direction: 'top' | 'bottom' | 'left' | 'right'
  ai_confidence: number  // 0-1
}
```

---

## Sprint Sequence Plan

**Sprint 1** (DONE): Frontend with mock data — validate UX with TWC
**Sprint 2+** (pending TWC approval): Backend — bridge registry, user auth, inspection CRUD
**Sprint 3+**: Upload pipeline (drone photos → orthomosaic → AI defect detection)
**Sprint 4+**: AI defect analysis integration, reviewer workflow
**Sprint 5+**: Report export (PDF/Excel), dashboard analytics

---

## Standards Used

- **Primary**: ISO 13822 Level 1-2 (visual assessment from drone imagery)
- **Physical escalation trigger**: V3+ severity findings → CNS 12891 physical inspection
- **NOT used directly**: CNS 12891 (requires physical contact: hammer sounding, core sampling)
- **Reference standards**: FHWA UAV guidelines, PAS 125 (UAV operations)

---

## Competitive Position vs Twinspect

Twinspect gaps that InfraInspect should fill:
- Per-image ✓ checkmark review workflow
- Image↔ortho sync (click defect → jump to ortho location)
- Flexible polygon annotation (not just bbox)
- JSON export of defect data
- Bridge registry + scheduling (Twinspect has none)
- zh-TW UI (Twinspect is German/English only)
- Historical comparison (Twinspect has none)
- Portfolio dashboard across all bridges (Twinspect has none)
