# CrewAI Tool Pitfalls

## CRITICAL: CrewAI agents HALLUCINATE execution results without real tool calls

**Symptom (2026-05-19, twwater-ai Sprint 2):** QA agent returns `Sprint 2: ✅ APPROVED` with
beautifully formatted output showing `HTTP/1.1 302 Found`, `TABLES: ['system_config']`, and
`Hermes Agent 啟動成功`. Reality check with `terminal()` reveals: none of the files existed,
GCP firewall was never opened, tables were never created.

**Root cause:** When a CrewAI agent does NOT have a tool that can actually execute code, it
generates the output it *expects the result to look like* based on the task description. This is
LLM hallucination, not tool execution. The agent happily writes fake curl output, fake ls output,
and fake verification results — all syntactically perfect, all fabricated.

**The rule: A CrewAI crew that only has LLM agents with no execution tools produces plausible-looking
hallucinations, NOT real work. Always verify with actual `terminal()` calls after any crew run.**

**Fix — crews that build things need real tool execution:**
```python
from crewai.tools import tool   # NOT from crewai_tools import tool (wrong in 1.14.4)
import subprocess, os

@tool("run_bash")
def run_bash(command: str) -> str:
    """Run a bash command and return stdout+stderr."""
    env = os.environ.copy()
    # Load .env so subprocess inherits credentials
    env_file = os.path.expanduser("~/.hermes/.env")
    if os.path.exists(env_file):
        with open(env_file) as f:
            for line in f:
                if '=' in line and not line.startswith('#'):
                    k, v = line.strip().split('=', 1)
                    env[k] = v
    result = subprocess.run(command, shell=True, capture_output=True, text=True,
                           env=env, cwd="/home/hunter_lin/projects/twwater-ai", timeout=120)
    return (result.stdout + result.stderr)[:2000]  # tail only
```

**Correct import for tool decorator in CrewAI 1.14.4:**
```python
from crewai.tools import tool        # ✅ CORRECT
from crewai_tools import tool        # ❌ ImportError: cannot import name 'tool'
```

**Verification rule:** After any crew that claims to have built something, always run:
```python
from hermes_tools import terminal
result = terminal("ls <expected_file> && curl -sI <expected_endpoint>")
# If file/endpoint doesn't exist, the crew hallucinated its report
```

---

## DEFINITIVE FINDING (17 May 2026): Large strings CANNOT pass through any CrewAI tool

CrewAI 1.14.4 drops any large string (10k+ chars) passed as a tool argument, regardless of:
- Tool signature (single-arg, multi-arg, named, positional)
- Tool name
- Pydantic schema design

This affects: WriteFile, WritePromptFile, InvokeClaudeCode with inline prompt — all fail the same way.
Symptom: `Tool 'X' arguments validation failed: Field required, input_value={}`

**The ONLY working pattern for large-text agent output:**
Use `Task(output_file=PATH)`. CrewAI saves the agent's Final Answer text directly to disk
without going through Pydantic tool validation. No serialisation limit applies.

```python
task_prompt = Task(
    description="Write a complete Claude Code prompt...",
    expected_output="The full prompt text starting with 'You are an expert...'",
    agent=prompt_engineer,  # Prompt Engineer has NO write tool — just ReadTextFile
    context=[task_study],
    output_file="/path/to/claude_code_prompt.md",  # CrewAI saves Final Answer here
)
```

See `autonomous-ai-agents/crewai-excel-financial-model/references/crewai-tool-design-pitfalls.md`
for full detail including Bug 7 (WritePromptFile failure confirmation).

 — Lessons from AquaOptima Session (May 2026)

## 1. Multi-arg `_run` silently drops content (CRITICAL)

**Symptom:** `write_file` tool called 25+ times, always "Written 0 chars", file stays empty.

**Root cause:** CrewAI passes a **single string** to `BaseTool._run()`. If your `_run` signature has `(self, path: str, content: str)`, CrewAI only fills the first positional arg — `content` is always empty/default.

