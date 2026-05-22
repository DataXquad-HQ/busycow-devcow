# Sprint Chain Design for Claude Code + CrewAI (validated 2026-05-20)

## Pattern: CrewAI Architect → Claude Code Executor → CrewAI QA (chained)

This is the validated pattern for running multi-sprint development pipelines where
CrewAI plans and verifies, Claude Code actually implements.

### File structure
```
project/
├── crew_chain.py              # Chain runner — loops sprints, stops on BLOCKED
├── crew_sprint2.py            # Per-sprint crew (or use crew_chain.py with sprint prompts)
├── output/
│   ├── sprint3_prompt.md      # Claude Code implementation spec (written by Hermes)
│   ├── sprint4_prompt.md
│   ├── ...
│   ├── sprint3_report.md      # CrewAI QA report for sprint 3
│   └── chain_report.md        # Full chain summary
└── scripts/
    └── gen_db_design.py       # Direct Anthropic SDK calls for large doc generation
```

### Sprint prompt template (write to file, never inline)

```markdown
# Sprint N — [Goal]

## Context
- Project: ~/projects/PROJECT
- [Connection strings, credentials, container names]
- [What was built in previous sprints]

## TASK 1: [Name]
[Exact bash commands or Python code to run]
[Expected output]

## TASK 2: [Name]
...

## TASK N: Verify
Python script checking:
1. [Concrete assertion 1]
2. [Concrete assertion 2]
Print VERIFICATION_PASSED=true if all pass.
```

Key rules for sprint prompts:
- ≤5 tasks per prompt (>5 → Claude Code hits max-turns mid-sprint)
- Always include a final "Verify" task that prints `VERIFICATION_PASSED=true`
- Write actual Python/bash code, not English descriptions
- Use `http://localhost:PORT` not container names for external API calls
- Specify encoding explicitly for any file I/O

### Chain runner pattern

```python
from crewai.tools import tool   # NOT from crewai_tools
import subprocess, os

@tool("run_claude_code")
def run_claude_code(prompt_file: str) -> str:
    """Execute sprint using Claude Code CLI."""
    cmd = (f'set -a; source ~/.hermes/.env; set +a; '
           f'claude -p "$(cat {prompt_file})" --dangerously-skip-permissions --max-turns 60')
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True,
        cwd=PROJECT_DIR, timeout=600)
    out = r.stdout + r.stderr
    return out[-3000:] if len(out) > 3000 else out

@tool("run_bash")
def run_bash(command: str) -> str:
    """Run verification bash command."""
    full = f"set -a; source ~/.hermes/.env 2>/dev/null; set +a; {command}"
    r = subprocess.run(full, shell=True, capture_output=True, text=True,
        cwd=PROJECT_DIR, timeout=120)
    return (r.stdout + r.stderr)[:2000]

def run_sprint(sprint_num: int) -> dict:
    """Run one sprint, return {approved: bool, report: str}"""
    prompt_file = f"{PROJECT_DIR}/output/sprint{sprint_num}_prompt.md"
    # Executor agent: runs claude code
    # QA agent: runs bash verification checks
    # Both MUST have real tool objects attached
    ...
    result = crew.kickoff()
    report = str(result)
    with open(f"{PROJECT_DIR}/output/sprint{sprint_num}_report.md", "w") as f:
        f.write(report)
    approved = f"Sprint {sprint_num}: APPROVED" in report
    return {"approved": approved, "report": report}

def run_chain(start=3, end=8):
    for sprint_num in range(start, end + 1):
        result = run_sprint(sprint_num)
        if result["approved"]:
            print(f"✅ Sprint {sprint_num}: APPROVED")
        else:
            print(f"❌ Sprint {sprint_num}: BLOCKED — stopping")
            break
```

### QA verification task template

The QA agent's task description must specify actual bash/Python commands that check
real state. Without `run_bash` tool, the agent fabricates results.

```python
review_task = Task(
    description=f"""
Verify Sprint {sprint_num} acceptance criteria by running actual checks:

1. File existence: run_bash("ls ~/projects/.../src/agents/")
2. API health: run_bash("curl -sI http://localhost:8089 | head -3")
3. DB rows: run_bash("python3 -c \"import requests; r=requests.get(...); print(r.json()['count'])\"")

For each check: report actual output, then PASS or FAIL.
Final line MUST be: **Sprint {sprint_num}: APPROVED** or **Sprint {sprint_num}: BLOCKED**
""",
    agent=qa_agent,  # qa_agent MUST have run_bash tool
)
```

---

## Large Document Generation: Bypass CrewAI, Use SDK Directly

When a crew task produces a document >15KB (schema designs, full PRDs, architecture specs),
CrewAI's 80-char display box + tee pipe truncate the output at ~64KB log buffer.

**Fix:** Call the Anthropic SDK directly, split into logical parts:

```python
import anthropic
client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

results = {}
for part_name, prompt in [("tables_1_6", PROMPT_PART1), ("tables_7_11", PROMPT_PART2)]:
    msg = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=8192,
        messages=[{"role": "user", "content": prompt}]
    )
    results[part_name] = msg.content[0].text
    print(f"{part_name}: {len(results[part_name])} chars")

# Combine and save
full = "\n\n---\n\n".join(results.values())
with open("output/complete_design.md", "w", encoding="utf-8") as f:
    f.write(full)
print(f"SAVED: {len(full)} chars")
```

Split points for Baserow schema design: Tables 1-6 in part1, Tables 7-11 + ER diagram +
Views + Migration + Permissions in part2. Each part targets ~8K tokens output.

---

## Sprint Prompt Engineering Rules

1. **≤5 tasks per prompt** — Claude Code exits with `Error: Reached max turns` mid-sprint if >5 tasks
2. **Write prompt to file, pass via `$(cat file)`** — never inline prompts >3KB (ARG_MAX issues)
3. **Always end with a Verify task** that prints `VERIFICATION_PASSED=true` — this is what the QA tool checks
4. **Specify localhost URLs** — inside Docker containers, use `http://localhost:PORT` not container names for API calls from scripts running on the host
5. **Include full Python examples** in task specs — Claude Code implements better from concrete code than English descriptions
6. **Split large features across sprints** — one Sprint = one coherent deliverable the QA agent can verify in <5 bash checks
