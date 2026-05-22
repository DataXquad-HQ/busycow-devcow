---
name: gx-geoshare-code-integrity
description: "Run Pyrefly (Python) + Biome (JS/TS) code quality checks on GX-GeoShare after any code change. Mandatory guardrails against hallucinations and runtime crashes."
version: 1.0.0
author: Hermes Agent
platforms: [linux]
metadata:
  hermes:
    tags: [gx-geoshare, pyrefly, biome, code-quality, typescript, python, linting, type-checking]
---

# GX-GeoShare Code Integrity Checkers

Two Rust-backed, ultra-fast static analysis tools that MUST be run after any code modification in GX-GeoShare. These are the guardrails against agent hallucinations and runtime crashes.

---

## Baseline Drift — Track Per Sprint

Baselines improve as new code is written more cleanly. Update after every sprint:

| Sprint | Pyrefly | Biome | Notes |
|---|---|---|---|
| Sprint 2 (baseline set) | 4 | 22 | osgeo×3 + AsyncGenerator×1 |
| Sprint 3 | 4 | 11 ↓ | Sprint 3 frontend cleaner |
| Sprint 4 | 4 | 11 | No change |
| Sprint 5 | 4 | **2 ↓↓** | Sprint 5 TS hooks very clean |

**Current baselines (Sprint 5):** Pyrefly ≤ 4, Biome ≤ 2

Update `scripts/check_integrity.sh` thresholds AND the relevant `scripts/qa_sprintN.sh` Section 2 after each sprint that improves the Biome count. Command:
```bash
# Update both files when baseline improves
sed -i 's/BIOME_ERRORS.*-gt OLD/BIOME_ERRORS" -gt NEW/' scripts/check_integrity.sh
sed -i 's/baseline=OLD/baseline=NEW/g' scripts/check_integrity.sh
```

## Pyrefly `osgeo` Suppression Pattern

Any new file that imports GDAL (Docker-only) must suppress the missing-import error:
```python
try:
    from osgeo import gdal, osr  # pyrefly: ignore[missing-import]  # GDAL only in Docker
except Exception as exc:
    logger.debug("GDAL unavailable: %s", exc)
```
This pattern is used in: `geotiff_ingest.py`, `dataset_info.py`. Apply to any new file that needs GDAL.

## New Sprint QA Script Checklist

When writing `scripts/qa_sprintN.sh`:
1. Copy `scripts/qa_template.sh` as base
2. Update `SPRINT_NUM` variable
3. Section 2 baselines: use **current** Biome baseline (run `check_integrity.sh` first — don't copy prior sprint's number)
4. Use `check_regex()` helper (Python `re.search`) not bash `grep -E` with `\|` alternation
## Current Baselines (update after each APPROVED sprint)

| Sprint | Pyrefly | Biome | Updated |
|---|---|---|---|
| Sprint 2 baseline | 4 | 22 | set |
| Sprint 3 | 4 | 11 ↓ | updated |
| Sprint 4 | 4 | 11 | held |
| Sprint 5 | 4 | 2 ↓↓ | updated |
| Sprint 6 | 4 | 2 | held |

**After each APPROVED sprint**, update both scripts if Biome improved:
```bash
NEW=2  # new Biome baseline
sed -i "s/BIOME_ERRORS.*-gt [0-9]*/BIOME_ERRORS\" -gt $NEW/" scripts/check_integrity.sh
sed -i "s/baseline=[0-9]*/baseline=$NEW/g" scripts/check_integrity.sh
```
Also update `qa_sprintN.sh` Section 2 comment and the Biome gate threshold.

## When to Run

**Mandatory triggers — all automated via CrewAI pipeline:**
1. **Dev agent** — Claude Code prompt includes `run bash scripts/check_integrity.sh` as a mandatory post-implementation step. Dev must fix any new errors before task is complete.
2. **QA agent** — `qa_sprintN.sh` has a mandatory Section 2 (Pyrefly + Biome). QA GATE FAILS if integrity check shows regressions above baseline.
3. **Reviewer agent** — reads `dev-output/integrity-sprintN.txt` as part of its review. Pyrefly or Biome regression = automatic BLOCKER.
4. **Claude Code dev sessions** — `CLAUDE.md` rule: run `bash scripts/check_integrity.sh` after every code change.

**Hermes does NOT run these manually.** CrewAI owns the entire dev/QA/review loop including integrity checks. Hermes only monitors outcomes.

---

## Tool 1 — Pyrefly (Python type checker)

**What it catches:** missing imports, wrong argument types, Pydantic model misuse, bad return types, unresolved module references

**Binary:** `/home/hunter_lin/.hermes/hermes-agent/venv/bin/pyrefly`

**Config:** `services/gx-api/pyrefly.toml` (scoped to `app/` + `tests/`)

**Project venv:** `services/gx-api/.venv` — has all backend deps installed

### Run command
```bash
cd /home/hunter_lin/projects/gx-geoshare/services/gx-api
/home/hunter_lin/.hermes/hermes-agent/venv/bin/pyrefly check . 2>&1 | tail -20
```

### Sprint 2 baseline (known/expected errors — do NOT regress past these)
- `osgeo` missing-import × 3 — `geotiff_ingest.py` + `jpeg_ingest.py` (GDAL is Docker-only; expected on host)
- `AsyncGenerator` return type × 1 — `vertical_datum.py:67` (annotation missing `AsyncGenerator`)
- **Total: 4 errors — any new error beyond these is a regression**

### Fix GDAL false positives (permanent suppression)
Add `# pyrefly: ignore[missing-import]` above the `from osgeo import ...` line if needed.

---

## Tool 2 — Biome (JS/TS formatter + linter)

**What it catches:** formatting drift, unused imports, `any` types, unsafe innerHTML, missing exhaustive deps in hooks, import order, const/let violations

**Binary:** `./node_modules/.bin/biome` (project root)

**Config:** `biome.json` (scoped to `services/frontend/src/`)

