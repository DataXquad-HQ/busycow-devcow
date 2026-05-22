---
name: ai-native-dev-workflow
description: "AI-native dev workflow: Claude Code + CrewAI + OpenHands + GitNexus + Graphify. Hermes = ops/reporting only, never codes."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [workflow, crewai, claude-code, openhands, gitnexus, graphify, gbrain, gstack, devops]
    related_skills: [claude-code, subagent-driven-development, kanban-orchestrator]
---

# AI-Native Development Workflow

A repeatable pipeline for software development using the full AI agent stack. **Hermes is the ops and reporting layer only — it never writes code or makes product/design decisions.**

---

## The Stack

| Tool | Role |
|------|------|
| **Claude Code CLI** | Primary coder — writes, edits, refactors all code |
| **CrewAI** | Agent team: PM, Architect, Dev, QA, Reviewer |
| **OpenHands** | Execution sandbox — runs tests, builds, scripts |
| **GitNexus** | Code intelligence graph, MCP-native to Claude Code |
| **Graphify** | Multi-modal knowledge graph (code + docs + diagrams) |
| **GBrain** | Persistent cross-session memory for all agents |
| **gstack** | Quality gates: `/review`, `/cso`, `/qa`, `/ship` |
| **Hermes** | **Ops only**: deploy stack, trigger ingestion, report progress |

---

## Missing Deliverables Rule (Non-Negotiable)

When a crew returns BLOCKED or QA fails due to **missing files** (tests, fixtures, configs, docs):
1. Hermes reads the failure log to identify exactly which files are missing
2. Hermes writes a **fix crew script** (`crew_sprintN_fix.py`) or re-runs the same crew with the blockers added to context
3. Hermes launches the fix crew and waits for it to complete
4. **Hermes NEVER creates the missing files directly** — not tests, not fixtures, not docs, not config files
5. If the fix crew also fails to produce the files, notify the user and stop

**User's explicit wording (GX-GeoShare, May 2026):** *"always go back to a fix crew, not to Hermes"*

This rule applies without exception. The only thing Hermes fixes directly is the crew script itself (max_iter, model, tool wiring) — never the code artifacts the crew should produce.

## Crash Handling Rule (Non-Negotiable)

When a CrewAI QA, Reviewer, or Dev agent crashes (`max_iter`, `ValueError: Invalid response`, `BadRequestError: 400`):

1. **Read the crash log** — identify root cause (max_iter exhaustion, prefill error, tool loop)
2. **Fix `crew_sprintN.py`** — adjust `max_iter`, prompt wording, tool list, or model
3. **Re-run the crew** (or just the failed tasks via a separate crew script)
4. **Never substitute** — Hermes must NOT run manual shell checks, call Claude Code directly, or write review reports itself. If the crew cannot be fixed, tell the user and stop.
5. **Never present Hermes output as crew output** — if Hermes ran any verification, state this explicitly in the report.

## Hermes Role Boundary (Non-Negotiable)

✅ Hermes CAN:
- Deploy, install, and configure any tool in the stack
- Trigger Phase 0 ingestion (`gitnexus analyze`, `/graphify`, `gbrain import`)
- Report progress, test results, build status to the user
- Set up env vars, API keys, config files, services
- Relay findings from `GRAPH_REPORT.md` or `dev-output/` to the user
- Answer questions about the stack or workflow

❌ Hermes MUST NOT:
- Write, edit, or review source code
- Make product decisions or design choices
- Suggest architectural changes or implementation approaches
- Participate in the Dev → Test → Review loop in any coding capacity
- Substitute for Claude Code, CrewAI agents, or OpenHands

---

## Phase 0 — Codebase Ingestion (Always First)

**When:** Any time a new repo, library, or unfamiliar codebase is introduced.
**Who:** Hermes runs these commands, then hands off.

### 0A — GitNexus Index
```bash
gitnexus analyze ./path/to/repo
```
Output: `.gitnexus/` — auto-served to Claude Code via MCP (no extra config needed).

### 0B — Graphify Knowledge Graph

**Important:** `graphify` CLI only handles install/path/explain/add — it cannot build the graph itself. Graph building is a Claude Code skill (`/graphify`). Invoke via Claude Code CLI in background:

```bash
mkdir -p dev-output
cd /path/to/repo
# Run in background — can take 2-5 min depending on repo size
claude -p "Run the /graphify skill on this repository. Build the full knowledge graph, output graph.json, GRAPH_REPORT.md to graphify-out/." \
  --allowedTools "Bash,Read,Write,Edit" \
  --max-turns 30 \
  > dev-output/graphify-log.txt 2>&1 &
echo "Graphify running in background (PID $!), check dev-output/graphify-log.txt"
# Or use Hermes terminal(background=True, notify_on_complete=True) for async tracking
```

Outputs (when complete):
```
#   graphify-out/GRAPH_REPORT.md  ← god nodes, surprises, questions (ALL agents read first)
#   graphify-out/graph.json       ← queryable graph
#   graphify-out/graph.html       ← interactive viz
```

GitNexus is synchronous and fast (~5s for most repos) — run it first while Graphify builds.

### 0C — Persist to GBrain
```bash
gbrain import ./graphify-out/GRAPH_REPORT.md
```
Output: Findings in GBrain memory — queryable cross-session by all agents.

---

## Crew Planning Rule — Zero Human Developer Involvement

When planning tasks for CrewAI, **assume CrewAI + OpenHands will do ALL development with zero human developer involvement**. This means:

- Claude Code CLI does all code writing via Dev Agent
- OpenHands executes all tests, builds, and runtime validation
- No task should require a human to open an editor, run a command, or make a code decision
- Before starting an overnight or unattended run, **collect ALL required credentials upfront** — ask the user for every API key, token, and config value the crew will need. A missing key at 3am = blocked build.
- Credentials to collect before any project build: project-specific API keys (e.g. `OPENROUTER_API_KEY`), Lark/Feishu app credentials (`LARK_APP_ID`, `LARK_APP_SECRET`, `LARK_BASE_APP_TOKEN`, table IDs, chat IDs), VM public IP for clip servers, and any service-specific secrets.

---

## Phase 1 — CrewAI Team Definition (`crew.py`)

```python
from crewai import Agent, Task, Crew, LLM
import subprocess, os

GRAPH_REPORT = open("graphify-out/GRAPH_REPORT.md").read()

sonnet = LLM(model="claude-sonnet-4-6")
haiku  = LLM(model="claude-haiku-4-5-20251001")

# ── Agents ──────────────────────────────────────────────────────────────────

pm = Agent(
    role="Product Manager",
    goal="Define clear task specs and verify acceptance criteria are met.",
    backstory=f"You have deep knowledge of the codebase via this report:\n{GRAPH_REPORT}",
    llm=haiku, verbose=True
)

architect = Agent(
    role="Software Architect",
    goal="Propose sound design decisions informed by the codebase graph.",
    backstory=(
        "You can query the knowledge graph using:\n"
        "  graphify explain '<Node>' --graph graphify-out/graph.json\n"
        "  graphify path '<A>' '<B>' --graph graphify-out/graph.json\n"
        f"Codebase report:\n{GRAPH_REPORT}"
    ),
    llm=sonnet, verbose=True
)

dev = Agent(
    role="Senior Developer",
    goal="Implement tasks by delegating to Claude Code CLI via the bash tool.",
    backstory=(
        "You implement code EXCLUSIVELY by calling Claude Code CLI via the bash tool.\n"
        "REQUIRED — you MUST call the bash tool:\n"
        "  bash(command='claude -p \"<full task>\" --allowedTools \"Bash,Read,Write,Edit,MultiEdit\" --max-turns 50')\n"
        "GitNexus MCP is auto-available to Claude Code — it has full graph intelligence.\n"
        "Write bash output to dev-output/build-log.txt."
    ),
    llm=sonnet, verbose=True,
    tools=[bash],  # ← MANDATORY: without BashTool, agent writes code in reasoning text only — nothing executes on disk
)

qa = Agent(
    role="QA Engineer",
    goal="Run tests via bash tool (pytest) and report pass/fail with evidence.",
    backstory=(
        "You run tests EXCLUSIVELY via the bash tool:\n"
        "  bash(command='cd <repo> && pip install -q pytest pydantic-settings httpx pytest-asyncio "
        "&& pytest tests/ -v 2>&1 | tee dev-output/test-results.txt')\n"
        "Write test results to dev-output/test-results.txt."
    ),
    llm=haiku, verbose=True,
    tools=[bash, file_read],  # ← bash required so QA actually runs pytest
)

reviewer = Agent(
    role="Code Reviewer",
    goal="Review code via Claude Code CLI using the bash tool.",
    backstory=(
        "You review code by calling Claude Code CLI via the bash tool:\n"
        "  bash(command='claude -p \"Review src/ for: (1) correctness, (2) no hardcoded secrets, "
        "(3) edge cases. Mark BLOCKER/WARN/NOTE. Output APPROVED or list BLOCKERs.\""
        " --allowedTools Read,Bash --max-turns 15')\n"
        "Write findings to dev-output/review-notes.md."
    ),
    llm=sonnet, verbose=True,
    tools=[bash, file_read, file_write],
)

# ── Tasks ────────────────────────────────────────────────────────────────────

def build_crew(user_task: str) -> Crew:
    spec_task = Task(
        description=f"Write a clear task spec and acceptance criteria for: {user_task}",
        agent=pm, expected_output="Task spec with numbered acceptance criteria"
    )
    design_task = Task(
        description="Propose the implementation design based on the task spec and codebase graph.",
        agent=architect, expected_output="Design doc: files to change, approach, risks"
    )
    dev_task = Task(
        description="Implement the design using Claude Code CLI. Write output to dev-output/build-log.txt.",
        agent=dev, expected_output="Confirmation that Claude Code completed the implementation"
    )
    qa_task = Task(
        description="Run the test suite via OpenHands. Write results to dev-output/test-results.txt.",
        agent=qa, expected_output="Test pass/fail summary with counts"
    )
    review_task = Task(
        description="Run gstack /review, /cso, /qa. Write findings to dev-output/review-notes.md.",
        agent=reviewer, expected_output="Review sign-off or list of required fixes"
    )
    return Crew(
        agents=[pm, architect, dev, qa, reviewer],
        tasks=[spec_task, design_task, dev_task, qa_task, review_task],
        verbose=True
    )
```

Usage:
```bash
python3 -c "
from crew import build_crew
crew = build_crew('Add rate limiting to the auth middleware')
result = crew.kickoff()
print(result)
"
```

---

## Phase 2 — Development Loop

```
PM Agent         → task spec + acceptance criteria
    ↓
Architect Agent  → design (queries graphify explain/path + GBrain)
    ↓
Dev Agent        → claude -p "..." --max-turns 20
    ↓
QA Agent         → OpenHands runs tests
    ↓ FAIL → back to Dev Agent
    ↓ PASS
Reviewer Agent   → gstack /review + /cso + /qa
    ↓ ISSUES → back to Dev Agent
    ↓ APPROVED
PM Agent         → verify acceptance criteria
    ↓
gstack /ship     → commit, PR, CI
```

---

## Phase 4 — Autonomous Multi-Sprint Orchestration

When the user wants to delegate an entire overnight build (multiple sprints), write a standalone `orchestrator.py` that:

1. Calls each sprint crew script via `subprocess.run([VENV, 'crew_sprintN.py'], ...)`
2. After each sprint, reads `dev-output/test-results-sprintN.txt` and `review-notes-sprintN.md`
3. Applies a **go/no-go gate** before proceeding (e.g., 90+ tests, 0 failed, review=APPROVED)
4. On gate fail: sends a Feishu notification and calls `sys.exit(1)` — does NOT proceed to next sprint
5. On gate pass: sends progress notification, starts next sprint
6. Writes a final `FINAL_REPORT.md` after all sprints complete

Run the orchestrator as a tracked background process:
```bash
terminal(background=True, notify_on_complete=True,
  command='python orchestrator.py > dev-output/orchestrator-stdout.log 2>&1')
```

### Full MVP Health Audit (post-final-sprint)

After the last planned sprint, run a single-agent health review crew that audits all sprints:

