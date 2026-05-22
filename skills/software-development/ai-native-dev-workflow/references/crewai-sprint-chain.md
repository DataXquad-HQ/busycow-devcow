# CrewAI Sequential Sprint Chain — Approval-Gated Pattern

Used when user says "run sprints 18, 19, 20 and then E2E" or any multi-sprint chain.

## Related References

- `references/crewai-tool-pitfalls.md#2b` — backstory size limit + `ValueError: Invalid response from LLM call - None or empty` fix
- `references/crewai-tool-pitfalls.md#6` — **page-file gap**: agents write components but miss page wrappers (S12/S13 pattern)
- `references/new-project-sprint-scaffold.md` — PRD→MVP 8-sprint scaffold: script structure, entity-to-sprint mapping, Sprint 1 529-fallback, Vite subpath + React Router basename, TypeScript type shape pitfalls

**Never batch all sprints at once.** Each sprint must be individually approved before the next fires.

## Hermes Execution Steps

1. **Run sprint N** as background process with `notify_on_complete=True`
2. **On completion** — check verdict: `tail -5 dev-output/review-notes-sprintN.md`
3. **If `VERDICT: APPROVED`** → immediately fire `crew_sprintN+1.py`
4. **If `VERDICT: BLOCKED`** → stop, report blockers to user, wait for instructions
5. **After final sprint** → rebuild containers → migrate → E2E

## Commands

```bash
# Run sprint
cd /home/hunter_lin/projects/<project>
source /home/hunter_lin/.hermes/hermes-agent/venv/bin/activate
python crew_sprint18.py 2>&1

# Check verdict
tail -10 dev-output/review-notes-sprint18.md
# look for: "VERDICT: APPROVED" or "VERDICT: BLOCKED"

# Rebuild after backend sprints (REQUIRED before E2E)
sudo docker compose build --build-arg VITE_API_URL="" frontend
sudo docker compose build gx-api
sudo docker compose up -d gx-api frontend
sudo docker compose exec gx-api alembic upgrade head

# E2E
npx playwright test tests/ux_journey/journey.spec.ts --reporter=list
```

## Pitfalls

### vite-plugin-cesium + Caddy handle_path — double dist layer

**Symptom:** `/infra/cesium/Cesium.js` returns `200` but body is the SPA's `index.html`.
Console errors: `Cesium is not defined`, `Unexpected token '<'`. App crashes before login form renders.

**Root cause:** `vite-plugin-cesium` with `base: '/infra/'` outputs Cesium static files into
`dist/infra/cesium/Cesium.js`. Caddy's `handle_path /infra/*` strips the `/infra` prefix before
file serving — so it looks for `cesium/Cesium.js` in `/srv/infra-inspect/`, but the file is
actually at `/srv/infra-inspect/infra/cesium/Cesium.js`. `try_files` falls through to `index.html`.

**Fix — double rsync:**
```bash
# Sync the whole dist first (index.html, assets/, favicon.svg, etc.)
rsync -a --delete /path/to/project/dist/ /path/to/caddy/infra-inspect/

# Then also sync dist/infra/ contents INTO caddy root (so cesium/ is at the right level)
rsync -a /path/to/project/dist/infra/ /path/to/caddy/infra-inspect/
```

After this: `/srv/infra-inspect/cesium/Cesium.js` exists and Caddy serves it correctly.

**Verify:** `curl -s http://<host>/infra/cesium/Cesium.js | head -3`
Should start with `/** @license` not `<!doctype html>`.

### Hermes password redaction in E2E test files

**Symptom:** E2E tests fail with 401; `TEST_PASSWORD='***'` visible in conversation display;
manual curl with `password: "***"` also fails 401.

**Root cause:** Hermes redacts secrets in display — `pass123` shows as `***`. The actual file bytes
contain the real password. Always confirm:
```python
with open('e2e/spec.ts', 'rb') as f:
    content = f.read()
idx = content.find(b'TEST_PASSWORD')
print(content[idx:idx+80].decode('utf-8', errors='replace'))
# Reveals: TEST_PASSWORD='pass123';   <-- NOT '***'
```
**Never reset DB password based on what Hermes displays** — read the raw bytes first.

### Bcrypt hash shell expansion corrupts `$2b$12$...` in docker exec

**Symptom:** `UPDATE 1` succeeds in postgres but login returns 401.

**Root cause:** Bcrypt hashes start with `$2b$12$` — double-quoted shell strings in `docker exec`
expand `$2`, `$12`, etc. as variables (empty), silently corrupting the hash.

**Fix:**
```bash
HASH=$(python3 -c "import bcrypt; print(bcrypt.hashpw(b'mypassword', bcrypt.gensalt(12)).decode())")
sudo docker exec <container> psql -U user -d db -c \
  "UPDATE users SET password_hash='${HASH//\$/\$}' WHERE email='test@test.com';"
# Verify immediately with a real login curl
```

- **VITE_API_URL must be empty for E2E** — build with `--build-arg VITE_API_URL=""` not the public IP.
  Absolute IP (`http://YOUR_VM_IP`) causes "Network Error" in Playwright headless browser (cross-origin).
- **Always run `alembic upgrade head` after backend sprints** — new migrations won't apply automatically.
- **Review file location:** `{PROJECT}/dev-output/review-notes-sprint{N}.md`
- **Don't run E2E against stale containers** — if gx-api or frontend were rebuilt without restarting, old code is still running.
- **Caddy must be up** — E2E goes through `localhost:80` (Caddy). If Caddy is stopped, all auth + API calls fail silently.

## E2E Failure Triage

| Symptom | Root Cause | Fix |
|---------|------------|-----|
| "Network Error" on form submit | `VITE_API_URL=<absolute-ip>` | Rebuild with `VITE_API_URL=""` |
| `waitForURL` timeout on project creation | XPath Create button selector broken (form layout changed after new fields added) | Use `page.getByRole('button', { name: 'Create', exact: true })` with `waitFor({ state:'visible' }) + toBeEnabled()` then click |
| Login fails entirely | Caddy not running | `sudo docker compose up -d caddy` |
| `alembic upgrade head` produces no output | Migrations already applied | OK, not an error |
| Test 4 (Share dialog) fails after Test 3 fails | Cascading — project was never created | Fix Test 3 first |
| 529 Overloaded on Claude Code CLI run | Anthropic API at capacity | Retry with `< /dev/null` stdin redirect; if persistent (2+ retries same day) build directly without Claude Code |
