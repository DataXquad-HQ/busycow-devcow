# Pyrefly + Biome Code Integrity Guardrails
## For AI-Native Dev Pipelines (CrewAI + Claude Code)

Validated pattern from GX-GeoShare Sprint 2/3 (May 2026).

---

## Why These Two Tools

Both are Rust-backed and sub-second on real codebases. The combination catches what the other misses:
- **Pyrefly**: Python deep type inference — catches bad Pydantic model usage, wrong FastAPI dep annotations, unresolved imports, argument mismatches that mypy misses
- **Biome**: JS/TS lint + format in one pass — catches unused imports, `any` types, unsafe innerHTML, import order, trailing commas, const/let violations

Neither requires a running server or test fixtures. Both run in < 2s on typical sprint output.

---

## Installation

```bash
# Pyrefly — into the project venv (NOT the hermes venv)
cd services/gx-api
python3 -m venv .venv
.venv/bin/pip install fastapi sqlalchemy alembic asyncpg pyjwt pydantic pydantic-settings httpx
# Then install Pyrefly into the hermes venv (it reads the project venv for dep resolution)
/home/hunter_lin/.hermes/hermes-agent/venv/bin/uv pip install pyrefly

# Biome — into the repo root (project-scoped, not global)
cd /path/to/repo
npm install --save-dev --save-exact @biomejs/biome
```

---

## Configuration

### Pyrefly (`services/gx-api/pyrefly.toml`)
**CRITICAL**: Use `pyrefly.toml` flat format, NOT `[tool.pyrefly]` in `pyproject.toml`.
`[tool.pyrefly]` nesting causes "Extra keys found in config" and is silently ignored.

```toml
python-interpreter = ".venv/bin/python3"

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

Generate starter: `pyrefly init` (run from the service directory).
Run: `cd services/gx-api && pyrefly check .`

### Biome v2 (`biome.json` at repo root)
**CRITICAL**: Biome 2.x schema changed significantly from 1.x. Key differences:
- `files.include` → `files.includes`
- `files.ignore` → `files.experimentalScannerIgnores`
- `typescript` top-level key → removed (merged into `javascript`)
- `organizeImports` top-level → `assist.actions.source.organizeImports: "on"`
- `style.noVar` → removed from linter rules in v2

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
  "javascript": {
    "formatter": { "quoteStyle": "double", "trailingCommas": "es5", "semicolons": "always" },
    "globals": ["React"]
  },
  "assist": { "enabled": true, "actions": { "source": { "organizeImports": "on" } } }
}
```

---

## The Baseline Pattern

Run both tools before any sprint crew starts and record counts. These are the **baseline**:
```
Pyrefly baseline: N errors
Biome baseline:   N errors
```

The QA gate rule: **new code must add ZERO new errors above baseline**.
Baseline naturally improves as new code is written cleanly — that's fine (e.g. 22 → 11 is a win).

---

## Three-Layer Enforcement in CrewAI

### Layer 1 — Dev Agent (Claude Code prompt)
Include in the Claude Code task prompt:
```
After writing all files, run: bash scripts/check_integrity.sh
Fix any NEW errors above baseline before completing this task.
```

### Layer 2 — QA Script (mandatory Section 2)
Every `scripts/qa_sprintN.sh` includes a non-removable Section 2:
```bash
# --- Pyrefly ---
PYREFLY_OUT=$($PYREFLY check "$REPO/services/gx-api" 2>&1 || true)
PYREFLY_COUNT=$(echo "$PYREFLY_OUT" | grep -oP '\d+(?= errors)' | head -1 || echo "0")
[ "$PYREFLY_COUNT" -le $BASELINE ] && pass "Pyrefly: $PYREFLY_COUNT errors" || fail "REGRESSION"

# --- Biome ---
BIOME_OUT=$("$BIOME" check "$REPO/services/frontend/src/" 2>&1 || true)
BIOME_ERRORS=$(echo "$BIOME_OUT" | grep -oP '\d+(?= errors)' | head -1 || echo "0")
[ "$BIOME_ERRORS" -le $BASELINE ] && pass "Biome: $BIOME_ERRORS errors" || fail "REGRESSION"
```

