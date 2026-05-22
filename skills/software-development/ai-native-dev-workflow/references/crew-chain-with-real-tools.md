# Python crew_chain.py Pattern — Real Tool Execution Architecture

## When to use this pattern
When Kevin says "run sprint N and chain to the rest of the planned sprints" — use a Python
`crew_chain.py` with `@tool`-decorated bash functions, NOT a bash shell script.

The Python chain handles:
- Dynamic sprint prompt loading from files
- Real subprocess execution (Claude Code CLI as actual developer)
- Independent spot-check verification (not agent-reported)
- Clean APPROVED/BLOCKED gate logic with report saving

---

## Core architecture

```
crew_chain.py
    run_chain(start=3, end=8)
        └── for each sprint:
            run_sprint(N)
                ├── Task 1: executor agent → run_claude_code(prompt_file)
                │     └── subprocess.run("claude -p '$(cat prompt.md)' --dangerously-skip-permissions")
                ├── Task 2: qa_agent → check_verification_passed(N)
                │     └── subprocess.run(real bash checks)
                └── spot_check(N) — INDEPENDENT verification, not agent-reported
```

---

## Tool decorator — correct import (CrewAI 1.14.4)

```python
from crewai.tools import tool        # ✅ CORRECT for CrewAI 1.14.4
# from crewai_tools import tool      # ❌ ImportError: cannot import name 'tool'

@tool("run_claude_code")
def run_claude_code(prompt_file: str) -> str:
    """Execute a sprint via Claude Code CLI."""
    env = os.environ.copy()
    env_file = os.path.expanduser("~/.hermes/.env")
    if os.path.exists(env_file):
        with open(env_file) as f:
            for line in f:
                if '=' in line and not line.startswith('#'):
                    k, v = line.strip().split('=', 1)
                    env[k] = v
    bash_cmd = f'set -a; source ~/.hermes/.env; set +a; claude -p "$(cat {prompt_file})" --dangerously-skip-permissions --max-turns 60'
    result = subprocess.run(bash_cmd, shell=True, capture_output=True, text=True,
                           cwd=PROJECT_DIR, env=env, timeout=600)
    output = result.stdout + result.stderr
    return output[-3000:] if len(output) > 3000 else output

@tool("run_bash")
def run_bash(command: str) -> str:
    """Run a bash verification command."""
    env = os.environ.copy()
    env_file = os.path.expanduser("~/.hermes/.env")
    if os.path.exists(env_file):
        with open(env_file) as f:
            for line in f:
                if '=' in line and not line.startswith('#'):
                    k, v = line.strip().split('=', 1)
                    env[k] = v
    full_cmd = f'set -a; source ~/.hermes/.env 2>/dev/null; set +a; {command}'
    result = subprocess.run(full_cmd, shell=True, capture_output=True, text=True,
                           cwd=PROJECT_DIR, env=env, timeout=120)
    return (result.stdout + result.stderr)[:2000]

@tool("check_verification_passed")
def check_verification_passed(sprint_number: int) -> str:
    """Run sprint-specific verification checks."""
    checks = {
        3: ["ls .table_ids", "ls hermes-agent/src/agents/"],
        4: ["grep DIFY_KNOWLEDGE_BASE_ID .env"],
        5: ["curl -s http://localhost:6333/collections | python3 -c ..."],
        ...
    }
    results = []
    for check in checks.get(sprint_number, []):
        out = run_bash(check)
        results.append(f"$ {check[:60]}\n{out[:300]}")
    combined = "\n".join(results)
    fail_indicators = ["FAIL", "Error", "not found", "No such file", "MISSING"]
    if any(ind in combined for ind in fail_indicators) and "PASS" not in combined:
        return f"FAILED:\n{combined}"
    return f"PASSED:\n{combined}"
```

---

## Agent setup — tools must be attached

```python
executor = Agent(
    role="Sprint 執行工程師",
    goal="使用 run_claude_code 工具執行 sprint prompt 檔案，讓 Claude Code 完成所有實作任務。",
    backstory="你是工程執行者，透過 Claude Code CLI 實作每個 sprint 的所有任務。",
    tools=[run_claude_code, run_bash],    # ← REQUIRED. No tools = hallucination.
    verbose=True,
    allow_delegation=False,
    llm=llm,
)

qa_agent = Agent(
    role="QA 驗收工程師",
    goal="使用 check_verification_passed 工具驗證 sprint 是否真正完成。最終輸出必須包含 'Sprint N: APPROVED' 或 'Sprint N: BLOCKED'。",
    backstory="你是嚴格的 QA 工程師，只接受實際測試通過的結果，不接受假設性的通過。",
    tools=[check_verification_passed, run_bash],    # ← REQUIRED
    verbose=True,
    allow_delegation=False,
    llm=llm,
)
```