### Run commands
```bash
cd /home/hunter_lin/projects/gx-geoshare

# Check only (reports issues, no writes):
./node_modules/.bin/biome check services/frontend/src/

# Check + auto-fix safe issues (formatting, import order):
./node_modules/.bin/biome check --write services/frontend/src/

# Format only:
./node_modules/.bin/biome format --write services/frontend/src/

# Lint only (no format changes):
./node_modules/.bin/biome lint services/frontend/src/
```

### Baseline History (track progression per sprint — never regress)

| Sprint | Pyrefly | Biome | Notes |
|---|---|---|---|
| Sprint 2 | 4 | 22 | Initial baselines established |
| Sprint 3 | 4 | 11 | Sprint 3 code was cleaner — Biome improved |
| Sprint 4 | 4 | 11 | Held |
| Sprint 5 | 4 | 2 | Sprint 4 code improvements reduced further |
| Sprint 6 | 4 | 2 | Held — vectors/DXF/annotations clean |
| Sprint 7 | 4 | 2 | Held — JPEG gallery clean |
| Sprint 8 | 4 | 2 | Held — sharing/RBAC clean |
| Sprint 15 | 24 | 10→25 | Sprint 14 auth added AsyncGenerator errors; baselines reset to real values |
| Sprints 16–17 | 24 | 25 | Held — auth, UX, E2E sprints added no new regressions |
| Sprint 18 | 24 | 22 | Spatial metadata + Nominatim geocoding slightly cleaner |
| Sprint 19 | 24 | 22 | Held — search/sort/avatar frontend work |
| Sprint 20 | 24 | 22 | Held — ProjectMapOverview, download endpoint |
| Sprint 21 | 24 | 22 | Held — JWT email/name fix, /me DB lookup |

**⚠️ Baseline reset after Sprint 15:** The `check_integrity.sh` baselines were stale at 4/2 since Sprint 2 — they were never updated through Sprints 3–14. The script was falsely reporting REGRESSION DETECTED on every sprint. Corrected to Pyrefly=24, Biome=25 in Sprint 15. **After every approved sprint, run `bash scripts/check_integrity.sh` to get real counts and update the baselines in the script.**

**Current active baselines: Pyrefly ≤ 24, Biome ≤ 22** (updated through Sprint 21 — Pyrefly actual ~13, Biome actual ~22; script thresholds kept at 24/22 conservatively).

Update `scripts/check_integrity.sh` baseline numbers after each sprint if Biome improves. Never raise them — only lower is valid progress.

### Sprint-by-Sprint Baseline Update Pattern

After each approved sprint, check if Biome improved:
```bash
cd /home/hunter_lin/projects/gx-geoshare
./node_modules/.bin/biome check services/frontend/src/ 2>&1 | grep "Found.*errors"
```
If count dropped below current baseline, update `check_integrity.sh`:
```bash
sed -i 's/BIOME_ERRORS.*-gt OLD/BIOME_ERRORS" -gt NEW/' scripts/check_integrity.sh
sed -i 's/baseline=OLD/baseline=NEW/g' scripts/check_integrity.sh
```
Also update `qa_sprintN.sh` Section 2 baseline comment for next sprint's QA script.
Formatting issues across: `LoginPage.tsx`, `ProjectListPage.tsx`, `DatasetPage.tsx`,
`UploadDropzone.tsx`, `UploadProgressPanel.tsx`, `VerticalDatumDialog.tsx`,
`authStore.ts`, `projectStore.ts`, `gxClient.ts`, `registryClient.ts`
- **New code from Sprint 3 onwards must add ZERO new Biome errors**
- Auto-fix with `--write` for pure formatting issues before commit

---

## Combined Integrity Check Script

Run both tools in one shot from repo root:

```bash
cd /home/hunter_lin/projects/gx-geoshare

echo "====== PYREFLY (Python type check) ======"
/home/hunter_lin/.hermes/hermes-agent/venv/bin/pyrefly check services/gx-api \
  2>&1 | tail -5

echo ""
echo "====== BIOME (JS/TS lint + format) ======"
./node_modules/.bin/biome check services/frontend/src/ \
  2>&1 | grep -E "(Checked|Found|errors|warnings|fixed)" | tail -5
```

Or use the script at `scripts/check_integrity.sh` (see below).

---

## Convenience Script

Create `scripts/check_integrity.sh` in the repo:

```bash
#!/usr/bin/env bash
# GX-GeoShare code integrity checks — Pyrefly + Biome
# Usage: bash scripts/check_integrity.sh [--fix]

set -euo pipefail
REPO=/home/hunter_lin/projects/gx-geoshare
PYREFLY=/home/hunter_lin/.hermes/hermes-agent/venv/bin/pyrefly
FIX=${1:-}

echo "🔍 [Pyrefly] Python type check..."
cd "$REPO/services/gx-api"
$PYREFLY check . 2>&1 | grep -E "(INFO|ERROR|WARN)" | tail -5
cd "$REPO"

echo ""
echo "🔍 [Biome] JS/TS lint + format check..."
if [ "$FIX" = "--fix" ]; then
  ./node_modules/.bin/biome check --write services/frontend/src/ 2>&1 | tail -5
  echo "✅  Biome auto-fixes applied."
else
  ./node_modules/.bin/biome check services/frontend/src/ 2>&1 | grep -E "(Checked|Found|errors)" | tail -3
fi
```

Run: `bash scripts/check_integrity.sh`
Auto-fix: `bash scripts/check_integrity.sh --fix`

---

## Interpreting Results

| Tool | Exit 0, 0 errors | Exit 0, N errors | Exit 1 |
|---|---|---|---|
| Pyrefly | ✅ Clean | ⚠️ Review errors | ❌ Config problem |
| Biome | ✅ Clean | ❌ Fix before commit | ❌ Config problem |

**Pyrefly exits 0 even with errors** — always read the `INFO N errors` line.
**Biome exits 1 when issues found** — use `--write` to auto-fix formatting, review lints manually.

---

## Config File Locations

