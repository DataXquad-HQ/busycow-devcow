# CrewAI Sprint Chain — Claude Code as Real Executor

Validated pattern from twwater-ai project (2026-05-20). Solves the core problem
of CrewAI agents *hallucinating* execution results when they have no real shell tool.

## The Problem: Agents Hallucinate Without Real Tools

A CrewAI QA agent with no shell tool will fabricate "PASS" results with realistic-looking
output (timestamps, row counts, HTTP 200 responses). The crew succeeds with APPROVED
verdicts while zero work was actually done on disk. Always verify with real bash calls.

## Architecture

```
crew_chain.py
  └─ per-sprint crew (sequential):
       1. Executor Agent   ← has run_claude_code() + run_bash() tools
            └─ calls Claude Code CLI to do the REAL implementation
       2. QA Agent         ← has check_verification_passed() + run_bash() tools
            └─ runs ACTUAL bash commands to verify files/API state
  └─ chain logic: APPROVED → next sprint, BLOCKED → stop
```

## Key Tool: `run_claude_code`

```python
from crewai.tools import tool   # NOT from crewai_tools import tool (wrong in 1.14.4)

@tool("run_claude_code")
def run_claude_code(prompt_file: str) -> str:
    """Execute a sprint via Claude Code CLI. Returns last 3000 chars of stdout."""
    env = os.environ.copy()
    env_file = os.path.expanduser("~/.hermes/.env")
    if os.path.exists(env_file):
        with open(env_file) as f:
            for line in f:
                if '=' in line and not line.startswith('#'):
                    k, v = line.strip().split('=', 1)
                    env[k] = v

    bash_cmd = (
        f'set -a; source ~/.hermes/.env; set +a; '
        f'claude -p "$(cat {prompt_file})" '
        f'--dangerously-skip-permissions --max-turns 60'
    )
    result = subprocess.run(
        bash_cmd, shell=True,
        capture_output=True, text=True,
        cwd=PROJECT_DIR, env=env,
        timeout=600
    )
    output = result.stdout + result.stderr
    return output[-3000:] if len(output) > 3000 else output
```

## Key Tool: `check_verification_passed`

```python
@tool("check_verification_passed")
def check_verification_passed(sprint_number: int) -> str:
    """Run actual bash verification for a sprint. Returns PASSED or FAILED: <reason>."""
    checks = {
        3: [
            "python3 -c \"import json; ids=json.load(open('.table_ids')); print('TABLES:', list(ids.keys()))\"",
            "ls hermes-agent/src/agents/",
        ],
        # ...per sprint
    }
    results = []
    for check in checks.get(sprint_number, []):
        out = run_bash(check)
        results.append(f"$ {check[:60]}\n{out[:300]}")
    combined = "\n".join(results)
    fail_indicators = ["FAIL", "Error", "error", "not found", "No such file", "MISSING"]
    if any(ind in combined for ind in fail_indicators) and "PASS" not in combined:
        return f"FAILED:\n{combined}"
    return f"PASSED:\n{combined}"
```

## Agent Prompts That Work

### Executor (tight — avoids exploration loop)
```python
executor = Agent(
    role="Sprint 執行工程師",
    goal="使用 run_claude_code 工具執行 sprint prompt 檔案，讓 Claude Code 完成所有實作任務。",
    backstory="你是工程執行者，透過 Claude Code CLI 實作每個 sprint 的所有任務。",
    tools=[run_claude_code, run_bash],
    llm=llm,
)

build_task = Task(
    description=f'呼叫 run_claude_code 工具，傳入 prompt_file="{prompt_file}"。等待完成後回報摘要。',
    expected_output="執行摘要",
    agent=executor,
)
```

### QA Agent (strict — must use real tools)
```python
qa_agent = Agent(
    role="QA 驗收工程師",
    goal=(
        "使用 check_verification_passed 和 run_bash 驗證 sprint。"
        "最終輸出必須包含 'Sprint N: APPROVED' 或 'Sprint N: BLOCKED'。"
    ),
    backstory="你是嚴格的 QA 工程師，只接受實際測試通過的結果，不接受假設性的通過。",
    tools=[check_verification_passed, run_bash],
    llm=llm,
)
```

## Sprint Prompt Files

Write each sprint as a self-contained markdown file (`output/sprint3_prompt.md`).
Claude Code reads it via `$(cat file)` and implements everything.

Structure:
```markdown
# Sprint N — [Title]

## Context
- Paths, URLs, credentials, already-completed state

## TASK 1: [name]
- Exact steps and code snippets
- Expected output format

## TASK N: Verify
- Python/bash verification script to run
- Print VERIFICATION_PASSED=true if all pass
```

Keep prompts < 10KB per sprint. Claude Code `--max-turns 60` handles complex sprints.
Split into Task 1-4 max per prompt; if more tasks are needed, use two sequential prompts.

## Chain Runner

```python
def run_sprint(sprint_num: int) -> dict:
    prompt_file = SPRINT_PROMPTS[sprint_num]
    build_task = Task(description=f'run_claude_code("{prompt_file}")', ...)
    review_task = Task(description=f'check_verification_passed({sprint_num})', context=[build_task], ...)
    crew = Crew(agents=[executor, qa_agent], tasks=[build_task, review_task], process=Process.sequential)
    result = crew.kickoff()
    approved = f"Sprint {sprint_num}: APPROVED" in str(result)
    return {"approved": approved, "report": str(result)}

def run_chain(start=3, end=8):
    for n in range(start, end+1):
        result = run_sprint(n)
        if result["approved"]:
            continue
        else:
            break   # stop on first BLOCKED
```

## Pitfalls

- **`from crewai_tools import tool` → ImportError in 1.14.4** — use `from crewai.tools import tool`
- **Agent hallucination without tools** — QA agent with no tools will invent PASS outputs. Always give it `run_bash`.
- **subprocess env**: tools running via subprocess need to source `.hermes/.env` to pick up `ANTHROPIC_API_KEY`
- **`$(cat file)` shell expansion in subprocess**: use `shell=True` + `bash_cmd = f'... $(cat {file})'`
- **Timeout**: set `timeout=600` in subprocess — Claude Code can take 8-10 min for complex sprints
- **Output truncation**: return last 3000 chars, not first — Claude Code outputs results at the end
- **CrewAI `max_iter` prefill error**: crew validators hitting `anthropic.BadRequestError: 400 - This model does not support assistant message prefill` is non-blocking — work completes before this fires. Not worth fixing unless it starts causing actual failures.
- **Google Sheets CSV double-encoding**: CSV files fetched via `requests` from Google Sheets may appear as mojibake. Fix: `raw.decode('utf-8').encode('latin-1').decode('utf-8')` — the bytes are valid UTF-8 that were accidentally re-encoded through a latin-1 pass.
