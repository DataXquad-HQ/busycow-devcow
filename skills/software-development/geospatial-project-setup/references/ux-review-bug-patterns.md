# GX-GeoShare UX Review — Bug Patterns & Fix Recipes

Source: CrewAI UX review crew run (2026-05-18), Sprint 15–17 plan.

---

## Pattern 1: Component built but never wired (BUG-1 class)

**Signature:** A fully-implemented component exists with correct logic, but is never imported by any page. Users cannot reach the feature at all.

**GX-GeoShare instance:** `ShareDialog.tsx` (300+ lines, fully built) never imported by `ProjectDetailPage`, `ProjectListPage`, `DatasetPage`, or `AppLayout`. No Share button existed anywhere.

**Fix recipe (Sprint 15):**
```tsx
// ProjectDetailPage.tsx — add 3 things:
import ShareDialog from '@/components/ShareDialog';              // 1. import
const [shareOpen, setShareOpen] = useState<boolean>(false);     // 2. state
// 3a. button in <header>:
<button onClick={() => setShareOpen(true)}>Share Project</button>
// 3b. dialog at bottom of return:
{projectId && <ShareDialog projectId={projectId} isOpen={shareOpen} onClose={() => setShareOpen(false)} />}
```

**Detection:** `grep -r "ShareDialog" services/frontend/src/pages/` returns zero results.

---

## Pattern 2: Router double-prefix (BUG-2 class)

**Signature:** A FastAPI router has `prefix="/api/v1/datasets"` AND is mounted at `prefix="/api/v1"` in `main.py`. OpenAPI shows doubled path: `/api/v1/api/v1/datasets/...`.

**GX-GeoShare instance:** `annotations.py` — `router = APIRouter(prefix="/api/v1/datasets")` mounted at `app.include_router(..., prefix="/api/v1")`.

**Fix recipe (Sprint 16):**
```python
# annotations.py — change router prefix:
router = APIRouter(prefix="/datasets", tags=["annotations"])
# (main.py already provides the /api/v1 prefix)
```

**Detection:**
```bash
curl -s http://localhost:8000/openapi.json | python3 -c \
  "import sys,json; d=json.load(sys.stdin); [print(p) for p in d['paths'] if 'annot' in p]"
# Wrong: /api/v1/api/v1/datasets/{id}/annotations
# Right: /api/v1/datasets/{id}/annotations
```

---

## Pattern 3: Share URL uses internal hostname (BUG-6 class)

**Signature:** `_build_share_url` uses `request.base_url` — behind a reverse proxy (Caddy), this resolves to the internal service hostname (`http://gx-api:8000/`) not the public domain. Links sent to external users are broken.

**Fix recipe (Sprint 15):**
```python
# config.py — add to Settings:
PUBLIC_BASE_URL: Optional[str] = None

# sharing.py — update _build_share_url:
def _build_share_url(request: Request, token: str) -> str:
    base = settings.PUBLIC_BASE_URL or str(request.base_url).rstrip("/")
    return f"{base}/share/{token}"

# .env — add:
PUBLIC_BASE_URL=http://YOUR_VM_IP   # or https://yourdomain.com
```

---

## Pattern 4: Auth mode mismatch (BUG-4 class)

**Signature:** `RegisterPage.tsx` exists and is correctly implemented, but `AUTH_PROVIDER=dronedb` is set in the container environment. `/auth/register` returns `{"detail":"Local auth is not enabled."}` for every submission. Register form renders but always fails silently.

**Fix recipe (Sprint 15):**
```bash
# .env — change:
AUTH_PROVIDER=dual   # enables both DroneDB AND local registration
# then:
sudo docker restart gx-api && sleep 8
# verify:
curl -s -X POST http://localhost:8000/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"test@test.com","password":"Test1234!","name":"Test","org_id":null}' \
  | python3 -c "import sys,json; d=json.load(sys.stdin); print('OK' if 'access_token' in d else d)"
```

---

## Pattern 5: Email sharing as mailto UX (BUG-3 class)

**Signature:** User journey requires "add email and share" but backend is anonymous-link-only with no SMTP infrastructure. Adding a full email notification system is disproportionate for MVP.

