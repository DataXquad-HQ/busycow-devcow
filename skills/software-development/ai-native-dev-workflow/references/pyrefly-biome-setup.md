# Pyrefly + Biome Setup for AI-Native Projects

Rust-backed static analysis guardrails for CrewAI + Claude Code pipelines.
Prevents hallucinated type errors and runtime crashes from reaching review.

Emerged from GX-GeoShare Sprint 3/4 (2026-05-16).

---

## Installation

```bash
# Pyrefly (Python deep type checker)
/path/to/venv/bin/uv pip install pyrefly   # or pip install pyrefly

# Biome (JS/TS formatter + linter)
cd <repo-root>
npm install --save-dev --save-exact @biomejs/biome
```

---

## Pyrefly Config (`services/gx-api/pyrefly.toml`)

**CRITICAL: Pyrefly config must be a flat TOML file in the Python project directory, NOT `[tool.pyrefly]` in a root `pyproject.toml`.** The `[tool.pyrefly]` nesting causes `Extra keys found in config` warnings and silently ignores all settings. Place it at `services/gx-api/pyrefly.toml` and run from that directory.

```toml
# pyrefly.toml — sits in services/gx-api/
python-interpreter = ".venv/bin/python3"  # project venv with all deps installed

project-includes = [
    "app/**/*.py",
    "alembic/**/*.py",
    "../../tests/**/*.py",
]

project-excludes = [
    "**/__pycache__/**",
    ".venv/**",
    "../../tests/fixtures/_generate.py",  # GDAL Docker-only
]
```

**Run command (from repo root):**
```bash
pyrefly check services/gx-api/
```

**Pitfall:** Running `pyrefly check .` from the repo root uses `pyproject.toml` which has wrong nesting — always run targeting the `services/gx-api/` directory or run from within it.

**Exit code:** Pyrefly exits 0 even with errors. Always parse the `INFO N errors` line, not the exit code.

### GDAL / osgeo suppression
On host, GDAL is Docker-only. Suppress with inline comment:
```python
from osgeo import gdal, osr  # pyrefly: ignore[missing-import]  # GDAL only in Docker
```
Not `# type: ignore` — Pyrefly uses its own ignore syntax.

### AsyncGenerator return annotation (recurring Sprint 3/4 pattern)
Any `async def get_db()` that uses `yield` must be annotated as `AsyncGenerator`, not `AsyncSession`:
```python
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
```
Missing this annotation produces `bad-return` errors on every new router file. Add to every `get_db()` written by Claude Code agents.

### PIL `getpixel` type suppression
PIL's `getpixel` returns `int | tuple` depending on image mode. When you know the mode is RGBA, suppress:
```python
r, g, b, a = img.getpixel((0, 0))  # type: ignore[misc]
```

---

## Biome Config (`biome.json` at repo root)

**Biome v2 breaking changes (vs v1 docs floating around online):**
- `files.include` → `files.includes` (plural)
- `files.ignore` → REMOVED; use `files.experimentalScannerIgnores` instead
- `rules.style.noVar` → moved out of `style` in v2; remove it or get schema error
- `organizeImports` top-level → moved to `assist.actions.source.organizeImports`
- `typescript` top-level key → REMOVED; put globals in `javascript.globals`

Always init from the installed version's schema:
```bash
./node_modules/.bin/biome --version   # check version first
# Then use: "$schema": "https://biomejs.dev/schemas/<VERSION>/schema.json"
```

