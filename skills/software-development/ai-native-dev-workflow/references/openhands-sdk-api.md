# OpenHands SDK v1.7.0 — Correct API Reference

Installed at: `~/openhands-venv/` (Python 3.12)

## ⚠️ This is the SDK edition, NOT the full OpenHands platform
The package is `openhands-ai` but the installed package is actually the SDK from
`github.com/OpenHands/software-agent-sdk`. AppConfig, AgentConfig, LLMConfig do NOT exist.

## Correct Imports

```python
import sys
sys.path.insert(0, '/home/hunter_lin/openhands-venv/lib/python3.12/site-packages')
# suppress the authlib deprecation banner
import os; os.environ['OPENHANDS_SUPPRESS_BANNER'] = '1'

from openhands.sdk import (
    Agent,
    LLM,
    LocalWorkspace,
    LocalConversation,
    AgentSettings,          # optional wrapper
    OpenHandsAgentSettings, # optional wrapper
)
```

## Correct Usage Pattern

```python
import os, asyncio

os.environ['OPENHANDS_SUPPRESS_BANNER'] = '1'

from openhands.sdk import Agent, LLM, LocalWorkspace, LocalConversation

workspace = LocalWorkspace(working_dir='/path/to/repo')  # ← keyword-only arg

agent = Agent(
    llm=LLM(
        model='claude-haiku-4-5-20251001',   # full model name, no anthropic/ prefix here
        api_key=os.environ['ANTHROPIC_API_KEY']
    )
)

conv = LocalConversation(agent=agent, workspace=workspace)

# ── SEND message first, THEN run ─────────────────────────────────────────────
conv.send_message('Run pytest -v and print the results')
conv.run()   # ← SYNCHRONOUS — do NOT await this
conv.close() # ← also synchronous

# ── OR use callbacks to capture events ───────────────────────────────────────
events = []
conv2 = LocalConversation(agent=agent, workspace=workspace, callbacks=[events.append])
conv2.send_message('task text')
conv2.run()
```

## Key API Facts

| Method | Signature | Notes |
|--------|-----------|-------|
| `LocalWorkspace.__init__` | `(*, working_dir: str\|Path, **kwargs)` | keyword-only `working_dir` |
| `LocalConversation.__init__` | `(agent, workspace, callbacks=None, ...)` | agent is positional |
| `conv.send_message(msg)` | `(str \| Message)` | call BEFORE run() |
| `conv.run()` | `()` | **synchronous**, returns None — do NOT await |
| `conv.close()` | `()` | synchronous |
| `LLM(model, api_key)` | — | model without `anthropic/` prefix works here |

## What Does NOT Exist (common mistakes)
- `AppConfig`, `AgentConfig`, `LLMConfig` — wrong package, these are from the full platform
- `run_controller()` — not in SDK
- `conv.run('task text')` — run() takes no arguments; use send_message() first
- `await conv.run()` — run() is NOT async, this raises `TypeError: NoneType can't be used in await`

## ⚠️ Crew Script Boot Pitfalls (verified 2026-05-17)

### 1. Venv activation path does not exist
**Wrong:** `source ~/.hermes/venv/bin/activate`
**Correct:** Run with plain `python3` — the hermes-agent venv python is on PATH:
```bash
cd ~/projects/my-project && python3 crew_xxx.py
```

### 2. Stale crewai_tools imports
`BaseTool` is NOT exported from `crewai_tools`. Only import what you need:
```python
from crewai_tools import FileReadTool   # ✅
from crewai_tools import FileReadTool, BaseTool  # ❌ ImportError
```

### 3. f-string curly-brace collision in textwrap.dedent task descriptions
URL path params like `{org_id}` inside an f-string task description raise `NameError`.
**Fix:** Escape as `{{org_id}}` inside any `f"""..."""` or `textwrap.dedent(f"""...""")` block:
```python
# ❌  TASK: GET /orgs/{org_id}/members   → NameError: org_id is not defined
# ✅  TASK: GET /orgs/{{org_id}}/members
```
**Alternative:** Use a plain `"""..."""` (non-f-string) and inject variables with `.format()` separately.

