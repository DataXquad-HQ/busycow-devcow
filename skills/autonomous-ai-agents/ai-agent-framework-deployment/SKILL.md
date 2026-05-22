---
name: ai-agent-framework-deployment
description: "Deploy AI agent frameworks and tools on Linux VMs: CrewAI, OpenHands, GitNexus, Graphify, GBrain, gstack, Claude Code CLI, and similar."
version: 2.0.0
author: Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [CrewAI, OpenHands, GitNexus, Graphify, GBrain, gstack, ClaudeCode, MCP, Deployment, Python, npm, Bun]
    related_skills: [claude-code, codex, opencode, hermes-agent]
---

# AI Agent Framework Deployment

Deploy and configure AI agent frameworks, coding agents, and tool ecosystems on Linux VMs. Covers Python-based frameworks (CrewAI, OpenHands, Graphify), npm/Bun tools (GitNexus, GBrain, gstack, Claude Code CLI), and integration wiring.

## Environment (Hermes VM profile)
- Ubuntu 22.04 on GCP, Python 3.11, Node 22, `uv` installed, no `pip3` in PATH (use `uv pip install`)
- `~/.hermes/.env` holds API keys; `ANTHROPIC_API_KEY` is available there
- No Docker by default — OpenHands sandboxed mode needs it
- Bun not pre-installed — required for GBrain and gstack (see GBrain section)

## CrewAI

**What it is:** Multi-agent orchestration framework. Agents have roles, goals, and tools; crews coordinate them on tasks.

### Install
```bash
uv pip install crewai crewai-tools
python3 -c "import crewai; print(crewai.__version__)"
```

### Basic usage
```python
from crewai import Agent, Task, Crew
researcher = Agent(role="Researcher", goal="Find info", backstory="Expert researcher")
task = Task(description="Research X", agent=researcher, expected_output="Summary")
crew = Crew(agents=[researcher], tasks=[task])
result = crew.kickoff()
```

### API key — native Anthropic backend (no LiteLLM)
CrewAI 1.14.4 uses **native provider backends**, NOT LiteLLM. `LITELLM_AVAILABLE=False` in this version. Pass key explicitly; use `anthropic/` prefix for model names:

```python
from crewai import LLM
llm = LLM(model="anthropic/claude-haiku-4-5-20251001", api_key=os.environ["ANTHROPIC_API_KEY"])
# Backend will be AnthropicCompletion (not LiteLLM)
```

**Model name format:** `anthropic/<model-id>` where model-id is the exact Anthropic API name. Check available models:
```python
import anthropic, os
client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
for m in client.models.list().data:
    print(m.id)
# e.g.: claude-sonnet-4-6, claude-haiku-4-5-20251001, claude-opus-4-20250514
```

**Critical pitfall — always pass `llm=crew_llm` to every Agent:** If you create an `Agent()` without an explicit `llm=` parameter, CrewAI defaults to OpenAI and immediately raises `ValueError: OPENAI_API_KEY is required` — even if `ANTHROPIC_API_KEY` is set. Always create the LLM object and pass it explicitly:

```python
from crewai import LLM
crew_llm = LLM(model="anthropic/claude-sonnet-4-5", api_key=os.getenv("ANTHROPIC_API_KEY"), temperature=0.1)

# Every agent must receive llm=crew_llm
agent = Agent(role="...", goal="...", backstory="...", llm=crew_llm, tools=[...])
```

**Common pitfall:** Model names like `claude-haiku-3-5`, `claude-haiku-3-5-sonnet-20241022`, or `claude-sonnet-4-5-20251001` (wrong date suffix) don't exist — always verify against the live models list before writing a new crew.py. Wrong names return `404 not_found_error` and crash the entire crew run immediately on the first agent turn.

**Verified names as of 2026-05-16** (from `.models.list()`):
- `anthropic/claude-haiku-4-5-20251001` ✅
- `anthropic/claude-sonnet-4-5-20250929` ✅  ← note: `20250929` not `20251001`
- `anthropic/claude-sonnet-4-6` ✅
- `anthropic/claude-opus-4-5-20251101` ✅
- `anthropic/claude-opus-4-20250514` ✅

**Pre-flight check** — run this before writing any crew LLM config:
```python
import anthropic, os
for m in anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"]).models.list().data:
    print(m.id)
```

---

## OpenHands (formerly OpenDevin)

**What it is:** AI software engineer SDK + platform. `pip install openhands-ai` installs the **SDK edition** (v1.7.0 = SDK v1.19.1), not the full web server. Use the SDK for headless programmatic task execution. Full server (Docker) is separate.

### Requires Python 3.12+
OpenHands ≥0.38.0 requires Python 3.12. On Ubuntu 22.04:
```bash
sudo add-apt-repository ppa:deadsnakes/ppa -y
sudo apt-get update -q
sudo apt-get install -y python3.12 python3.12-venv python3.12-dev
```

### Install into isolated venv
```bash
python3.12 -m venv ~/openhands-venv      # NOT /opt/ — needs no sudo
~/openhands-venv/bin/pip install --upgrade pip
~/openhands-venv/bin/pip install openhands-ai
~/openhands-venv/bin/python -c "import openhands; print(openhands.__version__)"
```

### Headless SDK usage (no Docker, no server)

The SDK's `LocalConversation` provides a synchronous agent loop. Correct pattern:

