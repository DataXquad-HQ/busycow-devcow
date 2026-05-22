# CrewAI Tool Design Pitfalls — Learned 17 May 2026

## Bug 1: WriteFile Tool — 0-char write + cache loop (CRITICAL)

### What happened
`WriteFile._run(self, path: str, content: str)` expects two separate parameters.
CrewAI always passes a **single string** as the first positional arg to `_run()`.
Result: `content` is always empty → writes 0 chars silently every time.

### Compounding factor: CrewAI result caching
After `write_file` returns `"Written 0 chars"`, CrewAI **caches that result**.
Every subsequent retry by the agent hits the cache and returns the same "Written 0 chars"
without re-executing. The agent loops 25+ times, never escapes.
This produced a 972KB log file of pure retry loops.

### Fix
**Eliminate WriteFile entirely.** Never give the Prompt Engineer a file-writing tool.
The correct pattern:
1. Prompt Engineer composes the full Claude Code prompt as its **Final Answer** (text in context)
2. Excel Builder receives it via CrewAI task context
3. Excel Builder passes it directly to `invoke_claude_code`

### Prevention checklist
- [ ] No agent has a `WriteFile` tool
- [ ] Builder agent has ONLY `invoke_claude_code` — no read/write tools
- [ ] `max_iter=4` on Builder (prevents spiral if Claude Code fails)

---

## Bug 2: Tool `_run` Signature Must Accept Single String

CrewAI always calls `tool._run(action_input_string)` — one positional arg.
Any tool with multiple required params (`_run(self, path, content)`) will silently
drop the second arg.

**All tools must have this signature:**
```python
def _run(self, input_string: str) -> str:
```

Parse out sub-fields inside `_run` if needed (e.g. JSON parsing), but the
outer signature must accept a single string.

---

## Bug 3: max_iter Not Set → Retry Spirals

Without `max_iter`, CrewAI will retry indefinitely when a tool returns an
unexpected result. Always set:
```python
model_analyst = Agent(..., max_iter=6)   # study phase: needs more turns
excel_builder = Agent(..., max_iter=4)   # build phase: invoke once, retry max 3x
qa_agent      = Agent(..., max_iter=3)   # verify: 2-3 checks max
```

---

## Verification Pattern (pre-launch)

Run this before every crew launch:
```python
# Load crew without running it
from crew_forecast import model_analyst, excel_builder, qa_agent

# 1. No WriteFile tool anywhere
all_tools = [t.name for a in [model_analyst, excel_builder, qa_agent] for t in a.tools]
assert 'write_file' not in all_tools, "WriteFile tool found — remove it"

# 2. Each tool accepts single string
import inspect
for a in [model_analyst, excel_builder, qa_agent]:
    for tool in a.tools:
        sig = inspect.signature(tool._run)
        params = list(sig.parameters.keys())
        assert len(params) == 1 or (len(params) == 2 and 'self' in str(sig)), \
            f"Tool {tool.name}._run has bad signature: {sig}"

# 3. max_iter set
for a in [model_analyst, excel_builder, qa_agent]:
    assert hasattr(a, 'max_iter') and a.max_iter is not None, f"{a.role} missing max_iter"

print("All checks passed — safe to launch crew")
```

---

## ARG_MAX: Claude Code Prompt Size

The Claude Code `-p` prompt is passed as a CLI argument.
Linux ARG_MAX = 2,097,152 chars. Prompts up to ~100K chars are safe.
Check: `getconf ARG_MAX`

If prompt exceeds limit, write it to a file and use:
```bash
claude -p "$(cat /tmp/prompt.md)" --dangerously-skip-permissions --max-turns 50
```

---

## Bug 4: Large Prompt String Fails Tool Validation (CRITICAL — new 17 May 2026)

### What happened (v4 crew failure)
The `invoke_claude_code` tool's `_run(self, prompt: str)` was correct.
BUT the Excel Builder agent constructed a tool call JSON like:
`{"prompt": "<20,000 char string>"}` — and CrewAI's Pydantic validation
silently dropped the content, calling the tool with `{}` instead.

**Result:** `Tool 'invoke_claude_code' arguments validation failed: Field required [prompt]`
The agent saw this 12+ times, retried in a loop, then hit `max_iter` and crashed
with `anthropic.BadRequestError: assistant prefill not supported`.

### Root cause
When the agent assembles a very large prompt string (10k+ chars) as a tool argument,
CrewAI's JSON serialisation / Pydantic schema validation strips it.
The tool is called with an empty dict `{}` — the `prompt` field appears missing.

