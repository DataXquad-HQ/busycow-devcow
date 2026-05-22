---
name: ai-stack-github-packager
description: Use when packaging Hermes skills, CrewAI crew templates, and the full AI agent stack (OpenHands, GitNexus, Graphify, GBrain, gstack) into a portable GitHub repo that another agent can clone and bootstrap from scratch.
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [github, skills, crewai, openhands, gitnexus, graphify, bootstrap, packaging, portability]
    related_skills: [ai-agent-framework-deployment, ai-native-dev-workflow, github-repo-management, github-pr-workflow]
---

# AI Stack GitHub Packager

Package all Hermes skills, CrewAI crew templates, and AI agent stack configurations into a portable GitHub repo. The output repo is self-contained: any new agent can clone it, run `setup.sh`, and have a working replicated environment.

---

## When to Use

- User wants to publish their AI agent setup to GitHub for reuse
- User wants another agent on a different VM to have the same stack
- User asks to "export skills" or "push my stack to GitHub"
- User provides a target GitHub repo URL/name

## Don't Use For

- Publishing a single skill in isolation → use `skill_manage` + `github-pr-workflow`
- General GitHub operations → use `github-repo-management`

---

## Target Repo Structure

```
<repo>/
├── README.md                         # Overview + quick-start
├── setup.sh                          # One-command bootstrap (installs everything)
├── .env.example                      # Required env vars (no secrets, keys = YOUR_KEY_HERE)
├── skills/                           # All exported Hermes skills
│   ├── autonomous-ai-agents/
│   │   ├── ai-agent-framework-deployment/SKILL.md
│   │   ├── ai-native-dev-workflow/SKILL.md
│   │   └── ...
│   └── software-development/
│       └── ...
├── crews/                            # CrewAI crew templates (runnable scripts)
│   ├── investigation/
│   │   └── crew_investigate.py
│   ├── devops-setup/
│   │   └── crew_setup.py
│   ├── excel-financial/
│   │   └── crew_excel.py
│   └── prd/
│       └── crew_prd.py
├── configs/                          # Tool configuration templates
│   ├── openhands-settings.json.template
│   ├── gbrain-config.json.template
│   └── caddyfile.template
└── docs/
    ├── stack-overview.md             # What each tool does, why it's in the stack
    ├── workflow.md                   # Full AI-native dev workflow
    └── pitfalls.md                   # Known issues and fixes
```

---

## Step-by-Step Execution

### Step 1 — Inventory existing skills

```python
from hermes_tools import terminal
# List all skill directories
r = terminal("find ~/.hermes/skills -name 'SKILL.md' | sort")
# Also list all crew scripts in ~/projects
r2 = terminal("find ~/projects -name 'crew_*.py' | sort")
```

### Step 2 — Clone / init the target GitHub repo

```bash
# If repo already exists:
git clone https://github.com/USERNAME/REPO_NAME ~/projects/ai-stack-export
cd ~/projects/ai-stack-export

# If starting fresh (repo must already exist on GitHub):
mkdir -p ~/projects/ai-stack-export
cd ~/projects/ai-stack-export
git init
git remote add origin https://github.com/USERNAME/REPO_NAME.git
```

### Step 3 — Copy skills

```bash
cd ~/projects/ai-stack-export
mkdir -p skills

# Copy entire skills tree
cp -r ~/.hermes/skills/* skills/

# Scrub any secret values from skill files (replace real keys with placeholders)
grep -r "ANTHROPIC_API_KEY\s*=\s*sk-" skills/ | while read f; do
  sed -i 's/ANTHROPIC_API_KEY=sk-[^ ]*/ANTHROPIC_API_KEY=YOUR_ANTHROPIC_API_KEY/g' "$f"
done
```

### Step 4 — Extract and copy crew templates

Look for existing crew scripts in `~/projects/`:

```python
from hermes_tools import terminal
r = terminal("find ~/projects -name 'crew_*.py' -not -path '*/.git/*' | sort")
# Copy each one into crews/<category>/ based on its name
```