```python
import os
from openhands.sdk import Agent, LLM, LocalWorkspace, LocalConversation

workspace = LocalWorkspace(working_dir='/tmp/my-task')  # 'working_dir' kwarg required
agent = Agent(
    llm=LLM(model='claude-haiku-4-5-20251001', api_key=os.environ['ANTHROPIC_API_KEY'])
)

events = []
conv = LocalConversation(
    agent=agent,
    workspace=workspace,
    callbacks=[lambda e: events.append(type(e).__name__)]
)

conv.send_message('Your task description here')  # set task BEFORE run()
conv.run()   # SYNCHRONOUS — do NOT await
conv.close() # also synchronous
```

**Critical API notes (v1.7 SDK):**
- `LocalWorkspace.__init__` requires `working_dir` as keyword argument (not positional `path`)
- `LocalConversation.run()` is **synchronous** — `await conv.run()` raises `TypeError: NoneType can't be used in 'await'`
- `LocalConversation.run(task)` does NOT work — task goes via `conv.send_message(task)` BEFORE `run()`
- `AppConfig` / `AgentConfig` from old full-platform API don't exist in SDK — use `Agent` + `LLM` directly
- `get_llm_config()` doesn't exist — LLM is at `config.agent_settings.llm` in settings.json only

### API key — settings.json
```bash
mkdir -p ~/.openhands
python3 -c "
import json, os
with open('/home/hunter_lin/.hermes/.env') as f:
    for line in f:
        line=line.strip()
        if line and not line.startswith('#') and '=' in line:
            k,v=line.split('=',1); os.environ[k]=v
cfg = {'agent_settings': {'llm': {'model': 'claude-sonnet-4-20250514', 'api_key': os.environ['ANTHROPIC_API_KEY']}}}
json.dump(cfg, open(os.path.expanduser('~/.openhands/settings.json'),'w'), indent=2)
print('Written')
"
```
**Use Python to write settings.json** — same special-char shell-interpolation issue as Lark secrets.

### Notes
- Suppress banner: `export OPENHANDS_SUPPRESS_BANNER=1`
- `WARNING: No persistence_dir provided` is harmless — uses InMemoryFileStore
- `conv.close()` is synchronous in v1.7; don't await it
- See `references/openhands-sdk-api.md` for full SDK class reference and smoke test pattern

---

## GitNexus

**What it is:** Graph-powered code intelligence MCP server. Indexes codebases into a knowledge graph.

### Install
```bash
npm install -g gitnexus
gitnexus setup    # auto-wires MCP into Claude Code, installs 7 skills, adds hooks
gitnexus --version
```

### Index a codebase
```bash
cd /path/to/repo
gitnexus analyze          # full analysis
gitnexus status / list / wiki / serve / mcp
```

### API key: none needed
Uses local ONNX embeddings. Zero API cost. `gitnexus doctor` confirms `Backend: local`.

---

## Claude Code CLI

**What it is:** Anthropic's autonomous coding agent CLI. Reads files, writes code, runs shell commands, and manages git workflows. Already covered in depth by the `claude-code` skill — see that for full usage. This section covers deployment only.

### Install
```bash
npm install -g @anthropic-ai/claude-code
claude --version   # 2.1.142+
```

### Authenticate with API key (headless/server)
The key already lives in `~/.hermes/.env` as `ANTHROPIC_API_KEY`. Source it and test:
```bash
set -a; source ~/.hermes/.env; set +a
claude -p "Say: ready" --max-turns 1
# Expected: "ready"
claude auth status --text
# Expected: "API key: ANTHROPIC_API_KEY"
```

Persist to shell so it's always available:
```bash
echo "export ANTHROPIC_API_KEY=$ANTHROPIC_API_KEY" >> ~/.bashrc
echo "export ANTHROPIC_API_KEY=$ANTHROPIC_API_KEY" >> ~/.profile
```

### Pitfalls
- **`claude doctor` hangs in non-PTY foreground** — use `claude auth status --text` + a quick `-p` test instead
- **npm binary path** — installed to `~/.hermes/node/bin/claude`; ensure `~/.hermes/node/bin` is in PATH or reference directly

---

## Graphify

**What it is:** Multi-modal knowledge graph builder for AI coding assistants. Combines Tree-sitter static analysis with LLM semantic extraction. PyPI package name is `graphifyy` (double-y); CLI command is `graphify`.

### Install
```bash
uv pip install graphifyy
graphify --version   # 0.8.2+
```

### Install skill into coding assistants
```bash
graphify install --platform claude      # → ~/.claude/skills/graphify/SKILL.md
graphify install --platform hermes      # → ~/.hermes/skills/graphify/SKILL.md
graphify install --platform codex       # → ~/.agents/skills/graphify/SKILL.md
graphify install --platform opencode    # → .opencode/opencode.json plugin
```

`gitnexus setup` auto-ran and wired GitNexus into Claude Code; graphify does the same via `graphify install`.

### API key — uses ANTHROPIC_API_KEY (claude backend, default)
Graphify's LLM backend config is in `graphify/llm.py`:
- `claude` backend: reads `ANTHROPIC_API_KEY`, default model `claude-sonnet-4-6`
- Other backends: `gemini` (GEMINI_API_KEY), `openai` (OPENAI_API_KEY), `ollama` (local, no key), `kimi` (MOONSHOT_API_KEY)
- Auto-selects whichever key is set if `--backend` not specified

Verify the key is picked up:
```python
from graphify.llm import _get_backend_api_key, BACKENDS
key = _get_backend_api_key("claude")
print(bool(key))  # True
```

### Trigger graph building (CRITICAL — `graphify .` does NOT work)

The `graphify` CLI has no `build` or `analyze` command. Use the internal `__main__` entry:

```bash
set -a; source ~/.hermes/.env; set +a
cd /path/to/repo && python3 -c "
import sys, os
sys.argv = ['graphify', 'extract', '.', '--backend', 'claude']
os.chdir('/path/to/repo')
from graphify.__main__ import main
main()
" > dev-output/graphify-log.txt 2>&1
```

