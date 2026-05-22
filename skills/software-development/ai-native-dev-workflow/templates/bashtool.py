"""
Canonical BashTool for CrewAI agents.
Import this in every crew.py — without it, agents hallucinate execution.

Usage:
    from bashtool import BashTool, bash
    dev = Agent(..., tools=[bash, file_read, file_write])
"""
import os, subprocess
from crewai.tools import BaseTool
from crewai_tools import FileReadTool, FileWriterTool, DirectoryReadTool
from pydantic import BaseModel, Field


class BashInput(BaseModel):
    command: str = Field(description="The shell command to execute")


class BashTool(BaseTool):
    name: str = "bash"
    description: str = (
        "Execute a shell command and return stdout+stderr. "
        "Use this to run: claude -p '...', pytest, pip install, python scripts, etc. "
        "REQUIRED PATTERN: bash(command='<your command here>')"
    )
    args_schema: type[BaseModel] = BashInput

    def _run(self, command: str) -> str:
        result = subprocess.run(
            command, shell=True,
            capture_output=True, text=True,
            cwd=os.environ.get('REPO_DIR', '.'),
            env={
                **os.environ,
                'PATH': (
                    '/home/hunter_lin/.hermes/hermes-agent/venv/bin:'
                    '/home/hunter_lin/.local/bin:/usr/local/bin:/usr/bin:/bin:'
                    + os.environ.get('PATH', '')
                ),
                'ANTHROPIC_API_KEY': os.environ.get('ANTHROPIC_API_KEY', ''),
                'OPENHANDS_SUPPRESS_BANNER': '1',
                'CREWAI_TRACING_ENABLED': 'false',
            },
            timeout=600,
        )
        out = result.stdout or ''
        err = result.stderr or ''
        combined = out + ('\nSTDERR:\n' + err if err.strip() else '')
        combined = combined.strip()
        # Cap output to avoid context overflow
        return combined[:8000] if len(combined) > 8000 else combined


# Singleton instances — import these directly
bash       = BashTool()
file_read  = FileReadTool()
file_write = FileWriterTool()
dir_read   = DirectoryReadTool()

# Agent tool assignments (MANDATORY):
#   PM:        tools=[file_read]
#   Architect: tools=[file_read, dir_read]
#   Dev:       tools=[bash, file_read, file_write, dir_read]  ← bash REQUIRED
#   QA:        tools=[bash, file_read]                        ← bash REQUIRED
#   Reviewer:  tools=[bash, file_read, file_write]            ← bash REQUIRED