### 4. Agents cannot reliably write files to disk
Crew agents asked to "save this to /path/file.md" frequently produce the content but don't write the file.
**Rule:** Always capture crew output in the Python script and write it yourself:
```python
result = crew.kickoff()
with open("/path/to/output.md", "a") as f:
    f.write(str(result))
```
Never instruct the agent to write via Python `open()` calls in its task description — it is unreliable.

### 5. Long plan output hits CrewAI display truncation
A single crew run producing >600 lines of markdown will be truncated in the terminal output box.
**Fix:** Split long deliverables into multiple focused scripts, each covering 1–2 sprints:
```
crew_plan_s10.py     → Sprint 10 only
crew_plan_s1112.py   → Sprints 11–12
crew_plan_s1314.py   → Sprints 13–14 + rollback + matrix
```
Each script appends to the same output file. Hermes runs them sequentially.

### 6. Planning crew must know existing sprint count — ALWAYS inject it
If a project has prior sprints, the crew will restart from "Sprint 1" unless told otherwise.
**Fix:** Always include current sprint history in the crew's CODEBASE_CONTEXT block:
```python
CODEBASE_CONTEXT = """
...
## Sprint History
Sprints 1–9 COMPLETE. Next sprint is Sprint 10.
Do NOT restart sprint numbering from 1.
"""
```
Pull current sprint number from GBrain or Lark Base before writing the crew script.

### 7. Replacement order matters when renumbering sprint IDs in documents
Replacing "Sprint 2" → "Sprint 10" BEFORE replacing "Sprint 1" → "Sprint 10" turns
"Sprint 20" into "Sprint 100", "Sprint 21" into "Sprint 101", etc.
**Fix:** Always replace longer/higher sprint numbers first (descending order), then lower:
```python
replacements = [
    ("Sprint 6", "Sprint 15"),  # highest first
    ("Sprint 5", "Sprint 14"),
    ("Sprint 4", "Sprint 13"),
    ("Sprint 3", "Sprint 12"),
    ("Sprint 2", "Sprint 11"),
    ("Sprint 1", "Sprint 10"),  # lowest last
]
```
Use `re.sub(r'Sprint 6\b', 'Sprint 15', content)` with word-boundary `\b` to avoid partial matches.

## Sprint Execution Contract (Kevin's workflow)
See `references/sprint-execution-contract.md` for:
- "go ahead on sprint N" → launch immediately, no questions
- Out-of-order sprints: check deps silently, never refuse
- Claude Code CLI for dev (not CrewAI dev agents), CrewAI only for QA+Reviewer
- Docker/DB ops cheatsheet for this VM

---

## ⚠️ GX-GeoShare VM — Docker & DB Ops Pitfalls

### 8. `sudo` required for docker commands on this VM
`docker compose ps` → `permission denied while trying to connect to docker API`
**Fix:** Always prefix with `sudo`:
```bash
sudo docker compose -f ~/projects/gx-geoshare/docker-compose.yml exec -T gx-api alembic upgrade head
sudo docker compose -f ~/projects/gx-geoshare/docker-compose.yml ps
```

### 9. Postgres user is `gxadmin`, NOT `gx`
Running `docker exec gx-postgres psql -U gx -d gx` fails with `FATAL: role "gx" does not exist`.
**Fix:**
```bash
sudo docker exec gx-postgres psql -U gxadmin -d gx -c "\d users"
```
Check `.env` with `grep POSTGRES_USER ~/projects/gx-geoshare/.env` to confirm.

### 11. Developer agent cannot implement 7+ tasks in one CrewAI task description
Even at `max_iter=40` with `claude-haiku-4-5-20251001`, a single CrewAI Developer agent
asked to create 7+ files in one shot hits max_iter and triggers the prefill crash.
**Correct pattern** (verified Sprint 11): Claude Code CLI for coding, CrewAI only for review.
See `templates/sprint-crew-pattern.py` for the complete working template.