Naming convention for `crews/` subdirectory:
- `crew_investigate*.py` → `crews/investigation/`
- `crew_setup*.py` or `crew_deploy*.py` → `crews/devops-setup/`
- `crew_excel*.py` or `crew_financial*.py` → `crews/excel-financial/`
- `crew_prd*.py` → `crews/prd/`
- Others → `crews/misc/`

**Before copying:** sanitize hardcoded paths:
```python
import re
content = open("crew_xxx.py").read()
# Replace hardcoded home paths with env-var equivalents
content = re.sub(r'/home/\w+/projects/', '~/projects/', content)
content = re.sub(r'/home/\w+/\.hermes/', '~/.hermes/', content)
open("crews/.../crew_xxx.py", "w").write(content)
```

### Step 5 — Generate setup.sh

The setup script must:
1. Install Python 3.11 + 3.12, Node 22, uv, Bun
2. Install all tools in the correct order
3. Configure API keys from `.env`
4. Install skills into `~/.hermes/skills/`
5. Verify each tool

Template structure:

```bash
#!/bin/bash
set -e

# ── 0. Source .env ──────────────────────────────────────────
set -a; source .env; set +a

# ── 1. System deps ──────────────────────────────────────────
sudo apt-get update -q
sudo apt-get install -y python3.11 python3.11-venv python3.12 python3.12-venv \
  python3.12-dev nodejs npm unzip curl git

# ── 2. uv ───────────────────────────────────────────────────
pip3 install uv 2>/dev/null || true

# ── 3. CrewAI + Graphify (Python 3.11) ──────────────────────
python3.11 -m venv ~/hermes-venv
~/hermes-venv/bin/pip install --upgrade pip
~/hermes-venv/bin/pip install crewai crewai-tools graphifyy

# ── 4. OpenHands (Python 3.12) ──────────────────────────────
python3.12 -m venv ~/openhands-venv
~/openhands-venv/bin/pip install --upgrade pip
~/openhands-venv/bin/pip install openhands-ai

# ── 5. Claude Code + GitNexus (npm) ─────────────────────────
npm install -g @anthropic-ai/claude-code gitnexus
gitnexus setup

# ── 6. Bun + GBrain + gstack ────────────────────────────────
curl -fsSL https://bun.sh/install | bash
export PATH=$PATH:~/.bun/bin
git clone https://github.com/garrytan/gbrain ~/gbrain
cd ~/gbrain && bun install && bun link
cat > ~/.local/bin/gbrain << 'GBRAIN'
#!/bin/bash
exec ~/.bun/bin/bun run --cwd ~/gbrain src/cli.ts "$@"
GBRAIN
chmod +x ~/.local/bin/gbrain
printf "1\n\n\n" | gbrain init --engine pglite
gbrain config set anthropic_api_key "$ANTHROPIC_API_KEY"
gbrain config set chat_model "anthropic:claude-sonnet-4-6"

git clone --single-branch --depth 1 https://github.com/garrytan/gstack.git ~/.claude/skills/gstack
cd ~/.claude/skills/gstack && PATH=$PATH:~/.bun/bin ./setup

# ── 7. Graphify + Install skills ────────────────────────────
graphify install --platform hermes
graphify install --platform claude

# ── 8. Install Hermes skills from this repo ─────────────────
mkdir -p ~/.hermes/skills
cp -r skills/* ~/.hermes/skills/

echo "✅ Setup complete. All tools installed."
```

### Step 6 — Generate .env.example

```bash
cat > .env.example << 'EOF'
# Required
ANTHROPIC_API_KEY=YOUR_ANTHROPIC_API_KEY

# Optional (enables GBrain vector search)
OPENAI_API_KEY=YOUR_OPENAI_API_KEY

# Optional (GitHub access for private repos)
GITHUB_TOKEN=YOUR_GITHUB_CLASSIC_PAT_WITH_REPO_SCOPE
EOF
```