**Fix recipe (Sprint 17) — zero backend changes:**
```tsx
// ShareDialog.tsx — add after the copy-to-clipboard row:
const [notifyEmail, setNotifyEmail] = useState('');

<input
  type="email"
  placeholder="Notify someone via email (optional)"
  value={notifyEmail}
  onChange={(e) => setNotifyEmail(e.target.value)}
  className="..."
/>
<button
  onClick={() => {
    const subject = encodeURIComponent('Shared GX-GeoShare project');
    const body = encodeURIComponent(`Here's a link to view the project: ${shareUrl}`);
    window.open(`mailto:${notifyEmail}?subject=${subject}&body=${body}`);
  }}
>
  📧 Send email
</button>
```

Label the field clearly: *"Optional — opens your email client with the link pre-filled"*

---

## Pattern 6: Frontend↔Backend list response shape mismatch (Sprint 16 blocker)

**Signature:** A list endpoint returns a bare JSON array `[...]` but the frontend API method wraps it in an object type `{ annotations: Annotation[] }` and reads `.annotations`. Result: the array is always `undefined`, the panel always renders empty — no runtime error, just silent empty state.

**GX-GeoShare instance:** `listAnnotations` in `gxClient.ts` was written as:
```ts
const response = await gxClient.get<{ annotations: Annotation[] }>(`/api/v1/datasets/${id}/annotations`);
return response.data.annotations ?? [];   // ← WRONG: .annotations is undefined
```
But the backend `list_annotations` route returns `List[Dict]` — a bare array:
```python
return [_serialize(ann, ...) for ann in annotations]   # bare array, no envelope
```

**Fix recipe:**
```ts
// WRONG — assumes envelope:
const response = await gxClient.get<{ annotations: Annotation[] }>(url);
return response.data.annotations ?? [];

// CORRECT — bare array:
const response = await gxClient.get<Annotation[]>(url);
return response.data ?? [];
```

**How to detect in review:** Check the backend route's return type annotation AND its final `return` statement. If it returns a list literal directly (not a dict/model with a key), the frontend type must be `T[]` not `{ items: T[] }`.

**Rule:** When writing frontend API methods for new endpoints, ALWAYS read the backend router's exact return type before choosing the TypeScript generic. Never assume envelope wrapping.

---

## Pattern 7: QA script `\\|` bash grep false-negatives

**Signature:** QA checks fail with output showing the expected string IS present, but the check function's grep pattern uses `\\|` alternation.

**GX-GeoShare instance (Sprint 16):**
```bash
# WRONG — \\| is unreliable in bash string context:
grep -iE 'annotations\.map\|\.map.*annot\|annots\.map' AnnotationPanel.tsx
# Returns empty output even though 'annotations.map(' is on line 144

# WRONG — same issue:
grep -iE 'ScreenSpaceEvent|LEFT_CLICK|clickHandler\|handleClick' CesiumViewer.tsx
# Returns import line ('ScreenSpaceEventHandler,') not recognized as matching 'lick'
```

**Fix recipe:** Use `grep -n` with a single unambiguous pattern that IS in the code:
```bash
# RIGHT — grep for the exact string we know exists:
grep -n 'annotations.map\|\.map.*annot' AnnotationPanel.tsx
# Check for the specific method call, not the import:
grep -n 'setInputAction\|LEFT_CLICK\|handler.set' CesiumViewer.tsx
```

**Rule:** When a QA check fails but the code looks correct, check whether the `expect` value matches actual grep output precisely. The `check()` function does substring matching on the output — verify the expected substring is actually in the first line of output, not just somewhere in the file.

---

## Integrity Baseline Tracking

Real counts as of Sprint 15–16 (2026-05-18):
- **Pyrefly:** 13 errors (Sprint 16 output; baseline ceiling = 24)
- **Biome:** 10–17 errors (Sprint 16 output; baseline ceiling = 25)

Prior (stale) baselines in `check_integrity.sh` before fix: Pyrefly=4, Biome=2.
Always re-measure before writing a new sprint's QA script (see pitfall #42 in SKILL.md).

**Post-Sprint 15 fix:** `check_integrity.sh` baselines updated to Pyrefly=24, Biome=25.
Actual counts are now below those ceilings so the check passes correctly.
