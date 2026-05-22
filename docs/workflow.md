# AI-Native Development Workflow

## Hermes = Ops Only

Hermes never writes code. It:
- Deploys and maintains the stack
- Triggers CrewAI crews
- Reports results
- Reads logs and diagnoses failures

All code is written by Claude Code CLI, orchestrated by CrewAI.

---

## Standard Sprint Cycle

```
1. Plan        → Hermes writes sprint scope (what to build)
2. Phase 0     → GitNexus + Graphify ingest codebase (first time or after major refactor)
3. Crew        → CrewAI sprint crew: Developer → Reviewer
4. Verify      → Hermes reads review notes, smoke tests
5. Commit      → Claude Code already committed in the sprint
6. Next sprint → Repeat
```

---

## Sprint Crew Architecture

```python
# 1. Define what to build (in task.description, NOT backstory)
CLAUDE_CMD1 = f"{CLAUDE} -p \"Implement feature X: (1) create model, (2) add endpoint, (3) write tests\" --dangerously-skip-permissions --max-turns 40"

# 2. Developer Agent fires Claude Code
dev_agent = Agent(
    role="Sprint N Developer",
    backstory="Execute bash commands in order. DO NOT explore. Just run the CALL blocks.",
    tools=[bash],
    max_iter=8,   # NEVER >10 for dev agents
)

# 3. Reviewer Agent verifies
reviewer_agent = Agent(
    role="Sprint N Reviewer",
    tools=[bash, file_read],
    max_iter=5,
)
```

### Critical Rule: Commands in `task.description`, not `backstory`

```python
# ✅ CORRECT — commands in task.description
task_dev = Task(
    description=f"Run this:\n```\n{CLAUDE_CMD1}\n```\nThen output DONE",
    agent=dev_agent,
)

# ❌ WRONG — commands in backstory cause 87+ wasted exploration calls
dev_agent = Agent(
    backstory=f"Run: {CLAUDE_CMD1}",  # NEVER put CALL blocks here
)
```

---

## Sprint Chain Pattern

For large features, chain multiple sprints sequentially:

```bash
# run_chain.sh
python3 crew_sprint22.py && \
python3 crew_sprint23.py && \
python3 crew_sprint24.py
```

Or use a loop with failure handling:

```bash
for sprint in 22 23 24; do
    echo "=== Sprint $sprint ==="
    python3 "crew_sprint${sprint}.py" || { echo "Sprint $sprint FAILED"; exit 1; }
done
```

---

## Investigation Workflow

When something breaks:

1. **Hermes collects evidence** (before starting any crew):
   ```bash
   sudo docker compose ps
   sudo docker compose logs <service> 2>&1 | tail -40
   curl -sv http://localhost:<port>/<path> 2>&1 | head -30
   ```

2. **Paste into `EVIDENCE` string** in `crew_investigate.py`

3. **Run investigation crew** → get structured report with root causes and fix options

4. **Kevin approves one fix option** → Hermes runs fix crew

Rule: Investigation crews NEVER implement fixes. They report only.

---

## Code Understanding — Phase 0

Always run Phase 0 before development on:
- A new project
- A codebase you haven't touched in 2+ weeks
- After a major refactor

```bash
# From the project root:
gitnexus analyze .                    # code intelligence graph → .gitnexus/
python3 -c "..."                      # graphify → graphify-out/
gbrain import graphify-out/GRAPH_REPORT.md  # → persistent memory
```

After Phase 0, GRAPH_REPORT.md is the first thing every Claude Code agent reads.

---

## Quality Gates (gstack)

After each sprint, optionally run quality gates via Claude Code:

```bash
# In Claude Code:
/review     # Engineering code review
/cso        # Security review  
/qa         # Full QA (headless browser)
/ship       # Release pipeline
```

---

## Docker on GCP VM

All docker commands in crews must use `sudo docker`:

```python
# ✅ correct
bash_tool._run("sudo docker compose ps")

# ❌ fails: permission denied on /var/run/docker.sock
bash_tool._run("docker ps")
```

Port conflicts on this VM:
- `:80` → gx-caddy
- `:5432` → gx-postgres
- `:6379` → gx-redis
- `:8000` → other services

New stacks use alternate ports (`:8088`, `:5433`, etc.)