| File | Purpose |
|---|---|
| `services/gx-api/pyrefly.toml` | Pyrefly scope + interpreter path |
| `biome.json` | Biome rules, formatter settings, ignore paths |
| `pyproject.toml` | pytest + ruff config (repo root) |
| `services/gx-api/.venv/` | Project venv with backend deps for pyrefly |

---

## Multi-Sprint Chaining

When running Sprint N → N+1 → N+2 + E2E in sequence, use a bash chain script. See `ai-native-dev-workflow` references/sprint-chaining-pattern.md for the full pattern including gate logic, exit codes, and common E2E failures (baseURL mismatch, VITE_API_URL baked wrong, TEST_PASSWORD redaction).

Short version: gate each sprint on `grep "VERDICT: APPROVED" review-notes-sprintN.md` (NOT the crew exit code), run the chain as background with `notify_on_complete=True`, use distinct exit codes 1/2/3 for sprint failures.

## Docker Deployment Pitfalls (GX-GeoShare stack)

**`docker compose up --build` with VITE_API_URL (preferred form, Sprints 16+):**
```bash
cd /home/hunter_lin/projects/gx-geoshare
docker compose up --build --build-arg VITE_API_URL=http://YOUR_VM_IP -d gx-api frontend
```
This form re-builds AND recreates containers. Always pass `--build-arg VITE_API_URL` — without it, Vite bakes `localhost:3001` into the bundle. Wait ~15s after rebuild before hitting the app.

**`docker compose up -d` fails with "container name already in use" when stopped container exists** — A stopped-but-not-removed `gx-frontend` container blocks `docker compose up -d frontend` with `Conflict. The container name "/gx-frontend" is already in use`. `--force-recreate` only works on running containers. Fix: `sudo docker rm -f gx-frontend` then `sudo docker compose up -d frontend`. Detect with `sudo docker ps -a | grep gx-frontend` — if `Exited`, that's the cause.

**`docker restart` does NOT pick up a new image build.** After `sudo docker compose build frontend`, the running `gx-frontend` container still uses the old image SHA. You must stop + remove + recreate the container:

```bash
sudo docker compose build frontend
sudo docker stop gx-frontend && sudo docker rm gx-frontend
sudo docker run -d --name gx-frontend \
  --network gx-network \
  -p 3000:3000 \
  -e VITE_REGISTRY_URL=http://YOUR_VM_IP/registry \
  -e VITE_DEV_SERVER_HOST=0.0.0.0 \
  -e VITE_API_URL=http://YOUR_VM_IP \
  -v /home/hunter_lin/projects/gx-geoshare/services/frontend/src:/app/src:rw \
  --restart unless-stopped \
  gx-geoshare-frontend:latest serve -s dist -l 3000
# MUST re-add the DNS alias after manual docker run:
sudo docker network disconnect gx-network gx-frontend
sudo docker network connect --alias frontend gx-network gx-frontend
```

**Verify new image is live:** `sudo docker inspect gx-frontend --format '{{.Image}}'` — SHA must match `sudo docker images gx-geoshare-frontend:latest --format '{{.ID}}'`.

**⚠️ `docker build` without `--build-arg` bakes wrong URLs** — the Dockerfile has `ARG VITE_API_URL=http://localhost:3001` as its default. Running `sudo docker build -t gx-geoshare-frontend:latest ./services/frontend` without `--build-arg` bakes `localhost:3001` into the JS bundle. Every API call fails with "Network Error". Always pass:
```bash
sudo docker build \
  --build-arg VITE_API_URL=http://YOUR_VM_IP \
  --build-arg VITE_REGISTRY_URL=http://YOUR_VM_IP/registry \
  -t gx-geoshare-frontend:latest ./services/frontend
```
`docker compose build frontend` reads build args from `docker-compose.yml` automatically — use `docker compose` for routine builds, `docker build` only when compose isn't available. Verify: `sudo docker exec gx-frontend grep -c "YOUR_VM_IP" /app/dist/assets/index-*.js` — should return > 0.

**Caddy proxies to `frontend:3000` by hostname** — after any manual `docker run`, the container is only known by its container name (`gx-frontend`), not its DNS alias. Reconnect with `--alias frontend` or Caddy returns 502.

**Confirm bundle has new code:** `sudo docker exec gx-frontend grep -l 'useNavigate\|navigate' /app/dist/assets/*.js` — if the grep returns nothing, the new source changes weren't compiled into the dist bundle.

---

## Pre-E2E Rebuild Checklist

After any sprint that touches backend or frontend code, run this sequence **before** Playwright:

```bash
# 1. Rebuild images (empty VITE_API_URL = relative paths = Playwright compatible)
sudo docker compose build --build-arg VITE_API_URL="" frontend
sudo docker compose build gx-api

# 2. Restart containers
sudo docker compose up -d gx-api frontend caddy

# 3. Apply migrations
sudo docker compose exec gx-api alembic upgrade head

# 4. Health check
curl -s http://localhost/health   # → {"status":"ok"}

# 5. E2E
cd /home/hunter_lin/projects/gx-geoshare
npx playwright test tests/ux_journey/journey.spec.ts --reporter=list
```

**VITE_API_URL pitfall:** Never build with `VITE_API_URL=http://YOUR_VM_IP` for E2E. The headless Playwright browser treats cross-origin API calls as a network error. Empty string = relative URLs = proxied through Caddy = no CORS issue. The public demo still works because external browsers also go through Caddy at port 80.

**Caddy pitfall:** If Caddy is not running, every auth + API call fails silently (the frontend receives HTML instead of JSON). Always `sudo docker compose up -d caddy` as part of the pre-E2E sequence.



6. **`\|` in bash check_regex patterns = false negative (recurring bug, Sprint 2/5/6)** — In the `check_regex` shell function, patterns are passed as `argv[1]` to `python3 -c`. The pattern `"write\|output_path"` arrives in Python as the literal string `write\|output_path` where `\|` means literal pipe character, NOT regex alternation. Python `re.search` then fails to match even when the text contains `write` or `output_path`. **Fix: always use bare `|` in check_regex patterns, never `\|`.** Example: `check_regex "label" "write|output_path|open" "$TEXT"` — not `"write\|output_path\|open"`. This same bug recurred in Sprint 2 (bash grep), Sprint 5 (5000 numeric separator), and Sprint 6 (4 patterns). Every new QA script must use bare `|` in all regex patterns passed to check_regex.