### 12. `set -e` in QA bash script aborts on first check failure
If the QA script starts with `set -e`, it exits on the first `grep` that returns
non-zero (a missing file/function). All subsequent checks are skipped, giving a
misleading single-failure report.
**Fix:** Remove `set -e` from QA scripts. Use `set -uo pipefail` (catches unbound vars
and pipe failures without aborting on grep miss). Use the `check()` function pattern
that accumulates PASS/FAIL counts without exiting early.

### 14. QA script grep logic — three false-negative patterns (verified Sprint 14)
**Pattern A — inverted line-count:** `grep -v 'bad' file | wc -l` checking for `"1"` is always
the full file length minus matches. For "no bad string" checks use:
```bash
check "no X" "grep -cE 'bad_pattern' file || echo 0" "0"
```

**Pattern B — count vs presence:** `grep -c 'foo' file` checking for `"1"` fails when string
appears multiple times (returns "4", "6", etc.). Use grep without `-c` to check presence:
```bash
check "foo exists" "grep 'foo' file" "foo"
```

**Pattern C — alias import mismatch:** `grep 'authClient.logout'` fails when the symbol was
imported with an alias: `import {{ logout as authLogout }} from authClient`. Always OR the alias:
```bash
check "logout called" "grep -E 'authLogout|authClient.logout|authClient.*logout' file" "ogout"
```

### 15. Claude Code max-turns for multi-task sprints — split strategy
`--max-turns 35-40` is insufficient for 6+ mixed tasks (especially frontend rewrites).
When `Error: Reached max turns` fires, **check the output files immediately** before assuming
failure — in Sprint 14, all 6 files were written correctly; only final verification calls were cut.

**Sizing guide:**
- ≤4 backend tasks (pure Python, 1-2 new files): `--max-turns 30`
- 5-7 mixed tasks: split into two Claude Code passes (group 1: models+config, group 2: routers+main)
- Frontend rewrites (store + interceptor + pages): split by concern — never all in one pass
- After any max-turns hit: run the QA script first; retry with fix-pass only if QA actually fails

### 13. `email-validator` missing when using Pydantic `EmailStr`
Pydantic's `EmailStr` type requires the `email-validator` package separately.
Using `EmailStr` in a Pydantic model without it raises `ImportError` at class definition time.
**Fix:** Add `email-validator==2.2.0` to `requirements.txt` whenever `EmailStr` is used.

### 10. We ARE on the GCP VM — no SSH needed
`hostname` returns `dataxquad-dev`. Hermes runs directly on `YOUR_VM_IP`.
Do NOT attempt `gcloud compute ssh` or `ssh hunter_lin@YOUR_VM_IP` — that's looping back to self.
Just run commands directly in `terminal()`.

### 16. When Claude Code hits max-turns, run QA before retrying
`Error: Reached max turns (35)` fires during tail-end verification steps **after** all files are
written. Sprint 14 hit this at turn 35 but all 6 files were complete and correct.
**Rule:** Always run the QA script immediately after a max-turns hit. Only open a fix-pass if
QA actually reports failures. Saves an entire `claude -p` invocation (~$0.50–$2).

### 18. CrewAI `llm=` MUST use `anthropic/` prefix — bare model name raises `OPENAI_API_KEY is required`
Setting `llm="claude-sonnet-4-6"` on a CrewAI Agent raises:
```
ValueError: OPENAI_API_KEY is required
```
CrewAI tries to route bare model names through OpenAI by default.
**Fix:** Always prefix with `anthropic/`:
```python
# ❌ Wrong — triggers OPENAI_API_KEY error
Agent(llm="claude-sonnet-4-6", ...)
Agent(llm="claude-haiku-4-5-20251001", ...)

# ✅ Correct
Agent(llm="anthropic/claude-sonnet-4-6", ...)
Agent(llm="anthropic/claude-haiku-4-5-20251001", ...)
```
This applies to ALL CrewAI agents: QA, Reviewer, Developer, PM, Architect.
Verify the crew script has the prefix BEFORE running — a single missing prefix wastes the entire run.

