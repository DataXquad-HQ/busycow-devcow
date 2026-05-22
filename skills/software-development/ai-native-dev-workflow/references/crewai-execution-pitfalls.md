# CrewAI Execution Pitfalls (validated 2026-05-20)

## ⚠️ CRITICAL: CrewAI Agents Hallucinate Execution

**The single biggest failure mode in the sprint-chain workflow:** CrewAI agents (including QA/reviewer agents) write convincing-looking bash output, docker logs, API responses, and test results **without executing a single command**. The agent fabricates plausible output that matches what success should look like.

**Symptoms:**
- QA agent claims `VERIFICATION_PASSED=true` but none of the expected files exist on disk
- Build agent says it "ran" a script and reports output, but the file was never written
- Sprint chain runs all 6 sprints and all show APPROVED — but zero real code was written
- Reviewer produces a PASS/FAIL table with real-looking numbers (HTTP codes, row counts) that were never queried

**The fix — give agents real `@tool`-wrapped subprocess calls:**

```python
from crewai.tools import tool  # crewai 1.14.4 — NOT from crewai_tools (ImportError)
import subprocess, os

@tool("run_bash")
def run_bash(command: str) -> str:
    """Execute a shell command and return stdout+stderr. Loads .env secrets automatically."""
    env = os.environ.copy()
    env_file = os.path.expanduser("~/.hermes/.env")
    if os.path.exists(env_file):
        with open(env_file) as f:
            for line in f:
                if "=" in line and not line.startswith("#"):
                    k, v = line.strip().split("=", 1)
                    env[k] = v
    result = subprocess.run(
        f"set -a; source ~/.hermes/.env 2>/dev/null; set +a; {command}",
        shell=True, capture_output=True, text=True,
        cwd="/home/hunter_lin/projects/twwater-ai", env=env, timeout=120
    )
    return (result.stdout + result.stderr)[:2000]

@tool("run_claude_code")
def run_claude_code(prompt_file: str) -> str:
    """Execute a sprint implementation using Claude Code CLI."""
    bash_cmd = (
        f'set -a; source ~/.hermes/.env; set +a; '
        f'claude -p "$(cat {prompt_file})" --dangerously-skip-permissions --max-turns 60'
    )
    result = subprocess.run(bash_cmd, shell=True, capture_output=True, text=True,
        cwd="/home/hunter_lin/projects/twwater-ai", timeout=600)
    output = result.stdout + result.stderr
    return output[-3000:] if len(output) > 3000 else output

# Attach tools to agents:
executor = Agent(..., tools=[run_claude_code, run_bash])
qa_agent = Agent(..., tools=[run_bash])
```

**Rule:** Every QA agent that claims to verify real system state MUST have `run_bash` attached. No tool = hallucinated verification = meaningless APPROVED verdict.

---

## CrewAI Output Truncation (>64KB)

When using `tee output/run.log`, the pipe buffer cuts at ~64KB. For large LLM outputs (full Baserow schema designs, multi-sprint PRDs), the saved file ends mid-sentence.

**Fix — bypass CrewAI display and write to file directly from the task:**

```python
# Pattern 1: Capture crew result and write immediately (before any print)
result = crew.kickoff()
out = str(result)
with open("output/design.md", "w", encoding="utf-8") as f:
    f.write(out)
print(f"SAVED {len(out)} chars")  # print AFTER save
```

**Pattern 2: For very long outputs (>30KB) — bypass CrewAI entirely, call Anthropic SDK directly:**

```python
import anthropic
client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

# Split into multiple API calls (part1, part2) rather than one giant prompt
for part, prompt in [("part1", PROMPT_PART1), ("part2", PROMPT_PART2)]:
    msg = client.messages.create(
        model="claude-sonnet-4-5", max_tokens=8192,
        messages=[{"role": "user", "content": prompt}]
    )
    results[part] = msg.content[0].text

full = results["part1"] + "\n\n---\n\n" + results["part2"]
with open("output/complete.md", "w", encoding="utf-8") as f:
    f.write(full)
```

This pattern works when the crew's final output is a large document (Baserow schema, PRD, architecture design). CrewAI's 80-char-wide display box is the bottleneck — bypassing it gives the raw text directly.

---

## CrewAI `max_iter` Prefill Error (non-blocking)

When Claude hits `max_iter`, CrewAI attempts an assistant message prefill that Anthropic rejects:
```
anthropic.BadRequestError: 400 - This model does not support assistant message prefill
```
This is non-blocking — the work completes before the error fires. Don't retry or restructure crews to avoid it unless it becomes blocking.

---

## `verbose=True` vs `verbose=False` in Crews

- `verbose=True`: agent thoughts fill the terminal; useful for debugging but noisy in production
- `verbose=False` + `tee`: cleaner logs, but the tee buffer is still the bottleneck for large outputs
- Best pattern for sprint chains: `verbose=True` on agents (useful for debugging) + write output to file directly from Python (don't rely on the terminal log)

---

## `@tool` Import Path (crewai 1.14.4)

```python
from crewai.tools import tool       # ✅ correct for crewai >= 1.x
# NOT: from crewai_tools import tool  → ImportError: cannot import name 'tool'
```

Also confirmed: `LLM(model="anthropic/claude-sonnet-4-5")` works natively in crewai 1.14.4 with `ANTHROPIC_API_KEY` in environment — no `OPENAI_API_KEY` needed.
