# QA and Review Patterns for Sprint Crews

Lessons from GX-GeoShare Sprints 1-6 (2026-05-16).

---

## The Pre-Written QA Script Pattern

**Problem:** QA agent given a list of 15+ bash commands exhausts `max_iter` before finishing, then triggers the prefill fallback crash.

**Solution:** Write `scripts/qa_sprintN.sh` before the crew runs. Give QA agent exactly 2 actions:

```python
qa = Agent(
    role="Sprint N QA Engineer",
    backstory=(
        "Two actions only:\n"
        f"1. bash(command='bash {PROJECT_ROOT}/scripts/qa_sprintN.sh 2>&1')\n"
        f"2. file_read(command='{TEST_RESULTS}')\n"
        "Return the file content as your Final Answer."
    ),
    llm=haiku, verbose=True, max_iter=4,   # 4 is enough for 2 actions
    tools=[bash, file_read],
)
```

### QA Script Template

```bash
#!/usr/bin/env bash
set -uo pipefail
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RESULTS="$PROJECT_ROOT/dev-output/test-results-sprintN.txt"

pass=0; fail=0

check_regex() {
    local label="$1" pattern="$2" text="$3"
    # CRITICAL: bare | for alternation, NOT \|
    # \| is a LITERAL escaped pipe in Python re.search() — not alternation
    python3 -c "import sys,re; sys.exit(0 if re.search(sys.argv[1], sys.argv[2], re.I|re.S) else 1)" \
        "$pattern" "$text" 2>/dev/null && { echo -e "PASS  $label"; pass=$((pass+1)); } || { echo -e "FAIL  $label"; fail=$((fail+1)); }
}

# SECTION 1 — Sprint-specific checks
# ...

# SECTION 2 — MANDATORY static analysis (never remove)
PYREFLY_OUT=$($PYREFLY check "$REPO/services/gx-api" 2>&1 || true)
PYREFLY_COUNT=$(echo "$PYREFLY_OUT" | grep -oP '\d+(?= errors)' | head -1 || echo "0")
[ "${PYREFLY_COUNT:-0}" -le 4 ] && pass "Pyrefly: $PYREFLY_COUNT (ok)" || fail "Pyrefly: $PYREFLY_COUNT (REGRESSION)"

BIOME_OUT=$("$BIOME" check "$REPO/services/frontend/src/" 2>&1 || true)
BIOME_COUNT=$(echo "$BIOME_OUT" | grep -oP '\d+(?= errors)' | head -1 || echo "0")
[ "${BIOME_COUNT:-0}" -le 2 ] && pass "Biome: $BIOME_COUNT (ok)" || fail "Biome: $BIOME_COUNT (REGRESSION)"

# SECTION 3 — Summary
echo "PASS: $pass | FAIL: $fail"
[ "$fail" -eq 0 ] && exit 0 || exit 1
```

**⚠️ MANDATORY AUDIT before running any QA script:**
```bash
grep '\\|' scripts/qa_sprint*.sh
# Any output = silent false FAILs guaranteed. Remove all backslashes before pipes.
```

**Key:** Always use `python3 -c "import re; sys.exit(0 if re.search(...))"` with **bare `|`** for alternation. See `references/qa-script-regex-patterns.md` for the complete safe-vs-broken pattern reference.

---

## The Single-Call Reviewer Pattern

**Problem:** Reviewer agent that reads files one-by-one exhausts `max_iter`. `claude-sonnet-4-6` then crashes on the prefill fallback with a 400 error.

**Solution:** ONE bash call to Claude Code that reads files, writes the review, and exits. Then ONE file_read to return the content. Max_iter=5.

```python
reviewer = Agent(
    role="Sprint N Code Reviewer",
    backstory=(
        "Exactly 2 actions:\n"
        "1. bash(command='claude -p \"\"\n"
        "Review Sprint N of <project>. "
        "FIRST ACTION: Write skeleton to {REVIEW_NOTES} immediately. "
        "Then run bash checks and update the file after each. "
        f"Read {INTEGRITY_LOG} first — Pyrefly>4 or Biome>2 = BLOCKER. "
        "Check: (list specific checks). "
        "Read docs/RISK_REGISTER.md. Mark BLOCKER/WARN/NOTE. "
        f"End file with: VERDICT: APPROVED or VERDICT: BLOCKED -- [blockers]\" "
        "--allowedTools Read,Write,Bash --max-turns 25 2>&1')\n\n"
        f"2. file_read(command='{REVIEW_NOTES}')\n"
        "Return the file content as your Final Answer."
    ),
    llm=sonnet, verbose=True, max_iter=5,
    tools=[bash, file_read],
)
```

**Write-first + grep-first hybrid (strongest pattern, confirmed Sprint 4/5/6):**

```
FIRST ACTION: Write skeleton to dev-output/review-notes-sprintN.md immediately.

Then run these checks in order, updating the file after each:
STEP 1: bash('grep -n "<pattern1>" <file1> | head -5')
STEP 2: bash('grep -n "<pattern2>" <file2> | head -5')
...
STEP N: bash('bash scripts/check_integrity.sh 2>&1 | tail -6')

Answer A-N (YES/NO + quote key line):
A) <check A> — quote step 1 output
B) <check B> — quote step 2 output

Write complete review to dev-output/review-notes-sprintN.md.
End with exactly: VERDICT: APPROVED or VERDICT: BLOCKED -- [only real blockers]
```