**Working v2.4.x config:**
```json
{
  "$schema": "https://biomejs.dev/schemas/2.4.15/schema.json",
  "files": {
    "includes": ["services/frontend/src/**/*.ts", "services/frontend/src/**/*.tsx"],
    "experimentalScannerIgnores": [
      "**/node_modules/**", "**/dist/**", "**/.venv/**", "**/venv/**",
      "**/dev-output/**", "**/graphify-out/**", "**/*.py"
    ]
  },
  "formatter": { "enabled": true, "indentStyle": "space", "indentWidth": 2, "lineWidth": 100 },
  "linter": {
    "enabled": true,
    "rules": {
      "recommended": true,
      "correctness": { "noUnusedVariables": "warn", "noUnusedImports": "warn" },
      "suspicious": { "noExplicitAny": "warn" },
      "style": { "useConst": "error", "useTemplate": "warn" },
      "security": { "noDangerouslySetInnerHtml": "error" }
    }
  },
  "javascript": { "formatter": { "quoteStyle": "double", "semicolons": "always" }, "globals": ["React"] },
  "assist": { "enabled": true, "actions": { "source": { "organizeImports": "on" } } }
}
```

**Run:** `./node_modules/.bin/biome check services/frontend/src/`
**Auto-fix (formatting + import order only):** `./node_modules/.bin/biome check --write services/frontend/src/`

---

## check_integrity.sh — Combined Runner

```bash
#!/usr/bin/env bash
# Usage: bash scripts/check_integrity.sh [--fix]
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
PYREFLY=/path/to/venv/bin/pyrefly
FIX="${1:-}"
ERRORS=0

# Pyrefly
PYREFLY_OUT=$($PYREFLY check "$REPO/services/gx-api" 2>&1 || true)
PYREFLY_COUNT=$(echo "$PYREFLY_OUT" | grep -oP '\d+(?= errors)' | head -1 || echo "0")
PYREFLY_BASELINE=4   # ← UPDATE when a sprint drives count lower
[ "${PYREFLY_COUNT:-0}" -le "$PYREFLY_BASELINE" ] || { echo "PYREFLY REGRESSION"; ERRORS=$((ERRORS+1)); }

# Biome
if [ "$FIX" = "--fix" ]; then
    ./node_modules/.bin/biome check --write "$REPO/services/frontend/src/" 2>&1 | tail -5
else
    BIOME_OUT=$(./node_modules/.bin/biome check "$REPO/services/frontend/src/" 2>&1 || true)
    BIOME_ERRORS=$(echo "$BIOME_OUT" | grep -oP '\d+(?= errors)' | head -1 || echo "0")
    BIOME_BASELINE=11   # ← UPDATE when a sprint drives count lower
    [ "${BIOME_ERRORS:-0}" -le "$BIOME_BASELINE" ] || { echo "BIOME REGRESSION"; ERRORS=$((ERRORS+1)); }
fi

[ "$ERRORS" -eq 0 ] && echo "INTEGRITY CHECK PASSED" || { echo "INTEGRITY CHECK FAILED"; exit 1; }
```

**Baseline management:** When a sprint produces fewer errors than the baseline (Sprint 3 dropped Biome from 22→11), immediately update the baseline values in `check_integrity.sh`. Lower is always better — don't preserve an artificially high ceiling.

---

## Wiring Into CrewAI Pipeline

Three enforcement layers — all in `crew_template.py`:

1. **Dev agent** — Claude Code prompt includes: `"After writing all files, run bash scripts/check_integrity.sh and fix any NEW errors above baseline"`
2. **QA agent** — `scripts/qa_sprintN.sh` has mandatory Section 2 (Pyrefly + Biome checks). QA GATE = FAIL if regression detected.
3. **Reviewer agent** — prompt includes `FIRST: Read dev-output/integrity-sprintN.txt — Pyrefly>N or Biome>N = BLOCKER`

**Baselines in QA script Section 2:**
```bash
# Always match check_integrity.sh baselines exactly
PYREFLY_BASELINE=4
BIOME_BASELINE=11  # updated from 22 after Sprint 3
```

---

## Project Venv for Pyrefly Resolution

Pyrefly needs all backend dependencies installed to resolve imports. Create a project venv separate from the CrewAI/Hermes venv:

```bash
cd services/gx-api
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
# Also install test deps:
.venv/bin/pip install pytest pytest-asyncio httpx piexif
```

Add `.venv/` to `.gitignore`. Reference in `pyrefly.toml` as `python-interpreter = ".venv/bin/python3"`.