Always run in background (`terminal(background=True, notify_on_complete=True)`). Takes 2–5 min.
See `references/graphify-invocation-pattern.md` for full details and alternative backends.

### Notes
- AST/structural extraction is **free** (no LLM). Key only consumed during semantic extraction (community naming, concept extraction from docs/diagrams).
- Outputs: `graphify-out/graph.html`, `graphify-out/graph.json`, `graphify-out/GRAPH_REPORT.md`
- `--watch` mode rebuilds on code changes; code-only changes skip LLM entirely
- `--max-turns 40+` required if using Claude Code skill method — 30 hits the limit

---

## GBrain

**What it is:** Garry Tan's AI agent memory/brain system. Self-wiring knowledge graph + hybrid RAG. 15k+ stars. Built on PGLite (embedded Postgres via WASM) — zero-config default.

**⚠️ WARNING:** Do NOT `npm install -g gbrain` — the npm name is squatted by an unrelated abandoned GPU library. Install from GitHub only.

### Prerequisites: Bun runtime
```bash
# Install unzip first (bun depends on it)
sudo apt-get install -y unzip
curl -fsSL https://bun.sh/install | bash
# Bun installs to ~/.bun/bin/bun
```

### Install
```bash
git clone https://github.com/garrytan/gbrain ~/gbrain
cd ~/gbrain
~/.bun/bin/bun install       # 271 packages, ~700ms
~/.bun/bin/bun link          # registers "gbrain" package name globally
```

### Create CLI wrapper (bun link doesn't create a shell binary)
`bun link` registers the package but does NOT create a PATH-accessible binary. Create a wrapper:
```bash
cat > ~/.local/bin/gbrain << 'EOF'
#!/bin/bash
exec ~/.bun/bin/bun run --cwd ~/gbrain src/cli.ts "$@"
EOF
chmod +x ~/.local/bin/gbrain
gbrain --version   # gbrain 0.34.4.0
```

### Initialize the brain (PGLite, zero-config)
```bash
set -a; source ~/.hermes/.env; set +a
printf "1\n\n\n" | gbrain init --engine pglite
# Runs 66 schema migrations, takes ~10 seconds
```

### Configure API keys
```bash
gbrain config set anthropic_api_key "$ANTHROPIC_API_KEY"
gbrain config set chat_model "anthropic:claude-sonnet-4-6"
gbrain config set expansion_model "anthropic:claude-haiku-4-5-20251001"
```

### Embedding / vector search caveat
GBrain's default embedding model is `openai:text-embedding-3-large`. **Anthropic has NO embedding model** — you cannot use `ANTHROPIC_API_KEY` for vector search. Without `OPENAI_API_KEY`:
- Keyword/BM25 search still works (search_mode: `conservative`)
- Vector search is skipped silently
- Health score ~80/100 (not 100 because embedding provider check warns)

To enable full hybrid search, also set:
```bash
gbrain config set openai_api_key "$OPENAI_API_KEY"
```

### Verify health
```bash
gbrain doctor
# Health score: 80/100 (keyword mode), 100/100 (with OpenAI key)
```

### Bulk Session Memory Ingest Pattern

After a productive session, bulk-write structured knowledge pages to GBrain using `gbrain put`:

```python
from hermes_tools import write_file, terminal

# Write a markdown page with YAML frontmatter
content = """\
---
title: My Topic
slug: project/topic-slug
type: concept          # concept | project | howto | log | person
tags: [tag1, tag2]
updated: 2026-05-18
---

# Title

...content...
"""
write_file("/tmp/gbrain_page.md", content)
r = terminal("cat /tmp/gbrain_page.md | ~/.local/bin/gbrain put project/topic-slug 2>&1", timeout=15)
```

**Frontmatter fields:**
- `slug`: hierarchical path like `project-name/topic` (use `/` for grouping)
- `type`: `concept` (architecture/API notes), `project` (overview), `howto` (procedure), `log` (changes/decisions), `person`
- `tags`: list of keywords for search

**Batch pattern:** write N pages into `/tmp/gbrain_pN.md`, put them all in one session. GBrain keyword search (`gbrain search "query"`) and hybrid query (`gbrain ask "question"`) both work without embeddings (PGLite mode).

**Check health:** `gbrain doctor --fast` — brain score 95/100 is expected with PGLite (no embeddings = some WARN).

**List all pages:** `gbrain list` — shows slug, type, date, title.

### Notes
- GBrain config stores in `~/.gbrain/` (PGLite engine: `~/.gbrain/brain.db`)
- `gbrain mcp setup` does not exist — MCP wiring must be done manually via `~/.claude.json`
- The [AGENT] markers in `gbrain init` output are for relaying search mode cost matrix to the user — important to check before committing to a search mode (25× cost spread between corners)
- `subagent_provider: Anthropic` ✅ in doctor output confirms chat/expansion uses Anthropic correctly
- `gbrain put <slug>` reads from stdin: `cat file.md | gbrain put slug` — pipe pattern required

---

## gstack

**What it is:** Garry Tan's AI engineering team toolkit for Claude Code. 97k+ stars. 50+ slash commands (skills) covering CEO review, QA, security, design, deployment, planning, and more.

### Prerequisites
- Claude Code CLI installed and authenticated
- Bun runtime installed (see GBrain section above)
- `bun` must be in PATH during `./setup`

### Install
```bash
git clone --single-branch --depth 1 https://github.com/garrytan/gstack.git ~/.claude/skills/gstack
cd ~/.claude/skills/gstack
PATH=$PATH:~/.bun/bin ./setup
# Takes ~20 seconds: npm install + compiles browse/design/pdf binaries + generates 475 SKILL.md files
```