**Max turns:** `--max-turns 25` with write-first is sufficient for 9 steps + verdict. Do NOT use 30 — the reviewer will try to read additional context files and exhaust turns before writing the verdict file.

---

## Model Selection for CrewAI Agents

| Use case | Model | Reason |
|----------|-------|--------|
| PM, QA (simple reasoning) | `anthropic/claude-haiku-4-5-20251001` | Fast, cheap, doesn't hit max_iter as fast |
| Dev, Reviewer (complex reasoning) | `anthropic/claude-sonnet-4-5-20250929` | Prefill-safe (unlike claude-sonnet-4-6) |
| Do NOT use | `anthropic/claude-sonnet-4-6` for CrewAI | Crashes with 400 when prefill fallback fires |

The prefill fallback fires when an agent hits `max_iter` without returning a Final Answer. `claude-sonnet-4-6` does not support assistant prefill → 400 error. `claude-sonnet-4-5-20250929` handles it gracefully.

---

## Docker-Dependent Test Environment

For projects using GDAL (osgeo), sqlalchemy[asyncio], or other Docker-only packages:

- **Do NOT** try to `pip install osgeo` on the host — it's not available outside Docker
- **Do NOT** run pytest against Docker-dep modules on the host — it will always fail with `ModuleNotFoundError`
- **Instead:** Use `python3 -m py_compile` for syntax checking on the host
- **Full pytest** runs inside the container: `docker compose run --rm gx-api pytest tests/api/ -v`
- In the QA script, add a clear NOTE explaining this instead of a FAIL:

```bash
echo "NOTE: osgeo/GDAL and sqlalchemy[asyncio] are Docker-only. Host pytest skipped." >> "$RESULTS"
echo "Full tests run with: docker compose run --rm gx-api pytest tests/api/ -v" >> "$RESULTS"
```

---

## Reviewer Hallucination Fix (Grep-First Pattern)

**Symptom:** Claude Code reviewer returns BLOCKERs that contradict what's actually on disk — e.g. "VerticalDatumDialog defaults to EGM96" when the code says `useState<VerticalDatum | null>(null)`. This is not a code bug; it's the reviewer reading from stale context-window state rather than re-reading files.

**Confirmed pattern (GX-GeoShare Sprint 2):** 3 consecutive reviewer runs all hallucinated the same 3 BLOCKERs even though the code was correct. The reviewer was relying on its own prior review output rather than re-reading disk.

**Do NOT:** Re-run the same review prompt — the reviewer will hallucinate again.

**Fix:** Force grep-first → quote → verdict (see Single-Call Reviewer Pattern above).

**Pre-check before launching:** Before deciding the reviewer is hallucinating, always run the greps yourself first (`grep -n '...' file`) to confirm the code IS actually correct. If the code is wrong, fix the code — don't force the reviewer to change its verdict.

---

## QA Script 3-Section Template (Canonical Pattern from Sprint 3-6)

Every `scripts/qa_sprintN.sh` must have exactly 3 sections:

```
SECTION 1 — Sprint-specific functional checks (customise per sprint)
  1A: Bug fix verification (if any)
  1B: New file existence checks
  1C: Content checks (use check_regex / check_absent helpers with bare |)
  1D: Python syntax + TypeScript type check

SECTION 2 — Static analysis (MANDATORY — never remove, never customise)
  Pyrefly: $PYREFLY check $REPO/services/gx-api/
  Biome:   $BIOME check $REPO/services/frontend/src/
  Gate: count against stored baselines (Pyrefly N, Biome N)
  ⚠️ Update baselines after each approved sprint if count improved

SECTION 3 — Summary (PASS/FAIL count, gate exit code)
```

**Baseline tracking:** When a sprint IMPROVES the Biome/Pyrefly count below the previous baseline, update `scripts/check_integrity.sh` immediately to use the new (lower) baseline.

```bash
# Example: after Sprint 5 improved Biome from 11 to 2
NEW=2
sed -i "s/BIOME_ERRORS.*-gt [0-9]*/BIOME_ERRORS\" -gt $NEW/" scripts/check_integrity.sh
sed -i "s/baseline=[0-9]*/baseline=$NEW/g" scripts/check_integrity.sh
```

**Biome baseline drift is a signal of improvement, not a problem.** When it drops, lower the gate.

Baseline history: Sprint 2=22, Sprint 3=11, Sprint 4=11, Sprint 5=2, Sprint 6=2.

---

## Sprint Crew Crash Recovery Procedure

When a CrewAI agent crashes (max_iter exhaustion → prefill 400, or any other crash):

1. **Read** `dev-output/sprintN-stdout.log` — identify which agent failed and why
2. **Diagnose** — is it max_iter? wrong model? too many tool calls? f-string syntax?
3. **Fix the crew script** — do NOT do the work manually as Hermes
4. **Write a targeted re-run script** — only re-run the failed agents, not the whole crew (dev already succeeded → don't rebuild)
5. **Notify user** of the crash, the fix applied, and the re-run

Hermes NEVER substitutes for a crashed agent by doing the work itself.