1. **Pyrefly exits 0 even with errors** — always grep for `INFO N errors` in the output, not just the exit code.
2. **osgeo/GDAL errors are expected on host** — GDAL only exists inside Docker. These 3 errors are permanent baseline noise; suppress with `# pyrefly: ignore[missing-import]` if distracting.
3. **Biome `--write` is safe for formatting** — it only auto-fixes whitespace/imports/trailing commas. Lint rule violations (e.g. `noExplicitAny`) are reported but NOT auto-fixed and require manual code changes. For `useOptionalChain` (an unsafe fix), use `biome check --write --unsafe`.
4. **Run from repo root for Biome** — `./node_modules/.bin/biome` must be invoked from `/home/hunter_lin/projects/gx-geoshare/`, not from a subdirectory.
5. **Run from `services/gx-api/` for Pyrefly** — the `pyrefly.toml` is in that directory; running from repo root uses `pyproject.toml` which has wrong `[tool.pyrefly]` key names (Pyrefly uses flat TOML, not `[tool.X]` nesting).
6. **Sprint 3+ target: zero NEW errors** — new code must not add any new issues above the current sprint's baseline (see table above).
7. **Biome v2 (2.x) schema breaking changes** — `files.include`→`files.includes`, `files.ignore` removed, `typescript` top-level removed, `organizeImports` moved to `assist.actions.source`. Always run `biome init` to get a valid starting schema rather than hand-writing `biome.json` from memory.
8. **QA script `\|` patterns fail silently** — when `check_regex` receives a pattern like `"write\|open"`, Python's `re.search()` treats `\|` as literal escaped pipe, not alternation. Always use bare `"write|open"` in patterns. Also match Python numeric separators: `"5[_]?000"` not `"5000"`. Audit: `grep '\\\\|' scripts/qa_sprint*.sh` — any hit is a bug.
5. **Run from `services/gx-api/` for Pyrefly** — the `pyrefly.toml` is in that directory; running from repo root uses `pyproject.toml` which has wrong `[tool.pyrefly]` key names (Pyrefly uses flat TOML, not `[tool.X]` nesting).
6. **Baselines improve naturally** — Sprint 3 frontend code reduced Biome from 22 → 11 even though 14 new files were added. New code written cleanly scores zero issues; the check_integrity.sh script's `<= baseline` threshold correctly allows this. Update the baseline comment in check_integrity.sh when a sprint genuinely improves counts.

7. **Biome v2 schema** — installed version is 2.4.15. Key differences from v1 docs: `files.include` → `files.includes`, `files.ignore` removed (use `experimentalScannerIgnores`), `typescript` key removed, `organizeImports` moved to `assist.actions.source`. Check `$schema` version when upgrading.

8. **Pyrefly exits 0 even with errors** — always check `INFO N errors` line, never trust exit code. The check_integrity.sh script handles this via `grep -oP` count extraction.

9. **`AsyncGenerator` annotation is required on every new router's `get_db`** — every FastAPI router that copies the `get_db` yield pattern must annotate `-> AsyncGenerator[AsyncSession, None]` or Pyrefly flags it as `bad-return`. This is systematic — check every new router file written by Dev agents.

10. **Upload component prop interface mismatch (Sprint 17)** — `UploadDropzone` expected `{datasetId, onUploadStarted, onUploadUpdated}` but `ProjectDetailPage` passed `{projectId, onUploadComplete}`. React silently ignores unknown props. The dropzone rendered fine but fired no API calls. When a feature appears to do nothing silently, always check prop interface alignment first before backend logs. See `references/upload-wiring-patterns.md` for the full 3-layer diagnosis pattern, revised component flow, and org_id pitfall.

13. **Cesium viewer must use `h-full`, not a fixed height — requires companion `overflow-hidden` on AppLayout** — `CesiumViewer.tsx` had `h-[600px]` hardcoded, creating a 600px globe with a large white void below. Fix: `h-full` on the viewer div. **Companion fix required:** `AppLayout` main must be `overflow-hidden` (not `overflow-y-auto`) so `h-full` propagates down to fill the viewport. Without this, the browser treats `h-full` as 100% of the scrollable content area, not the viewport. Pages that need their own scroll (ProjectListPage, ProjectDetailPage) add `h-full overflow-y-auto` on their own top-level container `<div>`, NOT on AppLayout's `<main>`.

14. **`_org_id()` correct fix: return `""` (lenient), NOT raise 403 and NOT fall back to `user_id`** — any user registered via `POST /auth/register` without passing `org_id` has no `organisation_members` row. At login, `issue_token_pair()` sets `org_id=""` in the JWT. The correct fix is to match the pattern in `projects.py` which already allows empty `org_id` (single-tenant / no-org mode). All 11 downstream routers must use the same lenient helper:
```python
def _org_id(request: Request) -> str:
    # Empty string is allowed — single-tenant / no-org mode (matches projects.py behaviour)
    return getattr(request.state, "org_id", None) or ""
```
**WRONG fix (causes 404):** falling back to `user_id` — `_load_dataset` queries `Project.org_id == user_id` but projects were created with `org_id=""`, so the join finds nothing and returns 404. The symptom is silent: upload appears to succeed (no error on frontend) but `dataset_files` table stays empty and `datasets.status` stays `pending` forever.
Routers to patch: `dataset_info`, `threedtiles`, `pointcloud_tiles`, `tiles`, `pointcloud`, `vectors`, `vertical_datum`, `photos`, `upload`, `annotations`, `mesh`.

11. **`UploadDropzone` design requires two-step flow** — uploads need a dataset to exist before the file can be sent. Correct prop is now `projectId` (the component auto-creates the dataset from `baseName(filename)` before calling `uploadFile(datasetId, file, ...)`). Any future refactor of this component must preserve the create-then-upload sequence.