### Step 7 — Generate README.md

README must include:
- Stack overview table (Tool → Role)
- Quick start: `git clone → cp .env.example .env → fill keys → bash setup.sh`
- What each `crews/` template does
- Link to `docs/` for deeper reading

### Step 8 — Commit and push

```bash
cd ~/projects/ai-stack-export
git add -A
git commit -m "chore: export Hermes AI agent stack v1

Includes:
- $(find skills -name 'SKILL.md' | wc -l) skills across $(ls skills | wc -l) categories
- $(find crews -name '*.py' | wc -l) CrewAI crew templates
- Full setup.sh bootstrap script
- .env.example with required keys"

git push -u origin main
```

---

## Sanitization Rules (Before Committing)

| Pattern | Replace With |
|---------|-------------|
| `sk-ant-...` (Anthropic key) | `YOUR_ANTHROPIC_API_KEY` |
| `sk-proj-...` (OpenAI key) | `YOUR_OPENAI_API_KEY` |
| `ghp_...` or `github_pat_...` | `YOUR_GITHUB_TOKEN` |
| `/home/hunter_lin/` | `~/` (use tilde) |
| Hardcoded IP `YOUR_VM_IP` | `YOUR_VM_IP` |
| Project-specific DB passwords | `YOUR_DB_PASSWORD` |

Run before commit:
```bash
# Scan for potential secrets
grep -r "sk-ant\|sk-proj\|ghp_\|github_pat_\|34\.57\.89\.158" . \
  --include="*.py" --include="*.md" --include="*.sh" --include="*.json" \
  --exclude-dir=.git
```

---

## Verification After Push

```bash
# From a clean temp directory, verify the repo is self-contained
cd /tmp
git clone https://github.com/USERNAME/REPO_NAME verify-test
ls verify-test/
# Expected: README.md  setup.sh  .env.example  skills/  crews/  configs/  docs/
ls verify-test/skills/
ls verify-test/crews/
cat verify-test/setup.sh | head -20
```

---

## Common Pitfalls

1. **Committing real API keys** — always run the sanitization grep before `git add`. GitHub secret scanning will flag it, and the key must be rotated.

2. **Hardcoded `/home/hunter_lin/` paths in crew scripts** — breaks on any other machine. Replace with `os.path.expanduser("~/")` or `Path.home()` in Python.

3. **crew scripts reference project-specific paths** — e.g. `~/projects/gx-geoshare/`. Strip these; replace with configurable constants at the top of the file.

4. **GBrain and gstack repos may update** — their install procedures can change. Pin versions or add a `# last verified: YYYY-MM-DD` comment in setup.sh.

5. **`bun` path not in subshell PATH** — setup.sh must explicitly add `export PATH=$PATH:~/.bun/bin` before calling bun/gstack setup.

6. **Skills with user-local references** — some skills reference `~/.hermes/skills/` linked files. When copying, also copy the `references/`, `templates/`, `scripts/` subdirs alongside SKILL.md.

7. **`gitnexus setup` is idempotent but may fail on bare VM** — needs Node 22. Ensure npm step runs before gitnexus.

8. **OpenHands Docker vs SDK confusion** — setup.sh installs SDK edition (`openhands-ai` pip). If the target use case needs the full web UI (Docker), add a separate `setup-openhands-docker.sh` that handles ghcr.io images, port 3100, and bind mount permissions.

---

## Verification Checklist

- [ ] No real secrets in any committed file (`grep -r "sk-ant\|ghp_" . --exclude-dir=.git`)
- [ ] `setup.sh` is executable and starts with `#!/bin/bash`
- [ ] `.env.example` exists with all required vars as placeholders
- [ ] `skills/` contains at least the core skills: `ai-agent-framework-deployment`, `ai-native-dev-workflow`
- [ ] `crews/` contains at least one runnable template
- [ ] `README.md` has quick-start instructions
- [ ] Repo is public (or target agent has access)
- [ ] Verified: fresh `git clone` + `ls` shows expected structure