### Layer 3 — Reviewer Agent (Claude Code review prompt)
Include in the reviewer's Claude Code prompt:
```
FIRST: Read dev-output/integrity-sprintN.txt
Pyrefly regression (>N errors) = BLOCKER
Biome regression (>N errors) = BLOCKER
```

### CLAUDE.md (Claude Code dev sessions)
Add to project CLAUDE.md:
```markdown
## Mandatory After Every Code Change
bash scripts/check_integrity.sh
Fix ALL new errors before completing task.
Baselines: Pyrefly ≤N errors | Biome ≤N errors
```

---

## Combined Runner (`scripts/check_integrity.sh`)

```bash
#!/usr/bin/env bash
set -uo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
PYREFLY=/home/hunter_lin/.hermes/hermes-agent/venv/bin/pyrefly
FIX="${1:-}"
ERRORS=0

echo "🔍 [1/2] Pyrefly..."
cd "$REPO/services/gx-api"
PYREFLY_OUT=$($PYREFLY check . 2>&1)
echo "$PYREFLY_OUT" | grep -E "(ERROR|WARN| INFO)" | tail -8 || true
PYREFLY_COUNT=$(echo "$PYREFLY_OUT" | grep -oP '\d+(?= errors)' | head -1 || echo "0")
[ "${PYREFLY_COUNT:-0}" -le 4 ] && echo "✅ Pyrefly OK" || { echo "❌ Pyrefly REGRESSION"; ERRORS=$((ERRORS+1)); }
cd "$REPO"

echo "🔍 [2/2] Biome..."
if [ "$FIX" = "--fix" ]; then
  ./node_modules/.bin/biome check --write services/frontend/src/ 2>&1 | tail -5 || true
else
  BIOME_OUT=$(./node_modules/.bin/biome check services/frontend/src/ 2>&1 || true)
  echo "$BIOME_OUT" | grep -E "(Checked|Found|errors)" | tail -3
  BIOME_ERRORS=$(echo "$BIOME_OUT" | grep -oP '\d+(?= errors)' | head -1 || echo "0")
  [ "${BIOME_ERRORS:-0}" -le 22 ] && echo "✅ Biome OK" || { echo "❌ Biome REGRESSION"; ERRORS=$((ERRORS+1)); }
fi

[ "$ERRORS" -gt 0 ] && { echo "❌ FAILED"; exit 1; } || echo "✅ PASSED"
```

---

## Common Pyrefly Issues and Fixes

### `AsyncGenerator` bad-return on FastAPI `get_db`
Any `async def get_db()` that uses `yield` is an async generator. Annotation must be:
```python
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
```
Apply to every new router that copies this pattern.

### `osgeo`/GDAL missing-import
GDAL only exists inside Docker. Suppress with inline ignore on the local import:
```python
try:
    from osgeo import gdal, osr  # pyrefly: ignore[missing-import]  # GDAL Docker-only
except Exception as exc:
    logger.debug("GDAL unavailable: %s", exc)
    return {}
```

### Pillow `getpixel` unpack type error
`Image.getpixel()` returns `int | tuple` — Pyrefly can't prove it's always a 4-tuple.
```python
r, g, b, a = img.getpixel((0, 0))  # type: ignore[misc]
```

### `bbox` array vs object access in TypeScript
Backend returns `bbox` as `[minx, miny, maxx, maxy]` (List[float]).
Frontend must use index access, not named keys:
```typescript
const bbox = info.bbox as [number, number, number, number] | undefined;
// Correct:  bbox[0], bbox[1], bbox[2], bbox[3]
// Wrong:    bbox.minx, bbox.miny  ← runtime TypeError
```
