# QA Script Regex Patterns — Safe Patterns for check_regex()

## The Core Rule

The `check_regex()` bash function passes patterns to Python's `re.search()` via `sys.argv[1]`.
In this context, **`\|` is NOT alternation** — it is a literal escaped pipe character.
Python regex alternation is bare `|`. Always use bare pipe.

## Known Bad Patterns (will silently fail)

```bash
# BAD — \| is literal, not alternation
check_regex "label" "write\|output_path\|open" "$CONTENT"
check_regex "label" "50000\|50_000" "$CONTENT"
check_regex "label" "5000\|refetchInterval.*5" "$CONTENT"
check_regex "label" "vectors/info\|vector.*info" "$CONTENT"
```

## Correct Patterns

```bash
# GOOD — bare | for alternation
check_regex "label" "write|output_path|open" "$CONTENT"
check_regex "label" "50000|50_000" "$CONTENT"
check_regex "label" "5[_]?000|refetchInterval" "$CONTENT"
check_regex "label" "vectors/info|vector.*info" "$CONTENT"
```

## Python Numeric Separator Trap

Python allows `5_000` as a numeric literal. When checking for a constant value
that may be written either way, use:
```bash
check_regex "polls 5s" "5[_]?000" "$CONTENT"
# matches both 5000 and 5_000
```

## Audit Command

Run this before any sprint to catch bad patterns before the crew runs them:
```bash
grep '\\\\|' scripts/qa_sprint*.sh
# Any output = bug. Fix by removing the backslashes.
```

## Special Cases

### Checking for absent patterns (check_absent)
Same rule applies — use bare `|` for alternation:
```bash
check_absent "no hardcoded token" "eyJhbGci|minioadmin" "$CONTENT"
```

### Content that includes literal pipes
If you need to match a literal `|` character in the content:
```bash
check_regex "has pipe" "\|" "$CONTENT"   # literal pipe in content
```
But this is rare in practice — most patterns are alternation, not literal pipes.

## check_regex Function Template (copy into every qa_sprintN.sh)

```bash
check_regex() {
    local label="$1" pattern="$2" text="$3"
    python3 -c "import sys,re; sys.exit(0 if re.search(sys.argv[1], sys.argv[2], re.I|re.S) else 1)" \
        "$pattern" "$text" 2>/dev/null && pass "$label" || fail "$label"
}

check_absent() {
    local label="$1" pattern="$2" text="$3"
    python3 -c "import sys,re; sys.exit(1 if re.search(sys.argv[1], sys.argv[2], re.I|re.S) else 0)" \
        "$pattern" "$text" 2>/dev/null && pass "$label" || fail "$label"
}
```

## Sprint History of This Bug

| Sprint | Pattern that failed | Root cause |
|---|---|---|
| Sprint 2 | `WGS84\\|EPSG` in bash grep | `\\|` in bash grep context |
| Sprint 5 | `5000\\|refetchInterval.*5` | `\\|` passed to Python re |
| Sprint 5 | `write\\|output_path\\|open` | `\\|` passed to Python re |
| Sprint 6 | `50000\\|50_000` | `\\|` passed to Python re |
| Sprint 6 | `vectors/info\\|vector.*info` | `\\|` passed to Python re |
| Sprint 9 | `check_absent` on `/share/` | Substring of new path `/api/v1/share/` |

Pattern: fired in **every other sprint**. Pre-flight audit is mandatory.

---

## check_absent Substring Trap (new — Sprint 9)

`check_absent` fails (false FAIL) when the "bad" pattern appears as a **substring** of
a valid longer pattern. Classic case: route path refactoring.

**Example:** After moving the route from `/share/{token}` to `/api/v1/share/{token}`:
```bash
# BROKEN — check_absent sees "/share/" inside "/api/v1/share/" → FAIL
check_absent "not old path" "/share/" "$CONTENT"
```

**Fix: scope the check to the specific function body:**
```bash
# SAFE — extract function body first, then check it
python3 -c "
import sys, re
content = sys.argv[1]
m = re.search(r'resolveSharedView.*?(?=\nexport|\Z)', content, re.S)
fn_body = m.group() if m else ''
if re.search(r'(?<!/v1)/share/', fn_body): sys.exit(1)
sys.exit(0)
" "$CONTENT" && pass "resolveSharedView not calling bare /share/" || fail "..."
```

**General rule:** before writing any `check_absent`, ask — "can the forbidden
pattern appear as a substring of a valid longer string in the same file?"
If yes, use function-body extraction or a more specific anchored pattern.
