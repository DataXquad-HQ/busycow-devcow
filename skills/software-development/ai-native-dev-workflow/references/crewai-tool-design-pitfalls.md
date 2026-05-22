# CrewAI Tool Design — Critical Pitfalls
> Discovered 2026-05-17 during AquaOptima financial forecast crew build

---

## Pitfall 1: Multi-arg `_run` tools → CrewAI always passes a SINGLE string

CrewAI calls `tool._run(action_input_string)` — it does **not** unpack kwargs. Any tool with two or more positional parameters beyond `self` will silently drop all args after the first.

```python
# BROKEN — content always empty, writes 0 chars every time
class WriteFile(BaseTool):
    def _run(self, path: str, content: str) -> str:
        Path(path).write_text(content)  # content is always "" ← silent bug
        return f"Written {len(content)} chars to {path}"

# CORRECT option A — accept single string, parse JSON internally
class WriteFile(BaseTool):
    def _run(self, input_json: str) -> str:
        import json
        d = json.loads(input_json)
        path, content = d['path'], d['content']
        Path(path).write_text(content)
        return f"Written {len(content)} chars to {path}"
```

**Best fix:** Eliminate file-writing tools entirely from CrewAI agents. Have the agent return its output as `Final Answer` text and pass it via `context=` to the next task.

---

## Pitfall 2: Result caching → infinite retry loop

When a tool returns the same string on every call (e.g. `"Written 0 chars"`), CrewAI **caches the result and replays it from cache** on every retry. The agent loops 25+ times without re-executing.

**Always set `max_iter` on every agent:**
```python
model_analyst = Agent(..., max_iter=6)
excel_builder  = Agent(..., max_iter=4)
qa_agent       = Agent(..., max_iter=3)
```

Symptom in logs: `Tool write_file executed with result (from cache): Written 0 chars...` repeated.

---

## Pitfall 3: Prompt Engineer + WriteFile = guaranteed loop

The "agent writes prompt to file, next agent reads it" pattern is fragile. Instead:

```
# FRAGILE (v2 pattern — caused 27-min loop)
Prompt Engineer → write_file(claude_code_prompt.md) → Builder reads file → invoke_claude_code

# CORRECT (v3 pattern — works)
Prompt Engineer → Final Answer = full prompt text
Builder receives via context=[task_prompt] → invoke_claude_code(prompt_text_from_context)
```

The Builder constructs the actual Claude Code prompt from its own task description (which already contains all the hardcoded numbers and spec), enriched by the analyst's blueprint from context.

---

## Pitfall 4: ARG_MAX for large `claude -p` prompts

Linux ARG_MAX = 2,097,152 bytes (~2MB). A 10K-char prompt is fine. For anything over ~500K chars, write to file and pipe:
```bash
cat /tmp/prompt.md | claude -p - --dangerously-skip-permissions --max-turns 50
```

---

## Pitfall 5: Always save the Claude Code prompt for debuggability

Inside `InvokeClaudeCode._run()`, write the prompt to disk before invoking:
```python
def _run(self, prompt: str) -> str:
    prompt_path = OUTPUT_DIR / "claude_code_prompt.md"
    prompt_path.write_text(prompt)  # saves for inspection + restart
    result = subprocess.run(["claude", "-p", prompt, "--dangerously-skip-permissions", "--max-turns", "50"], ...)
```

---

## Crew Architecture That Works (validated pattern)

```
3 agents, sequential, no file-passing:

Agent 1 (Analyst)      — tools: read_text_file, inspect_excel_sheets
                          max_iter=6
                          Final Answer = structured blueprint text

Agent 2 (Builder)      — tools: invoke_claude_code ONLY
                          max_iter=4
                          context=[task_from_analyst]
                          Builds prompt internally, calls Claude Code once

Agent 3 (QA)           — tools: verify_excel_output, read_text_file
                          max_iter=3
                          Reports PASS/PARTIAL/FAIL
```

Key rule: **Builder agent has only ONE tool — invoke_claude_code.** No WriteFile, no ReadFile. Forces clean single-shot invocation pattern.

---

## Source File Staging (mandatory for Claude Code tasks)

Before crew launches, Hermes stages all source files to the project directory:
```python
SOURCE_DIR = PROJECT_DIR / "source_materials"
# Copy downloaded files here — agents reference by absolute path
# Claude Code reads them directly — Hermes never summarizes content for agents
```

This is critical: **agents read source files directly via tools — Hermes must NOT summarize content and inject it into task descriptions.** That creates an information bottleneck and the crew loses file context.

---

## Feishu File Download Pattern (for VC-provided Excel/docs)

```python
# 1. Get token
import urllib.request, json
base = "https://open.larksuite.com"
data = json.dumps({"app_id": app_id, "app_secret": app_secret}).encode()
req = urllib.request.Request(f"{base}/open-apis/auth/v3/tenant_access_token/internal",
    data=data, headers={"Content-Type": "application/json"})
token = json.loads(urllib.request.urlopen(req).read())["tenant_access_token"]

# 2. Download file
url = f"{base}/open-apis/drive/v1/files/{file_token}/download"
req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
data = urllib.request.urlopen(req).read()
with open("/tmp/output.xlsx", "wb") as f: f.write(data)

# 3. Read doc content
url = f"{base}/open-apis/docx/v1/documents/{doc_token}/raw_content"
req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
content = json.loads(urllib.request.urlopen(req).read())["data"]["content"]
```

Uses `FEISHU_APP_ID` + `FEISHU_APP_SECRET` from `~/.hermes/.env` with `FEISHU_DOMAIN=lark`.
