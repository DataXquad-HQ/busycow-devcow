# Sprint Chain Patterns

Lessons from running sequential sprint chains (GeoShare sprints 18→19→20→E2E, InfraInspect 1→8).

## Multi-Sprint Sequential Execution

When user asks to run multiple sprints in sequence (e.g. "run sprints 18, 19, 20 then E2E"):

### Correct chain logic
```python
# Check VERDICT in review file, not just exit code
for sprint_num in [18, 19, 20]:
    run_sprint(sprint_num)  # background proc, notify_on_complete=True
    review = read_file(f"dev-output/review-notes-sprint{sprint_num}.md")
    if "VERDICT: APPROVED" not in review:
        stop_chain(f"Sprint {sprint_num} BLOCKED")
        break
# After all approved:
rebuild_containers()
run_alembic()
run_e2e()
```

**Key rule:** exit code 0 does NOT mean APPROVED. A crew can exit 0 with VERDICT: BLOCKED. Always read the review file.

### After backend sprints: always rebuild + migrate
```bash
sudo docker compose build --build-arg VITE_API_URL="" gx-api frontend
sudo docker compose up -d gx-api frontend
sudo docker compose exec gx-api alembic upgrade head
sleep 4 && curl -s http://localhost/health  # confirm up
```

### VITE_API_URL="" for E2E (critical)
Always rebuild frontend with EMPTY VITE_API_URL before Playwright runs.
`VITE_API_URL=http://YOUR_VM_IP` bakes the public IP into the bundle.
Playwright's headless browser treats this as cross-origin → "Network Error" on form submit.
Fix: `sudo docker compose build --build-arg VITE_API_URL="" frontend`

### Playwright selector brittleness
When new form fields are added between sprints (e.g. a `<textarea>` between `<input>` and `<button>`), XPath-based selectors break. Use:
```typescript
// Fragile — breaks when sibling elements added
.locator('xpath=ancestor::div[contains(@class,"bg-white")]//button[normalize-space()="Create"]')

// Robust — survives layout changes
const createBtn = page.getByRole('button', { name: 'Create', exact: true });
await expect(createBtn).toBeEnabled({ timeout: 5000 });
await createBtn.click();
```

## CrewAI Sprint Script Authoring Convention

The proven structure for InfraInspect/GeoShare sprint crew scripts:

```python
#!/usr/bin/env python3
"""
Sprint N — <Title>
==================
Goal: One-line goal.
Tasks:
  N.1  ...
  N.2  ...
IMPORTANT CONTEXT:
- Project root: /path/to/project
- Backend: /path/to/backend
- GeoShare reference: /path/to/reference
- Port: XXXX
- Integrity baseline: pyrefly ≤ NN, biome ≤ NN
"""

from pathlib import Path
from crewai import Agent, Task, Crew, Process

PROJECT_ROOT = Path("/home/hunter_lin/projects/...")
REVIEW_FILE  = PROJECT_ROOT / "dev-output" / f"review-sprint{N}.md"

# Agents: typically coder + reviewer (or fe_engineer + be_engineer + reviewer)
# Build task: ONE Claude Code call via terminal bash()
# Review task: reads files, runs curls, writes VERDICT to REVIEW_FILE

if __name__ == "__main__":
    crew.kickoff()
    verdict = "APPROVED" if "VERDICT: APPROVED" in REVIEW_FILE.read_text() else "BLOCKED"
    sys.exit(0 if verdict != "BLOCKED" else 1)
```

**Key pattern:** The docstring IS the spec. Pass it to Claude Code via `$(cat crew_sprintN.py | head -N)`. This avoids maintaining a separate prompt file.

**Claude Code invocation inside CrewAI task:**
```python
description = f"""
Use ONE Claude Code call:
set -a; source ~/.hermes/.env; set +a
claude -p "$(cat {PRD_DIR}/crew_sprint{N}.py | head -150)" \\
  --dangerously-skip-permissions --max-turns 80 \\
  --add-dir {PROJECT_ROOT}/backend < /dev/null
"""
```

## Frontend-First UX Validation Pattern

For new products with uncertain UX (e.g. InfraInspect for TWC):

1. **Sprint 1: Frontend only, all mock data** — build all pages, 0 backend calls
2. **Deploy at accessible URL** — `http://<ip>/product-name/` via Caddy static serving
3. **Client reviews UX** — before ANY backend work begins
4. **On approval: Sprint 2+ builds backend** — validated UX drives the API contracts

Benefits:
- No wasted BE effort if UX approach is wrong
- Client can interact with real UI, not wireframes
- Mock data doubles as the API contract spec

### Caddy static subpath serving setup
```
# Caddyfile entry (BEFORE catch-all handle block)
handle_path /infra/* {
    root * /srv/infra-inspect
    file_server
    try_files {path} /index.html
}
```
- Vite: `base: '/infra/'` (with trailing slash)
- React Router: `createBrowserRouter([...], { basename: '/infra' })` (no trailing slash)
- docker-compose: add volume mount `./services/caddy/infra-inspect:/srv/infra-inspect:ro`
- After each build: `cp -r dist/. /path/to/caddy/infra-inspect/`
- Restart Caddy: `sudo docker compose up -d caddy`

## InfraInspect Project Reference

Sprint plan (2–8 remaining as of 2026-05-19):
- Sprint 2: Backend Foundation (FastAPI + 7 models + Alembic + docker-compose, port 8001)
- Sprint 3: Bridge + Inspection CRUD APIs (health score = 100 - v1×2+v2×5+v3×12+v4×22+v5×40)
- Sprint 4: File Upload + Ortho Pipeline (MinIO, 5 file categories, AI results JSON ingestion)
- Sprint 5: Defect Management + Review Workflow (confirm/reject, DefectHistory audit trail)
- Sprint 6: Frontend → Real Backend (replace all mocks, Zustand auth, Caddy proxy for /infra/api/*)
- Sprint 7: Reports + Dashboard (fpdf2 bilingual PDF, dashboard stats/trends/schedule)
- Sprint 8: Hardening + E2E + MVP (Playwright 9-test suite, DB indexes, README handoff)

Crew scripts at: /home/hunter_lin/projects/infra-inspect-prd/crew_sprint{2..8}.py
Dev output: /home/hunter_lin/projects/infra-inspect-prd/dev-output/review-sprint{N}.md
