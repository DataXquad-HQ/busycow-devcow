# AI Agent Tools — Installed Versions & Paths (2026-05-15)

## Versions confirmed working on this VM

| Tool | Version | Install path | Binary/entrypoint |
|---|---|---|---|
| Claude Code CLI | 2.1.142 | npm global | `~/.hermes/node/bin/claude` |
| CrewAI | 1.14.4 | `~/.hermes/hermes-agent/venv` (Python 3.11) | `import crewai` |
| CrewAI Tools | bundled | same venv | `from crewai_tools import ...` |
| OpenHands | 1.7.0 | `~/openhands-venv` (Python 3.12) | `~/openhands-venv/bin/python -m uvicorn openhands.server.app:app` |
| GitNexus | 1.6.4 | npm global | `~/.hermes/node/bin/gitnexus` |
| Graphify | 0.8.2 | `~/.hermes/hermes-agent/venv` (Python 3.11) | `graphify` CLI |
| GBrain | 0.34.4.0 | `~/gbrain/` (Bun) | `~/.local/bin/gbrain` wrapper |
| gstack | 1.39.0.0 | `~/.claude/skills/gstack/` | slash commands via Claude Code |
| Bun | 1.3.14 | `~/.bun/bin/bun` | installed for GBrain + gstack |

## API Key Wiring

### ANTHROPIC_API_KEY (108 chars, sk-ant-...)
- Source: `~/.hermes/.env`
- Exported to: `~/.bashrc`, `~/.profile`
- Tools that read it: Claude Code, CrewAI (via LiteLLM), OpenHands (via LiteLLM + `~/.openhands/settings.json`), Graphify (claude backend), GBrain (chat + expansion models)

### OPENAI_API_KEY
- NOT configured — no OpenAI key on this VM
- Impact: GBrain vector search disabled (keyword/BM25 only); Graphify can still use `--backend claude`

## GBrain Configuration Details
```json
// ~/.gbrain/config.json (written via `gbrain config set`)
{
  "anthropic_api_key": "<redacted>",
  "chat_model": "anthropic:claude-sonnet-4-6",
  "expansion_model": "anthropic:claude-haiku-4-5-20251001",
  "engine": "pglite"
}
```
GBrain health: 80/100 (keyword search mode, no vector).
`subagent_provider: Anthropic` confirmed in `gbrain doctor`.

## OpenHands Settings
```json
// ~/.openhands/settings.json
{
  "agent_settings": {
    "llm": {
      "model": "claude-sonnet-4-20250514",
      "api_key": "<redacted>"
    }
  }
}
```

## gstack Skills Available (50+ total)
Key ones: office-hours, plan-ceo-review, review, qa, ship, land-and-deploy, cso, investigate, design-review, browse, autoplan, sync-gbrain, skillify, canary, retro, careful, document-generate, document-release, setup-gbrain, pair-agent, freeze/unfreeze, learn, scrape, make-pdf

Hermes-specific skills generated at: `~/.hermes/skills/gstack-*/SKILL.md`

## Graphify Skill Installations
- `~/.claude/skills/graphify/SKILL.md` (Claude Code)
- `~/.hermes/skills/graphify/SKILL.md` (Hermes)
- `~/.agents/skills/graphify/SKILL.md` (Codex)
- `.opencode/opencode.json` (OpenCode plugin)
- `~/.claude/CLAUDE.md` updated with graphify trigger

## GitNexus MCP Configuration
```json
// in ~/.claude.json mcpServers section:
{
  "gitnexus": {
    "command": "/home/hunter_lin/.hermes/node/bin/gitnexus",
    "args": ["mcp"]
  }
}
```

## Key Pitfalls from This Session
- `bun link` creates no shell binary — need `~/.local/bin/gbrain` wrapper
- `PATH=$PATH:~/.bun/bin ./setup` required for gstack (bun not in default PATH)
- `npm install -g gbrain` = WRONG (npm squatter). Always `git clone garrytan/gbrain`
- `graphifyy` (double-y) on PyPI, `graphify` as CLI command
- OpenHands needs `python3.12 -m venv ~/openhands-venv` NOT `uv pip install` (wrong Python version)
- GBrain: Anthropic has no embedding model — keyword search only without OPENAI_API_KEY