**`./setup` fails if `bun` not in PATH** — must explicitly prepend `~/.bun/bin`:
```bash
PATH=$PATH:~/.bun/bin ./setup       # ✅ correct
./setup                              # ❌ fails: "bun is required but not installed"
```

### Generate skills for other hosts
```bash
# Generate Hermes-specific skill files
cd ~/.claude/skills/gstack && PATH=$PATH:~/.bun/bin ~/.bun/bin/bun run gen:skill-docs --host hermes
# Output: .hermes/skills/gstack-*/SKILL.md for each skill
```

Supported `--host` values: `claude`, `hermes`, `codex`, `opencode`, `cursor`, `droid`, `trae`, `trae-cn`, `gemini`, `kiro`, `pi`, `antigravity`, `all`

### API key
gstack routes through Claude Code, which uses `ANTHROPIC_API_KEY`. No additional key needed.

### Key slash commands

| Command | Role |
|---|---|
| `/office-hours` | CEO-level strategic advice |
| `/plan-ceo-review` | Plan review with CEO lens |
| `/review` | Engineering code review |
| `/qa` | Full QA testing (uses headless browser) |
| `/ship` | Automated release pipeline |
| `/land-and-deploy` | Production deploy |
| `/cso` | Security review |
| `/investigate` | Deep root-cause debugging |
| `/design-review` | Design critique |
| `/browse` | Headless browser QA |
| `/autoplan` | Auto task decomposition |
| `/sync-gbrain` | Sync memory with GBrain |
| `/skillify` | Convert a workflow into a skill |
| `/canary` | Canary deploy checks |
| `/retro` | Sprint retrospective |

### Notes
- gstack version is in `~/.claude/skills/gstack/VERSION`
- `./setup --team` enables auto-update mode and shared repo config
- gstack and GBrain are designed to work together: `/setup-gbrain` and `/sync-gbrain` skills wire them

---

## OpenHands as Docker Sandbox (Dev = Prod Pattern)

OpenHands sandbox runs inside a Docker container. Point it at your **own custom image** so the dev environment IS the production image — zero env drift.

### Docker Image Registry — Use `ghcr.io`, NOT `docker.all-hands.dev`

**`docker.all-hands.dev` DNS does not resolve from GCP VMs.** Always use GitHub Container Registry:

```yaml
# docker-compose.yml
openhands:
  image: ghcr.io/all-hands-ai/openhands:latest   # ✅
  # NOT: docker.all-hands.dev/all-hands-ai/openhands:latest  # ❌ DNS failure

  environment:
    SANDBOX_RUNTIME_CONTAINER_IMAGE: ghcr.io/all-hands-ai/runtime:latest  # ✅
```

### Port — Use 3100, NOT 3000

Port 3000 is typically occupied on the GCP VM (gx-frontend, Dify-web on 3001, etc.).  
Always map to host port 3100:

```yaml
ports:
  - "3100:3000"   # ✅ — container listens on 3000, host exposes 3100
```

### Volume — Named Volume Causes PermissionError

`openhands_data:/root/.openhands` (named volume) causes `PermissionError: [Errno 13] Permission denied: '/.openhands/.jwt_secret'` because the process runs as `enduser` (uid 1000), not root.

**Fix:** Use a host-path bind mount with `chmod 777`:

```yaml
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
  - /home/hunter_lin/projects/twwater-ai:/opt/workspace_base/twwater-ai
  - /home/hunter_lin/projects/twwater-ai/.openhands-state:/.openhands  # ✅
```

```bash
mkdir -p /home/hunter_lin/projects/twwater-ai/.openhands-state
chmod 777 /home/hunter_lin/projects/twwater-ai/.openhands-state
```

### Full Working docker-compose.yml Stanza

```yaml
  openhands:
    image: ghcr.io/all-hands-ai/openhands:latest
    restart: unless-stopped
    ports:
      - "3100:3000"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - /home/hunter_lin/projects/PROJECT:/opt/workspace_base/PROJECT
      - /home/hunter_lin/projects/PROJECT/.openhands-state:/.openhands
    environment:
      SANDBOX_RUNTIME_CONTAINER_IMAGE: ghcr.io/all-hands-ai/runtime:latest
      SANDBOX_USER_ID: "1000"
      WORKSPACE_BASE: /opt/workspace_base
      LLM_MODEL: ${OPENHANDS_LLM_MODEL:-anthropic/claude-sonnet-4-5}
      LLM_API_KEY: ${ANTHROPIC_API_KEY}
      LLM_BASE_URL: ${OPENHANDS_LLM_BASE_URL:-}
      CORS_ALLOWED_ORIGINS: "*"
    extra_hosts:
      - "host.docker.internal:host-gateway"
    networks:
      - app-network
```

Setup commands:
```bash
mkdir -p ~/projects/PROJECT/.openhands-state && chmod 777 ~/projects/PROJECT/.openhands-state
sudo docker compose up -d openhands
sleep 10 && curl -s http://localhost:3100 -o /dev/null -w "HTTP %{http_code}\n"
# Expected: HTTP 200
```

### Access
- UI: `http://YOUR_VM_IP:3100` (open GCP firewall for port 3100)
- Project workspace pre-mounted at `/opt/workspace_base/PROJECT` inside sandbox
- All services (Baserow, Dify, Qdrant) reachable via `app-network` from the sandbox

### Config
```toml
# .openhands/config.toml  (in project root, for SDK/headless use)
[core]
workspace_base = "/path/to/project"

[sandbox]
base_container_image = "your-registry/your-project:latest"
timeout = 120
user_id = 1000

[llm]
model = "claude-sonnet-4-6"
api_key_from_env = "ANTHROPIC_API_KEY"
```

