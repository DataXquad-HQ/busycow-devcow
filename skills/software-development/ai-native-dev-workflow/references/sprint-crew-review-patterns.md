# Sprint Crew Review Patterns

Learned from GX-GeoShare Sprints 2–5. These patterns resolve the most common
crew reviewer failures without re-running the full crew.

---

## Pattern 1: Targeted Post-Fix Reviewer (preferred)

When the crew reviewer is BLOCKED with 2–4 specific issues that were fixed
surgically by Hermes (not by the crew), run a targeted Claude Code review
instead of re-running the full crew. This avoids 30–40 min crew overhead.

```bash
CLAUDE=/home/hunter_lin/.hermes/node/bin/claude

$CLAUDE -p "You are doing a targeted code review for Sprint N of GX-GeoShare.

Run these bash checks FIRST and paste exact output:

STEP 1: bash('grep -n \"<pattern1>\" <file1>')
STEP 2: bash('grep -n \"<pattern2>\" <file2>')
...
STEP N: bash('bash scripts/check_integrity.sh 2>&1 | tail -8')

Based ONLY on actual output, answer A-N (YES/NO + quote key line):
A) <criterion 1>
B) <criterion 2>
...

Write complete review to dev-output/review-notes-sprintN.md.
End with exactly: VERDICT: APPROVED or VERDICT: BLOCKED -- [list only real remaining blockers]" \
  --allowedTools "Read,Write,Bash" \
  --max-turns 20 \
  2>&1 | tee dev-output/review-build-log-sprintN-final.txt
```

**Key rules:**
- `--max-turns 20` (not 30) — targeted reviews need fewer turns
- Each STEP is one bash grep, not a file read — fast, cannot hallucinate
- Answer format A/B/C forces quoting actual lines — eliminates stale-state hallucination
- Max 9 criteria — more than that → split into two review calls

---

## Pattern 2: Write-First Full Sprint Review

For full sprint reviews (10+ new files), always use write-first phrasing:

```bash
$CLAUDE -p "You are reviewing Sprint N of GX-GeoShare.

WRITE FIRST: Create dev-output/review-notes-sprintN.md with a skeleton immediately.

Then check each criterion, updating the file after each bash command:
(1) <criterion>: bash('grep -n \"<pattern>\" <file>')
...

Mark each BLOCKER/WARN/NOTE. End with VERDICT: APPROVED or VERDICT: BLOCKED -- [list]" \
  --allowedTools "Read,Write,Bash" \
  --max-turns 25
```

**Why write-first matters:** Without it, the agent reads 15+ files, exhausts
`--max-turns 30`, and the output file is empty. Write-first guarantees a
partial review even on timeout.

---

## Pattern 3: Reviewer Hallucinating Stale State

**Symptom:** Reviewer reports BLOCKERs for things that were already fixed.
Grep confirms the fix is in the file. Reviewer wrote its verdict based on
prior output or context, not actual disk state.

**Diagnosis:** Run the targeted grep commands manually:
```bash
grep -n "<pattern>" <file>  # confirm fix is present
```

**Fix:** Use Pattern 1 (targeted reviewer) with explicit STEP-by-STEP bash
greps. The YES/NO + quote-the-line format forces the agent to read actual
file content before forming a verdict.

**Never:** Re-run the full crew to fix a stale-state hallucination. That's
30–40 min of wasted compute. A targeted reviewer takes 90 seconds.

---

## Pattern 4: Common Sprint Blockers and Their Surgical Fixes

These blockers recurred across GX-GeoShare sprints. Apply directly without
re-running the crew:

| Blocker | Root Cause | Surgical Fix |
|---|---|---|
| `AsyncGenerator bad-return` on `get_db()` | Missing return type annotation | Add `from typing import AsyncGenerator`; change `-> AsyncSession` to `-> AsyncGenerator[AsyncSession, None]` |
| Pillow `getpixel` type error | `int\|tuple` return not narrowed | Add `# type: ignore[misc]` on the unpack line |
| `osgeo/pdal` missing-import | Docker-only libs | Add `# pyrefly: ignore[missing-import]` on the import line |
| DatasetPage `datasetId` always undefined | Props instead of `useParams` | Replace props interface with `const { datasetId } = useParams<{datasetId: string}>()` |
| Caddy 404 on all API calls | `handle_path` strips prefix | Change `handle_path /api/*` to `handle /api/*` in Caddyfile |
| `bbox.minx` TS error | Backend returns array, frontend uses object keys | Access by index: `bbox[0]`, `bbox[1]`, `bbox[2]`, `bbox[3]` |

---

## Pattern 5: QA Script Section 2 (Mandatory Integrity Gate)

Every `qa_sprintN.sh` must include Section 2 — Pyrefly + Biome — with the
**current** baseline for that sprint. Copy from qa_template.sh and update
the baseline numbers.

Baseline evolution for GX-GeoShare:
- Sprint 2: Pyrefly=4, Biome=22
- Sprint 3: Pyrefly=4, Biome=11
- Sprint 4: Pyrefly=4, Biome=11
- Sprint 5: Pyrefly=4, Biome=2

After each sprint, check if Biome improved and update both `check_integrity.sh`
and the next sprint's QA script baseline.