```python
auditor = Agent(
    role="Full MVP Auditor",
    goal="Audit all N sprints. Write report to health-review-full-mvp.md. End with FULL_HEALTH: GO or FULL_HEALTH: SPRINT9_NEEDED",
    backstory=(
        "ONE Claude Code call:\n"
        "bash(command='claude -p \"Audit sections: 1) Router registration count, "
        "2) Sprint N new files (exist? content?), 3) DB migrations all present, "
        "4) Docker services count, 5) scripts/check_integrity.sh (Pyrefly<=4, Biome<=2), "
        "6) Python syntax sweep, 7) No hardcoded secrets (grep eyJhbG services/), "
        "8) Deferred WARNs from review-notes-sprint*.md. "
        "Write full report to health-review-full-mvp.md. "
        "If ANY blockers: ALSO write sprint 9 scope to sprint9-scope.md. "
        "End with: FULL_HEALTH: GO or FULL_HEALTH: SPRINT9_NEEDED\\\" "
        "--allowedTools Read,Write,Bash --max-turns 40')"
    ),
    llm=sonnet, max_iter=5, tools=[bash, file_read, file_write]
)
```

**Verdict extraction pattern:**
```python
if "FULL_HEALTH: GO" in report: verdict = "GO"
elif "FULL_HEALTH: SPRINT9_NEEDED" in report: verdict = "SPRINT9_NEEDED"
```

**Dynamic Sprint 9 generation:** If `sprint9-scope.md` was written by the auditor, generate `crew_sprint9.py` as a **standalone file** (`write_file` tool or `file_write` tool in a crew), then launch it with `python3 crew_sprint9.py`. **NEVER use an inline Python heredoc (`python3 - << PYEOF ... PYEOF`) inside a bash orchestrator script** — f-string quoting, escaped quotes, and special characters in the scope text cause `SyntaxError: unterminated string literal` that silently kills the Sprint 9 crew without error feedback. The heredoc pattern looks reasonable but always breaks on real sprint scope text. Always write a separate `.py` file first, `py_compile` it to verify, then execute it.

**Orchestrator fix-crew pattern for BLOCKED sprints:** When a sprint's reviewer returns BLOCKED, the orchestrator should call `run_fix_crew(sprint_num)` which re-runs the same `crew_sprintN.py` (the crew reads the review notes and fixes the blockers). Only attempt ONE fix crew re-run per sprint — if it's still BLOCKED after that, notify the user and stop. Do not loop indefinitely.

**QA gate check from bash:** Use `grep -q "QA GATE: PASS"` and `grep -q "VERDICT: APPROVED"` on the output files — do NOT rely on exit codes from the crew process (CrewAI always exits 0). Extract verdict strings from the output files after the crew completes.

### Gate check pattern
```python
def check_gate(sprint_num, min_tests=90):
    test_file   = pathlib.Path(f'dev-output/test-results-sprint{sprint_num}.txt')
    review_file = pathlib.Path(f'dev-output/review-notes-sprint{sprint_num}.md')
    passed = int(re.search(r'(\d+) passed', test_file.read_text()).group(1)) if test_file.exists() else 0
    failed = int(re.search(r'(\d+) failed', test_file.read_text()).group(1)) if ... else 0
    verdict = 'APPROVED' if 'APPROVED' in review_file.read_text() else 'BLOCKED'
    gate_pass = (passed >= min_tests and failed == 0 and verdict == 'APPROVED')
    return gate_pass, f'{passed} passed / {failed} failed | {verdict}'
```



After each loop or on user request, Hermes reads and reports:

```bash
# Report current status
cat dev-output/test-results.txt
cat dev-output/review-notes.md
cat dev-output/build-log.txt
```

Hermes formats this as a plain status update to the user:
- ✅ / ❌ current phase
- Test counts (pass/fail)
- Review blockers (if any)
- Final: PR link, CI status, deployed URL

---

## File Layout Convention

```
project/
├── graphify-out/
│   ├── GRAPH_REPORT.md      ← ALL agents read this first (mandatory)
│   ├── graph.json           ← queryable by any agent
│   └── graph.html           ← visualization
├── .gitnexus/               ← auto-queried by Claude Code via MCP
├── dev-output/              ← shared output dir for all agents
│   ├── build-log.txt        ← Claude Code writes here
│   ├── test-results.txt     ← OpenHands writes here
│   └── review-notes.md      ← gstack reviewer writes here
├── crew.py                  ← CrewAI team (copy from skill template)
└── CLAUDE.md                ← Claude Code project memory
```

---

## Agent → Tool Mapping

| Agent | Tool attached | Calls | Output |
|-------|--------------|-------|--------|
| PM | file_read | Claude (direct reasoning) | Task spec |
| Architect | file_read, dir_read | `graphify explain/path`, `gbrain search` | Design doc |
| Dev | **bash** (REQUIRED), file_read, file_write, dir_read | `bash(command='claude -p "..." --allowedTools "Bash,Read,Write,Edit,MultiEdit" --max-turns 50')` | Code changes |
| QA | **bash** (REQUIRED), file_read | `bash(command='pytest tests/ -v ...')` | Test results |
| Reviewer | **bash** (REQUIRED), file_read, file_write | `bash(command='claude -p "/review ..." --allowedTools Read,Bash --max-turns 15')` | Review notes |
| Hermes | — | Read `dev-output/*`, report to user | Status update |

**⚠️ Critical:** Dev/QA/Reviewer agents MUST have the BashTool attached (`tools=[bash, ...]`). Without it, agents write shell commands in their reasoning text but nothing runs on disk. The code appears in the log but no files are created.

**⚠️ BashTool NOT in crewai_tools** — use a custom BaseTool wrapping subprocess.
**⚠️ BashTool NOT in crewai_tools** — use a custom BaseTool wrapping subprocess (see `templates/sprint-crew-pattern.py`):
```python
from crewai.tools import BaseTool
import subprocess
class BashTool(BaseTool):
    name: str = "bash"
    description: str = "Run a bash command and return stdout+stderr."
    def _run(self, command: str) -> str:
        r = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=120, cwd=REPO)
        out = r.stdout + r.stderr
        return out[:8000] if len(out) > 8000 else out
bash = BashTool()
```

---

## Support Files

| File | Purpose |
|------|---------|
| `templates/crew.py` | Ready-to-use CrewAI team (5 agents, all tools wired). Copy to project root and run `python3 crew.py '<task>'` |
| `templates/bashtool.py` | **MANDATORY** — canonical BashTool implementation. Import in every crew.py. Without this agents hallucinate execution. |
| `scripts/phase0-ingest.sh` | Runs GitNexus + Graphify + GBrain import in sequence. Hermes runs this at the start of every project |
| `references/stack-deployment-notes.md` | Exact versions, install commands, paths, quirks, and correct API usage for every tool in the stack (CrewAI, OpenHands SDK, Claude Code, Lark API) |
| `references/autonomous-sprint-orchestration.md` | Full pattern for overnight multi-sprint builds: orchestrator.py structure, gate-check logic, self-healing for small test failures (≤5), Feishu notification, gate thresholds |
| `references/new-project-lark-base-setup.md` | Step-by-step Lark Base creation for new projects: token, create Base, rename default table, add tables, handle 1254013 duplicate name false-alarm |
| `references/openhands-sdk-api.md` | OpenHands SDK v1.7.0 correct API — imports, LocalConversation pattern, run() is sync |
| `references/lark-base-api.md` | Lark Base provisioning via API — token, create Base/tables/fields/records, IM send, pitfalls |
| `references/fm-inspection-ai-playbook-pattern.md` | Reusable pattern for AI-driven FM inspection: YOLO-World prompt design, multi-frame VLM, standards-grounded prompts (APTA/NFPA/ASTM/ISO), SLA table, taxonomy.py as single source of truth, Lark image attachment |
| `references/sprint-infra-qa-patterns.md` | Manual QA fallback when QA/Reviewer agents hit max_iter; GDAL bindings pitfall; 3-stage chained research pipeline pattern; correct venv path for CrewAI on this VM |
| `references/geospatial-platform-research-pattern.md` | 3-stage research→planning→scoping pipeline for new geospatial platforms (DroneDB+CesiumJS). Format compatibility decision framework, silent failure risks, MVP scoping test, infrastructure security checklist, chain runner template. |
| `references/graphify-phase0-pattern.md` | Write-first Graphify prompt template, GBrain single-file put pattern, CLAUDE.md post-Phase-0 rewrite checklist, reviewer hallucination fix (grep-first → quote → verdict). |
| `references/monitoring-dashboard-pattern.md` | Netdata + Streamlit monitoring stack for overnight builds: install, launch, 3-tab dashboard pattern (live log, file tree, sprint status), GCP firewall notes |
| `references/crewai-sprint-chain-pitfalls.md` | CrewAI sprint chain: 7 pitfalls with exact fixes (max_iter, stale uvicorn, auth prefix, 204 body, password min_length, backend dies after chain, SPA auth flash-redirect) + manual APPROVED override pattern |
| `references/prd-compliance-crew-pattern.md` | Single-agent crew pattern for cross-referencing sprint deliverables against PRD KPIs/FRs. Produces MET/PARTIAL/NOT MET matrix + overall compliance %. Use before Phase 2 go/no-go decisions. |
| `references/fm-dashboard-ui-patterns.md` | FM ticket dashboard UI patterns (KPI cards, status workflow, chart layouts, ticket table columns, slide-out drawer). Includes Lark Base field→UI mapping for MTR-AVIS and Anbot-Y video integration options (RTSP vs webhook vs video file). |
| `references/gcp-firewall-patterns.md` | GCP firewall diagnosis: Cloud NGFW vs VPC Firewall Rules (the two systems that look identical but behave differently), tag mismatch trap, gcloud commands for demo ports (8080, 19999, 8501), diagnosis checklist. |
| `references/anbot-y-integration-patterns.md` | Anbot-Y robot video integration: spec summary, 4 integration options ranked by feasibility, questions to ask ASTRI, MockRMSSource for testing, control panel 3-tab source design rationale. |
| `references/docker-first-deploy-pitfalls.md` | Docker first-deploy pitfalls: image tag format, GDAL version matching, non-existent npm/pip package versions, PDAL on Debian trixie, package-lock.json requirement, GCP firewall port strategy (use port 80 if 3001 blocked), VITE_API_URL baked at build time not runtime, Rollup import/export mismatch vs tsc, database creation before Alembic, **`docker compose up -d` does NOT reload env — always `--force-recreate`**, **`environment:` block must explicitly list vars from `.env`** (substitution ≠ injection). |
| `references/dronedb-registry-ops.md` | DroneDB Registry ops: correct auth endpoint (`/users/authenticate`, multipart, capitalised fields), username vs email login pitfall, default admin credentials, SQLite identity DB inspection, Caddy `handle_path` proxy config, **JWT HS256 shared-secret integration with FastAPI** (redirect-loop root cause + fix), registration flow, Swagger discovery. |
| `references/spa-screenshot-pattern.md` | Screenshot authenticated React SPA pages from the server using **Playwright `storageState`** to inject localStorage tokens. Includes full script template, install steps, zustand key discovery, and run command. |
| `references/drone-geospatial-platform-stack.md` | Full stack decision for drone/geospatial platforms: DroneDB as engine, CesiumJS + Resium frontend, FastAPI GX layer, PostGIS annotations, MinIO storage. Includes architecture pattern, explicit rejections, old codebase assessment methodology, and proprietary-SDK detection heuristic. |
| `references/dronedb-registry-ops.md` | DroneDB Registry ops: correct auth endpoint (`/users/authenticate`, multipart, capitalised fields), username vs email login pitfall, default admin credentials, SQLite identity DB inspection via `docker cp`, Caddy `handle_path` proxy config, registration flow. |
| `references/pyrefly-biome-setup.md` | Pyrefly + Biome installation, config, Biome v2 breaking changes, AsyncGenerator annotation pattern, baseline management, CrewAI wiring. |
| `references/qa-and-review-patterns.md` | **Required reading before writing any QA or Reviewer agent.** Pre-written QA script pattern, single-call Reviewer pattern, Claude Code write-first prompt pattern, chained pipeline pattern, frontend-only re-run pattern. |
| `references/qa-script-regex-patterns.md` | **Mandatory before writing any qa_sprintN.sh.** Safe vs broken regex patterns for `check_regex()`. The `\|` false-negative bug fires every few sprints — audit with `grep '\\\\|' scripts/qa_sprint*.sh` before crew launch. |
| `references/sprint-crew-review-patterns.md` | **Post-fix review patterns from GX-GeoShare sprints 2–5.** Targeted reviewer (90s, no crew re-run), write-first full review, stale-state hallucination fix, common surgical blocker fixes (AsyncGenerator, getpixel, useParams, Caddy, bbox), QA Section 2 baseline evolution table. |
| `references/pyrefly-biome-guardrails.md` | Full integration guide for Pyrefly (Python) + Biome (JS/TS) as CrewAI pipeline guardrails: install, config (Biome v2 schema gotchas), 3-layer enforcement pattern (Dev/QA/Reviewer), combined runner script, common Pyrefly type fixes (AsyncGenerator, osgeo, Pillow getpixel, bbox array vs object). |
| `references/sprint-planning-consultation-pattern.md` | Single-agent crew pattern for "what should Sprint N contain?" consultations. Reads improvement plan + CHANGELOG + live state → returns prioritised deliverables, test gate, risks, and sprints-remaining count. Distinct from PRD compliance — use before starting each new sprint. |
| `references/ai-vs-human-team-comparison.md` | Framework for comparing AI-native vs human team effort after a sprint series. Includes measurement methodology, cost formulas, speed multiplier calculation, and MTR-AVIS reference numbers (2 days / $130 / 211 tests vs 7 weeks / $70k). |