### Deploy to new VM
```bash
docker build -t registry/project:latest .
docker push registry/project:latest
# On target VM:
git clone <repo> && cp .env.example .env && vim .env
docker compose pull && docker compose up -d
```

---

## CrewAI for Tech Review / Investigation (3-Agent Evidence-First Pattern)

Use this pattern when a deployment is broken and the root cause is unclear. Different from the setup pattern — no shell tools in the crew, all evidence pre-collected by Hermes before crew starts.

### Why pre-collect evidence outside the crew
- Shell commands inside CrewAI tools are unreliable (timeouts, subprocess nesting)
- Docker commands need `sudo` which breaks inside sandboxed tool calls
- Evidence gathered once by Hermes = all 3 agents share the same ground truth
- Crew runs faster (no subprocess blocking) and produces better analysis

### Evidence collection checklist (Hermes does this before launching crew)
```bash
sudo docker compose ps                                    # status + ports
sudo docker compose logs caddy 2>&1 | tail -40           # proxy errors
sudo docker compose logs <service> 2>&1 | tail -20       # per-service logs
sudo docker exec <container> env | grep -E '<relevant vars>'  # running env vars
curl -sv http://<host>:<port>/<path> 2>&1 | head -30     # HTTP response trace
cat <config_file>                                        # actual config content
```

Compile all evidence into a Python string constant `EVIDENCE` in the crew script. Each agent gets a `ReadEvidence` tool that returns this constant — no subprocess calls needed.

### 3-Agent Investigation Architecture

```python
EVIDENCE = """
=== docker compose ps ===
...
=== Caddy logs ===
...
=== dify-api env vars ===
...
=== HTTP responses ===
...
"""

class ReadEvidence(BaseTool):
    def _run(self, _: str = "") -> str:
        return EVIDENCE

class ReadFile(BaseTool):
    def _run(self, path: str) -> str:
        return Path(PROJECT_DIR / path).read_text()[:6000]
```

| Agent | Role | Tools | max_iter | output_file |
|-------|------|-------|----------|-------------|
| Network Investigator | Proxy, ports, routing, access logs | `ReadEvidence`, `ReadFile` | 4 | `output/network_findings.md` |
| App Config Investigator | Env vars, URL mismatches, app-layer failures | `ReadEvidence`, `ReadFile` | 4 | `output/app_findings.md` |
| Root Cause Analyst | Synthesises both, writes structured report | `ReadEvidence`, `ReadFile` | 5 | `output/investigation_report.md` |

### Task wiring — pass prior agent's file to next agent
```python
task_app = Task(
    description=f"Read output/network_findings.md with read_file for context. Then investigate app layer...",
    agent=app_reviewer,
    context=[task_network],          # CrewAI context injection
    output_file="output/app_findings.md",
)
task_report = Task(
    description="Read output/network_findings.md and output/app_findings.md...",
    context=[task_network, task_app],
    output_file="output/investigation_report.md",
)
```

### Report structure (what to instruct the Analyst to produce)
```
## 1. Executive Summary (one-sentence root cause)
## 2. What the User Experiences (symptom table: action → what they see → cause)
## 3. Root Causes (numbered, Critical → High → Medium, each with causal chain)
## 4. What Is Working Correctly ✅
## 5. Proposed Solution Options (2-3 per root cause, pros/cons, effort estimate)
## 6. Recommended Fix Order
```

### Critical rule: report only, no fixes
Instruct all agents: "DO NOT implement any fixes — propose options only." Kevin decides which option to approve before CrewAI executes anything. This is the explicit workflow: investigate → report → approve → fix crew.

---

## CrewAI for DevOps / Environment Setup (4-Agent Pattern)

CrewAI can orchestrate full Docker stack deployments via a 4-agent pattern. Different from the Excel financial model pattern — tools are shell/subprocess-oriented, not file-read-oriented.

### Validated 4-Agent Architecture (2026-05-19)

```
Architect → Prompt Engineer → Executor → Validator
```

| Agent | Role | Tools | max_iter |
|-------|------|-------|----------|
| Architect | Reads project files, produces step-by-step deployment plan | `ReadProjectFiles`, `ReadFile` | 5 |
| Prompt Engineer | Reads arch plan, writes complete Claude Code prompt | `ReadFile` | 4 |
| Executor | Reads prompt file, fires Claude Code subprocess | `ExecuteSetupPrompt` | 3 |
| Validator | Runs shell health checks, produces ✅/❌ report | `RunShellCheck` | 5 |

### Tool Design Notes

**ReadProjectFiles** — concatenates all key project files in one call. Returns them all at once so Architect doesn't waste iterations on multiple reads:
```python
class ReadProjectFiles(BaseTool):
    def _run(self, _: str = "") -> str:
        files = [Path("docker-compose.yml"), Path("hermes-agent/Dockerfile"),
                 Path(".env.example"), Path("README.md")]
        return "\n\n".join(f"=== {f.name} ===\n{f.read_text()}" for f in files if f.exists())
```

**ExecuteSetupPrompt** — reads the prompt file (avoids Pydantic large-string truncation), passes it directly to `subprocess.run(["claude", "-p", prompt, "--dangerously-skip-permissions", "--max-turns", "50"])`:
```python
class ExecuteSetupPrompt(BaseTool):
    def _run(self, action: str = "run") -> str:
        prompt = Path(SETUP_PROMPT_FILE).read_text()
        result = subprocess.run(
            ["claude", "-p", prompt, "--dangerously-skip-permissions",
             "--max-turns", "50", "--output-format", "text"],
            cwd=str(PROJECT_DIR), capture_output=True, text=True, timeout=600,
            env={**os.environ, "ANTHROPIC_API_KEY": os.environ.get("ANTHROPIC_API_KEY", "")},
        )
        return f"[{'SUCCESS' if result.returncode == 0 else f'EXIT {result.returncode}'}]\n{result.stdout[-4000:]}"
```

