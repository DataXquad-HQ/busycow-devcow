# New Project Sprint Scaffold — PRD → MVP via CrewAI Chain

Pattern used when spinning up a brand-new product (not an iteration on an existing one)
from PRD documents all the way to production MVP via a chained sprint sequence.

## When to Use

User says something like:
- "write crew scripts for sprints 2–8 and start the chain"
- "scaffold the backend and wire the frontend for [new product]"
- "we have a PRD, now build it sprint by sprint"

## Reference Project

InfraInspect — Taiwan Water Corporation drone bridge inspection platform.
- PRD dir: `/home/hunter_lin/projects/infra-inspect-prd/`
- Dev dir: `/home/hunter_lin/projects/infra-inspect/`
- Sprint scripts: `crew_sprint2.py` … `crew_sprint8.py`
- Sprint prompts (alternative): `sprint2_prompt.md` … `sprint8_prompt.md`

## Canonical 8-Sprint Shape for a CRUD SaaS Product

| Sprint | Focus | Key outputs |
|--------|-------|-------------|
| **1** | Frontend UX (mock data) | All pages wired to mock data; PRD approved by stakeholder |
| **2** | Backend Foundation | FastAPI + SQLAlchemy models + Alembic + docker-compose + router stubs |
| **3** | Core CRUD APIs | Entity CRUD (Bridge/Inspection or equivalent) + seed data + auth |
| **4** | File Upload + Storage | MinIO upload pipeline + AI results ingestion + sub-entity views |
| **5** | Domain Workflow | Review/approve workflow + history tracking + comparison endpoints |
| **6** | Frontend → Real Backend | Delete all mocks, wire React Query, login page, Caddy proxy |
| **7** | Reports + Analytics | PDF/CSV export + dashboard stats + trend charts |
| **8** | Hardening + E2E + Deploy | Playwright suite, DB indexes, error boundaries, README handoff |

## Sprint Script Structure (critical)

Each `crew_sprint{N}.py` must follow the exact GeoShare pattern:
```python
SPRINT_SCOPE = """..."""  # full spec, defined at module level

dev = Agent(
    backstory=(
        "CALL 1 — [short name]:\n"
        f"  bash(command='{CLAUDE} -p \"WRITE FIRST...spec excerpt...\" --dangerously-skip-permissions --max-turns 50 2>&1 | tee {BUILD_LOG}')\n\n"
        "CALL 2 — Continue:\n"
        f"  bash(command='{CLAUDE} -p \"Continue...\" --dangerously-skip-permissions --max-turns 40 --add-dir {PROJECT_ROOT}/backend 2>&1 | tee -a {BUILD_LOG}')\n\n"
        "CALL 3 — Verify:\n"
        f"  bash(command='restart + curl /health')\n"
        + f"\nFull spec:\n{SPRINT_SCOPE}"  # ALWAYS appended, never inlined
    ),
    max_iter=20,  # never omit
)
reviewer = Agent(
    backstory=(
        "Exactly 2 actions:\n"
        f"1. bash(command='{CLAUDE} -p \"...VERDICT: APPROVED or BLOCKED...\" --max-turns 15 2>&1')\n"
        f"2. file_read(command='{REVIEW_NOTES}')\n"
        "Return file content as Final Answer."
    ),
    max_iter=5,  # never omit
)
```

**Critical failure mode:** If backstory exceeds ~3000 chars of non-SPRINT_SCOPE content,
LLM exhausts max_iter → `ValueError: Invalid response from LLM call - None or empty`.
See `references/crewai-tool-pitfalls.md#2b` for full diagnosis.

## PRD → Sprint Scope Extraction

When writing 7 sprint scripts from PRD documents:
1. Read architecture gap analysis (`architecture_migration.md`) for entity/router lists
2. Read `FINAL_PRD.md` for user roles, KPIs, compliance requirements
3. Read `FINAL_UXUI.md` for page/component spec
4. Assign entities to sprints: 1-2 entity groups per sprint max
5. Each sprint's SPRINT_SCOPE: ~20-30 lines of TASK entries — no prose, just directives

## Backend Pattern (FastAPI + SQLAlchemy async)

Copy these files verbatim from GeoShare:
- `services/gx-api/app/db.py` → async engine + session factory
- `services/gx-api/alembic/env.py` → async Alembic runner
- `services/gx-api/app/models/base.py` → DeclarativeBase

Standard port assignment: 8001 (avoids 8000 used by gx-api).

## Frontend Subpath Serving (Sprint 1 + Sprint 6)

- Sprint 1 (mock): `vite.config.ts base: '/infra/'` + router `basename: '/infra'`
- Sprint 6 (real API): add Caddy route `/infra/api/* → host.docker.internal:8001`
- API client `baseURL = '/infra/api/v1'` (relative, not absolute IP)
- See `references/vite-caddy-subpath-serving.md` for full Caddy config

## Sprint 1 Fallback: Build Directly if Claude Code 529

If Claude Code CLI returns `HTTP 529 Overloaded` twice in a row:
- Don't retry indefinitely — build Sprint 1 frontend directly using Hermes tools
- Write all files: types, mocks, components, pages, router in sequence
- Run `npm run build` directly, fix TypeScript errors, deploy
- This is acceptable for Sprint 1 (frontend-only, no backend calls)
- Sprint 2+ must use CrewAI (backend work requires Claude Code's file system access)

## TypeScript Type Shape Pitfall — Check `types/index.ts` Before Constructing Objects

**Symptom (S12 InfraInspect):** Build fails with TS errors like:
```
error TS2561: Object literal may only specify known properties,
but 'bbox_x' does not exist in type 'Defect'. Did you mean to write 'bbox'?
error TS2353: 'created_at' does not exist in type 'Defect'
```

**Root cause:** When Hermes writes page wrapper files to fix a BLOCK, it guesses at the type
shape from API responses (which have `bbox_x`, `bbox_y`, `created_at`). The `types/index.ts`
may use a different shape (e.g. `bbox: {x,y,w,h}` not flat fields; no `created_at` on Defect).

**Rule: always read `src/types/index.ts` before constructing typed objects in page wrapper files.**

```bash
# Check actual type shapes before writing a new page
cat src/types/index.ts
# Look for: interface Defect, interface Bridge, interface Inspection
# Note: bbox shape, optional fields, missing timestamps, etc.
```

**Common InfraInspect type gotchas:**
- `Defect.bbox` is `{ x: number; y: number; w: number; h: number }` — NOT flat `bbox_x/y/w/h`
- `Defect` has NO `created_at` or `updated_at` fields
- `ViewDirection` is `'top' | 'bottom' | 'left' | 'right'` — NOT `'front' | 'back' | 'left' | 'right'`
  - Map legacy `front` → `top`, `back` → `bottom` at API response parse time
- `Defect.affected_area_m2` and `Defect.crack_width_mm` exist and are required
