#!/usr/bin/env python3
"""
Sprint crew template — proven pattern for GX-GeoShare sprints 10-14.
Architecture: Claude Code CLI (impl) → QA bash script → CrewAI Reviewer only.

Max-turns sizing guide (learned from Sprint 14):
  ≤4 backend tasks (pure Python, 1-2 new files): --max-turns 30
  5-7 mixed tasks: SPLIT into two Claude Code passes
  Frontend rewrites (store + interceptor + pages): always split by concern
  When max-turns fires: run QA script FIRST — code may already be done correctly.

QA script grep pitfalls (learned from Sprint 14):
  - Do NOT use `grep -v ... | wc -l` and check for "1" (always wrong)
  - Do NOT use `grep -c 'foo'` checking for "1" if string appears multiple times
  - DO use `grep -cE 'pattern' file || echo 0` + check for "0" (absence)
  - DO use `grep 'foo' file` (presence check, no -c) for existence
  - DO OR alias imports: `grep -E 'authLogout|authClient.logout'`

Usage:
  cp templates/sprint-crew-pattern.py crew_sprintN.py
  # Edit PROMPT, QA_SCRIPT, review checklist
  set -a; source ~/.hermes/.env; set +a && python3 crew_sprintN.py
"""
import os, subprocess, textwrap, time

with open(os.path.expanduser("~/.hermes/.env")) as f:
    for line in f:
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k, v)

REPO = "/home/hunter_lin/projects/gx-geoshare"
API  = f"{REPO}/services/gx-api"
SPRINT = "N"  # ← change this

# ── QA Script (write before crew runs) ────────────────────────────────────────
# Write this upfront so QA agent just runs 1 bash command (no iteration waste)
QA_SCRIPT = f"""\
#!/bin/bash
set -uo pipefail
API="{API}"
REPO="{REPO}"
PASS=0; FAIL=0
check() {{
  local label="$1"; local cmd="$2"; local expect="$3"
  out=$(eval "$cmd" 2>&1)
  if echo "$out" | grep -qF "$expect"; then
    echo "PASS: $label"; ((PASS++)) || true
  else
    echo "FAIL: $label — got: $(echo "$out" | head -3)"; ((FAIL++)) || true
  fi
}}

# Add your checks here:
# check "label"  "command"  "expected_string_in_output"
check "example file exists"  "ls $API/app/core/security.py"  "security.py"

echo ""
echo "Results: $PASS passed, $FAIL failed"
[ $FAIL -eq 0 ] && echo "QA_STATUS=PASS" || echo "QA_STATUS=FAIL"
"""
os.makedirs(f"{REPO}/scripts", exist_ok=True)
with open(f"{REPO}/scripts/qa_sprint{SPRINT}.sh", "w") as f:
    f.write(QA_SCRIPT)
os.chmod(f"{REPO}/scripts/qa_sprint{SPRINT}.sh", 0o755)

# ── DB snapshot (for HIGH RISK sprints with migrations) ───────────────────────
# os.makedirs(f"{REPO}/backups", exist_ok=True)
# subprocess.run(
#     f"sudo docker exec gx-postgres pg_dump -U gxadmin gx > {REPO}/backups/pre_sprint{SPRINT}_$(date +%Y%m%d_%H%M%S).sql",
#     shell=True, cwd=REPO
# )

# ── Step 1: Claude Code CLI — implementation ───────────────────────────────────
PROMPT = """
You are implementing Sprint N of GX-GeoShare.
Project root: /home/hunter_lin/projects/gx-geoshare

CURRENT STATE:
- Alembic head: sprintX_YYY
- <list existing files>

READ THESE FILES FIRST:
  cat services/gx-api/app/models/...
  cat services/gx-api/app/main.py

TASKS:
### TASK N.1 — ...
### TASK N.2 — ...

After all tasks, verify:
  ls services/gx-api/app/...
"""

print(f"\n{'='*60}\nSprint {SPRINT} — Claude Code implementation\n{'='*60}")
result = subprocess.run(
    ["claude", "-p", PROMPT,
     "--allowedTools", "Read,Write,Edit,Bash",
     "--max-turns", "40",
     "--output-format", "text"],
    cwd=REPO, capture_output=True, text=True, timeout=600, env={**os.environ},
)
print(result.stdout[-2000:] if len(result.stdout) > 2000 else result.stdout)
if result.returncode != 0:
    print("STDERR:", result.stderr[-500:])
    exit(1)