### Fix: Pre-write the prompt to a file BEFORE crew starts
```python
# In the setup phase (before Crew.kickoff()):
PROMPT_FILE = OUTPUT_DIR / "claude_code_prompt.md"
PROMPT_FILE.write_text(full_claude_code_prompt)

# InvokeClaudeCode tool: reads from file, never receives prompt via tool args
class InvokeClaudeCode(BaseTool):
    def _run(self, action: str = "execute") -> str:
        prompt = Path(PROMPT_FILE).read_text()
        cmd = ["claude", "-p", prompt, "--dangerously-skip-permissions", "--max-turns", "60"]
        result = subprocess.run(cmd, ...)
        return f"exit {result.returncode}: {result.stdout[-3000:]}"

# Builder task description:
# "The prompt is pre-written at {PROMPT_FILE}. Call invoke_claude_code with 'execute'."
# Agent passes 7 chars ("execute") — never a large string through validation.
```

### Secondary benefit
- Prompt is saved to disk → inspectable after failures
- Agent 1 (Analyst) can be skipped entirely on re-runs — prompt already baked
- Reduces 3-agent crew to 2-agent crew for rebuild runs (Builder + QA only)

---

## Bug 7: WritePromptFile Tool ALSO Fails With Large Strings (v6 — definitive proof)

### What happened (v6 crew failure)
The `WritePromptFile._run(self, content: str)` tool was correctly designed with a
single-string signature — exactly as Bug 2's fix prescribed. The agent called it with
`write_prompt_file("execute")` pattern correctly in tests.

BUT when the Prompt Engineer agent built the actual Claude Code prompt (~15k chars) and
tried to pass it as the `content` argument, CrewAI's tool validation AGAIN dropped the
content: `Tool 'write_prompt_file' arguments validation failed: content Field required, input_value={}`.

### Root cause (definitive)
**CrewAI drops ANY large string passed as a tool argument**, regardless of:
- Tool signature (single vs multi param)
- Tool name
- Pydantic schema
This is a systematic serialisation limit in CrewAI 1.14.4, not a schema issue.

### Definitive fix: Hermes ALWAYS pre-writes the prompt. No exceptions.
There is NO reliable way to pass a large string through any CrewAI tool.
The ONLY working architecture:

```
Hermes (before crew.kickoff()):
  1. Write master plan to disk: MASTER_PLAN_FILE
  2. Write full Claude Code prompt to disk: PROMPT_FILE (if skipping Agent 2)
     OR let Agent 2 read master plan and write prompt IF agent output goes via Task.output_file

crew.kickoff():
  Agent 1 (Analyst): reads source files → Final Answer = blueprint → Task.output_file saves it
  Agent 2 (Prompt Engineer): reads blueprint file + master plan file → writes prompt via Task.output_file
  Agent 3 (Builder): reads prompt file → invokes Claude Code with file-based prompt
  Agent 4 (QA): verifies output
```

Key: **use `Task(output_file=PROMPT_FILE)` on the Prompt Engineer's task**, NOT a WritePromptFile tool.
The agent's Final Answer text IS the prompt — CrewAI saves it to disk without any tool call.
No large string ever passes through tool validation.

```python
task_prompt = Task(
    description="Write a complete Claude Code prompt...",
    expected_output="The full Claude Code prompt text, starting with 'You are an expert...'",
    agent=prompt_engineer,
    context=[task_study],
    output_file=PROMPT_FILE,  # CrewAI saves Final Answer to this file
)

# Builder reads the file directly:
class ExecutePromptFile(BaseTool):
    def _run(self, action: str = "execute") -> str:
        prompt = Path(PROMPT_FILE).read_text()
        cmd = ["claude", "-p", prompt, "--dangerously-skip-permissions", "--max-turns", "60"]
        result = subprocess.run(cmd, ...)
        return f"exit {result.returncode}"
```

Prompt Engineer agent has NO tools — it just writes a Final Answer.
Builder agent has ONE tool: `ExecutePromptFile`.

### Why `Task.output_file` works but tool doesn't
CrewAI saves the agent's Final Answer text directly to disk — it never passes through
Pydantic tool validation. The Final Answer is just a string in the LLM response, not
a tool call argument. No serialisation limit applies.

---

## Bug 5: `anthropic.BadRequestError: assistant prefill not supported`

### What happened
When `max_iter` is exceeded, CrewAI's error recovery calls the LLM with an
assistant-prefill message. `claude-sonnet-4-6` rejects this with HTTP 400:
`"This model does not support assistant message prefill."`