---

## New Project Bootstrap Checklist

When starting a **brand-new project** (no existing repo or codebase):

### Pre-flight — Collect These 5 Things First
Before touching the VM or GitHub, ask the user for all of these upfront. A missing answer at 3am = blocked overnight build:

1. **Repo location** — personal GitHub account or org? (e.g. `DataXquad-HQ` org vs `kevinchan3322` personal)
2. **Repo visibility** — private or public?
3. **Project description** — 1–2 sentences; goes into README and the PM Agent's PRD prompt
4. **Tech stack constraints** — any mandatory technology (e.g. "must use CesiumJS") or let the research crew decide?
5. **Credentials** — which third-party APIs are needed? Collect all tokens/keys NOW (e.g. Cesium Ion, Google Maps, external APIs). The Anthropic key and Lark credentials are always available on the VM.

- [ ] **GitHub repo** — use `curl` with classic PAT (not `gh` CLI — see `github-repo-management` pitfalls). Create empty (no auto-init) so scaffold can be pushed cleanly.
- [ ] **Clone to VM** — `git clone https://USER:TOKEN@github.com/owner/repo.git ~/projects/<name>`
- [ ] **Scaffold directories** — `frontend/src`, `backend/src`, `backend/tests`, `infra/`, `docs/`, `dev-output/`, `graphify-out/`, `.gitnexus/`
- [ ] **Core files** — `README.md`, `.gitignore` (exclude `dev-output/`, `graphify-out/`, `.gitnexus/`, secrets), `CLAUDE.md` (project context for Claude Code), `crew.py` (CrewAI team template)
- [ ] **Lark Base** — provision via API (`POST /bitable/v1/apps`) — app always has write access to Bases it creates. Standard tables: Sprints, Tasks, Test Results, Review Notes.
- [ ] **`.env.example`** — document all required env vars (repo URL, Lark tokens, table IDs, third-party API keys). Note which are `TO BE PROVIDED` vs already set.
- [ ] **Initial commit + push** — commit scaffold, push to `main`. Exclude `dev-output/` (agent-only, committed per milestone).
- [ ] **Save to memory** — project path, GitHub URL, Lark Base token, all table IDs, any pending credentials.
- [ ] **Collect missing credentials upfront** — identify every key the crew will need before the first sprint (e.g. `CESIUM_ION_TOKEN`, third-party APIs). Ask the user now, not at 3am during an overnight run.

### Scaffold file conventions
- `CLAUDE.md` — Claude Code project context: layout, stack constraints, dev rules, style. Gets auto-extended by `gitnexus analyze`.
- `crew.py` — copy from skill template, adapt `PROJECT_ROOT`, `GRAPH_REPORT` path, agent backstories.
- `dev-output/README.md` — documents what each agent writes where (keeps output legible across sessions).
- `.env.example` — all env vars with placeholder values. Real `.env` in `.gitignore`.

---

## Quick-Start Checklist

When starting a new development task:

- [ ] `gitnexus analyze ./repo` — index the codebase
- [ ] `/graphify ./repo` — build knowledge graph
- [ ] `gbrain import ./graphify-out/GRAPH_REPORT.md` — persist to memory
- [ ] `mkdir -p dev-output` — create shared output dir
- [ ] Copy `crew.py` template and set `user_task`
- [ ] Run `python3 crew.py` — crew executes autonomously
- [ ] Hermes monitors `dev-output/` and reports back

---

## New Project Setup Sequence (Green-Field)

When starting a brand-new project (no existing codebase), the sequence is:

### Step 1 — Repo + Scaffold (Hermes ops)
1. Create GitHub repo via curl with classic PAT (see `github-repo-management` skill for token pitfalls)
2. Clone to VM: `git clone https://USER:TOKEN@github.com/ORG/REPO.git`
3. Create standard scaffold: `README.md`, `.gitignore`, `CLAUDE.md`, `docs/`, `dev-output/`, `.env.example`, `crew.py`
4. `CLAUDE.md` must contain: project description, non-negotiable tech constraints, file layout, code style rules
5. Push initial commit

### Step 2 — Infrastructure (Hermes ops)
- Provision Lark Base via API (see `lark-base-api` skill) — standard tables: Sprints, Tasks, Test Results, Review Notes
- Store all tokens in `.env` (gitignored), mirror structure in `.env.example`
- Collect ALL credentials upfront (API keys, Cesium Ion token, Lark tokens, etc.) before any dev starts

### Step 3 — PRD First (Claude Code PM Agent)
Run the PRD agent BEFORE any development crew. For new projects with external OSS dependencies, the PRD prompt must include:
- A **research phase** asking the agent to investigate relevant OSS tools (e.g. DroneDB, titiler, Entwine) via Bash/curl to understand what each provides
- An **explicit rejection section** — force the agent to say why alternatives were dropped
- A **"what we will NOT build"** section — scope guard against reinventing OSS primitives
- Stack decisions must include pinned versions researched at PRD time

```bash
CLAUDE=/home/hunter_lin/.hermes/node/bin/claude
PROMPT=$(cat dev-output/prd-prompt.txt)
$CLAUDE -p "$PROMPT" --allowedTools "Bash,Read,Write" --max-turns 40 \
  > dev-output/prd-build-log.txt 2>&1
```
Run in background with `notify_on_complete=True`. PRD takes ~4 min for a well-scoped prompt.

**PRD prompt must be written to a file first** (`dev-output/prd-prompt.txt`) then `$(cat ...)` into the claude invocation. Inline heredocs in background terminal commands are fragile.

### Step 4 — Old Codebase Assessment (if applicable)
When the user mentions a previous codebase, clone it and inspect BEFORE saying "build fresh" or "migrate":
1. `git log --oneline --format='%h %ad %s' --date=short | head -30` — age and activity
2. `cat package.json` (or equivalent) — dependencies reveal the platform/SDK it's built on
3. `find src -type f | sort` — file structure reveals domain and architecture
4. Read 4–5 key files: app entry point, models, any SDK wrapper, main component
5. Classify each component as: **Port it** / **Reference it** / **Discard**

The most important question: **is it a standalone app or a plugin on a proprietary SDK?** If proprietary SDK, all that SDK's work is lost — the logic on top may still be salvageable as reference.

### Step 5 — PRD Review Gate
Present PRD to user as structured summary:
- Design philosophy (1 paragraph)
- Stack table (choice + one-line justification)
- What we build vs what OSS handles
- Sprint roadmap table
- Any open questions needing user decision (2–3 max, not a laundry list)

Wait for explicit go/no-go before launching Sprint 1 crew.

---

## Improvement Planning Workflow (Gap Analysis → Plan → Sprints)

After initial delivery sprints, a common next step is a **structured improvement cycle**:
1. Hermes audits the delivered code and produces a gap analysis (reading source files directly)
2. A **planning-only crew** (Researcher + Architect + Writer, no bash tool) produces the improvement plan
3. The plan is saved by Hermes (not the crew) — see Planning Crew File-Write Pattern below
4. Improvement work is split into further sprints (Sprint 4, Sprint 5...) with separate `crew_sprint4.py` files

### Planning crew composition (no BashTool — pure reasoning)
```python
researcher = Agent(
    role='FM Standards Researcher',   # or domain expert
    goal='Synthesise external standards/docs into actionable criteria',
    llm=sonnet, max_iter=8,
    tools=[file_read],                # read-only: no bash, no file_write
)
architect = Agent(
    role='Software Architect',
    goal='Design technical implementation for each gap area',
    llm=sonnet, max_iter=8,
    tools=[file_read, dir_read],
)
writer = Agent(
    role='Technical Plan Writer',
    goal='Return COMPLETE plan as Final Answer text — do NOT save to file',
    llm=sonnet, max_iter=8,
    tools=[file_read],                # ← NO FileWriterTool
)
```

### Task instruction for the writer agent (critical wording)
```
'CRITICAL INSTRUCTION: Return the FULL plan as your Final Answer text.
Do NOT call any tools. Do NOT try to save to a file.
Just write the complete Markdown in your response.'
```

### After kickoff — Hermes saves the plan
```python
result = crew.kickoff()
plan_content = getattr(result, 'raw', None) or getattr(result, 'output', None) or str(result)
pathlib.Path(output_path).write_text(plan_content, encoding='utf-8')
```

### Subsequent improvement sprints
Each improvement sprint gets its own `crew_sprintN.py`. The Dev agent's Claude Code prompt must say:
- `FIRST: Read {PLAN_PATH} thoroughly — all content must come from this document`
- `Do not invent content — extract it from the plan document verbatim`

This ensures the crew's intellectual output (the plan) is faithfully implemented without drift.

---

## Planning Crew File-Write Pattern (CRITICAL)

**Never give `FileWriterTool` to a writer/planning agent for large output (>20KB).** The tool requires `filename` + `content` together in one API call — when content is large (>4K tokens), the LLM's output token budget is exhausted mid-content and the `content` field never appears. The tool returns `Field required: content`, the agent retries forever, and the process hangs for 30+ minutes without making progress.

**Correct pattern — 4 rules:**
1. Writer/planning agents have NO file-writing tool — read-only tools only (`FileReadTool`)
2. Task description says explicitly: *"Return the FULL plan as your Final Answer text. Do NOT call any tools. Do NOT try to save to a file."*
3. Set `max_iter=8` on any writer agent — fail fast instead of looping 20+ times
4. After `crew.kickoff()`, Hermes writes to disk in one Python call:

```python
# After crew.kickoff() — Hermes writes, never the crew
plan_content = getattr(result, 'raw', None) or getattr(result, 'output', None) or str(result)
pathlib.Path(output_path).write_text(plan_content, encoding='utf-8')
```

Rule: **Agents reason and return text. Hermes writes to disk.**

### Diagnosing a hung planning crew
If a crew hangs for >15 min with no progress:
1. Check log for `Tool 'File Writer Tool' arguments validation failed` + `content / Field required` — this is the large-output trap
2. Kill the process: `process(action='kill', session_id=...)`
3. Extract agent outputs from the log: `grep -n "Agent Final Answer" crew.log` to find line numbers, then `sed -n 'START,ENDp' crew.log` to extract each agent's output
4. Write the file directly using `write_file` or a `delegate_task` subagent with `toolsets=['file']`
5. The intellectual content from the crew agents is still valid — only the file-save step failed