---

## Independent spot_check (outside agent loop)

```python
def spot_check(sprint_num: int) -> bool:
    """
    Reality check independent of agent reports.
    A crew without tools will report APPROVED even when nothing happened.
    This catches that before advancing the chain.
    """
    checks = {
        3: ["ls .table_ids", "ls hermes-agent/src/agents/scheduling_agent.py"],
        4: ["ls scripts/seed_test_data.py", "grep DIFY_KNOWLEDGE_BASE_ID .env || echo MISSING"],
        5: ["curl -s http://localhost:6333/collections | grep engineering_specs || echo MISSING"],
        6: ["ls hermes-agent/src/agents/scheduling_agent.py",
            "ls hermes-agent/src/middleware/token_circuit_breaker.py"],
        7: ["ls hermes-agent/src/agents/disaster_agent.py"],
        8: ["ls ai_memory/ | wc -l"],
    }
    for cmd in checks.get(sprint_num, []):
        r = subprocess.run(f"cd {PROJECT_DIR} && {cmd}", shell=True,
                          capture_output=True, text=True)
        if r.returncode != 0 or "MISSING" in r.stdout or "No such file" in r.stderr:
            return False
    return True

def run_chain(start_sprint: int = 3, end_sprint: int = 8):
    for sprint_num in range(start_sprint, end_sprint + 1):
        result = run_sprint(sprint_num)

        # INDEPENDENT check — crew report is NOT sufficient alone
        if result["approved"] and not spot_check(sprint_num):
            print(f"⚠️  Sprint {sprint_num}: Agent reported APPROVED but spot check FAILED")
            result["approved"] = False

        if result["approved"]:
            print(f"✅ Sprint {sprint_num}: APPROVED")
        else:
            print(f"❌ Sprint {sprint_num}: BLOCKED — stopping chain")
            break
```

---

## Sprint prompt file convention

Each sprint gets a file: `output/sprintN_prompt.md`

Prompt structure:
```markdown
# Sprint N — [Focus]

## Context
- Exact paths, ports, credentials, already-done state

## TASK 1: [Name]
[Exact instructions including code snippets and API calls]

## TASK 2: ...

## VERIFY
Python script checking all acceptance criteria. Print VERIFICATION_PASSED=true.
```

**Key principles for Claude Code prompts:**
- Include exact API endpoints, auth patterns, and field names
- Include full Python/bash snippets Claude should execute
- Keep each TASK to one coherent operation (one script, one Baserow table, one file)
- End with an explicit VERIFY section with assertions

---

## Chain run command

```python
terminal(background=True, notify_on_complete=True,
    command="""cd /home/hunter_lin/projects/twwater-ai && \
source ~/.hermes/hermes-agent/venv/bin/activate && \
set -a && source ~/.hermes/.env && set +a && \
python3 crew_chain.py 3 8 2>&1 | tee output/chain_run.log""")
```

Note: `set -a && source ~/.hermes/.env && set +a` loads env vars INCLUDING `ANTHROPIC_API_KEY`
which CrewAI's LLM provider needs. Without this, even properly-configured `LLM(model="anthropic/claude-sonnet-4-5")` will raise `ValueError: ANTHROPIC_API_KEY not set`.

---

## LLM setup for CrewAI on this VM

```python
from crewai import LLM

llm = LLM(model="anthropic/claude-sonnet-4-5")
# Requires ANTHROPIC_API_KEY in environment at runtime
# Source ~/.hermes/.env before running the crew script
```

**OpenAI fallback detection:** If `OPENAI_API_KEY` is not set and `ANTHROPIC_API_KEY` is set
but not sourced, CrewAI 1.14.4 raises `ValueError: OPENAI_API_KEY is required` even when the
LLM is configured for Anthropic. Always source the env file as the very first step.

---

## Feishu doc reading from VM (for PRD crew context injection)

```python
# Read Feishu doc to inject into crew context — use requests, not feishu_doc_read tool
# (feishu_doc_read only works in Feishu comment context, not in crew scripts)
import requests, os

with open(os.path.expanduser('~/.hermes/.env')) as f:
    env = dict(line.strip().split('=', 1) for line in f if '=' in line and not line.startswith('#'))

r = requests.post('https://open.larksuite.com/open-apis/auth/v3/tenant_access_token/internal',
    json={'app_id': env['FEISHU_APP_ID'], 'app_secret': env['FEISHU_APP_SECRET']})
token = r.json()['tenant_access_token']

r2 = requests.get(f'https://open.larksuite.com/open-apis/docx/v1/documents/{doc_token}/raw_content',
    headers={'Authorization': f'Bearer {token}'})
content = r2.json()['data']['content']
# Inject content as a Python string constant in the crew script — not via file read tool
PROPOSAL = content
```