# ── Step 2: Apply migration (if any) ─────────────────────────────────────────
# migrate = subprocess.run(
#     ["sudo", "docker", "compose", "-f", f"{REPO}/docker-compose.yml",
#      "exec", "-T", "gx-api", "alembic", "upgrade", "head"],
#     capture_output=True, text=True, timeout=60, cwd=REPO
# )
# print(migrate.stdout + migrate.stderr)

# ── Step 3: Restart container (if new routers added) ─────────────────────────
# subprocess.run(
#     ["sudo", "docker", "compose", "-f", f"{REPO}/docker-compose.yml", "restart", "gx-api"],
#     capture_output=True, text=True, timeout=60, cwd=REPO
# )
# time.sleep(6)

# ── Step 4: QA checks ─────────────────────────────────────────────────────────
print(f"\n{'='*60}\nSprint {SPRINT} — QA\n{'='*60}")
qa = subprocess.run(["bash", f"{REPO}/scripts/qa_sprint{SPRINT}.sh"],
                    capture_output=True, text=True, timeout=60)
print(qa.stdout)

if "QA_STATUS=FAIL" in qa.stdout:
    print("⚠️  QA FAILED — fix pass...")
    fix = subprocess.run(
        ["claude", "-p",
         f"QA script {REPO}/scripts/qa_sprint{SPRINT}.sh reports failures. "
         f"Run it, fix all failures, re-run until QA_STATUS=PASS.",
         "--allowedTools", "Read,Write,Edit,Bash", "--max-turns", "20"],
        cwd=REPO, capture_output=True, text=True, timeout=300, env={**os.environ}
    )
    print(fix.stdout[-1500:])
    qa = subprocess.run(["bash", f"{REPO}/scripts/qa_sprint{SPRINT}.sh"],
                        capture_output=True, text=True, timeout=60)
    print("QA re-run:", qa.stdout)

# ── Step 5: CrewAI Reviewer ───────────────────────────────────────────────────
from crewai import Agent, Crew, Process, Task
from crewai.tools import BaseTool

class BashTool(BaseTool):
    name: str = "bash"
    description: str = "Run a bash shell command. Returns stdout+stderr (max 5000 chars)."
    def _run(self, command: str) -> str:
        r = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=60, cwd=REPO)
        out = r.stdout + r.stderr
        return out[:5000] if len(out) > 5000 else out

reviewer = Agent(
    role="Senior Code Reviewer",
    goal=f"Review Sprint {SPRINT} implementation. Give APPROVED or BLOCKED verdict.",
    backstory="Expert reviewer. Checks correctness, security, no regressions.",
    llm="anthropic/claude-sonnet-4-6",
    tools=[BashTool()],
    verbose=True,
    max_iter=10,
)

review_task = Task(
    description=textwrap.dedent(f"""
        Review Sprint {SPRINT}. Read relevant files then give verdict.

        cat {API}/app/...

        Checklist:
        1. <check 1>
        2. <check 2>
        ...

        Final verdict: APPROVED or BLOCKED.
    """),
    expected_output="APPROVED or BLOCKED with findings.",
    agent=reviewer,
)

crew = Crew(agents=[reviewer], tasks=[review_task], process=Process.sequential, verbose=True)
review_result = crew.kickoff()

# ── Save + commit ─────────────────────────────────────────────────────────────
with open(f"{REPO}/sprint{SPRINT}_result.md", "w") as f:
    f.write(f"# Sprint {SPRINT} Result\n\n## QA\n```\n{qa.stdout}\n```\n\n## Review\n{review_result}\n")

print(f"\n✅ sprint{SPRINT}_result.md saved")
print(str(review_result)[-400:])

# git add + commit after verifying APPROVED:
# subprocess.run(
#     ["git", "add", "-A"],
#     cwd=REPO, capture_output=True
# )
# subprocess.run(
#     ["git", "commit", "-m", f"feat(sprint{SPRINT}): <description>"],
#     cwd=REPO, capture_output=True
# )
# subprocess.run(["git", "push"], cwd=REPO, capture_output=True)
