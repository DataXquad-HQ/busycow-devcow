# CrewAI output_file Truncation — Recovery Recipe

## Symptom
- Crew exits 0, all output files present
- `tail -20 output/final_doc.md` ends mid-sentence, mid-table, or mid-ASCII-diagram
- Both `draft` and `final` files truncate at the SAME point (same agent content hits the ceiling)
- File size is typically 14,000–18,000 bytes regardless of agent output length

## Root Cause
CrewAI's internal `output_file=` write mechanism has an undocumented byte ceiling (~15KB). The agent
generates the full response in memory but the file write silently stops. Not a token limit — the agent
finished successfully. The CrewAI crew log (stdout) contains the full content if needed.

## Which files to trust
- Files < 10KB: likely complete — verify with `tail`
- Files 14–18KB: almost certainly truncated — verify with `tail`
- Files > 20KB: genuinely large output, but still verify

## Recovery Steps

### Step 1: Assess what's complete
```bash
for f in output/*.md; do echo "$(wc -c < $f) $f"; tail -3 $f; echo "---"; done
```
Files that end cleanly (full stop, closing ```, complete table row) are usable.
Files that end mid-sentence are truncated.

### Step 2: Find the last clean boundary in truncated files
```python
with open('output/truncated_draft.md') as f:
    content = f.read()

# Find last complete section heading
import re
sections = [(m.start(), m.group()) for m in re.finditer(r'\n## ', content)]
print(f"Last complete section starts at char {sections[-1][0]}: {sections[-1][1]!r}")

# Cut at last complete section boundary OR at last complete paragraph
cut = content.rfind('\n\n## ')  # section boundary
# OR
cut = content.rfind('\n\n', 0, len(content)-500)  # last paragraph break before end
clean = content[:cut]
```

### Step 3: Write remaining sections as Python string constants
Do NOT re-run the crew for large doc outputs. Write the remaining sections directly in a build script.
Use the crew prompts as a guide for what each section should contain — you already have the context.

```python
SEC4_SOFTWARE_STACK = """
## SECTION 4: Software Stack
...
"""

SEC5_FUNCTIONAL = """
## SECTION 5: Functional Specification
...
"""

final = title_block + clean_sec1_2 + SEC4_SOFTWARE_STACK + SEC5_FUNCTIONAL + SEC6_ROADMAP + SEC7_DIRECTION

with open('output/final_complete.md', 'w') as f:
    f.write(final)
print(f"Final: {len(final)} chars, {final.count(chr(10))} lines")
```

### Step 4: Verify section completeness
```python
import re
required_sections = ['SECTION 1', 'SECTION 2', 'SECTION 3', 'SECTION 4', 'SECTION 5', 'SECTION 6', 'SECTION 7']
with open('output/final_complete.md') as f: content = f.read()
for s in required_sections:
    status = '✅' if s in content else '❌ MISSING'
    print(f"{status} {s}")
```

### Step 5: Remove duplicate section headers (common when inserting spec into draft)
```python
# Find and remove duplicate section headers (e.g., two "## SECTION 3" headings)
pos1 = content.find('## SECTION 3')
pos2 = content.find('## SECTION 3', pos1 + 1)
if pos2 > 0:
    end_of_line = content.find('\n', pos2)
    content = content[:pos2] + content[end_of_line + 1:]
```

## Uploading to Google Docs
Google Docs API accepts appended text but `--text` arg has shell limits for large content.
Use chunked append via subprocess with 12,000-char chunks:

```python
import subprocess, sys

GAPI_SCRIPT = "/home/hunter_lin/.hermes/skills/productivity/google-workspace/scripts/google_api.py"
DOC_ID = "YOUR_DOC_ID"

with open('output/final_complete.md') as f:
    content = f.read()

chunk_size = 12000
chunks = [content[i:i+chunk_size] for i in range(0, len(content), chunk_size)]

for i, chunk in enumerate(chunks):
    result = subprocess.run(
        [sys.executable, GAPI_SCRIPT, 'docs', 'append', DOC_ID, '--text', chunk],
        capture_output=True, text=True, timeout=30
    )
    status = 'OK' if result.returncode == 0 else 'ERROR'
    print(f"Chunk {i+1}/{len(chunks)}: {status}")
    if result.returncode != 0:
        print(result.stderr[:300])
        break
```

## Confirmed Working Example
- Session: AquaOptima Technology Roadmap, May 2026
- Crew: 3 agents (Physics Architect → Product Architect → Editor), sequential
- Output: `tech_roadmap_final.md` (18KB, truncated at Section 2 architecture diagram)
- Recovery: `build_final_doc.py` assembled Sections 1-7 from spec + draft + manually written sections
- Final doc: 57,106 chars, 687 lines, all 7 sections complete
- Uploaded to Google Docs via 5× 12,000-char chunked appends — all OK