**RunShellCheck** — generic shell command runner for Validator:
```python
class RunShellCheck(BaseTool):
    def _run(self, command: str) -> str:
        result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=60)
        return f"exit={result.returncode}\n{result.stdout[:2000]}\n{result.stderr[:500]}"
```

### Task output_file — use relative paths (same rule as Excel crew)
```python
task_architect    = Task(..., output_file="output/arch_plan.md")
task_prompt_eng   = Task(..., output_file="output/setup_prompt.md")
# Executor and Validator don't need output_file — their output goes to crew result
```

### Claude Code prompt requirements (what Prompt Engineer must write)
The Claude Code prompt must be fully self-contained. Include:
- Exact project path (`/home/hunter_lin/projects/...`)
- `sudo docker` for all docker commands (required on this GCP VM)
- Secret generation via `python3 -m secrets` or `secrets.token_hex()`
- `docker compose up --build -d` + health check loop
- Print service URLs + credentials at the end

### Env sourcing inside crew subprocess
Claude Code subprocess won't inherit `~/.hermes/.env` unless you source it before launching:
```python
env_path = Path.home() / ".hermes" / ".env"
if env_path.exists():
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
```

### Run the crew
```bash
cd ~/projects/<project> && source ~/.hermes/hermes-agent/venv/bin/activate
set -a; source ~/.hermes/.env; set +a
python3 crew_setup.py
```

### Timing (observed)
- Architect: ~2 min (reads files, writes arch_plan.md ~400 lines)
- Prompt Engineer: ~2 min (reads arch_plan, writes setup_prompt.md ~340 lines)  
- Executor (Claude Code): ~5-8 min (docker pull images, build, compose up)
- Validator: ~1 min (shell checks)
- **Total: ~10-13 min for a full 9-service stack**

---

## Docker on This GCP VM

`docker` requires `sudo` on this VM — all docker commands in scripts, prompts, and crews must use `sudo docker` and `sudo docker compose`.

```bash
# ✅ correct
sudo docker compose ps
sudo docker compose up --build -d
sudo docker images

# ❌ fails: permission denied on /var/run/docker.sock
docker ps
```

**Port conflicts:** Existing services (gx-caddy on :80, gx-postgres on :5432, gx-redis on :6379) occupy standard ports. New stacks must use alternate ports:
- Caddy: `:8088→80/tcp`, `:8543→443/tcp`  
- Postgres: use a different port or share the existing one
- Redis: use a different port or share the existing one

Claude Code correctly detects and handles port conflicts when writing docker-compose.yml — let it figure out port mapping rather than hardcoding.

**Health check pattern for validators:**
```bash
# Check all containers up
sudo docker compose ps

# Internal services (Qdrant, Redis, PG) — not exposed to host by design
# Check via logs, not curl to localhost:PORT
sudo docker compose logs --tail=5 <service>

# External-facing services — curl to host port
curl -s -o /dev/null -w "%{http_code}" http://localhost:8088
```

---

## GitHub Private Repo Access

When cloning private repos, PAT authentication has several failure modes to know upfront.

### Install gh CLI first
```bash
curl -fsSL https://cli.github.com/packages/githubcli-archive-keyring.gpg | sudo dd of=/usr/share/keyrings/githubcli-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/githubcli-archive-keyring.gpg] https://cli.github.com/packages stable main" | sudo tee /etc/apt/sources.list.d/github-cli.list > /dev/null
sudo apt-get update -q && sudo apt-get install -y gh
```

### Authenticate with PAT
```bash
echo "YOUR_TOKEN" | gh auth login --hostname github.com --git-protocol https --with-token
git config --global credential.helper store
echo "https://USERNAME:YOUR_TOKEN@github.com" > ~/.git-credentials
chmod 600 ~/.git-credentials
# Also save to .env
echo "GITHUB_TOKEN=YOUR_TOKEN" >> ~/.hermes/.env
```

### PAT requirements for private org repos

| PAT Type | Org repo visible? | Notes |
|---|---|---|
| Fine-grained PAT scoped to personal repos | ❌ No | Returns 404 even if collaborator added |
| Fine-grained PAT scoped to org (`DataXquad-HQ`) | ✅ Yes | Must select org as Resource Owner |
| Classic PAT with `repo` scope | ✅ Yes | Simplest — select `repo` checkbox |
| Classic PAT with only `write:packages` | ❌ No | Missing `repo` scope, returns 403 |

**Diagnosis:** If repo returns 404, check `X-OAuth-Scopes` header:
```bash
curl -si -H "Authorization: token $TOKEN" https://api.github.com/user | grep -i "x-oauth-scopes\|login"
```
Empty scopes = fine-grained PAT with wrong resource owner. `repo` in scopes = should work.

**For org repos, always use classic PAT with `repo` scope** — simplest and most reliable.

### Collaborator invites
Adding a collaborator does NOT immediately grant API access — the invite must be accepted. Check pending invites:
```bash
gh api /user/repository_invitations   # returns [] if none pending
```
If the account was added as admin but repo is still 404, the issue is PAT scope, not permissions.

---

## API Key Configuration Reference