### 19. SlowAPI `@limiter.limit` + `from __future__ import annotations` = ForwardRef crash

The combination of SlowAPI's `@limiter.limit` decorator and `from __future__ import annotations`
at the top of a FastAPI router file causes **two compounding failures**:

**Failure A — 422 body-as-query:** SlowAPI wraps the handler, causing FastAPI to treat Pydantic
body params as query params: `"loc": ["query", "body"], "msg": "Field required"`.

**Failure B — 500 ForwardRef crash:** With `from __future__ import annotations`, ALL type
annotations are lazily stringified into `ForwardRef`. When `= Body()` is added as a workaround,
Pydantic tries to resolve `TypeAdapter[Annotated[ForwardRef('MyModel'), Body(...)]]` and crashes:
```
pydantic.errors.PydanticUserError: `TypeAdapter[...]` is not fully defined; you should define
`...` and all referenced types, then call `.rebuild()` on the instance.
```

**Root cause:** `from __future__ import annotations` + SlowAPI wrapper + FastAPI body inference
are fundamentally incompatible in the same router file.

**Correct fix — remove `from __future__ import annotations` from the router file:**
```python
# ❌ REMOVE this line from any router that uses @limiter.limit with Pydantic body models
from __future__ import annotations

# ✅ Without it, plain type hints work fine with SlowAPI:
@router.post("/endpoint")
@limiter.limit("5/minute")
async def my_endpoint(request: Request, body: MyRequestModel, db = Depends(get_db)):
    ...
```

If you still need `Body()` for disambiguation in other endpoints, use `= Body()` default syntax
(not `Annotated`) — it survives without `from __future__ import annotations`:
```python
async def my_endpoint(request: Request, body: MyRequestModel = Body(), db = Depends(get_db)):
    ...
```

**Diagnosis path:**
1. `422` with `loc: ["query", "body"]` → SlowAPI + body inference conflict
2. `500` with `ForwardRef` in traceback → `from __future__ import annotations` is present
3. Fix: remove `from __future__ import annotations` from the router file

Apply this check to **every** `@limiter.limit`-decorated endpoint that takes a Pydantic body.
The `request: Request` parameter (required by SlowAPI) must still come first.

---

### 20. Caddy Caddyfile — add all API route prefixes, not just `/api/*`

When FastAPI mounts routers with non-`/api` prefixes (e.g. `/auth/*`, `/users/*`, `/orgs/*`,
`/health`), Caddy's catch-all `handle` for the React frontend intercepts them and returns HTML
instead of forwarding to the API container. This produces `422` errors that look like
FastAPI validation failures but are actually Caddy routing misses.

**Symptom:** `POST /auth/password-reset-request` returns HTML (the React SPA) instead of JSON.
Debug by testing the API container directly: `docker compose exec gx-api curl -s http://localhost:8000/auth/...`

**Fix:** Explicitly add `handle /auth/* { reverse_proxy gx-api:8000 }` blocks for every
non-`/api` prefix the FastAPI app exposes:

```caddyfile
:80 {
    handle /api/* {
        reverse_proxy gx-api:8000
    }

    # ← Add all FastAPI router prefixes explicitly
    handle /auth/* {
        reverse_proxy gx-api:8000
    }
    handle /users/* {
        reverse_proxy gx-api:8000
    }
    handle /orgs/* {
        reverse_proxy gx-api:8000
    }
    handle /health {
        reverse_proxy gx-api:8000
    }

    # Catch-all: React SPA (must be last)
    handle {
        reverse_proxy frontend:3000
    }
}
```

**Hot reload without rebuild** (Caddyfile is volume-mounted):
```bash
sudo docker compose exec caddy caddy reload --config /etc/caddy/Caddyfile
```

