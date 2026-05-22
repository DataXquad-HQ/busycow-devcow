# Chained Research → Planning → MVP Scoping Pipeline

Use this pattern for complex domain projects where format/integration errors are silent and catastrophic (geospatial, ML, media, hardware). Run BEFORE any sprint dev crews.

## When to Use
- New product with complex format or integration surface
- Stack involves multiple open-source tools with non-obvious compatibility gaps
- Silent data corruption is a risk (wrong coordinates, missing fields, bad encoding)
- User asks for "research the stack before coding" or "identify risks first"

## Stage 1 — Claude Code Research Agent

```bash
# Foreground: ~10-40 min depending on research depth
cd /path/to/project
CLAUDE=/home/hunter_lin/.hermes/node/bin/python3
PROMPT=$(cat dev-output/research-prompt.txt)

$CLAUDE -p "$PROMPT" \
  --allowedTools "Bash,Read,Write" \
  --max-turns 60 \
  > dev-output/research-build-log.txt 2>&1
```

**Research prompt must cover:**
- Format × tool compatibility matrix (what each tool ingests, what it outputs, what the next tool needs)
- Live GitHub issue query: `curl -s "https://api.github.com/repos/OWNER/REPO/issues?state=open&labels=bug&per_page=30"`
- Known bugs and version-specific failures
- Silent failure modes (no error, wrong result)
- Output files: `docs/FORMAT_COMPATIBILITY.md`, `docs/RISK_REGISTER.md`, `docs/SCOPE_ESTIMATE.md`

## Stage 2 — Planning Crew (3 agents)

```python
# agents: Risk Auditor (sonnet), Sprint Planner (sonnet), QA Test Architect (haiku)
# Risk Auditor: ranks top-10 risks by impact×likelihood, finds silent failure gaps
# Sprint Planner: rewrites sprint plan with format complexity and risks baked in
# QA Test Architect: defines detection test per risk
# Output: docs/MASTER_PLAN.md (Hermes writes, NOT the crew)
```

**Key agent rules:**
- All 3 agents: NO BashTool, NO FileWriterTool — pure reasoning only
- Task descriptions must say: "Return COMPLETE output as Final Answer. Do NOT call any tools."
- `max_iter=6-8` on all agents
- Hermes writes MASTER_PLAN.md from `getattr(result.tasks[N].output, 'raw', str(...))`

## Stage 3 — MVP Scoping Crew (3 agents)

```python
# agents: MVP Sprint Planner (sonnet), Limitations Analyst (sonnet), QA Gate Definer (haiku)
# MVP Planner: scoped sprint plan for chosen MVP format set only
# Limitations Analyst: honest "what users CANNOT do" table with workarounds
# QA Gate Definer: binary go/no-go gate per sprint (not ambiguous)
# Outputs: docs/MVP_PLAN.md, docs/MVP_LIMITATIONS.md, docs/MVP_QA_GATES.md
```

**MVP Limitations doc must include:**
- Supported formats table: Format | What happens | Viewer experience | Notes
- NOT supported table: Format | User impact | Reason | Workaround | Planned for
- Constraints on supported formats (e.g. "GeoTIFF: WGS84 only, max 4GB")
- Error behaviour: every unsupported format → HTTP 422 with machine-readable code + human message
- What does NOT happen (no silent acceptance, no silent corruption)

## Chain Runner Shell Script

```bash
#!/bin/bash
# chain_runner.sh — stages 2 and 3 auto-fire when previous stage outputs appear

set -a; source /home/hunter_lin/.hermes/.env; set +a
PROJECT=/path/to/project
VENV=/home/hunter_lin/.hermes/hermes-agent/venv/bin/python3   # ← exact path

# Stage 2: wait for research docs
while true; do
    if [ -f "$PROJECT/docs/FORMAT_COMPATIBILITY.md" ] && \
       [ -f "$PROJECT/docs/RISK_REGISTER.md" ] && \
       [ -f "$PROJECT/docs/SCOPE_ESTIMATE.md" ]; then
        sleep 20
        FC=$(wc -l < "$PROJECT/docs/FORMAT_COMPATIBILITY.md")
        [ "$FC" -gt 50 ] && break
    fi
    sleep 30
done
$VENV dev-output/planning_crew.py > dev-output/planning-crew-log.txt 2>&1

# Stage 3: wait for MASTER_PLAN.md
while true; do
    if [ -f "$PROJECT/docs/MASTER_PLAN.md" ]; then
        sleep 10
        MP=$(wc -l < "$PROJECT/docs/MASTER_PLAN.md")
        [ "$MP" -gt 50 ] && break
    fi
    sleep 20
done
$VENV dev-output/mvp_scoping_crew.py > dev-output/mvp-scoping-crew-log.txt 2>&1
```

**Launch the chain:**
```python
# Hermes: run Stage 1 in background first
terminal(background=True, notify_on_complete=True,
  command='$CLAUDE -p "$PROMPT" --allowedTools "Bash,Read,Write" --max-turns 60 > dev-output/research-build-log.txt 2>&1')

# Then launch chain runner in separate background process
terminal(background=True, notify_on_complete=True,
  command='bash dev-output/chain_runner.sh')
```

## MVP Format Scoping Pattern (Hunter Lin preference)

When the user says "focus on MVP / most common formats":
1. Propose a hard IN/OUT format list based on: frequency of use, pipeline complexity, silent error risk
2. Lock it as a constant in the MVP scoping crew prompt — agents must not deviate
3. For each OUT format: provide an exact workaround the user can do TODAY (e.g. "convert with ogr2ogr")
4. Every unsupported format must return HTTP 422 — never silently accept and silently fail

## Pitfalls

- **Stage 2/3 agents must NOT have FileWriterTool** — large output causes `content / Field required` tool validation loop. Hermes writes files from `task.output.raw`.
- **Venv path** on this VM: `/home/hunter_lin/.hermes/hermes-agent/venv/bin/python3` — NOT `.venv/bin/python`.
- **Chain runner polling** — check line count > threshold (not just file existence) to avoid triggering on empty/partial writes.
- **Research prompt depth** — for geospatial stacks, query live GitHub issues for real bugs, not just docs. Format compatibility bugs are rarely in official docs.
