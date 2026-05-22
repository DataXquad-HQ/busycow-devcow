# CrewAI Sprint Script Anti-Patterns
# Discovered during InfraInspect v2 sprint chain (2026-05-19)

## Anti-pattern A: Dev agent exploration trap (Crash 13)

**Symptom:** `ValueError: Invalid response from LLM call - None or empty` after 80+ tool calls.

**Cause:** When backstory lists CALL patterns and task description is vague ("implement Sprint N"),
the dev agent treats backstory as guidance and "explores first" — running ls/cat/grep until
max_iter exhausted. Zero actual work done.

**Fix — tight prompt pattern (max_iter=8, commands in task.description):**
```python
dev_agent = Agent(
    backstory=(
        "You execute exactly 3 bash commands in order and return DONE. "
        "DO NOT run ls, cat, or any exploratory command."
    ),
    max_iter=8,  # 3 calls + retries — never needs more
)

dev_task = Task(
    description=(
        "Run these 3 bash commands IN ORDER. DO NOT explore first.\n"
        f"CALL 1:\n{CALL1}\n\n"
        f"CALL 2:\n{CALL2}\n\n"
        f"CALL 3:\n{SMOKE_CMD}\n\n"
        "Return 'DONE' after all 3."
    ),
    expected_output="DONE",
)
```

Template at: `geospatial-project-setup/templates/crew_sprint_tight_pattern.py`

---

## Anti-pattern B: Stale uvicorn causes reviewer false BLOCKED (Crash 14)

**Symptom:** Sprint code correct, reviewer BLOCKs with "routes return 404 — restart server".

**Cause:** uvicorn started once at sprint 1 never loads new routes from later sprints.

**Fix — add to every run_chain.sh after crew exits:**
```bash
pkill -f 'uvicorn app.main' 2>/dev/null; sleep 2
DATABASE_URL='...' MINIO_ENDPOINT='...' \
nohup /correct/path/uvicorn app.main:app --host 0.0.0.0 --port PORT \
    > /tmp/uvicorn_sprint${N}.log 2>&1 &
sleep 8  # wait for startup — use 8s not 6s to be safe
# Also always rebuild + redeploy frontend:
bun run build && cp -r dist/. /caddy/serve/dir/
```

Template at: `geospatial-project-setup/templates/run_chain_template.sh`

---

## Anti-pattern C: Wrong Python/uvicorn binary in chain script

**Symptom:** `ModuleNotFoundError: No module named 'fastapi'` when chain restarts uvicorn.

**Cause:** Project `.venv` may only contain a subset of deps (e.g., only fpdf2+PIL for report generation). `source .venv/bin/activate && uvicorn` picks up the wrong Python.

**Diagnosis:**
```bash
ls .venv/lib/python*/site-packages/ | grep -E 'fastapi|sqlalchemy|asyncpg'
# If empty → .venv is NOT the runtime
```

**Fix:** Always use absolute binary paths. On the InfraInspect VM:
- Backend runtime: system Python 3.10 at `/home/hunter_lin/.local/`
- uvicorn: `/home/hunter_lin/.local/bin/uvicorn`
- alembic: `/home/hunter_lin/.local/bin/alembic`
- python: `/usr/bin/python3.10`
- NEVER: `source .venv/bin/activate` for this project

---

## Reviewer agent pattern (prevents max_iter exhaustion)

```python
reviewer_agent = Agent(
    backstory=(
        "You execute exactly 2 actions:\n"
        f"1. bash(command='{CLAUDE} -p \"Run checks... write to {REVIEW_NOTES}. "
        "End with VERDICT: APPROVED or VERDICT: BLOCKED -- reason\" "
        "--dangerously-skip-permissions --max-turns 15 2>&1')\n"
        f"2. file_read(command='{REVIEW_NOTES}')\n"
        "Return file content as Final Answer."
    ),
    llm=haiku,   # haiku sufficient for review
    max_iter=5,  # only 2 actions needed
)
```

Key: reviewer makes ONE Claude Code call (not many bash checks), then reads the result.
Claude Code itself runs all the checks and writes the verdict — reviewer just orchestrates.
