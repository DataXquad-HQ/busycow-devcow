# Sprint Execution Contract — Kevin / GX-GeoShare

## How Kevin issues sprint commands
- **"go ahead on sprint N"** = launch crew immediately. No clarifying questions.
- He may skip sprints out of order (e.g. ran 10→11→13→12). Check plan dependencies silently and note any gaps in the status report. Never refuse.
- Sprint numbering always continues from the last completed sprint. Inject the current sprint count into every crew's context block so crews never restart numbering from Sprint 1.

## Hermes infrastructure role
Handle all ops details (venv path confusion, docker sudo, missing packages, container restarts) without escalating. Kevin expects silent infrastructure competence.

## Sprint workflow pattern (proven over Sprints 10–13)
1. **Read the plan** — `sed -n '/^## Sprint N/,/^## Sprint N+1/p' AUTH_INDEPENDENCE_PLAN.md`
2. **Check current DB/code state** — alembic head, existing files, docker ps
3. **Write QA script upfront** (`scripts/qa_sprintN.sh`) before crew runs — QA agent just runs it (1 bash call, no iteration waste)
4. **Claude Code CLI** for implementation (`-p`, `--max-turns 40`, `--dangerously-skip-permissions`, `--allowedTools Read,Write,Edit,Bash`) — handles multi-file coding without max_iter crashes. `--dangerously-skip-permissions` is MANDATORY for any sprint task that writes files; without it, headless `-p` mode stalls silently and exits with "permission not granted" — wasting the full Claude Code run with zero output
5. **Apply migration** via `sudo docker compose exec -T gx-api alembic upgrade head`
6. **Restart container** if new routers/modules added
7. **Run QA script** — fix pass if FAIL
8. **CrewAI Reviewer only** (`max_iter=10`, `claude-sonnet-4-6`) — reads files, gives APPROVED/BLOCKED
9. **Commit + push** all sprint files in one commit with `feat(sprintN):` message
10. **Report to Kevin** — table of deliverables, reviewer verdict, live endpoint smoke tests

## Agent model assignment
- **Developer**: use Claude Code CLI (`-p` mode) — NOT a CrewAI agent. CrewAI dev agents always hit max_iter on multi-file tasks.
- **QA**: CrewAI agent, `claude-sonnet-4-6`, `max_iter=5` — only runs pre-written bash script
- **Reviewer**: CrewAI agent, `claude-sonnet-4-6`, `max_iter=10` — reads files, gives verdict

## Docker/DB ops on this VM
```bash
# Always use sudo for docker
sudo docker compose -f ~/projects/gx-geoshare/docker-compose.yml exec -T gx-api alembic upgrade head
sudo docker compose -f ~/projects/gx-geoshare/docker-compose.yml restart gx-api
# Postgres user is gxadmin (NOT gx)
sudo docker exec gx-postgres psql -U gxadmin -d gx -c "\d table_name"
# We ARE on the GCP VM — no SSH needed (hostname: dataxquad-dev)
```