```python
# BROKEN — content never arrives
class WriteFileTool(BaseTool):
    def _run(self, path: str, content: str = "") -> str:
        Path(path).write_text(content)  # content is always ""
```

**Fix options (pick one):**
- **Eliminate the tool** — have the agent include content directly in its Final Answer via CrewAI context (preferred)
- **Single JSON arg** — accept a single string, parse it: `data = json.loads(arg); path=data['path']; content=data['content']`
- **Single-purpose arg** — if the file path is fixed, only accept `content` as the arg

---

## 2b. `ValueError: Invalid response from LLM call - None or empty` — backstory too large

**Symptom:** Sprint crew exits with:
```
ValueError: Invalid response from LLM call - None or empty.
```
crewai/agent/core.py raises this when `max_iter` is exhausted AND the LLM returns an empty final-answer.

**Root cause:** Agent backstory exceeded ~3 000 chars. The LLM spends all its `max_iter` tool-calling iterations trying to parse/plan the oversized backstory and runs out before producing a Final Answer. The forced last-turn call returns empty/None.

**Fix — 3 rules for dev-agent backstory:**
1. **Numbered CALL blocks, each < 500 chars** — only bash() invocations to Claude Code CLI
2. **Full spec in `SPRINT_SCOPE` string** — defined separately at module level, appended at the END of backstory: `+ f"\nFull spec:\n{SPRINT_SCOPE}"` — NOT inlined mid-string
3. **`max_iter=20` for dev, `max_iter=5` for reviewer** — explicit caps prevent runaway

```python
# WRONG — entire 200-line spec inlined in backstory string
dev = Agent(
    backstory=(
        "Implement these tasks:\n"
        "TASK 1: Create alembic migration with columns bbox_west Float...\n"
        "TASK 2: Edit models/project.py, add Mapped columns...\n"
        # ... 150 more lines ...
    )
)

# CORRECT — short CALL blocks + SPRINT_SCOPE appended at end
SPRINT_SCOPE = """
TASK 2.1: Create directory structure ...
TASK 2.2: Write requirements.txt ...
"""  # full spec defined separately

dev = Agent(
    backstory=(
        "Implement via 3 Claude Code CLI calls.\n\n"
        "CALL 1 — Scaffold:\n"
        f"  bash(command='{CLAUDE} -p \"WRITE FIRST...\" --dangerously-skip-permissions --max-turns 50 2>&1 | tee {BUILD_LOG}')\n\n"
        "CALL 2 — Continue:\n"
        f"  bash(command='{CLAUDE} -p \"Continue sprint N...\" --dangerously-skip-permissions --max-turns 40 ...')\n\n"
        "CALL 3 — Verify:\n"
        f"  bash(command='curl -s http://localhost:8001/health')\n"
        + f"\nFull spec:\n{SPRINT_SCOPE}"  # appended, not inlined
    ),
    max_iter=20,
)
```

**Reviewer backstory must be exactly 2 actions:**
```python
reviewer = Agent(
    backstory=(
        "Exactly 2 actions:\n"
        f"1. bash(command='{CLAUDE} -p \"Review sprint N. Write verdict to {REVIEW_NOTES}.\n\nCheck...\n\nEnd with: VERDICT: APPROVED or VERDICT: BLOCKED -- [reason]\n\" --dangerously-skip-permissions --max-turns 15 2>&1')\n"
        f"2. file_read(command='{REVIEW_NOTES}')\n"
        "Return file content as Final Answer."
    ),
    max_iter=5,
)
```

---

## 2c. Dev agent explores codebase instead of firing Claude Code (87+ wasted iterations)

**Symptom:** Sprint crew exits with `ValueError: Invalid response from LLM call - None or empty` after 20 iterations. Log shows tool calls #85, #86, #87 are `bash(command='cat ...')`, `bash(command='ls ...')` — the agent is reading files instead of running Claude Code.

**Root cause:** When the CALL blocks are described in the `backstory` (not the `task.description`), the LLM treats them as background context rather than a direct instruction sequence. It decides to "understand the codebase first" by exploring with cat/ls, burning all its iterations before ever making the actual Claude Code call.

