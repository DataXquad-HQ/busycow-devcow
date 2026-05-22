# Upload & Container Pitfalls — GX-GeoShare / Geospatial Platforms

Session learnings from Sprint 18–22 and live debugging.

---

## Upload Timeout: Three-Layer Fix

**Symptom:** User sees "timeout of 30000ms exceeded" when uploading DOM/DSM GeoTIFFs.

**Root cause:** Axios global `timeout: 30_000` is inherited by `uploadFile()`. Caddy also has a default ~10MB body limit.

**All three layers must be fixed together:**

| Layer | Problem | Fix |
|-------|---------|-----|
| Axios (`gxClient.ts`) | Global `timeout: 30_000` inherited | Add `timeout: 0` to `uploadFile`'s own config object |
| Caddy (`services/caddy/Caddyfile`) | Default ~10MB body limit | Add `request_body { max_size 2GB }` inside `handle /api/*` |
| FastAPI (`config.py`) | Usually fine | `MAX_FILE_SIZE_BYTES = 4 * 1024 * 1024 * 1024` |

**Axios fix:**
```typescript
const config: AxiosRequestConfig = {
  headers: { "Content-Type": "multipart/form-data" },
  timeout: 0, // no timeout for uploads — file size can be large
  onUploadProgress: ...
};
```

**Caddyfile fix:**
```
handle /api/* {
    request_body {
        max_size 2GB
    }
    reverse_proxy gx-api:8000
}
```

**After Caddyfile change:** `sudo docker rm -f gx-caddy && sudo docker compose up -d caddy`

**Validate:** `sudo docker exec gx-caddy caddy validate --config /etc/caddy/Caddyfile`

---

## Dataset Stuck at "Pending" — Diagnosis Flowchart

**Symptom:** Dataset shows `pending` with 0.00 MB, nothing in Celery queue.

This is almost always an **empty shell** (dataset row created, file never uploaded), NOT a worker bug.

**Diagnosis:**
```sql
-- Check for empty shells
SELECT id, name, status FROM datasets WHERE status='pending';
-- Check if any files were uploaded
SELECT * FROM dataset_files WHERE dataset_id='<uuid>';
-- Check Celery queue
redis-cli LLEN celery  -- 0 = no tasks, expected if no upload happened
```

**Root causes in order of frequency:**
1. User created dataset record but never dropped a file onto the dropzone
2. Upload button hidden behind sticky header (see Playwright pitfall 22)
3. `UploadDropzone` 409 fallback returns early instead of reusing dataset ID
4. Upload timed out (see three-layer fix above)

**Note for DOM/DSM files (Float32 single-band GeoTIFF):** upload returns `202 awaiting_vertical_datum` — dataset stays `pending` until user selects vertical datum in the dialog. This is correct behaviour, not a bug.

---

## `docker compose up -d` Blocked by Stopped Container

**Symptom:** `Error response from daemon: Conflict. The container name "/gx-frontend" is already in use by container "a6d2b03..."`

**Cause:** Container was stopped but not removed. `docker compose up -d --force-recreate` only works on running containers.

**Fix:**
```bash
sudo docker rm -f gx-frontend        # removes regardless of running/stopped state
sudo docker compose up -d frontend
```

**Detect first:** `sudo docker ps -a | grep gx-frontend` — if `Exited`, this is the cause.

**Prevention:** Always use `sudo docker rm -f <name>` before `docker compose up -d` when you know the container state may be inconsistent.

---

## SQLAlchemy `MissingGreenlet` on `/auth/refresh` 

**Symptom:** `POST /auth/refresh` returns 500. Users silently get logged out after token expiry.

**Root cause:** `user.organisation_memberships` accessed after async query completes triggers lazy-load in wrong greenlet.

**Fix:** Always use `selectinload()` when loading User that will have relationships accessed downstream:
```python
from sqlalchemy.orm import selectinload

user_result = await db.execute(
    select(User)
    .options(selectinload(User.organisation_memberships))
    .where(User.id == rt.user_id)
)
user = user_result.scalar_one_or_none()
```

Apply to: `register_user`, `authenticate_user`, `refresh_token_pair`, any endpoint that calls `issue_token_pair()`.

**Never use `await db.refresh(user)` on a model with lazy relationships** — it re-loads scalar columns but NOT relationships, then accessing the relationship triggers lazy-load → `MissingGreenlet`.

---

## CrewAI PRD Crew: `output_file=` Paths Fail Silently

**Symptom:** Crew exits with code 1; `output/` directory is empty even though agents produced full content.

**Root cause:** CrewAI writes `output_file=` relative to the working directory at crew execution time, not the absolute path passed. If the venv activation changes cwd, the write fails silently.

**Recovery:** Extract content from the process log JSON directly:
```python
import json, re

with open('/tmp/hermes-results/<toolu_id>.txt') as f:
    d = json.load(f)
text = d['output']

# Find agent Final Answer blocks (crew output format)
fa_positions = [m.start() for m in re.finditer(r'✅ Agent Final Answer', text)]
# Extract content after each block header (~200 chars for the box)
# Content starts at first "# " heading
for pos in fa_positions:
    segment = text[pos + 200:]
    content_start = segment.find('# ')
    content = segment[content_start:next_pos]  # trim to next block
```

**Best practice:** Use absolute paths for `output_file=` AND extract from process log as backup. Always check `ls output/` before trusting crew success.
