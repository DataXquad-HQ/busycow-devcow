# Sprint Crew Execution Patterns
_Accumulated from GX-GeoShare auth independence sprints (2026-05-17)_

## Correct Tool Split: Claude Code vs CrewAI

| Task type | Tool | Why |
|-----------|------|-----|
| Multi-file coding (3+ files) | Claude Code CLI `-p` | CrewAI dev agents hit `max_iter` on file read+write+verify loops |
| Analysis / architecture planning | CrewAI Architect agent | Good at reasoning, low tool use |
| Sprint planning | CrewAI PM agent | Text output, no tool calls needed |
| QA verification | Bash script run by QA agent | 1 tool call, no `max_iter` risk |
| Code review | CrewAI Reviewer (max_iter=8) | Read-only, bounded tool use |

## Claude Code Max-Turns Budget

Allocate ~8 turns per coding task:
- 1-2 tasks → `--max-turns 15`
- 3 tasks → `--max-turns 25`
- 4-5 tasks → `--max-turns 35`
- 5+ tasks → **split into two `-p` passes** using `--continue` to resume

Never stuff more than 3-4 tasks into a single `-p` call — hits the limit and exits mid-sprint.

## QA Script Pattern (Shell)

Write `scripts/qa_sprintN.sh` **before** the crew runs. Give QA agent exactly:
1. `bash scripts/qa_sprintN.sh`
2. Report output

```bash
#!/usr/bin/env bash
# DO NOT use set -e — it stops at first failure and hides subsequent ones
set -uo pipefail
PASS=0; FAIL=0

check() {
  local label="$1"; local cmd="$2"; local expect="$3"
  out=$(eval "$cmd" 2>&1)
  if echo "$out" | grep -qF "$expect"; then
    echo "PASS: $label"; ((PASS++)) || true
  else
    echo "FAIL: $label — got: $(echo "$out" | head -3)"; ((FAIL++)) || true
  fi
}

# checks...
check "file exists" "ls path/to/file.py" "file.py"
check "function defined" "grep 'def my_func' path/to/file.py" "my_func"

echo ""
echo "Results: $PASS passed, $FAIL failed"
[ $FAIL -eq 0 ] && echo "QA_STATUS=PASS" || echo "QA_STATUS=FAIL"
```

Key rules:
- **No `set -e`** — use `set -uo pipefail` instead
- Counter increments must use `|| true` guard
- Always end with `QA_STATUS=PASS` or `QA_STATUS=FAIL` for grep detection
- Use broad OR patterns in grep: `grep -E 'require_role|require_org_role|_role_rank'` — implementation names often differ from spec names

## CrewAI Agent Settings for Sprint Crew

```python
# Developer: use haiku (prefill-compatible) with high max_iter
developer = Agent(llm="anthropic/claude-haiku-4-5-20251001", max_iter=40, tools=[bash])

# QA: sonnet is fine, low max_iter since it runs a script
qa = Agent(llm="anthropic/claude-sonnet-4-6", max_iter=5, tools=[bash])

# Reviewer: sonnet, bounded max_iter, read-only
reviewer = Agent(llm="anthropic/claude-sonnet-4-6", max_iter=8, tools=[bash])
```

⚠️ `claude-sonnet-4-6` does NOT support assistant prefill. If a dev agent hits `max_iter`, CrewAI triggers prefill fallback → `BadRequestError: 400`. Fix: use `claude-haiku-4-5-20251001` for developer agents (prefill-compatible) + raise `max_iter`.

## Sprint Numbering in Planning Crews

Always inject the current sprint count into the planning crew context:
```python
CONTEXT = """
...
## Sprint History
Sprints 1–9 COMPLETE. Next sprint is Sprint 10.
Do NOT restart sprint numbering from 1.
"""
```

If renumbering a document (e.g., 1-6 → 10-15), replace in **descending** order to avoid partial matches:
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
Use `re.sub(r'Sprint 6\b', 'Sprint 15', content)` with `\b` word boundary to avoid partial matches on multi-digit numbers.

## f-string Curly Brace Collision in Task Descriptions

URL path params like `{org_id}` inside an f-string `textwrap.dedent(f"""...""")` raise `NameError`.

Fix: escape as `{{org_id}}`:
```python
# ❌  TASK: GET /orgs/{org_id}/members   → NameError
# ✅  TASK: GET /orgs/{{org_id}}/members
```

Or use a plain string with `.format()` separately.

## Hermes Writes Files, Agents Don't

Crew agents asked to "save to /path/file.md" frequently produce the content in their reasoning but don't write the file.

**Rule:** Always capture crew output in Python and write it yourself:
```python
result = crew.kickoff()
with open("/path/to/output.md", "a") as f:
    f.write(str(result))
```

Never instruct an agent to call `open()` in its task description — unreliable.

## GX-GeoShare VM Ops Reminders

- `sudo` required for all docker commands
- Postgres user: `gxadmin` (not `gx`)
- We ARE on the GCP VM (`hostname` = `dataxquad-dev`) — no SSH needed
- Run crew scripts: `cd ~/projects/gx-geoshare && python3 crew_sprintN.py`
- Apply migrations: `sudo docker compose -f ~/projects/gx-geoshare/docker-compose.yml exec -T gx-api alembic upgrade head`
- Restart container: `sudo docker compose restart gx-api`
- Verify health: `sudo docker inspect gx-api --format='{{.State.Health.Status}}'`
