# BusyCow DevCow 🐄

> AI-native development environment — portable, bootstrappable, replicable.

A self-contained package of Hermes AI agent skills, CrewAI crew templates, and the full AI agent stack configuration. Clone this repo on any Linux VM and run `setup.sh` to get an identical development environment.

---

## The Stack

| Tool | Role |
|------|------|
| **Claude Code CLI** | Primary coder — writes, edits, refactors all code |
| **CrewAI** | Agent team orchestration: sprint dev, review, investigation, PRD |
| **OpenHands** | Execution sandbox — safe environment for running builds and tests |
| **GitNexus** | Graph-powered code intelligence, MCP-native to Claude Code |
| **Graphify** | Multi-modal knowledge graph (code + docs + diagrams) |
| **GBrain** | Persistent cross-session agent memory |
| **gstack** | Quality gates: `/review`, `/cso`, `/qa`, `/ship` |
| **Hermes Agent** | Ops only: deploy stack, trigger ingestion, report progress |

---

## Quick Start

```bash
# 1. Clone
git clone https://github.com/DataXquad-HQ/busycow-devcow
cd busycow-devcow

# 2. Configure secrets
cp .env.example .env
# Edit .env — fill in ANTHROPIC_API_KEY at minimum

# 3. Bootstrap everything
chmod +x setup.sh
bash setup.sh

# 4. Verify
bash verify.sh
```

---

## What's Included

### `skills/`
All Hermes agent skills — loaded into `~/.hermes/skills/` by `setup.sh`.

Includes everything in the `autonomous-ai-agents` and `software-development` categories, which cover:
- Full stack deployment playbooks (CrewAI, OpenHands, GitNexus, Graphify, GBrain, gstack)
- AI-native dev workflow (sprint chains, review patterns, investigation patterns)
- GitHub workflow (auth, PRs, code review, issues)
- And 80+ more skills across all domains

### `crews/`
Runnable CrewAI crew templates — copy, configure constants at the top, run.

| Template | Purpose |
|----------|---------|
| `crews/sprint-dev/crew_sprint_template.py` | 2-agent sprint: Developer + Reviewer |
| `crews/investigation/crew_investigate.py` | 3-agent investigation: Network + App + Analyst |
| `crews/devops-setup/crew_setup.py` | 4-agent DevOps: Architect + Prompt Engineer + Executor + Validator |
| `crews/prd/crew_prd_template.py` | PM + UX + Research crew to produce full PRD |

### `configs/`
Configuration file templates for each tool.

### `docs/`
- `stack-overview.md` — Architecture and tool roles
- `workflow.md` — The AI-native development workflow
- `pitfalls.md` — Known issues, gotchas, and their fixes
- `crew-authoring.md` — How to write effective CrewAI crews for this stack

---

## Prerequisites

- Ubuntu 22.04 (GCP VM or equivalent)
- `ANTHROPIC_API_KEY` — required for all AI tools
- `OPENAI_API_KEY` — optional, enables GBrain vector search
- `GITHUB_TOKEN` — optional, for private repo access

---

## Project Structure

```
busycow-devcow/
├── README.md
├── setup.sh                    # One-command bootstrap
├── verify.sh                   # Post-setup health check
├── .env.example                # Required env vars (no real secrets)
├── skills/                     # All Hermes skills
│   ├── autonomous-ai-agents/
│   ├── software-development/
│   ├── github/
│   └── ...
├── crews/                      # CrewAI templates
│   ├── sprint-dev/
│   ├── investigation/
│   ├── devops-setup/
│   └── prd/
├── configs/                    # Tool config templates
└── docs/                       # Deep-dive documentation
```

---

## License

MIT
