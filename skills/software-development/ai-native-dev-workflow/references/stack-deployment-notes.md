# Stack Deployment Notes
## Versions deployed on this VM (2026-05-15, GCP n2 AMD EPYC 8-core, 31GB RAM)

| Tool | Version | Install method | Notes |
|------|---------|----------------|-------|
| Claude Code CLI | 2.1.142 | `npm install -g @anthropic-ai/claude-code` | Binary at `~/.hermes/node/bin/claude` |
| CrewAI | 1.14.4 | `uv pip install crewai crewai-tools` | Python 3.11 venv (hermes-agent venv). LITELLM_AVAILABLE=False — uses native AnthropicCompletion provider |
| OpenHands | 1.7.0 | `python3.12 -m venv ~/openhands-venv && pip install openhands-ai` | SDK edition (not full platform). Requires Python 3.12+. No Docker — headless SDK mode only. See OpenHands SDK API section below. |
| GitNexus | 1.6.4 | `npm install -g gitnexus && gitnexus setup` | Auto-wired into Claude Code MCP via `~/.claude.json`. 7 skills installed. Local ONNX embeddings, no API key needed |
| Graphify | 0.8.2 | `uv pip install graphifyy && graphify install --platform claude/hermes/codex/opencode` | PyPI package name is `graphifyy`, CLI is `graphify`. Uses `ANTHROPIC_API_KEY` for semantic extraction |
| GBrain | 0.34.4.0 | `git clone https://github.com/garrytan/gbrain && bun install && bun link` | Wrapper at `~/.local/bin/gbrain`. PGLite engine (embedded, zero-config). Keyword-only search (no OpenAI key). Chat model: `anthropic:claude-sonnet-4-6` |
| gstack | 1.39.0.0 | `git clone https://github.com/garrytan/gstack ~/.claude/skills/gstack && ./setup` | 475 SKILL.md files, 50+ slash commands. Hermes skills generated at `~/.hermes/skills/gstack-*/` |
| Streamlit | 1.57.0 | `pip install streamlit` (in hermes venv) | Used for monitoring dashboard. Launch: `streamlit run app.py --server.port 8501 --server.address 0.0.0.0 --server.headless true` |
| Netdata | v2.10.0-nightly | `curl https://get.netdata.cloud/kickstart.sh \| sh --non-interactive` | Systemd service on port 19999. Enabled on boot. |
| gh CLI | 2.92.0 | `sudo apt-get install gh` | Authenticated as `kevinchan3322` |
| Bun | 1.3.14 | `curl -fsSL https://bun.sh/install \| bash` (requires `unzip`) | At `~/.bun/bin/bun`. Add to PATH: `export PATH=$PATH:~/.bun/bin` |

## API Key Configuration

All tools use `ANTHROPIC_API_KEY` from `~/.hermes/.env`.
- Claude Code: reads from env automatically
- CrewAI: via native AnthropicCompletion provider (NOT LiteLLM — `LITELLM_AVAILABLE=False`)
- OpenHands: stored in `~/.openhands/settings.json` AND env
- Graphify: env (`ANTHROPIC_API_KEY`, backend=claude, model=claude-sonnet-4-6)
- GBrain: `gbrain config set anthropic_api_key ...` + env

GBrain does NOT have an OpenAI key — vector search is disabled, keyword (BM25) search works fine.

## Verified Anthropic Model Names (from API, 2026-05-16)
Use `anthropic/` prefix for CrewAI LLM constructor:
```python
sonnet = LLM(model='anthropic/claude-sonnet-4-6',         api_key=ANTHROPIC_API_KEY)
haiku  = LLM(model='anthropic/claude-haiku-4-5-20251001', api_key=ANTHROPIC_API_KEY)
opus   = LLM(model='anthropic/claude-opus-4-20250514',    api_key=ANTHROPIC_API_KEY)
```
**IMPORTANT — CrewAI prefill compatibility:**
`claude-sonnet-4-6` causes `400 BadRequestError: model does not support assistant message prefill`
when any agent exhausts `max_iter` and CrewAI's recovery fallback fires. Use `claude-sonnet-4-5-20250929`
for all CrewAI agents to avoid this. `claude-haiku-4-5-20251001` is prefill-safe.

Models that do NOT exist on this account (return 404):
- `claude-haiku-3-5`
- `claude-haiku-3-5-sonnet-20241022`
- `claude-sonnet-4` (without date suffix)
- `claude-sonnet-4-5-20251001` (wrong date — use `20250929`)

Check live: `anthropic.Anthropic(api_key=key).models.list()`

## CrewAI Tool Wiring (CRITICAL — agents hallucinate without this)

**Dev, QA, and Reviewer agents MUST have `tools=[bash, ...]` attached.**
Without BashTool, agents write subprocess code in their reasoning text but NEVER execute it.
Files are not created. The agent says "done" but nothing happened on disk.