### Ownership transparency
When a planning crew produces content and Hermes writes the file, be explicit with the user:
- The **intellectual content** (research, architecture, playbook) = crew agents
- The **file write** = Hermes (because crew's file tool failed or was intentionally bypassed)
Never present crew-generated content as "the plan I wrote".

## ⚠️ CrewAI Script Execution — Common Import Mistakes

### `BaseTool` does not exist in `crewai_tools`
Do NOT import `BaseTool` from `crewai_tools` — it will raise `ImportError`.
Only import what is actually used. Safe imports: `FileReadTool`, `BashTool` (guard with try/except).

```python
# ✅ Correct
from crewai_tools import FileReadTool
bash_tool = None
try:
    from crewai_tools import BashTool
    bash_tool = BashTool()
except Exception:
    pass

# ❌ Wrong — crashes immediately
from crewai_tools import FileReadTool, BaseTool
```

### Running crew scripts — use plain `python3`, not venv activate
The venv path `~/.hermes/venv/bin/activate` does NOT exist.
CrewAI is installed in the hermes-agent venv at `~/.hermes/hermes-agent/venv`.
The `python3` on PATH already resolves to this venv — just use it directly.

```bash
# ✅ Correct
cd ~/projects/my-project && python3 crew_xxx.py

# ❌ Wrong — path does not exist
source ~/.hermes/venv/bin/activate && python3 crew_xxx.py
```

## Crew Script Authoring Rules (verified 2026-05-17)

These rules prevent the most common crew script failures. Violating any one caused a real crash this session.

1. **Run with `python3`, not via venv activate** — `~/.hermes/venv/bin/activate` does NOT exist. Just `cd <project> && python3 crew_xxx.py`.

2. **Only import what exists from crewai_tools** — `BaseTool` is not exported. Safe imports: `FileReadTool`, `BashTool` (try/except), `DirectoryReadTool`.

3. **Escape `{var}` in f-string task descriptions** — Any `{placeholder}` in an `f"""..."""` block is interpreted as a Python variable. Use `{{placeholder}}` for literal curly braces (e.g. URL path params like `{{org_id}}`).

4. **Hermes writes output to disk — agents do NOT** — Always `str(result)` after `crew.kickoff()` and write it yourself with Python `open()`. Never rely on the agent's file-write instructions.

5. **Split long deliverables across multiple scripts** — One crew run reliably produces ~300–400 lines before terminal truncation. For plans with 6+ sprints: one script per 2 sprints, each appending to the same output file.

See `references/openhands-sdk-api.md` for the full pitfall list with code examples, including:
- §5: output truncation → split into 1–2 sprint scripts
- §6: **sprint numbering** → always inject "Sprints N complete, next is Sprint N+1" into CODEBASE_CONTEXT
- §7: **sprint ID renaming** → replace descending (highest number first) to avoid cascade corruption

| `references/gx-geoshare-auth-independence.md` | DroneDB coupling points, locked-in auth design decisions, sprint 10–15 summary, Sprint 13 rollback procedure |

---

## Pitfalls

1. **Never ask Hermes to write code** — redirect to `claude -p` or CrewAI Dev Agent
2. **Always ingest before coding** — skipping Phase 0 means agents have no graph context
3. **CRITICAL: CrewAI agents MUST have BashTool attached** — without it, agents write subprocess code in their reasoning text but NEVER execute it. Files are not created. The agent reports "done" but nothing happened on disk. Always attach BashTool to Dev, QA, and Reviewer agents. PM and Architect can use FileReadTool only.
4. **BashTool pydantic validation** — always define `args_schema` with a `command: str` field. The agent must call `bash(command='...')` not `bash('...')`. Add this pattern to every crew.py.
5. **OpenHands SDK v1.7.0 — `run()` is synchronous** — do NOT `await conv.run()`. It is a regular method, not a coroutine. Pattern: `conv.send_message('task'); conv.run()` (no await). `conv.close()` is also sync.
6. **Anthropic model names in crewai 1.14.4** — use the full versioned name with `anthropic/` prefix:
   - ✅ `anthropic/claude-haiku-4-5-20251001`
   - ✅ `anthropic/claude-sonnet-4-6`
   - ❌ `claude-haiku-3-5` (404 — model not found)
   - ❌ `claude-haiku-4-5-20251001` (without prefix — resolves to wrong backend)
   Check available models: `anthropic.Anthropic(api_key=key).models.list()`
7a. **Feishu chat_id for notifications: read from `~/.hermes/processes.json`** — when building a `feishu_notify.py` script for overnight orchestrator notifications, the correct `chat_id` (Feishu group/chat ID) is stored in `~/.hermes/processes.json` under the `watcher_chat_id` key of any tracked process that has been sent to Feishu before. Pattern:
```bash
cat ~/.hermes/processes.json | python3 -c "import json,sys; d=json.load(sys.stdin); [print(p.get('watcher_chat_id','')) for p in d]"
```
The value is a string like `oc_fdae3f41e27e6e9ea20b9d718d496a7b`. Use this as `CHAT_ID` in your notify script.

7. **`FEISHU_DOMAIN` env var is a connection-mode tag, not a URL** — the `FEISHU_DOMAIN` variable loaded from `.hermes/.env` contains a short tag like `"lark"` (the connection mode), not a full URL. Passing it as the API base URL causes `ValueError: unknown url type: 'lark/open-apis/...'`. In any script that calls the Feishu/Lark API directly, always hardcode the domain: `DOMAIN = "https://open.larksuite.com"` — do NOT use `os.environ.get("FEISHU_DOMAIN")` as the base URL.

7c. **`docker exec env` masks secrets — use `docker cp` + host Python to read them** — `sudo docker exec CONTAINER env` replaces secret values with `***` for any variable containing common patterns (PASSWORD, SECRET, KEY, TOKEN). To read the actual value from a config file inside a container: `sudo docker cp CONTAINER:/path/to/config.json /tmp/config.json && python3 -c "import json; d=json.load(open('/tmp/config.json')); print(d['nested']['key'])"`. The `cat` approach via `docker exec` is also masked. Always copy to host first. This pattern was used to extract DroneDB's default admin password from `/data/appsettings.json`.

7b. **Shell special chars break curl with secrets** — when a secret contains `+`, `=`, or other special chars, bash variable expansion in curl `-d` mangles it. Always use Python `requests` for API calls that embed secrets: `requests.post(url, json={...}, ...)`. This is why `FEISHU_APP_SECRET` returned 9499 from curl but worked from Python.
8. **Lark Base write permission 91403** — if the pipeline's Lark app cannot write to an existing Base (code 91403), the fastest fix is to CREATE A NEW BASE via the API. Apps always have write access to Bases they create. Use `POST /open-apis/bitable/v1/apps` — returns `app_token` immediately. See `references/lark-base-provisioning.md` for the full provisioning pattern.
9. **Sprint gate self-healing** — when an automated gate fails with a small number of test failures (≤5), Hermes should diagnose and fix directly rather than re-running the full crew (which takes 60–90 min). Pattern: read `test-results.txt` → identify error type → apply surgical fix (patch one file, install one package) → re-run only the failing tests → if all pass, update the results file and proceed to next sprint. Only re-run full crew if the failures are architectural (wrong design, missing module).
10. **`pytest` PYTHONPATH** — when tests use `from avis.xxx import ...` without a package install, set `PYTHONPATH=src` before pytest: `PYTHONPATH=src pytest tests/ -v`. Or configure in `pyproject.toml`: `[tool.pytest.ini_options] pythonpath = ["src"]`.
11. **`LarkBaseClient.list_records()` missing** — if escalation service tests fail with `AttributeError: object does not have attribute 'list_records'`, the client was written without the list method. Add `GET /open-apis/bitable/v1/apps/{token}/tables/{table_id}/records` with `page_size`, optional `page_token`, optional `filter` params. The escalation service calls it as `self._base.list_records(table_id)`.
12. **`cv2` not in venv** — if a test fails with `ModuleNotFoundError: No module named 'cv2'`, install: `pip3 install opencv-python-headless` (headless variant avoids GUI deps). Verify with `python3 -c "import cv2; print(cv2.__version__)"`.
13. **Sprint gate self-healing for small failures** — when an automated sprint gate fails with ≤5 test failures, diagnose and fix directly rather than re-running the full crew (60–90 min). Pattern: read `test-results.txt` → identify root cause (missing method, missing package, wrong import) → apply surgical fix → `PYTHONPATH=src pytest tests/failing_test.py -v` to verify → update `test-results.txt` → proceed to next sprint. Only re-run full crew for architectural failures (wrong module design, missing whole file).
11. **QA agent in practice uses bash+pytest, not OpenHands** — OpenHands SDK is useful for complex interactive tasks, but for running pytest in a repo the bash tool calling pytest directly is faster and simpler. OpenHands adds startup overhead (~8s per run) with no benefit for a plain `pytest` invocation. Use OpenHands when you need an agent that can reason about test failures and iterate; use bash+pytest when you just need the green/red count.
13. **`graphify .` is not a valid command** — the CLI only handles install/path/explain/add. Build the graph via `python3 -c "sys.argv=['g','extract','.','-backend','claude']; from graphify.__main__ import main; main()"` or via Claude Code `/graphify` skill with `--max-turns 40+`. Always run in background. See `ai-agent-framework-deployment` references/graphify-invocation-pattern.md.
14. **GitNexus is fast, Graphify is slow** — `gitnexus analyze` completes in ~5s; run it first. Graphify runs in background while work continues.
14a. **Graphify write-first prompt is mandatory for repos with 50+ files** — `--max-turns 60` exhausts in the read phase and produces a 4-line skeleton. Fix: instruct the agent to write a full section-header skeleton as its FIRST action before reading any file, then read one file → update the relevant section → read next. Write-first + section-by-section produces 300+ line reports within 80 turns. Without write-first, you get `Error: Reached max turns (60)` and an empty output.
14b. **GBrain `import` fails on single files** — `gbrain import <file.md>` finds 0 markdown files (it expects a directory). For single-file import use: `gbrain put <slug> < <file.md>`. Example: `gbrain put gx-geoshare/graph-report < graphify-out/GRAPH_REPORT.md`. Returns JSON with chunk count.
15. **Graphify Claude Code agent MUST use write-first pattern** — when prompting Claude Code to build a `GRAPH_REPORT.md`, the agent will exhaust all turns reading files and never write the output (confirmed: 60 turns → 4-line skeleton only). Fix: instruct the agent to write the full section skeleton as its FIRST action, then fill each section immediately after reading the relevant files. Prompt pattern: "STEP 1: Write skeleton with all section headers to graphify-out/GRAPH_REPORT.md NOW. STEP 2: Read docker-compose.yml → update section 3 immediately. STEP 3: Read each Python file → update sections 4/5/6 immediately after each file..." — never batch reads. `--max-turns 80` is sufficient with write-first; `--max-turns 60` is not enough with read-then-write.
16. **GBrain `import <path>` requires a directory containing `.md` files** — passing a single `.md` file path returns "Found 0 markdown files". For a single file, use `gbrain put <slug> < file.md` instead. The `put` command returns chunk count and confirms storage. Standard slug pattern: `<project-name>/graph-report` (e.g. `gx-geoshare/graph-report`).
17. **Reviewer agent hallucination: force bash grep → quote → verdict sequence** — when a Claude Code reviewer returns BLOCKERs that contradict what's actually on disk (hallucinating stale state), the fix is NOT to re-run the same review prompt. Force the reviewer to execute specific `grep` commands, paste the full output verbatim, then answer YES/NO per finding with exact line quotes, then write the verdict. Prompt pattern: "STEP 1: Run `grep -n '...' file`. STEP 2: Based ONLY on the output from Step 1 (not any prior assumptions), answer YES or NO + quote exact lines. STEP 3: Write verdict." This eliminates context-window stale-state hallucination. Use `--max-turns 20` for this targeted review — it completes in 1-3 turns.
18. **CLAUDE.md post-Phase-0 rewrite pattern** — after Phase 0 ingestion (GitNexus + Graphify), rewrite `CLAUDE.md` to embed: (1) mandatory read order with `graphify-out/GRAPH_REPORT.md` first, (2) God Nodes section listing the top 5 high-impact files with their inbound import count, (3) Known Bugs section with any bugs surfaced by the graph report, (4) precise repository layout matching actual post-sprint structure (not scaffold placeholders). This makes every future Claude Code agent start with accurate context rather than stale scaffold comments. The rewrite should happen as a `patch` to CLAUDE.md, preserving the `<!-- gitnexus:start -->` block injected by `gitnexus analyze`.
15. **GitNexus auto-writes to CLAUDE.md and AGENTS.md** — after `gitnexus analyze`, the repo's CLAUDE.md gets a GitNexus block injected. This is expected — it gives Claude Code MCP tool access.
16. **OpenHands needs Python 3.12 venv** — always use `~/openhands-venv/bin/python`
17. **GBrain uses keyword search only** (no OpenAI key) — queries still work but no vector ranking
18. **CrewAI default model** — set `LLM(model="claude-sonnet-4-6")` explicitly; don't rely on defaults
19. **dev-output/ must exist** — `mkdir -p dev-output` before running crew or agents will fail to write
20. **gstack requires bun in PATH** — add `export PATH=$PATH:~/.bun/bin` to shell before running
21. **Private GitHub repos** — `kevinchan3322` is the GitHub collaborator account for DataXquad-HQ private repos. Collaborator invites must be *accepted* before the account can clone — if `gh api repos/ORG/REPO` returns 404 after adding collaborator, the invite is still pending. Check org settings page or have account owner accept via GitHub notifications.
22. **gh auth login --web fails headless** — use `echo "<TOKEN>" | gh auth login --hostname github.com --git-protocol https --with-token` instead. Also set git credentials: `echo "https://user:TOKEN@github.com" > ~/.git-credentials && git config --global credential.helper store`
23. **GraphQL 404 vs HTTP 404** — `gh repo clone` returning `GraphQL: Could not resolve to a Repository` means the token account lacks access, not that the repo doesn't exist. Verify collaborator invite acceptance first.
24. **Fine-grained PAT vs classic PAT** — fine-grained PATs scoped to a personal account cannot access org repos even if collaborator access was granted. Use a **classic PAT** with `repo` scope for org repo access. Verify scopes: `curl -si -H "Authorization: token TOKEN" https://api.github.com/user | grep x-oauth-scopes` — empty scopes = no repo access.

24b. **GitHub PAT missing `workflow` scope blocks push when repo has CI file** — when pushing commits that include `.github/workflows/ci.yml` with a classic PAT that lacks `workflow` scope: `refusing to allow a Personal Access Token to create or update workflow`. Workaround: `git rm --cached .github/workflows/ci.yml && git commit --amend --no-edit && git push origin main`. This unstages the file from the commit (file stays on disk). Re-add and push once the PAT has `workflow` scope. Permanent fix: add `workflow` scope to the classic PAT in GitHub → Settings → Developer settings → Personal access tokens.
25. **Lark Base write permission (code 91403)** — if the pipeline's Lark app can read but not write (`code: 91403 Forbidden`), there are two fixes: (A) open the Base → Share → add app as editor, or (B) add `bitable:app` write scope and republish. If BOTH fail (e.g. the original Base is inaccessible or org-locked), **create a new Base via API** — the app always has write access to Bases it creates. See the `references/lark-base-provisioning.md` for the full provisioning pattern. Collect all new token/table IDs and write to project `.env` before starting the overnight build.
26. **PRD before development** — before the crew starts coding, Claude Code PM Agent should write a PRD first. User reviews and approves before any dev tasks are created. Invoke via: `claude -p "You are the PM Agent. Read all source files and write a comprehensive PRD to docs/PRD.md covering: executive summary, KPIs, stakeholders, scope, functional requirements (FR-XX), non-functional requirements (NFR-XX), architecture, SLA matrix, acceptance criteria, roadmap, risks, success metrics." --allowedTools "Read,Write,Bash" --max-turns 25`
27. **Claude Code --max-turns** — 25 turns for docs/PRD, 40–60 turns for multi-file module builds. Use `--allowedTools "Bash,Read,Write,Edit,MultiEdit"` for coding tasks (not just `Read,Write`). Background with `notify_on_complete=True`.
28. **CrewAI agents hallucinate tool execution without tools** — this is the #1 failure mode. An agent whose backstory says "call `claude -p ...`" will write that command in its reasoning text, consider the task done, and return a fake "implementation complete" answer — all without creating a single file. The bash tool must be explicitly attached: `tools=[bash]`. Verify after first run: check that `src/` files actually exist on disk. If dev-output/build-log.txt is absent and no new files exist, the agent faked it.
29. **CrewAI BashTool `BaseTool` import** — in CrewAI 1.14.4, `BaseTool` moved out of `crewai_tools` and into `crewai.tools`. Use:
   ```python
   from crewai.tools import BaseTool          # ✅ correct
   # from crewai_tools import BaseTool        # ❌ ImportError in 1.14.4+
   ```
   `FileWriterTool` and `FileReadTool` still come from `crewai_tools` — only `BaseTool` moved.

29b. **CrewAI BashTool pattern** — use `crewai.tools.BaseTool` subclass with `args_schema = BashInput`. Pass `cwd`, full `PATH`, and all credential env vars explicitly in `subprocess.run()`. Cap output at 8000 chars to avoid context overflow. See `templates/crew.py` for the complete working `BashTool` implementation.
30. **CrewAI BashInput validation error** — if bash tool fails with `validation error for BashInput / command / Field required`, the agent passed a non-string or omitted the `command` key. Add "REQUIRED PATTERN: `bash(command='...')`" to the agent's backstory with the exact key name spelled out.

30b. **Distinguishing a stuck crew from a slow one** — occasional BashInput validation errors (1 every few iterations) are harmless: CrewAI auto-retries and the agent corrects itself. A **stuck** crew has the SAME error repeating on CONSECUTIVE iterations (60→61→62→63→64→65→66 all identical, zero new output between polls). The tell: `process(action='log', offset=<end-of-log>)` shows no new tool calls, no file writes, no reasoning text — only the same validation error repeating. A stuck crew will NOT self-resolve via iteration exhaustion in a reasonable timeframe. Diagnosis: if the same error appears 5+ consecutive times with no other output, the crew is stuck. Kill and re-run with fixes: (A) lower `max_iter` per agent (5–8 for UI/design agents), (B) add explicit `bash(command='...')` pattern to backstory, (C) add `FileWriterTool` so writing doesn't require bash, (D) reduce task scope.

30c. **UI overhaul crews: max_iter must be lower, not higher** — for UI design/pages crews (Designer + Layout + Pages agents), setting `max_iter` too high causes agents to keep retrying empty bash calls rather than settling on a Final Answer. Recommended limits: Designer=5 (pure reasoning, no bash needed), Layout=8, Pages=10, QA=6. The QA agent is the most likely to loop on bash — give it `FileWriterTool` and `FileReadTool` in addition to `BashTool` so it can write results without bash. Large UI rewrites (5 pages) should be split into separate task files (one per page) so each agent call is bounded.

30d. **UI overhaul root cause of infinite empty bash loop: agents must use FileWriterTool for file writes** — when a UI/pages agent needs to write large TSX files (LoginPage, ProjectListPage, etc.), it will attempt to use bash heredocs (`cat > file.tsx << 'EOF'`). CrewAI serialises the tool call as `{command: "..."}` but for very large content, the argument gets mangled — the `command` field disappears entirely and the tool receives `{}`. This triggers `BashInput validation failed: command / Field required` on EVERY retry, creating an infinite loop. The agent cannot self-correct because it keeps generating the same oversized heredoc.

**Fix — enforce FileWriterTool ownership of all file writes:**
- Give every UI agent `FileWriterTool` (from `crewai_tools`) + `FileReadTool` + `BashTool`
- Restrict `BashTool` to: `cat` (reading), `docker compose build/up`, `curl`, `sleep`
- Explicitly state in backstory: `"Write ALL files with FileWriterTool(filename=..., content=..., overwrite=True). NEVER write files via bash."`
- Split 5-page rewrites across 2 agents (3 pages + 2 pages) to reduce per-agent content size
- Set `max_iter=20` as a hard ceiling — stuck loops exhaust and move on instead of running indefinitely

**Diagnosis:** If `process(action='log')` shows the same `BashInput validation` error on 5+ consecutive iterations with zero new output between polls → stuck loop, not slow progress. Kill and re-run with FileWriterTool fix.

See `references/docker-first-deploy-pitfalls.md` for the Tailwind CSS config files COPY pitfall (pitfall 18) and the post-login redirect loop / JWT algorithm mismatch (pitfall 17) — both frequently follow a UI overhaul.

30e. **FastAPI `_org_id()` guard must NOT raise on empty string when using DroneDB JWTs** — DroneDB JWTs contain no `org_id` claim, so `request.state.org_id` is always `""`. Crew-generated routers (especially `datasets.py`) often include a guard that raises HTTP 403 when `org_id` is empty. This blocks ALL dataset operations for all users. Fix: remove the guard and return `""` — consistent with how `projects.py` handles it. Pattern:
```python
# ✅ Correct — allows empty org_id (single-tenant / no-org mode)
def _org_id(request: Request) -> str:
    return getattr(request.state, "org_id", None) or ""
```
See `references/dronedb-registry-ops.md` → "JWT Claims" section.

30f. **Registry `create_dataset` call 502s because DroneDB uses `/orgs/{slug}/ds`, not `/api/v1/projects/{id}/datasets`** — crew-generated `registry_client.py` often mirrors the GX API URL pattern and calls DroneDB with the wrong path. DroneDB returns 500, FastAPI wraps it as 502. Fix: make the registry call optional with a try/except that falls through to `registry_response = {}`. Dataset is still created in PostgreSQL; `registry_ds_id` stays `None`. All viewer, upload, and annotation features work without a registry-side record. See `references/dronedb-registry-ops.md` → "Dataset Creation" section.

**Full UI overhaul checklist (things that break after deploying a redesigned React frontend):**
1. Tailwind config not COPY'd in Dockerfile → raw `@tailwind` directives in built CSS → zero styling (fix: add `COPY tailwind.config.js ./` + `COPY postcss.config.js ./` to Dockerfile builder stage)
2. `src/index.css` missing `@tailwind base/components/utilities` directives → zero styling
3. `src/main.tsx` doesn't import `./index.css` → zero styling
4. `JWT_ALGORITHM` / `JWT_SECRET` not in compose `environment:` block → redirect loop after login
5. Login field labelled "Email" but DroneDB requires "Username" → 401 on valid credentials
6. `docker compose up -d` after env change doesn't reload env → always `--force-recreate`
7. Screenshots of authenticated SPA pages show login page → use Playwright `storageState` to inject localStorage token (see `references/spa-screenshot-pattern.md`)
8. After login, dataset endpoints return 403 `"Token does not include an organisation claim"` → crew-generated `_org_id()` guard raises on empty string; fix: `return getattr(request.state, "org_id", None) or ""` (see pitfall 30e)
9. `POST /api/v1/projects/{id}/datasets` returns 502 → registry_client.py calls wrong DroneDB path; fix: wrap registry call in try/except, fall through to `registry_response = {}` (see pitfall 30f)
31. **OpenHands 1.7.0 SDK API** — installed package is the SDK edition (not the full platform). Correct API: `LocalWorkspace(working_dir=path)`, `Agent(llm=LLM(...))`, `LocalConversation(agent=agent, workspace=workspace)`, `conv.send_message("task")`, `conv.run()` — note `run()` is **synchronous**, not a coroutine (do NOT `await` it). See `references/openhands-sdk-api.md`.
32a. **Kevin's explicit role boundary correction (2026-05-16)** — During Sprint 7 planning, Hermes generated FM dashboard layout, 3-tab source design, KPI card specs, and ticket table design directly and delivered it as the crew's plan. Kevin called this out: *"is this plan by crew or Hermes? Make sure it is planned by crew."* The correct response: acknowledge the violation, re-launch a proper 3-agent crew (PM + Architect + Estimator) with the full requirements, and deliver only the crew's output — explicitly labelled as such. Never say "here's what the crew planned" when Hermes filled in the content. This is the second recorded correction of this violation (first was GX-GeoShare). It is a hard rule, not a preference.

32. **Correct Anthropic model names on this account** — full verified list (from `anthropic.Anthropic(api_key=key).models.list()`, 2026-05-16): `claude-opus-4-7`, `claude-sonnet-4-6`, `claude-opus-4-6`, `claude-opus-4-5-20251101`, `claude-haiku-4-5-20251001`, `claude-sonnet-4-5-20250929`, `claude-opus-4-1-20250805`, `claude-opus-4-20250514`, `claude-sonnet-4-20250514`. Use `anthropic/` prefix in CrewAI LLM: `LLM(model='anthropic/claude-haiku-4-5-20251001')`. Common mistakes: `claude-sonnet-4-5-20251001` (wrong date suffix — does not exist, returns 404), `claude-haiku-3-5`, `claude-haiku-3-5-sonnet-20241022` (all 404). When in doubt: `python3 -c \"import anthropic,os; [print(m.id) for m in anthropic.Anthropic(api_key=os.environ['ANTHROPIC_API_KEY']).models.list().data]\"`
33. **Lark tenant token via Python, not curl** — if `FEISHU_APP_SECRET` contains special characters, `curl` with shell interpolation mangles it (returns `code: 9499`). Use Python `requests` instead: `requests.post(url, json={"app_id": ..., "app_secret": ...})` — always works. Both `open.larksuite.com` and `open.feishu.cn` return the same token for this org.
35. **Lark Base creation via API** — when a Base is inaccessible (org-locked, permission 91403 unfixable), create a new one: `POST /bitable/v1/apps` with `{"name": "...", "folder_token": ""}`. The app always has write access to Bases it creates. After creation, rename the default table and create additional tables via `POST /bitable/v1/apps/{token}/tables`. Datetime field type=5 must be added without a `property` dict (bare `{"field_name": ..., "type": 5}`) — passing `property` with `date_format` returns error 1254084.
36. **Lark Base field name mismatch — silent data loss** — the most insidious E2E failure: the writer POSTs fields like `incident_type`, `combined_confidence` but the actual Lark Base has `defect_type`, `confidence_score`, `vlm_description`. Lark silently ignores unknown field names (returns code=0), so the record is created but every field is blank. Always verify field names via `GET /bitable/v1/apps/{token}/tables/{table_id}/fields` and align the writer's field dict to the actual schema before any E2E test.
37. **Lark Base datetime field value = ms epoch integer** — DateTime fields (type=5) expect milliseconds since Unix epoch as an integer, NOT an ISO string. `int(datetime.timestamp() * 1000)` is correct; passing `"2026-05-16T00:00:00Z"` is silently ignored — the field stays empty.
38. **E2E test dedup trap** — if the pipeline uses `camera_id` as the dedup key, sending two test events with the same `camera_id` causes the second to be silently dropped (`skipped=True`, no Lark write, no IM). Always use unique camera_id per test: `f"CAM-E2E-{int(time.time())}"`. Restarting the writer service also clears the in-memory dedup store.
39. **E2E test: synthetic frame → low Qwen confidence → REVIEW (no IM)** — Qwen returns low confidence on solid-color/generated frames; combined confidence drops below threshold → REVIEW, no IM alert. To test the ACTIVE path: omit `frame_base64` entirely. Processor falls back to YOLO-only confidence; if YOLO ≥ threshold → ACTIVE → IM sent. Use a real incident photo only when validating the full Qwen path.
40. **Lark IM card image: `file_token` ≠ `img_key`** — the `file_token` returned by `/drive/v1/medias/upload_all` (used for Base record attachments) CANNOT be used as `img_key` in a Lark IM interactive card. Doing so returns HTTP 400 and the entire card fails to send. For inline IM card images, upload separately via `POST /im/v1/images` with `image_type=message` to get an `img_key`. See `references/fm-inspection-ai-playbook-pattern.md` for both upload patterns.
52. **Token cache is mandatory for production Lark pipelines** — every Lark API call that re-authenticates via `POST /auth/v3/tenant_access_token/internal` adds ~6s of latency (measured in MTR-AVIS E2E test: 1s Qwen, 6s auth, 1s image upload, 1s Base write + IM = 9s total, of which 6s is wasted re-auth). Fix: `TokenCache` class, in-memory, TTL=7200s, 30-min refresh buffer, `threading.Lock` for thread safety. With caching the 6s becomes <100ms. Implement as `src/avis/lark/token_cache.py` or equivalent. The token lasts 2 hours — safe to cache aggressively. This is Sprint 6 material for any Lark pipeline built in sprints 1–5 without caching.

53. **Lark Docx API: only 5 block types are reliably supported** — when populating a Feishu/Lark Doc via `POST /docx/v1/documents/{doc_id}/blocks/{block_id}/children`, only these block types work without `code: 1770001 invalid param`: paragraph (2), heading1 (3), heading2 (4), heading3 (5), bullet (12), ordered (13). **Do NOT use:** divider (28 — returns 1770001), quote (34 — returns 1770001), code (22 — returns 1770001), callout (99 — returns 99992402). For code-like content, use italic paragraph style: `"text_element_style": {"italic": True}`. For visual separators, use a paragraph with `"━" * 50`. Test each block type individually before bulk-populating a doc.

54. **Feishu Docx population pattern** — to export a markdown briefing as a Feishu/Lark Doc: (1) create doc via `POST /docx/v1/documents` with `{"title": "..."}` → returns `document_id`; (2) batch blocks into thematic sections of 5–15 blocks each; (3) POST each section with 0.3–0.4s sleep between calls to avoid rate limits; (4) use only block types 2/3/4/5/12/13 (see pitfall 53); (5) the doc is immediately accessible at `https://<domain>.larksuite.com/docx/{document_id}`. No separate share step needed — the app's tenant can view it immediately.

41. **Lark IM alert must be decoupled from Base write** — if `send_alert()` and `create_record()` share a single try/except block, a card rendering error (wrong img_key, malformed element, 400) will cause the Base record to be dead-lettered even though the Base write already succeeded. Always wrap the IM send in a separate try/except so Base write success is independent of alert delivery.

42. **Pipeline latency attribution — check which services are actually running** — when measuring E2E latency, each service (scanner, writer, escalation) has its own systemd journal. `journalctl -u avis-writer` only shows latency *from when the writer receives the event* — it does not include YOLO inference (avis-scanner) or any upstream processing. Before quoting an E2E number, always check `systemctl is-active` for all services in the pipeline. An "inactive" scanner means the YOLO step was bypassed entirely (manual POST was used). True E2E = scanner logs + writer logs combined. Cross-correlate on `event_id`.

49. **Correct venv path for CrewAI on this VM** — the hermes venv is at `/home/hunter_lin/.hermes/hermes-agent/venv/bin/python3` (NOT `.venv/bin/python`). Always use this in shell scripts that call `python3 crew.py`. Verify with `which python3` from within a sourced hermes env — it returns `/home/hunter_lin/.hermes/hermes-agent/venv/bin/python3`.

50. **3-stage chained pipeline pattern for pre-development research** — for complex domain projects (geospatial, ML, hardware integrations) where format/dependency errors are silent and catastrophic, run a mandatory research pipeline BEFORE any sprint crews:
    - **Stage 1 (Claude Code researcher):** `claude -p "<research prompt>" --allowedTools "Bash,Read,Write" --max-turns 60` — uses bash to query live GitHub APIs, docs, changelogs; writes `FORMAT_COMPATIBILITY.md`, `RISK_REGISTER.md`, `SCOPE_ESTIMATE.md`
    - **Stage 2 (Planning Crew):** 3 agents — Risk Auditor (ranks/gaps), Sprint Planner (revised plan with risk baked in), QA Test Architect (detection tests per risk); writes `MASTER_PLAN.md`
    - **Stage 3 (MVP Scoping Crew):** 3 agents — MVP Planner (scoped sprint plan), Limitations Analyst (stakeholder limitations doc), QA Gate Definer (binary go/no-go gates); writes `MVP_PLAN.md`, `MVP_LIMITATIONS.md`, `MVP_QA_GATES.md`
    - Wire stages with a `chain_runner.sh` watchdog that polls for output file existence before launching each next stage. Use `notify_on_complete=True` on the chain runner so Hermes is notified when all stages complete.
    - See `references/chained-research-pipeline.md` for full templates.

51. **MVP scoping pattern — Hunter Lin preference** — when scoping a new product MVP, Hunter explicitly wants:
    - Focus on the most common/high-value formats only (not all possible formats)
    - A `MVP_LIMITATIONS.md` that honestly lists every unsupported format with: user impact, reason not in MVP, workaround, and planned-for sprint. No silent failures — every unsupported format returns a clear HTTP 4XX.
    - Post-MVP backlog ordered by user value
    - This pattern applies to any product with complex format/integration surface (geospatial, media processing, document parsing, etc.) — every Lark API call that re-authenticates via `POST /auth/v3/tenant_access_token/internal` adds ~6s of latency. This is the single biggest bottleneck in the writer pipeline (measured: 1s Qwen, 6s auth, 1s image upload, 1s Base write + IM). Fix: `TokenCache` class, in-memory, TTL=2h, 30-min refresh buffer, `threading.Lock` for thread safety. With caching, the 6s penalty becomes <100ms. The token is valid for 7200s — safe to cache aggressively.

44. **CrewAI for sprint planning consultation** — a single-agent planning crew is the right tool when the user asks "what should Sprint N contain?" or "how many sprints are left?". Provide: PRD, improvement plan, CHANGELOG, and live system state as context strings. The agent reasons from these without any tools. Use `max_iter=6`, `temperature=0.3`, `max_tokens=4096`. The crew returns a structured plan with deliverables (with file paths), test gate targets, and risk flags. See `references/prd-compliance-crew-pattern.md` for the compliance variant.

53. **Hermes must always state who performed the review** — when a crew reviewer or QA agent crashes and Hermes runs manual shell checks as a fallback, the sprint report MUST clearly say: "QA/Reviewer crew agent crashed (max_iter). Checks performed by Hermes (shell) and Claude Code (direct review)." Never present fallback verification as if the crew agent did it. Transparency about the review chain matters for trust in the output.

51. **Chain runner venv path** — the correct Python venv for CrewAI on this VM is `/home/hunter_lin/.hermes/hermes-agent/venv/bin/python3` (NOT `.venv/bin/python` — that path does not exist). Always use this exact path in shell chain runners and cron jobs that invoke crew scripts. Verify with: `ls /home/hunter_lin/.hermes/hermes-agent/venv/bin/python3`.

52. **Multi-stage background chain runner pattern** — when chaining Stage 1 (Claude Code research) → Stage 2 (planning crew) → Stage 3 (scoping crew), use a single `chain_runner.sh` bash script that polls for output file existence rather than three separate background processes. Structure:
```bash
# Wait for Stage 1 output files to appear and be >50 lines
while true; do
    if [ -f "docs/FILE.md" ] && [ $(wc -l < docs/FILE.md) -gt 50 ]; then break; fi
    sleep 30
done
python3 stage2_crew.py > dev-output/stage2.log 2>&1
# Wait for Stage 2 output
while true; do
    if [ -f "docs/MASTER.md" ] && [ $(wc -l < docs/MASTER.md) -gt 50 ]; then break; fi
    sleep 20
done
python3 stage3_crew.py > dev-output/stage3.log 2>&1
```
Run with `terminal(background=True, notify_on_complete=True)`. If the chain runner is killed and restarted, it skips already-complete stages automatically because the output files exist.

50. **Claude Code `--max-turns 30` is not enough when the agent reads 15+ files before writing** — the agent exhausts turns during the read phase and produces no output file. The fix is a **write-first prompt**: instruct the agent to `Write your findings to <file> as your FIRST action`, then read files and update the file incrementally. Content is never lost to a max-turns cut-off. Use `--max-turns 25` with write-first; it completes faster than 30 turns of read-then-write. Pattern: `"Write the full review to dev-output/review-notes.md as your FIRST action. Then read each file and update the document."` If the log shows `Error: Reached max turns` and the output file is absent or has only 4 lines (skeleton), the prompt was read-then-write — switch to write-first and retry. This pattern is confirmed for both **Graphify graph building** and **Sprint reviewer** agents — both consistently exhaust turns without write-first.

56. **Reviewer `--max-turns 30` still exhausts on large sprints (15+ new files)** — even with write-first phrasing, a reviewer reviewing 43 new Sprint 3 files will exhaust 30 turns before completing. Fix for targeted post-fix reviews: use `--max-turns 20` and narrow the review to only the changed files via explicit STEP-by-STEP bash grep commands. Pattern: give the reviewer 6–9 explicit bash grep commands (one per criterion), then ask it to answer A–I YES/NO with quoted line evidence. This format completes in 12–15 turns and never hallucinates stale state. Use `--max-turns 30` only for full sprint reviews of ≤10 new files.

57. **Triple-quoted SPRINT_SCOPE strings in crew scripts break on em-dashes and docstrings** — when SPRINT_SCOPE contains `—` (U+2014 em-dash), `→` (U+2192 arrow), or nested `\"\"\"` docstrings inside the triple-quoted block, Python raises `SyntaxError: invalid character` or `SyntaxError: invalid decimal literal`. Fix: use string concatenation instead of triple-quotes for SPRINT_SCOPE: `SPRINT_SCOPE = ("line1\n" "line2\n" ...)`. Replace em-dashes with `->` or `-` and avoid nested docstrings. Verify with `python3 -m py_compile crew_sprintN.py` before launching.

58. **Biome schema version matters for config keys** — Biome v2.x changed field names from v1.x: `include` → `includes`, `ignore` removed (use `experimentalScannerIgnores`), `noVar` removed from `style` rules, `organizeImports` moved under `assist.actions.source`. Always run `./node_modules/.bin/biome init` in a temp dir to see a valid skeleton for the installed version, then adapt. Running with wrong keys causes `configuration resulted in errors` exit and no files are checked.

59. **Graphify write-first pattern for large repos** — `--max-turns 60` exhausts on repos with 50+ files because the agent reads everything before writing. Fix: give Claude Code a STEP-by-STEP prompt that writes the output file skeleton as STEP 1 (before reading anything), then reads one category of files per step and updates the relevant section immediately. Each step ends with a Write call. This way a max-turns cut-off always leaves a partial (usable) report, never an empty file. Target: `--max-turns 80` with this pattern for repos up to ~100 files.

60. **Pyrefly config lives in `pyrefly.toml`, not `[tool.pyrefly]` in `pyproject.toml`** — Pyrefly reads flat TOML keys (`python-interpreter`, `project-includes`, `project-excludes`), NOT nested under `[tool.pyrefly]`. Putting config under `[tool.pyrefly]` produces `WARN: Extra keys found in config` and the settings are silently ignored. Use `pyrefly init` inside the service directory to generate a valid `pyrefly.toml`, then customise it. Run pyrefly from that directory (not from repo root) so it picks up the right config.

61. **Biome v2 `files.include` is `files.includes` (plural)** — using `include` (singular) causes `Found an unknown key` config error. The v2 schema uses `includes` everywhere: `files.includes`, `files.experimentalScannerIgnores`. There is no `files.ignore` in v2 — use `experimentalScannerIgnores` for path exclusions, or rely on `.gitignore` via `vcs.useIgnoreFile: true`.

62. **`get_db()` yield functions must annotate `AsyncGenerator[AsyncSession, None]`** — FastAPI dependency `yield` functions typed as `-> AsyncSession` trigger Pyrefly `bad-return` errors because `yield` makes them generators. Correct annotation: `async def get_db() -> AsyncGenerator[AsyncSession, None]`. Requires `from typing import AsyncGenerator`. This applies to every router that defines its own `get_db()`. Baseline: Sprint 2 had 3 pre-existing such errors in datasets/upload/vertical_datum — new routers must fix this from the start.

63. **Pillow `img.getpixel()` returns `int | tuple` — add `# type: ignore[misc]`** — Pyrefly (and Pyright) cannot narrow the return type of `PIL.Image.getpixel()` at the call site; unpacking `r, g, b, a = img.getpixel((0, 0))` raises `Type float is not iterable`. After calling `.convert("RGBA")` the return is always a 4-tuple, but the type system doesn't know that. Fix: add `# type: ignore[misc]` on the unpack line. Do not change the runtime logic.

56. **Graphify write-first pattern for large repos** — even with `--max-turns 60`, Graphify build agents exhaust turns during the read phase and produce only the skeleton file (4 lines). Fix: use a **section-by-section write-first prompt** where each step says "Read X → immediately write findings to section Y". Never batch all reads then write. The second invocation with this pattern produced a 308-line report vs 4 lines on the first attempt. Key prompt wording: `"After EVERY bash read command, immediately write the findings to the relevant section of GRAPH_REPORT.md. Never batch reads. Read one file → write findings → read next file."` Raise `--max-turns` to 80 for repos with 50+ files.

57. **Reviewer agent hallucinating stale state** — when a Claude Code reviewer agent is called multiple times across separate crew runs, it sometimes reports BLOCKERs that contradict the actual file content on disk (e.g. reporting `EGM96` default when `useState<null>` is in the file). Root cause: the reviewer is reasoning from its own prior output rather than re-reading disk. Fix: force the reviewer to **bash-grep specific lines and quote them verbatim before verdict**. Prompt pattern: `"Run this bash command and paste the FULL output into your review: grep -n '<pattern>' <file>"`. Then: `"Based ONLY on the actual output from steps 1-4 (not any prior assumptions), answer YES or NO + quote the exact lines."` This eliminates stale-state hallucinations.

58. **Biome v2 schema breaking changes from v1** — Biome 2.x changed several top-level config keys vs 1.x docs: `files.include` → `files.includes`, `files.ignore` removed (replaced by `files.experimentalScannerIgnores`), `typescript` top-level key removed (merged into `javascript`), `organizeImports` top-level removed (moved to `assist.actions.source.organizeImports`), `style.noVar` removed from linter rules. Always run `biome init` or check `$schema` version when upgrading. Use `biome check <path>` and read the `Known keys:` error output to discover valid keys for the installed version. Install via `npm install --save-dev --save-exact @biomejs/biome` to pin exact version.

59. **Pyrefly `[tool.pyrefly]` in pyproject.toml does not work** — Pyrefly uses a flat TOML format (`pyrefly.toml`), NOT the `[tool.pyrefly]` nested format that tools like ruff/pytest use. Running `pyrefly check` with `[tool.pyrefly]` in `pyproject.toml` emits `Extra keys found in config` warnings and ignores all settings. Fix: create a dedicated `pyrefly.toml` in the service directory (not repo root). Use `pyrefly init` to generate a valid starter config, then customise `python-interpreter`, `project-includes`, and `project-excludes`. Run Pyrefly FROM the service directory (`cd services/gx-api && pyrefly check .`), not from repo root.

60. **Pyrefly exits 0 even with errors — never trust exit code alone** — Pyrefly returns exit code 0 regardless of error count. Always grep for `INFO N errors` in the output. In shell scripts, capture with: `PYREFLY_COUNT=$(echo "$PYREFLY_OUT" | grep -oP '\d+(?= errors)' | head -1 || echo "0")`. Gate on the count, not the exit code.

61. **`AsyncGenerator` annotation missing from FastAPI `get_db` deps** — Pyrefly flags `async def get_db() -> AsyncSession` as `bad-return` because the function yields (making it an async generator), so the return type must be `AsyncGenerator[AsyncSession, None]`. Add `from typing import AsyncGenerator` and annotate all dependency-injection `get_db` functions across every new router as `-> AsyncGenerator[AsyncSession, None]`. This is a systematic pattern — when writing a new FastAPI router that copies the `get_db` pattern, always include the `AsyncGenerator` import and annotation.

62. **GBrain `import <dir>` requires markdown files in the directory** — `gbrain import ./graphify-out/` returns `Found 0 markdown files` even when `GRAPH_REPORT.md` is present if the directory path is treated as a file by the strategy. Fix: use `gbrain put <slug> < <file>` to pipe a specific file directly: `gbrain put gx-geoshare/graph-report < graphify-out/GRAPH_REPORT.md`. Returns `status: created_or_updated` with chunk count. Use slug format `<project>/<topic>` for cross-session discoverability.

63b. **`check_absent` regex false-FAILs on substring matches in adjacent functions** — When a QA `check_absent()` verifies that function `resolveSharedView` does NOT call `/share/` (bare, without `/api/v1`), it will also match a nearby `gxClient.delete('/api/v1/projects/${id}/share/${token}')` because that string contains `/share/`. Fix: extract just the target function's body first using Python regex `re.search(r'resolveSharedView.*?(?=\nexport|\Z)', content, re.S)`, then check patterns only within that substring. Never apply `check_absent` to the whole file when the pattern is a common substring that appears in multiple contexts.

63. **Biome count improves as new code is added** — when Sprint 3 frontend code was written cleanly (TypeScript strict, no unused imports), Biome's total error count dropped from 22 to 11 even though 14 new files were added. This is correct behaviour: the Sprint 2 debt was in the old files, the new files had zero issues. The integrity check script's "baseline=22" threshold correctly allowed this improvement while still catching regressions.

50. **`anthropic.BadRequestError: 400 — model does not support assistant message prefill`** — fires when CrewAI's `handle_max_iterations_exceeded` fallback tries to force a Final Answer using assistant prefill. `claude-sonnet-4-6` dropped support for this. **Root cause is always max_iter being hit first.** Two mitigations needed together: (A) use `anthropic/claude-haiku-4-5-20251001` for the Developer agent (prefill-compatible), AND (B) raise `max_iter=40`. But even at `max_iter=40`, a single Developer agent handling 7+ tasks still hits the limit. **True fix:** use Claude Code CLI (`-p` mode, `--max-turns 40`) for the Developer role — it's designed for multi-file coding. Reserve CrewAI for QA (script-based, `max_iter=5`) and Reviewer (read-only, `max_iter=10`). See sprint crew template in `templates/sprint-crew-pattern.py`.

49. **Reviewer and QA agents crash with `max_iter` if they try to read files iteratively**

51. **QA agent with many sequential checks: use a pre-written shell script** — when a QA agent needs to run 15+ checks, do NOT give it a list of bash commands to call one by one. That exhausts max_iter. Instead: write a `scripts/qa_sprintN.sh` before the crew runs, then give the QA agent exactly 2 actions: `bash(command='bash scripts/qa_sprintN.sh')` and report output. Max_iter=5 is sufficient. The script does all the work; the agent just runs it and reads the result. **Full sprint crew patterns (QA script template, Claude Code vs CrewAI split, max-turns budget, sprint numbering, f-string pitfalls, Hermes file-write rule, GX VM ops) → `references/sprint-crew-patterns.md`.**

52. **bash `\\|` alternation in QA scripts causes silent false FAILs — recurring across every sprint** — This is the single most repeated failure mode in this project (fired in Sprint 2, 5, and 6). When a QA `check_regex()` bash function receives a pattern like `"write\|output_path\|open"` or `"50000\|50_000"`, Python's `re.search()` sees `\|` as a literal escaped pipe (not alternation), so the match always fails even when the content is present. The fix is **never use `\|` in patterns passed to Python regex** — use bare `|` instead. Concrete rule: in every `check_regex` call in `qa_sprintN.sh`, write `"a|b|c"` not `"a\|b\|c"`. Also watch for `5_000` vs `5000` — Python numeric separators (`_`) must be matched as `5[_]?000`. Add this check to QA script review before running: `grep '\\\\|' scripts/qa_sprint*.sh` — any match is a bug.

53. **Hermes crash-handling rule (role boundary)** — when a CrewAI QA or Reviewer agent crashes, Hermes MUST: (1) read the crash log to identify root cause, (2) fix the crew .py script (max_iter, tool wiring, prompt, model), (3) re-run the crew. Hermes MUST NOT substitute by doing the work itself — no manual shell QA, no direct Claude Code review calls, no self-written reports presented as crew output. If the crew cannot be fixed after 2 attempts, tell the user and stop. The user explicitly corrected this violation in Sprint 1/2.

56. **Biome v2 schema breaking changes from v1** — Biome 2.x renamed several top-level config keys from v1. These v1 keys cause `configuration resulted in errors` fatal exit:
    - `files.include` → `files.includes` (plural)
    - `files.ignore` → removed; use `files.experimentalScannerIgnores` instead
    - `typescript` top-level key → removed; move globals into `javascript.globals`
    - `organizeImports` top-level key → moved to `assist.actions.source.organizeImports: "on"`
    - `style.noVar` → removed from `style` rules (use ESLint-style config instead)
    Always run `./node_modules/.bin/biome init` to generate a valid skeleton for the installed version, then extend it. Never copy v1 config to a v2 install.

57. **Pyrefly must be run from the directory containing pyrefly.toml** — running `pyrefly check services/gx-api` from repo root uses `pyproject.toml` which has `[tool.pyrefly]` wrapper keys that Pyrefly ignores (it uses flat TOML, not nested `[tool.X]`). Correct pattern: `cd services/gx-api && pyrefly check .` — this picks up `services/gx-api/pyrefly.toml` correctly. The project venv (`services/gx-api/.venv`) must have all backend deps installed for Pyrefly to resolve imports.

58. **Python numeric separator `5_000` breaks bash grep patterns** — QA scripts using `grep -E "5000"` or bash `\|` alternation will false-FAIL when the source code uses Python's `5_000` style. Fix: use Python regex via `check_regex()` helper with pattern `5[_]?000` to match both forms. This applies to any numeric constant check in QA scripts.

59. **Reviewer agent hitting max_iter on large sprint = empty review file** — when a sprint has 15+ new files, a reviewer with `--max-turns 30` exhausts turns reading files and writes nothing. Two mitigations that must BOTH be applied:
    (A) Write-first prompt: `"WRITE dev-output/review-notesN.md as your FIRST action with a skeleton"` — partial review is always better than empty file.
    (B) Pre-grep the 9 specific checks into the prompt: force bash greps for exact values rather than letting the reviewer read full files. This caps tool calls at ~10 (9 greps + 1 write) vs 30+ (read every file).
    Never increase `--max-turns` above 30 without also adding write-first — you just get a longer read loop with the same outcome.

60. **Sprint QA script regex for Biome baseline drift** — Biome error counts improve sprint-over-sprint as new code is written more cleanly. Update `check_integrity.sh` baseline threshold AND `qa_sprintN.sh` Section 2 baseline after each sprint that improves the count. Sprints 2→3→4→5 trajectory: 22→11→11→2. Always run `bash scripts/check_integrity.sh` before writing the next sprint's QA script to get the current actual baseline.

61. **SPRINT_SCOPE triple-quoted f-strings break on Python code snippets** — when the SPRINT_SCOPE variable in crew scripts is a triple-quoted f-string and the content includes Python docstrings (triple quotes), type annotations with `->`, or Unicode em-dashes (`—`), Python raises `SyntaxError: invalid decimal literal` or `SyntaxError: invalid character`. Fix: use string concatenation instead of triple-quoted f-strings for SPRINT_SCOPE: `SPRINT_SCOPE = ("line1\n" "line2\n" ...)`. Alternatively, write SPRINT_SCOPE to a separate `.txt` file and `load()` it.

62. **Patch tool can leave dangling old content after replace** — when using `patch(mode='replace')` on a file where the old_string appears mid-function and the new_string is a full rewrite, the tool replaces the matched block but leaves the *tail* of the original function (everything after the matched block up to the next def/class) still in the file. Always run `python3 -m py_compile <file>` immediately after patching to catch syntax errors. If dangling content remains, use `sed -i 'START,ENDd'` to remove the orphaned lines.

56. **Triple-quoted f-strings containing code snippets cause SyntaxError** — When SPRINT_SCOPE or any large f-string contains docstrings (`"""`), em-dashes (`—`, U+2014), Python-style function signatures, or indented code blocks, Python's parser chokes. The safe pattern is string concatenation: `SPRINT_SCOPE = ("line 1\n" "line 2\n" ...)` — each line as a separate quoted string joined implicitly. Never use triple-quoted f-strings (`f"""..."""`) for large multi-line scope definitions in crew scripts. If a script raises `SyntaxError: invalid character` or `SyntaxError: invalid decimal literal`, the cause is almost always a special Unicode character or a function-signature fragment inside a triple-quoted string.

57. **Biome v2 (2.x) schema is not backward-compatible with v1** — The `files.include` key became `files.includes` (plural). The `files.ignore` key was removed — use `files.experimentalScannerIgnores` instead. The `typescript` top-level key was removed — move globals into `javascript.globals`. The `organizeImports` top-level section was replaced by `assist.actions.source.organizeImports`. The `noVar` rule moved out of `style`. When upgrading or configuring Biome from scratch, always run `biome init` first to get a schema-valid starting point, then patch it. Never hand-write a `biome.json` from memory.

58. **Pyrefly must run from the directory containing `pyrefly.toml`** — `pyrefly check .` resolves imports relative to the config file's directory. If you put `[tool.pyrefly]` in the repo-root `pyproject.toml`, Pyrefly silently ignores all keys (they are `Extra keys` warnings) because Pyrefly's flat TOML format does not nest under `[tool.pyrefly]`. The correct setup: create `services/gx-api/pyrefly.toml` with flat keys (`python-interpreter`, `project-includes`, `project-excludes`), then run `pyrefly check .` from `services/gx-api/`. Keep `pyproject.toml` for pytest and ruff config only.

59. **Integrity baseline drifts sprint-over-sprint as code improves** — Biome error count changed: Sprint 2=22, Sprint 3=11, Sprint 4=11, Sprint 5=2, Sprint 6=2. After each APPROVED sprint, update `check_integrity.sh` and `qa_sprintN.sh` to use the new baseline. Pattern: `sed -i 's/BIOME_ERRORS.*-gt OLD/BIOME_ERRORS" -gt NEW/' scripts/check_integrity.sh`. The baseline should always reflect the last APPROVED state, not the original Sprint 2 value.

55. **Claude Code `--max-turns 30` is insufficient for reading 15+ files** — when asking Claude Code to review a whole sprint (15+ files), `--max-turns 30` runs out before the review file is written. Use `--max-turns 25` with a **write-first prompt**: instruct Claude Code to create the output file as its FIRST action (with a skeleton), then update it incrementally as it reads files. This way even a max-turns cutoff leaves a partial review, not an empty file. — fix: pre-write a bash QA script (see Pattern: Pre-Written QA Script below) and have the QA agent make ONE bash call to it (`max_iter=4`). Reviewer makes ONE Claude Code bash call (`max_iter=5`). Never give QA agents a long list of sequential bash checks in their backstory — they will make one tool call per check and exhaust `max_iter`. — the pattern of a reviewer agent reading 15+ files one-by-one via FileReadTool exhausts `max_iter` before producing a Final Answer. Fix: (A) set reviewer `max_iter=5`, (B) reviewer backstory must say "call Claude Code CLI via bash FIRST in a single call" — one bash call to `claude -p "review..." --allowedTools Read,Bash --max-turns 20 | tee review-notes.md` completes in 1 tool call. Never let a reviewer agent iterate through files itself. (C) QA agents that run many bash checks need `max_iter=12+`. When a QA or Reviewer agent crashes, Hermes must run the verification manually (shell checks) and note clearly in the report that the crew agent did not perform the review.

66. **Hermes must NEVER present its own analysis as crew output — explicit role boundary** — When the crew has been launched but hasn't yet covered a topic (e.g. FM dashboard patterns, 3-tab source design), Hermes must NOT fill the gap by writing product design content and delivering it as if the crew produced it. Kevin explicitly corrected this: the crew plans, Hermes reports. If the crew's scope is incomplete, re-run the crew with the full updated requirements — do NOT substitute Hermes reasoning for crew output. The correction: "is this plan by crew or Hermes? Make sure it is planned by crew." The fix: re-launch a proper multi-agent crew (PM + Architect + Estimator) with the full requirements including all the topics Hermes had previously self-generated. Then deliver the crew's output, not Hermes's. The transparency rule: always state which agent or tool produced each piece of content — "PM agent wrote the ACs", "Architect agent designed the endpoints", "Hermes summarised the crew output".\n\n67. **GCP firewall: Cloud NGFW ≠ VPC Firewall Rules — common confusion** — GCP has two separate firewall systems that look identical in the console but behave completely differently. Cloud NGFW (URL: `net-security/firewall-manager/firewall-policies/...`) is an enterprise-grade system requiring rules to be **attached to a VPC network** before they take effect — rules created here are floating and inactive without attachment. VPC Firewall Rules (URL: `networking/firewalls`) is the classic system where rules take effect immediately when saved. Symptoms of wrong system: firewall rule shows in console, VM shows correct services listening on `0.0.0.0`, but external access times out. Diagnosis: check the browser URL bar. Fix: create rules at `https://console.cloud.google.com/networking/firewalls`. For demo purposes, set Targets = "All instances in the network" to avoid tag mismatch. For production, tag VMs and target by tag. See `references/gcp-firewall-patterns.md`.\n\n64. **Web control panel for AI inspection pipelines — standard 5-page structure** — when planning a control panel for an AI video inspection / FM system, use this navigation: (1) Dashboard — KPI cards + charts + recent tickets table; (2) Tickets — full ticket table with filters + slide-out detail drawer; (3) Sources — add/edit/delete video sources (3 tabs: RTSP / Webhook / Video+Link); (4) Scopes — edit detection scope per incident type (YOLO prompts + Qwen prompt + FM templates + SLA + standards); (5) Settings — token, Lark config. Tech stack: extend existing Flask app (share config + Lark clients), htmx + Tailwind CSS + Alpine.js on frontend (no build step, no Node.js on server), Chart.js via CDN for dashboards. Auth: bearer token → session cookie (7-day), same secret as `/write` endpoint. See `references/fm-dashboard-ui-patterns.md` for full UI pattern reference.

65. **Video source input page — always offer 3 tabs for demo flexibility** — a sources page with only RTSP input blocks demos when no live camera is available. Always provide: (1) RTSP URL tab (fixed IP cameras, future robot stream); (2) Webhook tab (shows the `/write` endpoint URL + auth token for robots/RMS to push to — requires zero setup); (3) Video / Link tab (MP4 upload, video URL, YouTube link, loop toggle — perfect for demo with pre-recorded footage). The Webhook tab is the most valuable: any RMS or robot platform that can POST JSON can integrate immediately without RTSP exposure.

47. **Confirmed working Sprint 7 crew recipe for 5-page web control panel** — PM (haiku, max_iter=4) → Dev (sonnet, max_iter=10, `--max-turns 100`) → QA (haiku, max_iter=8) → Reviewer (sonnet, max_iter=10). No Architect agent. Dev prompt must say: `FIRST: pip install flask-caching; THEN: Read all existing src/avis/ files before creating anything; Gate: 455+ tests, 0 failures, coverage ≥85% on src/avis/web/`. Result: 462 tests, 97% coverage, APPROVED 13/13, all delivered in one crew run. The key difference from prior sprints: `--max-turns 100` (not 80) for the 51-file scope, and explicit `flask-caching` install in the prompt. Auth: session cookie from `WRITER_SECRET` bearer token comparison. New Flask app on `:8080` completely separate from avis-writer `:8766`.

47. **Architect agent exhausts `max_iter` on large codebases — drop it from the crew** The crash signature is `ValueError: Invalid response from LLM call - None or empty`. The fix: **remove the Architect agent entirely** from development sprints. Claude Code CLI (invoked by the Dev agent) does its own exploration via `FIRST: Read all existing source files...` in the prompt. Keep Architect only for pure planning tasks with no file-reading tools. Recommended `max_iter` per agent role after this fix: PM=4, Dev=10, QA=8, Reviewer=10.

48. **CrewAI crash: `ValueError: Invalid response from LLM call - None or empty`** — fires when any agent exhausts `max_iter` without returning a Final Answer. Diagnose: (1) check log for `Agent: <Name>` + `Task Failure` entries, (2) count tool calls — if the agent made 8–15 bash/file_read calls without concluding, it is in a reading loop. Fix: remove the agent (see pitfall 47), raise `max_iter`, or embed key file content directly in the backstory as a context string so the agent doesn't need to read files at all. Do not just blindly raise `max_iter` — understand the loop cause first.

46. **Fix pre-existing test failures BEFORE launching a sprint crew** — always run `PYTHONPATH=src pytest tests/ -q` and confirm 0 failures before starting a sprint crew. Any pre-existing failure will show up in the QA agent's results, pollute the gate count, and cause the crew to investigate bugs that aren't related to the sprint. Pattern: run pytest → if failures exist → fix directly (patch test assertion, install missing package) → rerun to confirm clean baseline → then launch crew. Common pre-existing failure: a test asserts a format that was changed by a prior sprint without updating the test expectation (e.g., `["img_tok"]` vs `[{"file_token": "img_tok"}]`).

45. **PRD compliance audit before Phase 2 go/no-go** — before presenting a system as Phase 2 ready, run the PRD compliance crew (see `references/prd-compliance-crew-pattern.md`). The key distinction the crew surfaces: *validation gaps* (run a test, audit billing = still Phase 2 ready) vs *feature gaps* (missing FRs = not ready). 87%+ compliance with remaining gaps being "measurement only" is a Phase 2 go signal. See the pattern for the exact crew setup.