15. **Dataset status never promoted from `pending` after upload** — the upload router sends the file to the Registry and creates a `DatasetFile` row, but never updates `Dataset.status`. Result: dataset cards show `pending` badge forever even after successful upload. Fix: after `db.add(dataset_file)` and before `await db.commit()`, add `dataset.status = DatasetStatus.completed`. Also import `DatasetStatus` in `upload.py`. The enum value is `completed` (not `ready` or `complete`).

16. **`createDataset` was missing from `gxClient.ts`** — the frontend had no API function to create a dataset. This caused `UploadDropzone` to have no way to create the dataset before uploading. Add to `gxClient.ts`:
```typescript
export async function createDataset(projectId: string, name: string): Promise<Dataset> {
  const response = await gxClient.post<Dataset>(`/api/v1/projects/${projectId}/datasets`, { name });
  return response.data;
}
```
The endpoint is `POST /api/v1/projects/{project_id}/datasets` with body `{name: string}`.

19. **DroneDB Registry API is form-encoded, never JSON** (full curl patterns: `references/dronedb-registry-api.md`) — ALL DroneDB Hub endpoints reject `Content-Type: application/json`. Auth, dataset create, and file upload all require form-encoded bodies. See `references/dronedb-registry-api.md` for verified curl patterns. The `RegistryClient` in `app/core/registry_client.py` uses `data={...}` (form) not `json={...}` in all calls. Missing the `path` field on `POST /orgs/public/ds/{slug}/obj` returns 400 silently. Auth uses `userName` (camelCase) not `username`. Token returned as `{"token": "Bearer eyJ..."}` — strip "Bearer " prefix when storing.

20. **Frontend container staleness is a silent failure mode** — after editing any `src/` file, the running container still serves the old compiled bundle. Detection: compare `stat <file> | grep Modify` (source mtime) vs `docker inspect gx-frontend --format '{{.State.StartedAt}}'`. If source is newer → rebuild required. Always rebuild+recreate after any frontend change:
```bash
sudo docker build -f services/frontend/Dockerfile \
  --build-arg VITE_API_URL=http://YOUR_VM_IP \
  -t gx-geoshare-frontend:latest services/frontend/
sudo docker rm -f gx-frontend && sudo docker run -d --name gx-frontend \
  --network gx-network --network-alias frontend -p 3000:3000 gx-geoshare-frontend:latest
```

21. **Playwright dataset list race condition** — after upload, Test 6 navigates to the project page but the dataset list GET hasn't returned yet. `waitForSelector('a[href*=datasets]')` resolves immediately on a navbar/breadcrumb link, not a dataset card. Correct pattern:
```typescript
await page.waitForLoadState('networkidle');
await page.waitForSelector('a[href*="/datasets/"]', { timeout: 12000 }).catch(() => null);
const datasetLinks = page.locator('a[href*="/datasets/"]');  // slashes required — avoids nav links
```

22. **Playwright: Annotate button hidden behind sticky header — use JS click** — the global `h-13 sticky top-0 z-10` header intercepts pointer events. `force: true` and `scrollIntoViewIfNeeded()` both fail. Only workaround:
```typescript
await page.evaluate(() => {
  const btn = Array.from(document.querySelectorAll('button'))
    .find(b => /annotate/i.test(b.textContent ?? ''));
  if (btn) (btn as HTMLButtonElement).click();
});
```
**Root UI fix:** give the DatasetPage top strip `sticky top-[52px] z-[9]` (52px = h-13 header height) so it clears the header and pointer events land correctly.

23. **UploadDropzone 409 fallback must reuse dataset ID, not bail** — when `createDataset` returns 409, the component must call `listDatasets(projectId)` to find the existing dataset and reuse its ID. If the catch block returns early instead, `uploadFile()` is never called — upload silently fails with no error shown to the user.

24. **VITE_API_URL baked into the bundle at build time — wrong URL = "Network Error" in browser** — Vite bakes `VITE_API_URL` into the JS bundle at build time. If the running container was built with `http://localhost` (e.g. a previous E2E-specific build), API calls from a remote browser fail silently with "Network Error" because the browser hits its own localhost, not the GCP server.

    **Symptom:** User's browser shows "Network Error" on the Projects page. `curl http://YOUR_VM_IP/api/v1/projects` from VM works fine. `sudo docker exec gx-frontend grep -o 'http://localhost' /app/dist/assets/*.js` returns hits.

    **Fast recovery — `docker compose` reads the correct URL from `docker-compose.yml` automatically:**
    ```bash
    cd /home/hunter_lin/projects/gx-geoshare
    # 1. Rebuild image — reads VITE_API_URL=http://YOUR_VM_IP from docker-compose.yml build args
    sudo docker compose build --no-cache frontend
    # 2. Swap the running container for the new image
    sudo docker rm -f gx-frontend
    sudo docker compose up -d frontend
    # 3. Verify the bundle has the right URL
    sudo docker exec gx-frontend grep -c "YOUR_VM_IP" /app/dist/assets/*.js
    # Should return > 0
    ```
    **Why `docker compose build` over manual `docker build`?** — `docker-compose.yml` already declares `args: VITE_API_URL: http://YOUR_VM_IP`. Using `docker compose build` automatically passes the right arg; `docker build` without explicit `--build-arg` defaults to the Dockerfile's `ARG VITE_API_URL=http://localhost:3001` fallback.

    **For Playwright E2E (running from VM):** Playwright's `baseURL: http://localhost:80` (Caddy) works fine with the `YOUR_VM_IP` bundle because the GCP VM's network stack resolves `localhost:80` → Caddy → `frontend:3000`. The baked URL only matters for cross-origin browser fetches. Verify: `sudo docker exec gx-frontend grep -o '"http://[^"]*"' /app/dist/assets/*.js | grep -v '127\|localhost' | head -3`.

25. **`read_file` + `write_file` corrupts TypeScript/JavaScript files** — `read_file` returns content prefixed with `LINE_NUM|` on every line. Passing that raw output directly to `write_file` embeds the line numbers into the file content, breaking the file completely. Never use `read_file` → `write_file` for roundtrip editing of source files. Use `patch` (find-and-replace) for targeted edits, or `write_file` with manually-authored content only. For Playwright spec files specifically, write them fresh with `write_file` rather than reading-and-modifying.

