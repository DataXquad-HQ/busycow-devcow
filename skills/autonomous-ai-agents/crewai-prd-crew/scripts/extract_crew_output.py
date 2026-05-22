#!/usr/bin/env python3
"""
Extract CrewAI PRD crew output from the Hermes process log JSON.

Usage:
    python3 extract_crew_output.py <log_json_path> <output_dir>

Example:
    python3 extract_crew_output.py \
        /tmp/hermes-results/toolu_01ABC123.txt \
        /home/hunter_lin/projects/my-prd/output

The log JSON is written to /tmp/hermes-results/<toolu_id>.txt
when a process log is retrieved via process(action='log').
"""

import json
import re
import os
import sys


def clean_box(raw: str) -> str:
    """Strip CrewAI box-drawing characters from agent output."""
    lines = raw.split('\n')
    cleaned = []
    for line in lines:
        line = (line
                .replace('│', '')
                .replace('╰', '')
                .replace('╭', '')
                .replace('╮', '')
                .replace('╯', ''))
        line = re.sub(r'^\s*[─═]+\s*$', '', line)
        line = line.strip()
        if line:
            cleaned.append(line)
    return '\n'.join(cleaned)


def extract_sections(text: str) -> list[tuple[str, str]]:
    """
    Find all '✅ Agent Final Answer' blocks and extract their content.
    Returns list of (agent_name, content) tuples.
    """
    # Find all final answer block positions
    fa_positions = [m.start() for m in re.finditer(r'✅ Agent Final Answer', text)]

    if not fa_positions:
        print("WARNING: No '✅ Agent Final Answer' blocks found.", file=sys.stderr)
        print("Trying fallback: looking for '# ' headings as section starts...", file=sys.stderr)
        # Fallback: split on major headings
        parts = re.split(r'\n(?=# [A-Z])', text)
        return [(f"section_{i}", clean_box(p)) for i, p in enumerate(parts) if len(p) > 200]

    sections = []
    for i, pos in enumerate(fa_positions):
        segment = text[pos:]
        end_pos = fa_positions[i + 1] if i + 1 < len(fa_positions) else len(text)
        block = text[pos:end_pos]

        # Extract agent name from header box
        agent_match = re.search(r'Agent:\s*([^\n│]+)', block)
        agent_name = agent_match.group(1).strip() if agent_match else f"agent_{i}"

        # Content starts after the header box, at first "# " heading
        content_start = block.find('# ', 200)
        if content_start < 0:
            content_start = 300  # fallback past header

        content = clean_box(block[content_start:])
        sections.append((agent_name, content))
        print(f"  Extracted: '{agent_name[:60]}' — {len(content)} chars")

    return sections


def main():
    if len(sys.argv) < 3:
        print(f"Usage: {sys.argv[0]} <log_json_path> <output_dir>")
        sys.exit(1)

    log_path = sys.argv[1]
    output_dir = sys.argv[2]
    os.makedirs(output_dir, exist_ok=True)

    print(f"Loading log from: {log_path}")
    with open(log_path) as f:
        d = json.load(f)

    text = d.get('output', '')
    if not text:
        print("ERROR: 'output' field is empty in log JSON", file=sys.stderr)
        sys.exit(1)

    print(f"Log length: {len(text)} chars")
    print("Extracting sections...")

    sections = extract_sections(text)

    if not sections:
        print("ERROR: No sections extracted", file=sys.stderr)
        sys.exit(1)

    # Map sections to filenames by position (4-task crew order)
    # Task 1 = Research Analyst → research_report.md
    # Task 2 = Product Manager (features) → features_list.md
    # Task 3 = Product Manager (PRD) → prd.md
    # Task 4 = UX Designer → uxui_design.md
    default_names = ['research_report.md', 'features_list.md', 'prd.md', 'uxui_design.md']

    for i, (agent_name, content) in enumerate(sections):
        filename = default_names[i] if i < len(default_names) else f"section_{i}.md"
        out_path = os.path.join(output_dir, filename)
        with open(out_path, 'w') as f:
            f.write(content)
        size_kb = len(content) // 1024
        print(f"  Saved {filename} ({size_kb}KB) — {agent_name[:50]}")

    print(f"\nDone. {len(sections)} files written to {output_dir}/")


if __name__ == '__main__':
    main()