| Tool | Key Required | Env Var | Config File | Notes |
|---|---|---|---|---|
| Claude Code CLI | Yes | `ANTHROPIC_API_KEY` | — | Reads from env directly |
| CrewAI | Yes (for Claude) | `ANTHROPIC_API_KEY` | — | Native AnthropicCompletion provider (not LiteLLM); model prefix: `anthropic/<id>` |
| OpenHands | Yes | `ANTHROPIC_API_KEY` | `~/.openhands/settings.json` | SDK edition (headless); write settings.json with Python not shell |
| GitNexus | No | — | — | Local ONNX embeddings only |
| Graphify | Yes (semantic step) | `ANTHROPIC_API_KEY` | — | AST step is free; LLM only for semantic extraction |
| GBrain (chat) | Yes | `ANTHROPIC_API_KEY` | `~/.gbrain/config.json` via `gbrain config set` | |
| GBrain (vectors) | Yes (OpenAI only) | `OPENAI_API_KEY` | `~/.gbrain/config.json` | Anthropic has NO embedding model; keyword search works without |
| gstack | No (uses Claude Code) | — | — | Inherits from Claude Code auth |

---

## Deployment Checklist

| Step | Check |
|---|------|
| Python 3.11 for CrewAI/Graphify | `python3 --version` |
| Python 3.12 for OpenHands | `python3.12 --version` — install from deadsnakes if missing |
| Node 22 + npm for GitNexus/Claude Code | `node --version && npm --version` |
| Bun for GBrain + gstack | `~/.bun/bin/bun --version` — install with `sudo apt install unzip && curl -fsSL https://bun.sh/install \| bash` |
| `uv` for pip installs | `uv --version` |
| API keys sourced | `set -a; source ~/.hermes/.env; set +a` |
| Docker | `docker --version` — OpenHands full sandbox needs it |

## Pitfalls

