# InfraInspect — Sprint Plan Reference
# Project: /home/hunter_lin/projects/infra-inspect (dev) + /home/hunter_lin/projects/infra-inspect-prd (PRD)
# Demo: http://YOUR_VM_IP/infra/ (served via Caddy handle_path /infra/* → /srv/infra-inspect)
# Stack: Vite + React + TS + Tailwind v3, FastAPI backend (to be built from GeoShare fork)

## Context
Taiwan Water Corporation (TWC) drone-based water aqueduct bridge inspection platform.
140 bridges, annual inspections minimum. Severity scale V1–V5 (visual-only, ISO 13822 Level 1-2).
TWC brand: Blue #0066B3 + Amber #F5A623. Bilingual zh-TW primary / EN secondary.

## Sprint Status

| Sprint | Focus | Status |
|--------|-------|--------|
| 1 | **Frontend UX (mock data only)** — Dashboard, Bridges, Inspection Wizard, Ortho Views, Defect Table | ✅ DONE |
| 2 | Backend Foundation — DB models (Bridge, Inspection, OrthographicView, Defect), Alembic migrations, new routers | ⏳ TODO |
| 3 | Bridge Registry + Inspection CRUD — bridge import CSV, lifecycle (planned→approved), health score calc | ⏳ TODO |
| 4 | File Upload + Ortho Pipeline — multipart upload (drone photos/3D/GeoTIFF/point cloud), AI results ingestion | ⏳ TODO |
| 5 | Defect Management — CRUD, bbox/polygon, severity workflow (AI→confirm/reject), history tracking | ⏳ TODO |
| 6 | Frontend → Real Backend — wire all 5 pages off mock data to live APIs; auth for TWC inspectors | ⏳ TODO |
| 7 | Reports + Dashboard Analytics — PDF/CSV export, dashboard stats, defect trends, bridge health map | ⏳ TODO |
| 8 | Hardening + E2E + Deploy — Playwright suite, bilingual PDF, production docker-compose, TWC handoff | ⏳ TODO |

**Total: 7 sprints remaining to MVP.**

## Architecture Notes
- Builds on top of GeoShare stack (FastAPI + SQLAlchemy async + Caddy + postgres/redis/minio)
- Bridge = replaces Project entity; Inspection = replaces Dataset; Defect = replaces Annotation
- 4 orthographic views per inspection: 俯視圖/仰視圖/左側視圖/右側視圖 (top/bottom/left/right)
- Defect types: 裂縫/剝落/鏽蝕/接縫滲漏/鋼筋外露/沖刷/變形/白華
- NO CNS 12891 (requires physical contact) — use ISO 13822 Level 1-2 visual assessment only
- V3+ severity triggers physical inspection recommendation
- Full PRD at: /home/hunter_lin/projects/infra-inspect-prd/output/FINAL_PRD.md
- UXUI spec at: /home/hunter_lin/projects/infra-inspect-prd/output/FINAL_UXUI.md
- Architecture gap analysis: /home/hunter_lin/projects/infra-inspect-prd/output/architecture_migration.md

## Frontend Structure (Sprint 1 complete)
- `/src/types/index.ts` — Bridge, Inspection, Defect, DefectCount, severity/status enums
- `/src/mocks/index.ts` — 10 mock bridges on real Taiwan rivers, 5 inspections, 10 defects
- `/src/lib/utils.ts` — cn(), severityColor/Label(), healthColor(), formatDate(), defectTypeLabel(), inspectionStatusLabel()
- `/src/components/layout/` — TopNav, Sidebar (collapsible), AppShell
- `/src/components/ui/` — SeverityBadge, HealthScoreGauge (SVG), KPIDeltaCard
- `/src/components/bridges/` — BridgeCard
- `/src/components/charts/` — DefectDonutChart (recharts), HealthTrendLine (recharts)
- `/src/pages/` — DashboardPage, BridgeListPage, BridgeDetailPage, NewInspectionPage (4-step wizard), InspectionDetailPage (ortho+defect tabs), PlaceholderPage
- Router: createBrowserRouter with `basename: '/infra'` (matches Vite base: '/infra/')
- Caddy: `handle_path /infra/* { root * /srv/infra-inspect; file_server; try_files {path} /index.html }`
- Deploy: `npm run build` → `cp -r dist/. /projects/gx-geoshare/services/caddy/infra-inspect/`

## Key TWC Design Tokens
```
primary-500: #0066B3  (blue)
accent-500:  #F5A623  (amber)
severity: v1=#52B788 v2=#F9C74F v3=#F8961E v4=#F3722C v5=#D62828
fonts: Noto Sans TC (zh) + Inter (Latin/numbers)
bg: bg-slate-50 (light, NOT dark)
```
