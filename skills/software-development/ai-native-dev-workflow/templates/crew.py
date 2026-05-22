"""
MTR-AVIS / Generic AI-native dev crew — ready-to-use template.

CRITICAL: Dev, QA, and Reviewer agents MUST have BashTool attached.
Without it, agents write shell commands in reasoning text only — nothing
executes on disk. Always verify files exist after the Dev agent runs.

Usage:
  python3 crew.py "Add rate limiting to the auth middleware"
"""

import os, pathlib, subprocess
from pydantic import BaseModel, Field
from crewai import Agent, Task, Crew, LLM
from crewai.tools import BaseTool
from crewai_tools import FileReadTool, FileWriterTool, DirectoryReadTool

# ── Load credentials ──────────────────────────────────────────────────────────
def _load_env(path: str):
    p = pathlib.Path(path)
    if not p.exists():
        return
    for line in p.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            k, v = line.split('=', 1)
            os.environ.setdefault(k, v)

_load_env(os.path.expanduser('~/.hermes/.env'))
_load_env('.env')  # project .env

# ── BashTool — REQUIRED for Dev, QA, Reviewer ────────────────────────────────

class BashInput(BaseModel):
    command: str = Field(description="The shell command to execute")

class BashTool(BaseTool):
    name: str = "bash"
    description: str = (
        "Execute a shell command and return stdout+stderr. "
        "Use to run: claude -p '...', pytest, python, pip install, etc."
    )
    args_schema: type[BaseModel] = BashInput

    def _run(self, command: str) -> str:
        result = subprocess.run(
            command, shell=True,
            capture_output=True, text=True,
            cwd=REPO,
            env={**os.environ,
                 'PATH': '/home/hunter_lin/.hermes/hermes-agent/venv/bin:'
                         '/home/hunter_lin/.local/bin:/usr/local/bin:/usr/bin:/bin:'
                         + os.environ.get('PATH', ''),
                 'ANTHROPIC_API_KEY': os.environ.get('ANTHROPIC_API_KEY', ''),
                 'OPENHANDS_SUPPRESS_BANNER': '1',
                 'CREWAI_TRACING_ENABLED': 'false'},
            timeout=600
        )
        out = (result.stdout or '') + ('\nSTDERR:\n' + result.stderr if result.stderr.strip() else '')
        return out.strip()[:8000]  # cap to avoid context overflow

# ── Config ────────────────────────────────────────────────────────────────────
REPO    = str(pathlib.Path(__file__).parent)
DEV_OUT = f'{REPO}/dev-output'
pathlib.Path(DEV_OUT).mkdir(parents=True, exist_ok=True)

GRAPH_REPORT = (pathlib.Path(REPO) / 'graphify-out/GRAPH_REPORT.md').read_text()[:3000] \
               if (pathlib.Path(REPO) / 'graphify-out/GRAPH_REPORT.md').exists() \
               else '[no graph report — run Phase 0 ingestion first]'

# ── LLMs ─────────────────────────────────────────────────────────────────────
# Verified model names for this Anthropic account:
sonnet = LLM(model='anthropic/claude-sonnet-4-6',         api_key=os.environ['ANTHROPIC_API_KEY'])
haiku  = LLM(model='anthropic/claude-haiku-4-5-20251001', api_key=os.environ['ANTHROPIC_API_KEY'])

# ── Tool instances ────────────────────────────────────────────────────────────
bash       = BashTool()
file_read  = FileReadTool()
file_write = FileWriterTool()
dir_read   = DirectoryReadTool()

# ── Agents ────────────────────────────────────────────────────────────────────

pm = Agent(
    role='Product Manager',
    goal='Write clear task spec and numbered acceptance criteria.',
    backstory=(
        f'You have read the codebase graph report:\n{GRAPH_REPORT}\n\n'
        'Write numbered AC-01..AC-N acceptance criteria.'
    ),
    llm=haiku, verbose=True, allow_delegation=False,
    tools=[file_read],
)

architect = Agent(
    role='Software Architect',
    goal='Produce a file-by-file implementation blueprint.',
    backstory=(
        f'Codebase graph:\n{GRAPH_REPORT}'
    ),
    llm=sonnet, verbose=True, allow_delegation=False,
    tools=[file_read, dir_read],
)