No container restart or image rebuild needed — the reload is instant.

---

### 21. SQLAlchemy multiple FK paths to same table — `Could not determine join condition`

When a model has **two FK columns pointing to the same parent table**, SQLAlchemy raises at startup:
```
sqlalchemy.exc.InvalidRequestError: One or more mappers failed to initialize ...
Could not determine join condition between parent/child tables on relationship X.user
— there are multiple foreign key paths linking the tables. Specify the 'foreign_keys' argument.
```

**Trigger:** Adding a second FK column (e.g. `local_user_id UUID FK → users.id`) to a table that
already has a FK to the same parent (`user_id UUID FK → users.id`). Any `relationship()` on either
side that doesn't specify which FK to use will crash all mapper initialization.

**Fix:** Add `foreign_keys=` to **both sides** of the relationship — the parent's backref and the
child's relationship:

```python
# In User model — must disambiguate which FK the relationship follows
organisation_memberships: Mapped[List["OrganisationMember"]] = relationship(
    "OrganisationMember",
    back_populates="user",
    cascade="all, delete-orphan",
    foreign_keys="[OrganisationMember.user_id]",   # ← specify the primary FK
)

# In OrganisationMember model — keep existing foreign_keys on both relationships
user: Mapped["User"] = relationship(
    "User",
    back_populates="organisation_memberships",
    foreign_keys=[user_id],          # ← primary FK
)
local_user: Mapped[Optional["User"]] = relationship(
    "User",
    foreign_keys=[local_user_id],    # ← secondary FK
)
```

**Rule:** Whenever you add a migration that creates a second FK from table A to table B,
immediately check all `relationship()` declarations on both models and add `foreign_keys=`.
The crash only surfaces at app startup (first mapper access), not at migration time.

---

### 22. Claude Code CLI headless mode (`-p`) requires `--dangerously-skip-permissions`

Running `claude -p "..."` without `--dangerously-skip-permissions` blocks on **every file write**
with "Claude requested permissions to write... but you haven't granted it yet." In a non-interactive
background process, these prompts are never answered and Claude produces zero file output.

**Symptom:** Claude Code reports it cannot write, holds on each Edit/Write attempt, and exits after
asking the user to grant permissions — even though no UI is available to approve them.

**Always use:**
```bash
claude -p "$(cat prompt.md)" --max-turns 40 --dangerously-skip-permissions
```

**With env sourcing (GX-GeoShare VM pattern):**
```bash
cd ~/projects/gx-geoshare && set -a && source ~/.hermes/.env && set +a && \
  claude -p "$(cat scripts/sprint_prompt.md)" \
    --max-turns 40 \
    --dangerously-skip-permissions \
    2>&1
```

This flag is safe for trusted project directories on the VM — it bypasses the interactive
permission prompts that are meaningless in a `-p` pipeline context.

---

### 17. Independent auth sprint pattern reference
Full sprint-by-sprint pattern for replacing external auth (DroneDB, Auth0, etc.) with local
HS256 JWT in FastAPI + React — DB schema, feature flag, data migration, frontend cut-over,
sprint ordering. See `references/independent-auth-sprint-pattern.md`.

```python
import os
os.environ['OPENHANDS_SUPPRESS_BANNER'] = '1'
with open('/home/hunter_lin/.hermes/.env') as f:
    for line in f:
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            k, v = line.split('=', 1); os.environ.setdefault(k, v)

from openhands.sdk import Agent, LLM, LocalWorkspace, LocalConversation

workspace = LocalWorkspace(working_dir='/tmp/oh-test')
agent = Agent(llm=LLM(model='claude-haiku-4-5-20251001', api_key=os.environ['ANTHROPIC_API_KEY']))
conv = LocalConversation(agent=agent, workspace=workspace)
conv.send_message('Reply SMOKE_OK only')
conv.run()
conv.close()
# Expected: agent prints "SMOKE_OK" to stdout (~$0.006 cost)
```
