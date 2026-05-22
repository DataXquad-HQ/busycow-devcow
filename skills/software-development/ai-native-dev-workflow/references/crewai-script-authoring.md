# CrewAI Sprint Script Authoring — Mandatory Pattern

Discovered during InfraInspect sprint automation (May 2026). Deviating from this pattern causes silent failures.

## Required Boilerplate

```python
import os, subprocess, pathlib
from crewai import Agent, Task, Crew, LLM
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from typing import Type

CLAUDE        = "/home/hunter_lin/.hermes/node/bin/claude"
ANTHROPIC_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

class BashInput(BaseModel):
    command: str = Field(description="Shell command to run")

class BashTool(BaseTool):
    name: str = "bash"
    description: str = "Run a shell command. REQUIRED: bash(command='...')"
    args_schema: Type[BaseModel] = BashInput
    def _run(self, command: str) -> str:
        env = os.environ.copy()
        env["PATH"] = "/home/hunter_lin/.bun/bin:/home/hunter_lin/.local/bin:" + env.get("PATH", "")
        env["ANTHROPIC_API_KEY"] = ANTHROPIC_KEY
        r = subprocess.run(command, shell=True, capture_output=True, text=True,
                           env=env, cwd=str(PROJECT_ROOT), timeout=600)
        return (r.stdout + r.stderr)[-12000:]

class FileReadTool(BaseTool):
    name: str = "file_read"
    description: str = "Read a file. REQUIRED: file_read(command='<path>')"
    args_schema: Type[BaseModel] = BashInput
    def _run(self, command: str) -> str:
        try: return pathlib.Path(command.strip()).read_text(encoding="utf-8")[-6000:]
        except Exception as e: return f"Error: {e}"

bash = BashTool(); file_read = FileReadTool()
sonnet = LLM(model="anthropic/claude-sonnet-4-5-20250929")
haiku  = LLM(model="anthropic/claude-haiku-4-5-20251001")
```

## Agent Rules

### Dev Agent (max_iter=20)
```python
SPRINT_SCOPE = """SPRINT N — Title
[compact task list]
"""  # define at module level

dev = Agent(
    role="Sprint N Developer",
    goal="Short specific goal",
    backstory=(
        "CALL 1 — scaffold:\n"
        f"  bash(command='{CLAUDE} -p \"WRITE FIRST.\\n\\n[concise spec ~500 chars]\""
        f" --dangerously-skip-permissions --max-turns 50 2>&1 | tee {BUILD_LOG}')\n\n"
        "CALL 2 — migrate + start:\n"
        f"  bash(command='cd backend && alembic upgrade head && uvicorn ...')\n\n"
        + f"\nFull spec:\n{SPRINT_SCOPE}"  # ← always append OUTSIDE the CALL blocks
    ),
    llm=sonnet, verbose=True, max_iter=20, allow_delegation=False,
    tools=[bash, file_read],
)
```

### Reviewer Agent (max_iter=5, EXACTLY 2 actions)
```python
reviewer = Agent(
    role="Sprint N Reviewer",
    goal=f"Write verdict to {REVIEW_NOTES}",
    backstory=(
        "Exactly 2 actions:\n"
        f"1. bash(command='{CLAUDE} -p \"Review. Write verdict to {REVIEW_NOTES}.\\n\\n"
        "Checks:\\n1. ls models/ -- 7 files\\n2. curl /health -- 200\\n\\n"
        "End with: VERDICT: APPROVED or VERDICT: BLOCKED -- [reason]\\n"
        f"\\\" --dangerously-skip-permissions --max-turns 15 2>&1')\n"
        f"2. file_read(command='{REVIEW_NOTES}')\n"
        "Return file content as Final Answer."
    ),
    llm=sonnet, verbose=True, max_iter=5, allow_delegation=False,
    tools=[bash, file_read],
)
```

## Pitfalls

| # | Symptom | Cause | Fix |
|---|---------|-------|-----|
| 1 | `ValueError: OPENAI_API_KEY is required` | No LLM specified → defaults to OpenAI | Add `llm=sonnet` to every Agent |
| 2 | `ValueError: Invalid response from LLM call - None or empty.` | Backstory > 3000 chars → LLM hits max_iter on forced final answer | Move full spec to module-level `SPRINT_SCOPE`, append at end: `+ f"\nFull spec:\n{SPRINT_SCOPE}"` |
| 3 | Agent reports done, no files written | BashTool not attached | Add `tools=[bash, file_read]` to all dev/reviewer agents |
| 4 | Reviewer runs out of iterations, no verdict file | More than 2 actions in reviewer backstory | Limit reviewer to exactly: (1) bash Claude review call, (2) file_read verdict |
| 5 | `permission denied on /var/run/docker.sock` in BashTool | Docker requires sudo | Use `sudo docker compose` in bash() calls |
| 6 | `could not translate host name "infra-postgres"` | Container hostname not resolvable from host | Use `localhost:<mapped-port>` — find via `sudo docker ps --format '{{.Ports}}'` |
| 7 | VERDICT: BLOCKED when code is correct | Reviewer blocked on curl check, service not started | Start service manually before crew run; or accept manual APPROVED after verifying file checks |

## Validation Checklist Before Running

```python
import ast
for f in crew_scripts:
    txt = open(f).read()
    ast.parse(txt)  # syntax check
    assert 'LLM(model=' in txt, "Missing LLM"
    assert '.hermes/node/bin/claude' in txt, "Missing CLAUDE path"
    assert 'BashTool' in txt, "Missing BashTool"
    assert 'max_iter=20' in txt, "Missing dev max_iter"
    assert 'max_iter=5' in txt, "Missing reviewer max_iter"
    assert 'SPRINT_SCOPE' in txt, "Missing SPRINT_SCOPE"
```

## Chain Runner Pattern

For sequential sprint chains (sprint N → N+1 only on APPROVED):

```bash
#!/bin/bash
# run_chain.sh
set -a; source ~/.hermes/.env; source /path/to/backend/.env; set +a
source /path/to/venv/bin/activate

run_sprint() {
    local N=$1
    python "crew_sprint${N}.py" 2>&1
    local REVIEW="dev-output/review-sprint${N}.md"
    local VERDICT="UNKNOWN"
    grep -q "VERDICT: APPROVED" "$REVIEW" 2>/dev/null && VERDICT="APPROVED"
    grep -q "VERDICT: BLOCKED" "$REVIEW" 2>/dev/null && VERDICT="BLOCKED"
    echo "Sprint $N: $VERDICT"
    [ "$VERDICT" != "APPROVED" ] && exit 1
}

for N in 3 4 5 6 7 8; do run_sprint $N; done
```

Run: `bash run_chain.sh 2>&1` in background with `notify_on_complete=True`.