dev = Agent(
    role='Senior Developer',
    goal='Implement the blueprint by calling Claude Code CLI via the bash tool.',
    backstory=(
        f'Repo: {REPO}\n'
        'You implement code EXCLUSIVELY by calling the bash tool:\n'
        '  bash(command=\'claude -p "<full task>" --allowedTools "Bash,Read,Write,Edit,MultiEdit" --max-turns 50\')\n\n'
        'NEVER write code yourself. ALWAYS use the bash tool.\n'
        'GitNexus MCP is auto-wired to Claude Code.\n'
        f'Save claude output to {DEV_OUT}/build-log.txt via file_write.'
    ),
    llm=sonnet, verbose=True, allow_delegation=False,
    tools=[bash, file_read, file_write, dir_read],  # bash is REQUIRED
)

qa = Agent(
    role='QA Engineer',
    goal='Run pytest via the bash tool and report results.',
    backstory=(
        f'Repo: {REPO}\n'
        'Run tests via bash tool:\n'
        f'  bash(command="cd {REPO} && pip install -q pytest pydantic-settings httpx pytest-asyncio '
        f'&& pytest tests/ -v 2>&1 | tee {DEV_OUT}/test-results.txt")\n\n'
        'Read test-results.txt with file_read and report: N passed, M failed.'
    ),
    llm=haiku, verbose=True, allow_delegation=False,
    tools=[bash, file_read],  # bash is REQUIRED
)

reviewer = Agent(
    role='Code Reviewer',
    goal='Review code via Claude Code CLI using the bash tool.',
    backstory=(
        f'Repo: {REPO}\n'
        'Review via bash tool:\n'
        '  bash(command=\'claude -p "Review src/ for: (1) correctness, (2) no hardcoded secrets, '
        '(3) edge cases. Mark BLOCKER/WARN/NOTE. Output APPROVED or BLOCKERs." '
        '--allowedTools Read,Bash --max-turns 15\')\n\n'
        f'Write findings to {DEV_OUT}/review-notes.md via file_write.'
    ),
    llm=sonnet, verbose=True, allow_delegation=False,
    tools=[bash, file_read, file_write],  # bash is REQUIRED
)

# ── Task builder ──────────────────────────────────────────────────────────────

def build_crew(user_task: str) -> Crew:
    spec_task = Task(
        description=f'Write task spec + acceptance criteria for:\n{user_task}',
        agent=pm,
        expected_output='Spec paragraph + numbered AC-01..AC-N',
    )
    design_task = Task(
        description=(
            'Produce a file-by-file blueprint: paths, signatures, dependencies, bug-fix notes.'
        ),
        agent=architect,
        expected_output='Blueprint: paths, signatures, risks',
        context=[spec_task],
    )
    dev_task = Task(
        description=(
            'Implement the blueprint using the bash tool to call Claude Code CLI.\n'
            'Your prompt to claude must include the full blueprint and task spec.\n'
            f'Save output to {DEV_OUT}/build-log.txt via file_write.'
        ),
        agent=dev,
        expected_output='Files created + build-log.txt written',
        context=[design_task],
    )
    qa_task = Task(
        description=(
            f'Run pytest via bash. Save to {DEV_OUT}/test-results.txt.\n'
            'Report: N passed, M failed.'
        ),
        agent=qa,
        expected_output='Test summary: N passed, M failed. test-results.txt written.',
        context=[dev_task],
    )
    review_task = Task(
        description=(
            'Review src/ via Claude Code CLI (bash tool).\n'
            f'Write findings to {DEV_OUT}/review-notes.md.\n'
            'Output: APPROVED or BLOCKERs.'
        ),
        agent=reviewer,
        expected_output='APPROVED or BLOCKERs. review-notes.md written.',
        context=[qa_task],
    )
    return Crew(
        agents=[pm, architect, dev, qa, reviewer],
        tasks=[spec_task, design_task, dev_task, qa_task, review_task],
        verbose=True,
    )

# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == '__main__':
    import sys
    task = ' '.join(sys.argv[1:]) if len(sys.argv) > 1 else input('Task: ')
    crew = build_crew(task)
    result = crew.kickoff()
    print('\n=== CREW RESULT ===')
    print(result)
    pathlib.Path(f'{DEV_OUT}/sprint-result.txt').write_text(str(result))
    print(f'\nResult → {DEV_OUT}/sprint-result.txt')