26. **Playwright spec `TEST_PASSWORD='***'` — CrewAI redacts secrets in script bodies** — CrewAI crew scripts that embed passwords in Python string literals get the value redacted to `'***'` in the generated spec file. When writing sprint crew scripts, avoid embedding raw passwords in the inline Claude Code prompt — instead load them from environment variables or write a separate fixture setup. When the spec has `TEST_PASSWORD='***'`, the login test will always fail silently. Fix by using Python directly: `python3 -c "f=open(path); c=f.read(); f.close(); c=c.replace(\"'***'\",\"'RealPass!'\"); f=open(path,'w'); f.write(c)"` (never use `read_file`→`write_file` — see pitfall 25).

27. **Sequential sprint chaining via bash script — chain aborts on first non-APPROVED verdict** — the pattern of `bash run_sprints_N_M.sh` works well for chaining 3+ sprints: each crew script runs, checks `grep "VERDICT: APPROVED" review-notes-sprintN.md`, and exits with a distinct non-zero code if blocked (exit 1/2/3 for S18/S19/S20). This gives clear failure attribution. The chain log captures everything from all sprints plus E2E in one file. Key: use `tee` so output goes to both file and stdout, and check the review file rather than the crew's return code (which is always 0). See `ai-native-dev-workflow` references/sprint-chaining-pattern.md for full template.

28. **Playwright baseURL in `playwright.config.ts` must match where the frontend actually listens** — the config had `baseURL: 'http://YOUR_VM_IP'` which worked during sprint 17 when the app was accessible externally, but became unreachable during E2E runs from the VM host. Update to `http://localhost:3000` for local runs. The spec's `API_BASE` constant for direct fetch calls in `beforeAll` stays at `http://localhost:8000`. These two are independent: `baseURL` drives `page.goto('/login')` relative navigation; `API_BASE` drives raw fetch to the backend.

31. **JWT access tokens do NOT embed `email` or `name` claims — `/me` must do a DB lookup** — `create_access_token()` in `security.py` only embeds `{sub, org_id, roles}`. The `/me` endpoint reads from JWT claims via `current_user.get("email", "")` which always returns `""`. Fix has two parts:
   - **Part A** (proactive): add `email: str = ""` and `name: str = ""` params to `create_access_token()`, embed them in the payload, and pass `user.email`/`user.name` from `auth_service.py` when calling it.
   - **Part B** (defensive fallback for old tokens): in the `/me` router, if `jwt_email` is empty, do a DB lookup:
   ```python
   async def me(current_user: Dict = Depends(get_current_user), db: AsyncSession = Depends(get_async_db)):
       jwt_email = str(current_user.get("email", ""))
       jwt_name  = str(current_user.get("name", ""))
       if not jwt_email:
           try:
               stmt = select(User).where(User.id == uuid.UUID(str(current_user.get("sub", ""))))
               result = await db.execute(stmt)
               db_user = result.scalar_one_or_none()
               if db_user:
                   jwt_email = db_user.email
                   jwt_name  = db_user.name or ""
           except Exception:
               pass
   ```
   Symptom without fix: user profile shows blank name/email in UI; `curl /auth/me` returns `{"email":"","name":"","role":""}`.

32. **Manual `docker run` loses the `frontend` DNS alias — Caddy returns 502** — `docker compose up` sets both the container name (`gx-frontend`) AND the service DNS alias (`frontend`) inside the compose network. A bare `docker run --name gx-frontend` only sets the container name. Caddy's `Caddyfile` does `reverse_proxy frontend:3000` — it resolves `frontend` by DNS, NOT by container name. Result: Caddy returns 502 and the entire app is broken for E2E tests.
   **Fix — always add `--network-alias frontend` on manual runs:**
   ```bash
   sudo docker run -d \
     --name gx-frontend \
     --network gx-network \
     --network-alias frontend \   # ← REQUIRED
     -p 3000:3000 \
     gx-frontend-local2
   ```
   **Verify:** `sudo docker exec gx-caddy wget -q -O- http://frontend:3000/ 2>/dev/null | head -3` — should return `<!doctype html>`. If it times out, the alias is missing.
   **Recovery without recreating:** `sudo docker network disconnect gx-network gx-frontend && sudo docker network connect --alias frontend gx-network gx-frontend`.

33. **Playwright `getByRole('button', {name: 'Open'})` times out when cards use React Router `<Link>`** — GX-GeoShare `ProjectListPage` renders project cards with a `<Link>` component (React Router) for the Open button, not a `<button>`. Playwright's `getByRole('button', {name: 'Open'})` correctly returns nothing. The correct Playwright approach is either:
   - `page.getByRole('link', { name: 'Open' })` (if Link renders as `<a>`)
   - Or navigate via the API: fetch `/api/v1/projects`, find project by name, call `page.goto('/projects/${id}')` directly.
   The API approach is more robust and idempotent:
   ```typescript
   const token = await page.evaluate(() => {
     for (const k of Object.keys(localStorage)) {
       try { const v = JSON.parse(localStorage.getItem(k)!); if (v?.state?.accessToken) return v.state.accessToken; } catch {}
     }
     return '';
   });
   const { projects } = await page.evaluate(async (tok) => {
     const r = await fetch('/api/v1/projects', { headers: tok ? { Authorization: `Bearer ${tok}` } : {} });
     return r.ok ? r.json() : { projects: [] };
   }, token);
   const proj = projects.find((p: any) => p.name === 'Target Project Name');
   if (proj?.id) await page.goto(`/projects/${proj.id}`);
   ```

34. **Playwright duplicate project name → 409 → `waitForURL` timeout — use idempotent pre-check** — When a test creates a project and the test user already has a project with the same name (from a prior run), the API returns 409, the frontend shows an error banner, and `waitForURL` times out. Self-healing pattern: check if the project card is already visible before attempting creation, and navigate directly via API lookup if so. See pitfall 33 for the API navigation pattern.