**Fix — 3 changes together (all required):**

1. **Move CALL commands to `task.description`** — the task description is the immediate instruction, backstory is background context.
2. **Add explicit "DO NOT explore" prohibition** to task description AND backstory.
3. **Set `max_iter=6-8`** (not 20–30) — each sprint dev task only needs 2–3 tool calls (one per Claude Code invocation). A high max_iter encourages exploration.

```python
# WRONG — CALL blocks in backstory → agent treats as context, explores first
dev_agent = Agent(
    backstory=(
        "CALL 1: bash(command='claude -p \"Write schemas...\"')\\n"
        "CALL 2: bash(command='claude -p \"Write routers...\"')\\n"
        "CALL 3: bash(command='alembic upgrade head && curl ...')"
    ),
    max_iter=20,  # encourages exploration
)

dev_task = Task(
    description="Implement all Sprint 3 tasks.",
    agent=dev_agent,
)

# CORRECT — CALL blocks in task.description, backstory says what NOT to do
dev_agent = Agent(
    backstory=(
        "You execute exactly 3 bash commands in order and return DONE. "
        "DO NOT run ls, cat, or any exploratory command. "
        "After 3 calls return: DONE"
    ),
    max_iter=6,  # 2-3 actual calls max
)

dev_task = Task(
    description=(
        "Run these 3 bash commands IN ORDER. DO NOT explore first.\\n"
        f"CALL 1:\\n{CLAUDE_CMD1}\\n\\n"
        f"CALL 2:\\n{CLAUDE_CMD2}\\n\\n"
        f"CALL 3:\\n{SMOKE_CMD}\\n\\n"
        "Return 'DONE' after all 3."
    ),
    expected_output="DONE",
    agent=dev_agent,
)
```

**Rule of thumb for `max_iter` per agent type:**
- Dev agent (2–3 Claude Code calls): `max_iter=6–8`
- Reviewer agent (1 Claude Code call + 1 file_read): `max_iter=5`
- Never use `max_iter=20–30` for sprint-chain dev agents — it gives the LLM "permission to explore"

---

## 2. CrewAI result caching → infinite retry loop

**Symptom:** Agent loops 20-25 times on the same broken tool result. Log shows `"from cache"` on every retry.

**Root cause:** Once a tool returns a bad result (e.g. "Written 0 chars"), CrewAI caches that exact input→output pair. Every subsequent retry with the same args hits the cache and returns the same failure. The agent can never escape.

**Fix:**
- Add `max_iter=6` (or lower) to every Agent to cap the spiral
- Design tools to return clear success/fail signals the agent can distinguish
- If a tool can be called with identical args multiple times (retries), make the result deterministic and non-cacheable by embedding a counter or timestamp

```python
model_analyst = Agent(
    ...
    max_iter=6,   # ALWAYS set this — prevents runaway retry spirals
)
```

---

## 3. Source Material Staging — never have Hermes summarize for agents

**Corrected by user (explicit):** *"would crewai team and claude need to read it so they know what do instead of just hermes reading these information and data?"*

**Wrong pattern:** Hermes reads Feishu docs + Excel files → summarizes → pastes summary into agent task descriptions.

**Correct pattern:**
1. Download all source files to `<project>/source_materials/` on VM
2. Give agents the **actual file paths** — they read with their own tools
3. Claude Code also gets file paths — it reads with openpyxl / open()
4. Hermes only stages files and launches crew — zero content processing

```
project/
├── source_materials/
│   ├── VC_Template.xlsx          ← agent inspects with openpyxl
│   ├── Reference_Draft.xlsx      ← agent inspects with openpyxl
│   ├── Assumptions.txt           ← agent reads as text
│   └── Market_Sizing.txt         ← agent reads as text
└── crew_<project>.py
```

---

## 4. Prompt Engineer agent anti-pattern — use context not file writes