### Fix
Keep `max_iter` tight (3–4 for Builder) so it is never hit. The pre-written
prompt file approach (Bug 4 fix) means the Builder only needs 1 tool call —
`max_iter=3` is more than enough and the error never triggers.

If you must handle it: catch `anthropic.BadRequestError` in the tool and return
a graceful error string so the agent can report failure cleanly instead of crashing.

---

## Bug 6: ARR formula in Station Ramp — data_only=True shows `-`

When openpyxl loads a file with `data_only=True`, cells containing formulas
that reference named ranges (like `=D2*(690000/70)`) show `None` or `-` unless
the file was previously saved/calculated by Excel or LibreOffice.

**This is normal and expected.** The formulas ARE present (confirmed with `data_only=False`).
When the user opens the file in Excel or Google Sheets, all values calculate correctly.

Verify formulas are present with `data_only=False`:
```python
wb = openpyxl.load_workbook(path, data_only=False)
formula_cells = [c for ws in wb for row in ws for c in row if str(c.value or '').startswith('=')]
print(f"Formula cells: {len(formula_cells)}")  # should be 100+
```

---

## Bug 8: `Task.output_file` Strips Leading `/` from Absolute Paths (v7 — CRITICAL)

### What happened (v7 crew failure)
All 4 agents completed successfully (4 Final Answers logged, 0 tool errors).
But the Excel was NOT built because `execute_prompt_file` couldn't find the prompt file:
`ERROR: Prompt file not found at /home/hunter_lin/projects/.../claude_code_prompt_v7.md`

### Root cause
CrewAI 1.14.4 **silently strips the leading `/` from absolute paths** passed to `Task(output_file=...)`.

```python
# What you set:
Task(output_file="/home/hunter_lin/projects/aquaoptima-forecast/output/prompt.md")
# What CrewAI stores:
task.output_file == "home/hunter_lin/projects/aquaoptima-forecast/output/prompt.md"
# File saved at (relative to CWD):
# /home/hunter_lin/.hermes/hermes-agent/home/hunter_lin/.../prompt.md  ← WRONG
```

Verified:
```python
from crewai import Task
t = Task(description='x', expected_output='x', output_file='/tmp/test.md')
print(t.output_file)  # → "tmp/test.md"  (leading / stripped)
```

### Fix: Always use relative paths from the project CWD

```python
# ❌ WRONG — absolute path, gets stripped
task_prompt = Task(..., output_file="/home/hunter_lin/projects/aqua/output/prompt.md")

# ✅ CORRECT — relative to CWD (run crew from project root)
task_prompt = Task(..., output_file="output/claude_code_prompt_v7.md")

# Also ensure ExecutePromptFile uses the absolute path internally:
PROMPT_FILE = str(Path(__file__).parent / "output" / "claude_code_prompt_v7.md")
class ExecutePromptFile(BaseTool):
    def _run(self, action: str = "execute") -> str:
        prompt = Path(PROMPT_FILE).read_text()  # absolute path works here
        ...
```

### Pre-flight check
```python
from crewai import Task
t = Task(description='x', expected_output='x', output_file='output/test.md')
assert t.output_file == 'output/test.md', f"Path mangled: {t.output_file}"
# Write a test file to verify it lands in the right place before running crew
import os; os.makedirs('output', exist_ok=True)
with open(t.output_file, 'w') as f: f.write('test')
from pathlib import Path
assert Path('/absolute/project/output/test.md').exists(), "File not at expected absolute path"
```

---

## Bug 9: Claude Code Exit Code 1 ≠ No Output (v8 — important)

### What happened
The v8 crew ran successfully through all 4 agents with 0 tool errors.
Agent 3 called `execute_prompt_file("execute")`. Claude Code ran and exited with code 1.
The `ExecutePromptFile` tool returned "Claude Code exit 1" — Agent 3 reported failure,
QA confirmed FAIL verdict.

**But** `build_forecast_v2.py` (80KB) had already been written and run successfully,
producing the Excel. Claude Code exited 1 because it hit `--max-turns` while doing its
internal file-existence verification step — AFTER the Python script had already run.

### Fix: Always check for output before declaring failure