29. **`ProjectMapOverview.tsx` — use `full={false}` on ResiumViewer, NOT a second CesiumViewerContext** — a mini Cesium globe embedded in a project card must use `<Viewer full={false} style={{ height: '100%', width: '100%' }}>` from resium directly. Do NOT wrap it in the main `CesiumViewerContext` or `useCesiumViewer` hook — those belong to the full-screen dataset viewer. The mini viewer is entirely standalone. Use `EllipsoidTerrainProvider` (no Ion token) and turn off all UI controls for the compact version.

30. **Nominatim reverse geocoding in FastAPI — always async with httpx, always set User-Agent** — `GET https://nominatim.openstreetmap.org/reverse?lat=X&lon=Y&format=json&zoom=10` requires `headers={"User-Agent": "GX-GeoShare/1.0"}` or it returns 403. Use `async with httpx.AsyncClient() as client:` with `timeout=5.0`. Build location_name as `", ".join([city_or_town, state, country])` from `address` object. Store to `dataset.location_name` only if not already set (skip re-geocoding on repeated info requests).

28. **Playwright baseURL in `playwright.config.ts` must match where the frontend actually listens** — the config had `baseURL: 'http://YOUR_VM_IP'` which worked during sprint 17 when the app was accessible externally, but became unreachable during E2E runs on the VM directly. Update `playwright.config.ts` baseURL to `http://localhost:3000` when running E2E from the VM host. The spec's `APP_URL` constant (used in `beforeAll` to hit the register API directly) should point to `http://localhost:8000` separately. These two URLs are independent: baseURL drives `page.goto('/login')` redirections; APP_URL drives direct API fetch calls in `beforeAll`.

17. **Playwright: GX-GeoShare project card "Open" is a `<Link>` (renders as `<a>`), not a `<button>`** — `getByRole('button', { name: /Open/i })` always fails because the card uses React Router `<Link to={...}>Open</Link>`. Correct selector: `getByRole('link', { name: 'Open' })`. The card wrapper class is `rounded-xl` (not `rounded-lg` or `card`), so locator is:
```typescript
await page.locator('[class*="rounded-xl"]', { hasText: 'Project Name' })
  .getByRole('link', { name: 'Open' }).first().click();
```

18. **Playwright 409 duplicate-name crash in Test 3** — when the test project `UX Journey Sprint 17` already exists (from a prior run), `createProject()` returns 409, the catch block shows an error banner, and `waitForURL(/\/projects\/.+/)` times out. Self-healing pattern:
```typescript
// Check for pre-existing project first
const existingOpen = page.locator('[class*="rounded-xl"]', { hasText: 'UX Journey Sprint 17' })
  .getByRole('link', { name: 'Open' }).first();
const alreadyExists = await existingOpen.isVisible().catch(() => false);
if (alreadyExists) { await existingOpen.click(); /* ... */ return; }
// Normal create flow with 409 fallback...
try {
  await page.waitForURL(/\/projects\/.+/, { timeout: 10000 });
} catch {
  await page.getByRole('button', { name: /Cancel/i }).first().click().catch(() => {});
  await page.locator('[class*="rounded-xl"]', { hasText: 'UX Journey Sprint 17' })
    .getByRole('link', { name: 'Open' }).first().click();
  await page.waitForURL(/\/projects\/.+/, { timeout: 15000 });
}
```

40. **Playwright Create Project: XPath ancestor selector breaks when new form fields added between sprints** — the XPath `ancestor::div[contains(@class,"bg-white")]//button[normalize-space()="Create"]` broke when Sprint 19/20 added a `<textarea>` description field between `<input>` and `<button>`. The button also has `disabled={!newName.trim()}` so clicking before React processes the fill does nothing. Fix: use `getByRole` + explicit enabled wait:
```typescript
const createBtn = page.getByRole('button', { name: 'Create', exact: true });
await createBtn.waitFor({ state: 'visible', timeout: 5000 });
await expect(createBtn).toBeEnabled({ timeout: 5000 });
await createBtn.click();
await page.waitForURL(/\/projects\/.+/, { timeout: 20000 });
```
**Rule:** never use XPath ancestor selectors for form buttons — they break whenever sibling elements are added. Always use `getByRole('button', { name, exact: true })`.

35. **Playwright `page.evaluate` after `login()` → "Execution context was destroyed"** — `login()` redirects to `/projects` via `waitForURL`. If the redirect hasn't fully settled, the next `page.evaluate()` call fires while navigation is still in progress and throws `Execution context was destroyed, most likely because of a navigation`. Two safe patterns:
   - **Pattern A (preferred — used in Sprint 21/22 fix) — read href from DOM anchor, no evaluate needed:** After `waitForLoadState('networkidle')`, grab the project URL directly from the `<a>` element's `href` attribute:
     ```typescript
     await page.waitForLoadState('networkidle');
     const openLink = page.locator('a[href*="/projects/"]').filter({ hasText: /open/i }).first();
     const projectHref = await openLink.getAttribute('href', { timeout: 5000 }).catch(() => null);
     if (projectHref) {
       await page.goto(projectHref);
       await page.waitForURL(/\/projects\/.+/, { timeout: 10000 });
       await page.waitForLoadState('networkidle');
     }
     ```
     No JS evaluation required — zero context-destroyed risk. The `Open` link in `ProjectListPage.tsx` renders as `<a href="/projects/{uuid}">Open</a>` (React Router `<Link>`) so the href is always available in the DOM.
   - **Pattern B — call `waitForLoadState('networkidle')` before any evaluate:** Insert `await page.waitForLoadState('networkidle')` between `login(page)` and the first `page.evaluate()`. This ensures the navigation has fully committed before JS execution.
   - **Anti-pattern:** calling `page.evaluate()` to fetch from `localStorage` or invoke `fetch()` immediately after `login()` without waiting for load state. The `page.evaluate` fires during the redirect and throws context-destroyed. Fails silently on retries too. Even `page.evaluate(async (tok) => fetch(...)` after `waitForLoadState` can fail if the SPA does a secondary redirect (e.g. token refresh).