**Problem:** Having a "Prompt Engineer" agent whose only job is to write a prompt to a file, then a separate "Builder" agent to read that file, adds a tool dependency that can fail (see pitfall #1).

**Better pattern:** 3-agent design:
- **Analyst** → studies source files → produces blueprint as Final Answer
- **Builder** → receives blueprint via `context=[task_study]` → builds full Claude Code prompt in-memory → passes directly to `invoke_claude_code` tool
- **QA** → verifies output

The prompt never needs to touch the filesystem — it flows through CrewAI context.

---

## 6. CrewAI dev agent writes components but misses page-level wrapper files

**Symptom (S12/S13 InfraInspect, 2026-05-19):** Reviewer BLOCKS sprint with:
```
VERDICT: BLOCKED -- DefectReviewPage.tsx and DefectListPage.tsx are missing
from src/pages/. Review-related components exist under src/components/review/
but no page-level routes were delivered.
```

**Root cause:** Claude Code dev agent working within tight `max_turns` and `max_iter` correctly writes all
component files (`src/components/review/DefectReviewCard.tsx`, `MiniDefectList.tsx`, etc.) but runs
out of turns before writing the page wrapper (`src/pages/DefectReviewPage.tsx`) that assembles them and
registers a route in `router.tsx`. This happened identically for S12, S13.

**Pattern:** Components ✅ → Page file ❌ → Router wiring ❌ → Build succeeds but BLOCKED.

**Fix options (in order of preference):**
1. **Explicit page checklist in task description** — add to Claude Code prompt: `"REQUIRED DELIVERABLES: (1) src/pages/DefectReviewPage.tsx (2) src/pages/DefectListPage.tsx (3) wire both into src/router.tsx. These are MANDATORY — do not consider complete without them."`
2. **Separate CALL for router wiring** — dedicate one Claude Code call to only: `"Wire all new pages into router.tsx. Check that every page in src/pages/ is imported and has a route."`
3. **Hermes fallback** — if reviewer BLOCKs for missing pages: create the page wrapper manually (it's usually trivial — assembles existing components), rebuild, re-run reviewer rather than re-running the full crew sprint.

**Fast Hermes fix pattern for page-gap BLOCKs:**
```bash
# 1. Check what components exist
ls src/components/<feature>/

# 2. Check what API functions exist
grep "^export async function" src/lib/api.ts

# 3. Check types
grep "interface\|type " src/types/index.ts

# 4. Create page wrapper using existing components
# (Write file directly — no Claude Code needed for wrapper boilerplate)
# write_file("src/pages/FeaturePage.tsx", ...)

# 5. Wire router
# patch router.tsx: add import + route entry

# 6. Build + sync
bun run build && rsync -a dist/ caddy-dir/

# 7. Update run_chain.sh start sprint to N+1 (already fixed) and re-fire
```

**Typical page wrapper is <200 lines** — always faster to write directly than to re-run the crew.

---

## 5. Feishu / Lark file download from VM

Token auth (larksuite domain):
```python
import urllib.request, json, os

with open('/home/hunter_lin/.hermes/.env') as f:
    for line in f:
        if '=' in line and not line.startswith('#'):
            k, v = line.strip().split('=', 1)
            os.environ[k] = v

base = 'https://open.larksuite.com'  # NOT feishu.cn when FEISHU_DOMAIN=lark
data = json.dumps({'app_id': os.environ['FEISHU_APP_ID'],
                   'app_secret': os.environ['FEISHU_APP_SECRET']}).encode()
req = urllib.request.Request(f'{base}/open-apis/auth/v3/tenant_access_token/internal',
    data=data, headers={'Content-Type': 'application/json'})
token = json.loads(urllib.request.urlopen(req).read())['tenant_access_token']
```

Download Excel file:
```
GET /open-apis/drive/v1/files/<file_token>/download
Authorization: Bearer <token>
```

Read Docx content:
```
GET /open-apis/docx/v1/documents/<doc_token>/raw_content
Authorization: Bearer <token>
→ response.data.content  (plain text)
```

Note: `feishu_doc_read` tool only works in Feishu comment context. From VM scripts, use direct HTTP above.
