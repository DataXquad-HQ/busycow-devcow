"""
CrewAI Crew Boilerplate — Correct Patterns (v3, May 2026)
=========================================================
Key rules encoded here:
  1. BaseTool._run takes ONE string arg only (never path+content separately)
  2. max_iter set on every agent (prevents cache-loop spirals)
  3. No WriteFile tool — content flows via context=[task_X]
  4. Source files staged in source_materials/ — agents read them directly
  5. 3-agent pattern: Analyst → Builder (prompt+execute) → QA
"""

import os, subprocess, textwrap
from pathlib import Path
from crewai import Agent, Task, Crew, Process
from crewai.tools import BaseTool

PROJECT_DIR  = Path(__file__).parent.resolve()
SOURCE_DIR   = PROJECT_DIR / "source_materials"   # stage all source files here
OUTPUT_DIR   = PROJECT_DIR / "output"
OUTPUT_DIR.mkdir(exist_ok=True)
LLM          = "anthropic/claude-sonnet-4-6"

# ─── Tool design rules ────────────────────────────────────────────────────────
# RULE: _run always takes exactly ONE positional string arg.
# CrewAI calls _run(arg_string) — multi-arg signatures silently drop content.

class ReadTextFile(BaseTool):
    name: str = "read_text_file"
    description: str = "Read a text file. Input: absolute file path."
    def _run(self, file_path: str) -> str:          # ONE arg only
        p = Path(file_path.strip())
        if not p.exists(): return f"Not found: {file_path}"
        text = p.read_text(errors='replace')
        return text[:60000] + "\n...[TRUNCATED]" if len(text) > 60000 else text

class InspectExcel(BaseTool):
    name: str = "inspect_excel"
    description: str = "List sheets and sample rows from an xlsx. Input: absolute path."
    def _run(self, file_path: str) -> str:          # ONE arg only
        import openpyxl
        p = Path(file_path.strip())
        if not p.exists(): return f"Not found: {file_path}"
        wb = openpyxl.load_workbook(str(p), data_only=False)
        out = [f"Sheets: {wb.sheetnames}"]
        for sn in wb.sheetnames:
            ws = wb[sn]
            out.append(f"\n=== {sn} ({ws.max_row}r x {ws.max_column}c) ===")
            for row in ws.iter_rows(min_row=1, max_row=20, values_only=False):
                cells = [f"{c.coordinate}={str(c.value)[:40]}" for c in row if c.value]
                if cells: out.append("  " + " | ".join(cells[:6]))
        wb.close()
        result = "\n".join(out)
        return result[:40000] if len(result) > 40000 else result

class InvokeClaudeCode(BaseTool):
    name: str = "invoke_claude_code"
    description: str = (
        "Invoke Claude Code CLI. Input: complete self-contained prompt string. "
        "Include all file paths, specs, and exact output path. Claude Code reads "
        "source files itself, writes code, and executes it."
    )
    def _run(self, prompt: str) -> str:             # ONE arg only — full prompt
        env = os.environ.copy()
        (OUTPUT_DIR / "claude_code_prompt.md").write_text(prompt)
        cmd = ["claude", "-p", prompt,
               "--dangerously-skip-permissions", "--max-turns", "50"]
        result = subprocess.run(cmd, cwd=str(OUTPUT_DIR), env=env,
                                capture_output=True, text=True, timeout=900)
        if result.returncode != 0:
            return f"Exit {result.returncode}\n{result.stdout[-2000:]}\n{result.stderr[-500:]}"
        return f"Claude Code done (exit 0).\n{result.stdout[-3000:]}"

class VerifyOutput(BaseTool):
    name: str = "verify_output"
    description: str = "Check if expected output file exists. Input: absolute file path."
    def _run(self, file_path: str) -> str:          # ONE arg only
        p = Path(file_path.strip())
        if not p.exists(): return f"FAIL: not found at {file_path}"
        size_kb = p.stat().st_size / 1024
        try:
            import openpyxl
            wb = openpyxl.load_workbook(str(p))
            sheets = wb.sheetnames; wb.close()
            return f"OK: {file_path} ({size_kb:.1f} KB)\nSheets: {sheets}"
        except:
            return f"OK: {file_path} ({size_kb:.1f} KB) — not an xlsx or unreadable"

# ─── Agents — always set max_iter ─────────────────────────────────────────────

analyst = Agent(
    role="Analyst",
    goal="Study source materials and produce a complete blueprint.",
    backstory="Senior analyst who reads primary sources — never works from summaries.",
    verbose=True, llm=LLM,
    max_iter=6,   # REQUIRED — prevents cache-loop spiral
    tools=[InspectExcel(), ReadTextFile()],
)

builder = Agent(
    role="Builder",
    goal="Build the deliverable by constructing a Claude Code prompt and invoking it.",
    backstory="Expert prompt engineer who writes exhaustive, self-contained Claude Code prompts.",
    verbose=True, llm=LLM,
    max_iter=4,   # REQUIRED
    tools=[InvokeClaudeCode()],
)

qa = Agent(
    role="QA",
    goal="Verify the output exists and matches spec. Report PASS/PARTIAL/FAIL.",
    backstory="Meticulous auditor.",
    verbose=True, llm=LLM,
    max_iter=3,   # REQUIRED
    tools=[VerifyOutput()],
)

# ─── Tasks — use context=[] for data flow, not file writes ───────────────────

task_study = Task(
    description=textwrap.dedent(f"""
        Read source files in {SOURCE_DIR}/ using your tools.
        Inspect any Excel files. Read any text spec files.
        Produce a detailed blueprint with exact layouts, formulas, and numbers.
    """),
    expected_output="Complete structural blueprint with explicit specs.",
    agent=analyst,
)

task_build = Task(
    description=textwrap.dedent(f"""
        Using the analyst's blueprint (in context), write a complete Claude Code
        prompt and invoke it via invoke_claude_code. The prompt must be fully
        self-contained — include all file paths, exact numbers, formulas, and output path.
        Output path: {OUTPUT_DIR}/<deliverable>.xlsx
    """),
    expected_output="Report on whether Claude Code built the output successfully.",
    agent=builder,
    context=[task_study],   # blueprint flows here — no file write needed
)

task_qa = Task(
    description="Verify the output file exists and has expected structure.",
    expected_output="PASS/PARTIAL/FAIL QA report with file path and sheet list.",
    agent=qa,
    context=[task_build],
)

# ─── Crew ─────────────────────────────────────────────────────────────────────

crew = Crew(
    agents=[analyst, builder, qa],
    tasks=[task_study, task_build, task_qa],
    process=Process.sequential,
    verbose=True,
)

if __name__ == "__main__":
    result = crew.kickoff()
    print(result)
