# Sprint Chain BLOCK Recovery Pattern

Session: May 2026 — InfraInspect Sprints 9–20 chain.

## The Problem

The Claude Code dev agent consistently builds **component-level files** (e.g. `DefectReviewCard.tsx`, `InspectionTable.tsx`) but **misses page-level wrapper files** and **router wiring**. The reviewer catches this and returns `VERDICT: BLOCKED`.

Pattern observed across multiple sprints (12, 13): agent writes everything EXCEPT:
- `src/pages/<FeatureName>Page.tsx`
- Route entry in `src/router.tsx`

## Recovery Strategy: Direct File Write + Chain Restart

**Do NOT re-run the full sprint crew.** That wastes another 20–30 min API budget and often produces the same result.

Instead:

### Step 1 — Read what exists
```bash
ls src/pages/
ls src/components/<feature>/
grep "import\|Route\|path" src/router.tsx
```

### Step 2 — Check the existing component APIs
```bash
head -30 src/components/<feature>/<MainComponent>.tsx
# Identify: interface props, required fields, import paths
```

### Step 3 — Write the page file directly

The page is always a thin wrapper around existing components. Key rules:
- Import types from `../types` (NOT redefine them)
- Use `asString(v)/asNumber(v)` guards for API record casting
- Check `ViewDirection` type — it's `'top'|'bottom'|'left'|'right'` NOT `'front'|'back'`
- Check `Defect` bbox shape — it's `{x,y,w,h}` NOT flat `bbox_x/bbox_y`
- Always include `data-testid` on the root element (reviewer checks this)

### Step 4 — Write the router entry

```bash
# Check for trailing junk (previous patch attempts may leave duplicate routes)
cat src/router.tsx
# Rewrite the whole file if there's duplication — don't patch
```

### Step 5 — Build and verify

```bash
cd /home/hunter_lin/projects/infra-inspect && /home/hunter_lin/.bun/bin/bun run build 2>&1 | tail -10
```

Fix TypeScript errors immediately — common ones:
- `'front' not assignable to ViewDirection` → map front→top, back→bottom
- `bbox_x does not exist in Defect` → use `bbox: {x,y,w,h}` object
- `created_at does not exist in Defect` → check types/index.ts for actual fields
- `onDefectClick does not exist` → check actual OrthoPhotoViewer props

### Step 6 — Sync to Caddy and restart chain

```bash
rsync -a --delete dist/ /home/hunter_lin/projects/gx-geoshare/services/caddy/infra-inspect/
rsync -a dist/infra/ /home/hunter_lin/projects/gx-geoshare/services/caddy/infra-inspect/
```

Update run_chain_v2.sh `SPRINTS=(N ...)` to start from the recovered sprint, then fire again.

---

## Page File Template (React + TypeScript)

```tsx
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import ExistingComponent from '../components/<feature>/ExistingComponent';
import { apiFunction, type ApiRecord } from '../lib/api';
import type { SomeType } from '../types';

function asString(v: unknown, fb = ''): string { return typeof v === 'string' ? v : fb; }
function asNumber(v: unknown, fb = 0): number { return typeof v === 'number' && isFinite(v) ? v : fb; }

export default function FeaturePage() {
  const navigate = useNavigate();
  const [data, setData] = useState<SomeType[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFunction().then(r => {
      setData((r as ApiRecord[]).map(/* map to SomeType */));
    }).finally(() => setLoading(false));
  }, []);

  if (loading) return <div data-testid="feature-loading">載入中…</div>;

  return (
    <div data-testid="feature-page">
      <ExistingComponent data={data} onAction={(id) => navigate(`/path/${id}`)} />
    </div>
  );
}
```

---

## Typical Recovery Time

- Read + write page files: 5 min
- TypeScript fix cycle: 2–5 min per error
- Build + sync: 2 min
- **Total: 10–15 min** vs 30 min to re-run crew

---

## Root Cause

The Claude Code agent (via `--max-turns 50`) hits its iteration budget on component code and runs out of turns before writing the page wrapper and router entry. The agent marks the task complete based on having written "most" of the sprint scope.

**Prevention (in sprint task descriptions):** Always end the CALL with explicit instructions:
> "FINALLY: (N) Create src/pages/<FeatureName>Page.tsx wrapping the components above. (N+1) Add route to src/router.tsx: {path: 'route', element: <FeaturePage />}. (N+2) Run bun run build."

Listing page file + router as the LAST steps (not buried in the middle) helps because the agent completes them before running out of turns.