See `templates/bashtool.py` for the canonical BashTool implementation.

Key points:
- Always set `args_schema` with `command: str = Field(...)` — pydantic validates this
- Agents must call `bash(command='...')` (named arg), not `bash('...')` (positional)
- Cap output at 8000 chars to prevent context overflow
- Set PATH to include the hermes venv bin dir so `claude` CLI is found

```python
from crewai_tools import FileReadTool, FileWriterTool, DirectoryReadTool
bash       = BashTool()     # from templates/bashtool.py
file_read  = FileReadTool()
file_write = FileWriterTool()
dir_read   = DirectoryReadTool()

# Assign tools per agent role:
pm        → tools=[file_read]                          # no bash needed
architect → tools=[file_read, dir_read]               # no bash needed
dev       → tools=[bash, file_read, file_write, dir_read]
qa        → tools=[bash, file_read]
reviewer  → tools=[bash, file_read, file_write]
```

## Claude Code CLI Flags for Coding Tasks
```bash
claude -p "<task>" \
  --allowedTools "Bash,Read,Write,Edit,MultiEdit" \
  --max-turns 50      # use 40-60 for multi-file module builds, 25 for docs
```
For review-only tasks: `--allowedTools "Read,Bash" --max-turns 15`

## OpenHands SDK v1.7.0 — Correct Usage Pattern

The installed package is the **SDK edition** (openhands-ai), not the full platform.

```python
import sys
sys.path.insert(0, '/home/hunter_lin/openhands-venv/lib/python3.12/site-packages')
os.environ['OPENHANDS_SUPPRESS_BANNER'] = '1'

from openhands.sdk import Agent, LLM, LocalWorkspace, LocalConversation

workspace = LocalWorkspace(working_dir='/path/to/repo')   # 'working_dir' is required kwarg
agent = Agent(llm=LLM(model='claude-haiku-4-5-20251001', api_key=ANTHROPIC_API_KEY))
conv = LocalConversation(agent=agent, workspace=workspace)

conv.send_message('your task here')   # sets the task
conv.run()                             # SYNCHRONOUS — do NOT await
# conv.close() is also sync
```

Critical API facts:
- `LocalWorkspace.__init__` requires `working_dir` (keyword-only), not `path`
- `LocalConversation.__init__` requires `agent` (first) and `workspace` (second)
- `conv.run()` is synchronous (returns None, not a coroutine) — NEVER `await conv.run()`
- `conv.send_message(text)` accepts a plain string
- Pass `callbacks=[fn]` to `LocalConversation(...)` to capture events

## Shell Special Characters in Secrets — ALWAYS Use Python requests

When env vars contain `+`, `=`, `/`, or other shell-special chars (common in API keys),
bash variable expansion in curl `-d` strings will mangle them, causing auth errors like 9499.

```python
# ✅ CORRECT — Python requests avoids shell escaping entirely
import os, requests
resp = requests.post(url, json={'app_id': os.environ['ID'], 'app_secret': os.environ['SECRET']})

# ❌ WRONG — shell may mangle special chars in $SECRET
# curl -X POST url -d "{\"app_secret\": \"$SECRET\"}"
```

## Key Paths
- `~/.hermes/.env` — all secrets (ANTHROPIC_API_KEY, FEISHU_APP_ID, FEISHU_APP_SECRET, etc.)
- `~/.bashrc` / `~/.profile` — `ANTHROPIC_API_KEY` exported
- `~/.claude.json` — Claude Code MCP config (GitNexus registered here)
- `~/.claude/skills/` — gstack + graphify skills for Claude Code
- `~/.hermes/skills/` — hermes skills
- `~/openhands-venv/` — Python 3.12 venv for OpenHands SDK
- `~/gbrain/` — GBrain source
- `/home/hunter_lin/projects/mtr-avis-feasibility/` — MTR-AVIS project repo

## GitHub Access
- Account: `kevinchan3322`
- Org access: `DataXquad-HQ` (added as collaborator on private repos)
- Token stored in `~/.hermes/.env` as `GITHUB_TOKEN` and `~/.git-credentials`
- Auth configured via `gh auth login --with-token`
- Use classic PAT with `repo` scope for org repo access (fine-grained PATs don't work for org repos)

## Monitoring Stack (deployed 2026-05-16)
- Netdata: http://YOUR_VM_IP:19999 (systemd, enabled on boot)
- Streamlit dashboard: http://YOUR_VM_IP:8501 (process proc_369df8c6c34a)
  - monitor_app.py at /home/hunter_lin/projects/mtr-avis-feasibility/monitor_app.py
  - Tabs: Live Log, File Progress (src/avis/ tree), Sprint Status