```python
class ExecutePromptFile(BaseTool):
    def _run(self, action: str = "execute") -> str:
        ...
        result = subprocess.run(cmd, ...)
        stdout = result.stdout.strip()
        
        # ALWAYS check for output file regardless of exit code
        excel_exists = Path(EXCEL_OUT).exists()
        size = Path(EXCEL_OUT).stat().st_size // 1024 if excel_exists else 0
        
        if result.returncode != 0:
            if excel_exists:
                # Claude Code may have completed successfully but failed during verification
                return (f"Claude Code exit {result.returncode} BUT EXCEL EXISTS: "
                        f"{EXCEL_OUT} ({size} KB). Run QA to verify.\n"
                        f"Last output:\n{stdout[-1000:]}")
            return f"Claude Code exit {result.returncode}. No output file found.\nSTDOUT:\n{stdout[-2000:]}"
        
        status = f"Excel created: {EXCEL_OUT} ({size} KB)" if excel_exists else "WARNING: Excel not found"
        return f"Claude Code finished (exit 0). {status}\nLast output:\n{stdout[-2000:]}"
```

### Trigger pattern
Exit 1 with successful output is most common when:
- `--max-turns` is hit during Claude Code's final verification step
- The build script ran and produced output but Claude Code timed out before confirming it
- Increase `--max-turns` to 80 if this happens repeatedly (60 is the previous default)

---

---

## Pattern: Evidence-as-Constant for Investigation/Diagnostic Crews

When building a crew to debug a deployment or diagnose failures, **do NOT give agents shell tools that run `subprocess`/SSH commands**. These time out in the crew agent loop (60s execute_code limit, process isolation) and produce fragile results.

**Correct pattern:** Collect all evidence BEFORE launching the crew, embed it as a Python string constant, and give agents a `ReadEvidence` tool that returns it.

```python
# Collect evidence outside the crew (in the setup script or Hermes directly)
EVIDENCE = """
=== docker compose ps ===
twwater-ai-caddy-1   Up 2 hrs   0.0.0.0:8088->80/tcp
...

=== Caddy logs ===
Error: adapting config using caddyfile: Unexpected next token after '{' on same line, at /etc/caddy/Caddyfile:38
...

=== dify-api env vars ===
CONSOLE_API_URL=http://127.0.0.1:5001
...
"""

class ReadEvidence(BaseTool):
    name: str = "read_evidence"
    description: str = "Read the collected system evidence. No args needed."
    def _run(self, _: str = "") -> str:
        return EVIDENCE
```

**Why this works:** Evidence is pre-collected synchronously before crew starts. Agents get all data instantly on their first tool call. No subprocess timeouts, no SSH, no permission issues. The crew can do full parallel analysis with zero risk of evidence-collection failure.

**What to collect before the crew:**
- `sudo docker compose ps` — container status + ports
- `sudo docker compose logs <service> --tail=40` — all relevant service logs
- `sudo docker exec <container> env` — environment variables
- `curl -sv http://...` — HTTP response headers from VM localhost (NOT external — see false positive warning)
- File contents: `cat Caddyfile`, key sections of `docker-compose.yml`

---

## Pattern: Fix-Crew Prompt Truncation Recovery (shell-execution tasks)

When a CrewAI fix crew (Architect → Executor → Validator) is used to apply config changes + restart Docker services, the Architect agent commonly produces a prompt that is too long for `Task.output_file` (truncates at ~23KB). Claude Code then edits files but never reaches the `docker compose down/up` commands.

**Detection:**
```bash
tail -10 output/fix_prompt.md  # if ends mid-command or before docker compose, it's truncated
ls -la output/fix_prompt.md    # if > 12KB for a simple config fix, probably truncated
# Claude Code edited files but didn't restart:
sudo docker compose ps  # containers still show old uptime (3+ hours)
```

**Recovery (do NOT re-run the crew — same truncation will repeat):**
1. Verify which files were actually edited: `cat Caddyfile`, `grep CONSOLE_API_URL docker-compose.yml`
2. If files look correct, run compose manually:
```bash
cd ~/projects/twwater-ai
sudo docker compose down
sudo docker compose up -d
# OR just restart affected services:
sudo docker compose restart caddy dify-api dify-web
```
3. Verify health after restart (30s wait for services to come up)

**Prevention — keep fix prompts focused:**
- Architect agent should write a prompt that covers file edits ONLY
- Add compose restart as a separate `RunShell` tool call in the Executor task, not embedded in the Claude Code prompt
- Keep `--max-turns 25` for config-only fixes (not 40-50) — smaller scope = less truncation risk

---

## Feishu API: Bad Request on Token (domain mismatch)

If `FEISHU_DOMAIN=lark`, use `https://open.larksuite.com` (not `open.feishu.cn`).
The env var `FEISHU_DOMAIN=lark` means larksuite.com international.
Error code 9499 = Bad Request = wrong domain or malformed JSON.

Correct pattern:
```python
domain = os.environ.get('FEISHU_DOMAIN', 'lark')
base_url = 'https://open.larksuite.com' if domain == 'lark' else 'https://open.feishu.cn'
```
