# Stack Overview

The BusyCow DevCow stack is a fully AI-native development environment. There are no human developers writing code — every implementation, review, and deployment is orchestrated through AI agents.

---

## Tool Roles

| Tool | Role | Language |
|------|------|----------|
| **Hermes Agent** | Ops only: deploy stack, trigger runs, report. Never writes code. | Python |
| **Claude Code CLI** | Primary coder — writes, edits, refactors all production code | Node.js |
| **CrewAI** | Multi-agent orchestration: sprint dev, review, investigation, PRD | Python |
| **OpenHands** | Execution sandbox — safe environment for builds and tests | Python 3.12 |
| **GitNexus** | Graph-powered code intelligence, MCP-native to Claude Code | Node.js |
| **Graphify** | Multi-modal knowledge graph (code + docs + diagrams) | Python |
| **GBrain** | Persistent cross-session agent memory (hybrid RAG) | Bun/TypeScript |
| **gstack** | Quality gates: `/review`, `/cso`, `/qa`, `/ship`, `/autoplan` | Bun/TypeScript |

---

## Install Paths

| Tool | Install Path | Binary/Entry |
|------|-------------|--------------|
| Claude Code | npm -g | `~/.hermes/node/bin/claude` |
| GitNexus | npm -g | `gitnexus` |
| CrewAI | `~/.hermes/hermes-agent/venv` | Python venv |
| Graphify | `~/.hermes/hermes-agent/venv` | `graphify` CLI |
| OpenHands | `~/openhands-venv` | Python 3.12 venv |
| GBrain | `~/gbrain` (git) | `~/.local/bin/gbrain` |
| gstack | `~/.claude/skills/gstack` | slash commands |

---

## API Keys

| Tool | Required Key | Notes |
|------|-------------|-------|
| Claude Code | `ANTHROPIC_API_KEY` | Reads from env |
| CrewAI | `ANTHROPIC_API_KEY` | Native AnthropicCompletion, NOT LiteLLM |
| OpenHands | `ANTHROPIC_API_KEY` | Written to `~/.openhands/settings.json` |
| GitNexus | None | Local ONNX embeddings, zero API cost |
| Graphify | `ANTHROPIC_API_KEY` | AST step free; key only for semantic extraction |
| GBrain (chat) | `ANTHROPIC_API_KEY` | |
| GBrain (vectors) | `OPENAI_API_KEY` | Anthropic has no embedding API; keyword search works without |
| gstack | None | Routes through Claude Code |

---

## Model Names (verified 2026-05-22)

CrewAI 1.14.4 uses native AnthropicCompletion (not LiteLLM). Model names must be `anthropic/<exact-id>`:

```python
from crewai import LLM
LLM(model="anthropic/claude-sonnet-4-5-20250929", api_key=os.environ["ANTHROPIC_API_KEY"])
LLM(model="anthropic/claude-haiku-4-5-20251001", api_key=os.environ["ANTHROPIC_API_KEY"])
LLM(model="anthropic/claude-opus-4-20250514",    api_key=os.environ["ANTHROPIC_API_KEY"])
LLM(model="anthropic/claude-sonnet-4-6",         api_key=os.environ["ANTHROPIC_API_KEY"])
```

Pre-flight check — always verify before writing a new crew:
```python
import anthropic, os
for m in anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"]).models.list().data:
    print(m.id)
```

---

## CrewAI Crew Patterns

### 2-Agent Sprint (most common)
```
Developer Agent → Reviewer Agent
```
- Dev: fires 2-3 Claude Code calls, max_iter=8
- Reviewer: smoke test + build log read, max_iter=5
- Total runtime: ~10-15 min per sprint

### 3-Agent Investigation
```
Network Investigator → App Config Investigator → Root Cause Analyst
```
- Evidence pre-collected OUTSIDE the crew by Hermes
- Agents read evidence string, never run shell commands
- Output: structured report with fix options only (never implementations)

### 4-Agent DevOps Setup
```
Architect → Prompt Engineer → Executor → Validator
```
- Architect reads project files, writes deployment plan
- Prompt Engineer translates plan to Claude Code prompt
- Executor fires Claude Code subprocess
- Validator runs health checks

### 3-Agent PRD
```
Research Analyst → Product Manager → UX Designer
```
- Sequential context passing via output_file + context=[prev_task]
- Opus for PM (strategic depth), Sonnet for others

---

## Phase 0 — New Project Ingestion

Before any development on a new codebase, run Phase 0:

```bash
cd /path/to/repo

# 1. GitNexus — builds code intelligence graph
gitnexus analyze .

# 2. Graphify — builds multi-modal knowledge graph
set -a; source ~/.hermes/.env; set +a
python3 -c "
import sys, os
sys.argv = ['graphify', 'extract', '.', '--backend', 'claude']
from graphify.__main__ import main
main()
"

# 3. GBrain — import graph report into persistent memory
gbrain import graphify-out/GRAPH_REPORT.md
```

After this, GRAPH_REPORT.md and graph.json are available for all agents.
