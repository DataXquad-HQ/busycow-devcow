"""
BashTool — drop-in replacement for crewai_tools.BashTool (which does NOT exist).
Copy this class into any crew script. Set REPO to the working directory.

Usage:
    bash = BashTool()
    agent = Agent(..., tools=[bash])
"""
from crewai.tools import BaseTool
import subprocess

REPO = "/home/hunter_lin/projects/gx-geoshare"  # change per project


class BashTool(BaseTool):
    name: str = "bash"
    description: str = (
        "Run a bash shell command and return combined stdout+stderr. "
        "Input is a single shell command string. "
        "Use for reading files, running tests, checking git status, etc."
    )

    def _run(self, command: str) -> str:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=120,
            cwd=REPO,
        )
        output = result.stdout + result.stderr
        # Truncate to avoid flooding the agent context window
        return output[:8000] if len(output) > 8000 else output


bash = BashTool()