1. **`uv pip install` not `pip3`** — `pip3` not in PATH on this VM; use `uv pip install` for Hermes venv or isolated venvs
2. **OpenHands requires Python 3.12** — fails on 3.11 with resolver error; install from deadsnakes PPA
3. **`/opt/` venv fails without sudo** — use `~/openhands-venv` not `/opt/openhands-venv`
4. **`npm install -g gbrain` installs the WRONG package** — squatter on npm. Always `git clone garrytan/gbrain`
5. **`bun link` does NOT create a shell binary** — create `~/.local/bin/gbrain` wrapper manually (see GBrain section)
6. **`PATH=$PATH:~/.bun/bin` required for gstack `./setup`** — bun not in default PATH after install; `source ~/.bashrc` doesn't help in non-login shells
7. **`gitnexus setup` is idempotent** — safe to re-run; skips already-configured tools
8. **GitNexus is npm only** — not on PyPI
9. **Graphify PyPI package is `graphifyy` (double-y)** — CLI command is `graphify` (single y)
10. **OpenHands SDK (`openhands-ai` pip) is NOT the full web server** — it's the SDK edition. No `uvicorn` server, no `AppConfig`/`AgentConfig` classes. Use `LocalConversation` for headless execution.
11. **`await conv.run()` crashes** — `LocalConversation.run()` is synchronous (returns None); calling `await` raises `TypeError: NoneType can't be used in 'await expression'`
12. **`LocalConversation.run(task_string)` crashes** — `run()` takes no arguments. Send task via `conv.send_message(task)` BEFORE calling `run()`
13. **`LocalWorkspace(path=...)` crashes** — the kwarg is `working_dir`, not `path`. `LocalWorkspace(working_dir='/tmp/foo')` is correct.
14. **CrewAI 1.14.4 does NOT use LiteLLM** — `LITELLM_AVAILABLE=False`; uses native `AnthropicCompletion` provider. Model names must be `anthropic/<exact-model-id>`.
15. **CrewAI model names are NOT shortcuts** — `claude-haiku-3-5` and `claude-haiku-3-5-sonnet-20241022` both 404. Always check live model list via `client.models.list()`.
16. **OpenHands SQLAlchemy mapper logs are harmless** — set `OPENHANDS_SUPPRESS_BANNER=1`; noise lines contain `INFO mapper.py:2480`
17. **`claude doctor` hangs in non-PTY** — use `claude auth status --text` + `claude -p "hello" --max-turns 1`
18. **GBrain `gbrain init` search mode matrix** — the [AGENT] banner after init shows a 9-cell cost matrix (mode × model). Read it and confirm search mode before continuing — 25× cost spread between corners
19. **OpenHands `get_llm_config()` doesn't exist in v1.7** — LLM is at `config.agent_settings.llm`, use `~/.openhands/settings.json` for persistent config
21. **`graphify .` is not a valid command** — use `python3 -c "sys.argv=['g','extract','.',...]; from graphify.__main__ import main; main()"`. See references/graphify-invocation-pattern.md
22. **`--max-turns 30` is not enough for graphify via Claude Code** — always use 40+
23. **Fine-grained PATs for org private repos return 404** — use classic PAT with `repo` scope for org repos (see GitHub Private Repo Access section)
24. **gh `--web` auth flow requires browser** — use `--with-token` for headless server environments
25. **OpenHands Docker image: `docker.all-hands.dev` DNS fails on GCP VMs** — use `ghcr.io/all-hands-ai/openhands:latest` and `ghcr.io/all-hands-ai/runtime:latest` instead. The `docker.all-hands.dev` registry is not resolvable from GCP VMs.
26. **OpenHands Docker: named volume causes PermissionError on `/.openhands/.jwt_secret`** — OpenHands runs as `enduser` (uid 1000), not root. Named volumes mount as root:root. Use a host-path bind mount with `chmod 777` instead: `-/home/user/project/.openhands-state:/.openhands`
27. **OpenHands Docker: port 3000 is occupied** — gx-frontend and other services use port 3000. Map to host port 3100: `- "3100:3000"`
28. **CrewAI `Agent()` without `llm=` raises `ValueError: OPENAI_API_KEY is required`** — CrewAI defaults to OpenAI if no LLM is specified, even if `ANTHROPIC_API_KEY` is set. Always pass `llm=crew_llm` explicitly to every Agent.
29. **Caddyfile bare hostname → HTTPS redirect loop on `*.localhost`** — bare `{$DIFY_DOMAIN:dify.localhost}` blocks trigger Caddy's auto-TLS and produce `308 Permanent Redirect → https://dify.localhost/`. The cert fails for `.localhost` domains, making all requests unreachable. Fix: prefix every block with `http://`: `http://{$DIFY_DOMAIN:dify.localhost} { ... }`. Verify after restart: `curl -H "Host: dify.localhost" http://localhost:8088` should return 307/302, not 308. See `references/self-hosted-ai-stack-docker-compose.md` Caddyfile section.
25. **Caddyfile `handle` blocks must be multi-line** — `handle /path/* { reverse_proxy upstream:port }` inline syntax causes `Error: Unexpected next token after '{'` and Caddy fails to start. Always expand to multi-line: `handle /path/* {\n    reverse_proxy upstream:port\n}`. Inline form is NOT valid Caddyfile syntax.
26. **Blank page on bare IP ≠ connection refused** — if browser shows a blank white page (not "connection refused"), Caddy IS reachable but returning empty body because the request's Host header (`YOUR_VM_IP`) doesn't match any Caddyfile block. Fix: add a bare-IP fallback block (see reference), OR add `dify.localhost` to your local `/etc/hosts` pointing to the VM IP and access via subdomain URL. Test routing with `curl -v http://localhost:8088` — look for response body vs empty.
27. **GCP firewall rule must target the right network** — creating the rule with "Apply to all" + TCP port is correct. If still blocked, check: (a) rule is Ingress/Allow, (b) same network as the VM, (c) no higher-priority DENY rule. `sudo ss -tlnp | grep 8088` confirms port is listening on VM side.
28. **Dify DB migration required before first use** — `docker compose up -d` starts the containers but does NOT run Alembic migrations. Without `sudo docker compose exec dify-api flask db upgrade`, the `dify_setups` table doesn't exist and the `/install` page spins forever with `500 Internal Server Error`. Run migration first, then verify: `curl -s http://localhost:8088/console/api/setup` should return `{"step": "not_started"}`.
29. **Chrome HSTS forces HTTPS even after you fix the stack** — If Caddy ever redirected you to `https://` before the fix, Chrome stores an HSTS record and will silently upgrade `http://` requests to `https://` on subsequent visits. Symptoms: page spins or fails even though VM-side `curl http://localhost:8088` returns 200. Fix: go to `chrome://net-internals/#hsts`, enter the domain/IP in "Delete domain security policies" → Delete. Or use Firefox, which doesn't have this aggressive HSTS pre-loading behavior. Also clears with Chrome cache wipe (Ctrl+Shift+Delete → "Cached images and files").
30. **Caddyfile site address must be container port, NOT host port** — `http://IP:8088 { ... }` tells Caddy to bind port 8088 INSIDE the container. Docker maps `host:8088 → container:80`, so nothing listens on container:8088. Caddy starts and logs "serving initial configuration" but all requests get connection reset. Always use `:80 { ... }` in Caddyfile when Docker maps `host:XXXX→container:80`. Diagnostic: `sudo docker exec <caddy> ss -tlnp` should show `:80`, not `:8088`.
31. **Baserow returns 404 when proxied by outer Caddy** — Baserow bundles its own internal Caddy. When `BASEROW_PUBLIC_URL=http://IP:8089` is set, Baserow's internal Caddy only responds to `Host: IP:8089`. Outer Caddy sends `Host: baserow` by default → 404. Fix: add `header_up Host "IP:8089"` inside the reverse_proxy block. Test: `curl -H 'Host: IP:8089' http://localhost:8089/` → 302 (correct); `curl http://localhost:8089/` → 404 (broken).
32. **`NEXT_PUBLIC_API_PREFIX` must match browser-accessible URL** — Dify's Next.js frontend bakes the API URL into browser-side JS at container start. If set to `http://dify.localhost:8088/...` but user accesses via bare IP, browser can't resolve `dify.localhost` → infinite spinner. Set it to `http://<ACTUAL_IP>:8088/...` when using bare-IP access, or `http://dify.localhost:8088/...` when using `/etc/hosts` subdomain. After changing, must `rm -sf dify-web` + `create` + `start` (not just `restart`) to pick up the new env vars. See `references/self-hosted-ai-stack-docker-compose.md` Step 1. — creating the rule with "Apply to all" + TCP port is correct. If still blocked, check: (a) the rule is in the `default` network, (b) VM's network tags don't have a higher-priority DENY rule, (c) VM is actually in the `default` network. Verify with `gcloud compute instances describe <name> --zone=<zone>` (needs auth scope).

## References

- See `references/tools-reference.md` for per-tool version, install path, and API key wiring details
- See `references/graphify-invocation-pattern.md` for how to correctly invoke Graphify graph building (CLI vs Claude Code skill)
- See `references/openhands-sdk-api.md` for full OpenHands SDK class reference, correct `LocalConversation` usage pattern, and smoke test
- See `references/self-hosted-ai-stack-docker-compose.md` for the validated Hermes Agent + Dify + Baserow + Qdrant docker-compose stack — service layout, .env keys, Caddyfile pattern, first-time setup steps, and port conflict notes for GCP VMs with existing stacks