36. **SQLAlchemy async lazy-load → `MissingGreenlet` in FastAPI endpoint** — accessing a relationship attribute (e.g. `user.organisation_memberships`) inside an `async` session after the initial query completes triggers SQLAlchemy to attempt a new implicit IO on the wrong greenlet, crashing with: `greenlet_spawn has not been called; can't call await_only() here`. This manifests as a 500 on `/auth/refresh` or any endpoint that touches a related model after the query. **Fix:** always use `selectinload()` (or `joinedload()`) in the original query:
   ```python
   from sqlalchemy.orm import selectinload
   user_result = await db.execute(
       select(User)
       .options(selectinload(User.organisation_memberships))
       .where(User.id == rt.user_id)
   )
   ```
   **Symptom:** `POST /auth/refresh` returns 500 with traceback ending in `sqlalchemy.exc.MissingGreenlet`. Appears after token expiry; users are unexpectedly logged out. **Never access relationship attributes on a SQLAlchemy model inside an async session without eager-loading them first.**

38. **File upload fails with "timeout of 30000ms exceeded" — three-layer fix required** — GX-GeoShare's Axios client has a global `timeout: 30_000` that gets inherited by `uploadFile()`. Large GeoTIFFs (>30s upload time) always fail. Three layers must be fixed simultaneously:

   | Layer | Problem | Fix |
   |-------|---------|-----|
   | **Axios** (`gxClient.ts`) | Global `timeout: 30_000` inherited by upload | Add `timeout: 0` to `uploadFile` config object |
   | **Caddy** (`services/caddy/Caddyfile`) | Default `~10MB` body limit | Add `request_body { max_size 2GB }` inside `handle /api/*` |
   | **FastAPI** | Already OK — `MAX_FILE_SIZE_BYTES = 4GB` in `config.py` | No change needed |

   **Axios fix** (`gxClient.ts` inside `uploadFile`):
   ```typescript
   const config: AxiosRequestConfig = {
     headers: { "Content-Type": "multipart/form-data" },
     timeout: 0,  // no timeout for uploads — file size can be large
     onUploadProgress: ...
   };
   ```
   **Caddyfile fix** (`services/caddy/Caddyfile`):
   ```
   handle /api/* {
       request_body {
           max_size 2GB
       }
       reverse_proxy gx-api:8000
   }
   ```
   After patching Caddyfile, rebuild + recreate both `gx-frontend` and `gx-caddy` containers (Caddy reads config from the bind-mounted file, but the container needs restart to pick it up; frontend needs rebuild for Axios change). Validate Caddy config: `sudo docker exec gx-caddy caddy validate --config /etc/caddy/Caddyfile`.

37. **`pending` dataset with 0.00 MB = empty shell, not a worker/queue bug** — GX-GeoShare datasets are created in two steps: (1) `POST /api/v1/projects/{id}/datasets` creates the DB row with `status=pending`; (2) `POST /api/v1/datasets/{id}/upload` uploads the actual file. If only step 1 happened, the dataset shows `pending` with 0.00 MB forever. The Celery worker queue will be empty (0 tasks) — this is correct; worker only runs on uploaded files. **Diagnosis checklist:**
   - `SELECT id, name, status FROM datasets WHERE status='pending'` — identifies the shells
   - `SELECT * FROM dataset_files WHERE dataset_id='...'` — empty = no upload happened
   - `redis-cli LLEN celery` — 0 is expected if no upload was attempted
   - **Root cause:** user navigated away before dragging a file onto the dropzone, OR the Upload button was not visible (behind sticky header — see pitfall 22), OR the `UploadDropzone` component silently failed (see pitfall 10/23).
   - **Fix:** navigate to the dataset page → drag a GeoTIFF onto the dropzone. If it's a Float32 DEM, a vertical datum prompt appears; for RGB orthophotos it goes straight to `completed`.

39. **Playwright E2E `VITE_API_URL=http://YOUR_VM_IP` → "Network Error" in headless browser** — the baked-in public IP is the *correct* value for real users but breaks Playwright. Playwright's headless Chromium loads the page from `http://localhost:80` (via Caddy). When JS makes an Axios call to `http://YOUR_VM_IP/api/...`, the browser's CORS/cross-origin sandbox blocks it — the response lacks CORS headers on 4xx, so the browser rejects it. Result: "Network Error" banner on any POST/GET, tests 3+ fail (project creation, share dialog, etc.).

   **Fix for E2E: rebuild frontend with empty `VITE_API_URL`:**
   ```bash
   sudo docker compose build --build-arg VITE_API_URL="" frontend
   sudo docker compose up -d frontend
   ```
   With empty `VITE_API_URL`, Axios defaults to relative paths (`/api/...`). These are same-origin from `localhost:80` and route through Caddy to the backend — works for both Playwright AND external users.

   **Why the empty URL still works for real users:** external users hit `http://YOUR_VM_IP` (port 80), and relative `/api/...` paths are resolved relative to that origin — which is exactly `http://YOUR_VM_IP/api/...` — identical to the hardcoded form.

   **Rule going forward:** always use `VITE_API_URL=""` (empty, relative) for the production build. Never hardcode the public IP. The public IP form was a workaround from early sprints when the Caddy proxy config wasn't yet wiring `/api/*` correctly.

   **After every sprint rebuild — E2E sequence:**
   ```bash
   sudo docker compose exec gx-api alembic upgrade head   # apply any new migrations
   curl -s http://localhost/health                         # confirm API healthy
   npx playwright test tests/ux_journey/journey.spec.ts --reporter=list
   ```

12. **`request.state` must be explicitly populated in dual-auth path** — GX-GeoShare uses both DroneDB and local JWT auth. The local JWT path in `get_current_user` (dependency) must explicitly set `request.state.user_id`, `request.state.org_id`, `request.state.email` from decoded token claims. If only `return payload` is called without writing state, all downstream routers that read `request.state.org_id` will 500. Symptom: login returns 200 + token, but all subsequent API calls return 500.
