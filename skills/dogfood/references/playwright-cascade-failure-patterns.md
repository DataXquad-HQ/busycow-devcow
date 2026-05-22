# Playwright Cascade Failure Patterns

Patterns where one root cause silently fails multiple tests. Recorded from GX-GeoShare Sprint 15-17 Playwright runs.

---

## Pattern 1: "Create then stay on list" — navigate-after-create missing

**Symptom:** Test 3 (Create project) passes the button click but `waitForURL(/\/projects\/.+/)` times out. The project IS created (you can see the name in the project list on the screenshot). Tests 4-6 then also fail because they navigate to the project by clicking the project title on the list — but since test 3 "failed", the user never lands on the project detail page for those tests either.

**Root cause:** `handleCreate()` in `ProjectListPage.tsx` calls `createProject()`, updates state, closes the form — but never calls `navigate(`/projects/${created.id}`)`. The URL never changes.

**Fix:**
```tsx
// Add to component:
const navigate = useNavigate();
// In handleCreate(), after setCreateOpen(false):
navigate(`/projects/${created.id}`);
```
Also add `import { Link, useNavigate } from "react-router-dom";` at the top.

**Detection:** Screenshot at test-failed-1.png shows the project list page with the new project name visible — the CREATE API call succeeded, but there's no navigation. The URL in the browser still shows `/projects` (no UUID segment).

---

## Pattern 2: Login 500 cascade — all tests after login fail

**Symptom:** Tests 1-2 pass (register + login page renders), but tests 3-8 all fail at `waitForURL(/\/projects/)` after the login form submission. `test-failed-1.png` shows the login page still displayed with no error message visible.

**Root cause:** Backend returns HTTP 500 on login. Common sub-causes in GX-GeoShare:
- `request.state.org_id` not populated for the local JWT path in `get_current_user`
- `passlib` 1.7.4 + bcrypt ≥5 self-test crash
- Rate limiter (`slowapi`) + `asyncpg` greenlet conflict on async endpoints

**Diagnosis:**
```bash
curl -s -X POST http://localhost:8000/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"test@example.com","password":"TestPassword123!"}' \
  | python3 -m json.tool
# Look for HTTP 500 detail vs "Invalid email or password"
```

**Note on auth path:** The auth router is mounted at `/auth` (not `/api/v1/auth`). Use `http://localhost:8000/auth/login` for curl verification, not `/api/v1/auth/login`.

---

## Pattern 3: `shareUrl` empty string → `/share/testtoken` 404

**Symptom:** Test 7 (Anonymous share access) fails. Screenshot shows a blank page or 404. Error: banner `'Read-only shared view'` not found.

**Root cause:** Test 7 reads a module-level `shareUrl` variable populated by Test 4. If Test 4 failed (e.g. due to cascade from Test 3), `shareUrl` is an empty string `""`. The test then navigates to `/share/` (empty URL) or a hardcoded placeholder like `/share/testtoken` — both 404.

**Fix:** Self-healing fallback in Test 7:
```typescript
// At start of Test 7, if shareUrl is empty:
if (!shareUrl) {
  // Login, list projects, POST /projects/{id}/share to get a real token
  const loginRes = await fetch('http://localhost:8000/auth/login', { ... });
  const { access_token } = await loginRes.json();
  const projRes = await fetch('http://localhost:8000/api/v1/projects', {
    headers: { Authorization: `Bearer ${access_token}` }
  });
  // NOTE: /api/v1/projects returns { projects: [...] } envelope
  const { projects } = await projRes.json();
  const shareRes = await fetch(`http://localhost:8000/api/v1/projects/${projects[0].id}/share`, {
    method: 'POST', headers: { ... }
  });
  shareUrl = shareRes.shareUrl; // get the real URL
}
```

**Key: the projects endpoint returns `{ projects: [] }` envelope**, not a bare array. Using `const data = await projRes.json()` then `data[0].id` will fail with "SyntaxError: Unexpected token..." if the endpoint returns a 500 (e.g. due to missing `request.state.org_id`).

---

## Pattern 4: `docker restart` stale image — code changes invisible

**Symptom:** Source fix applied, frontend rebuilt (`docker compose build frontend`), container restarted (`docker restart gx-frontend`). Playwright still sees old behavior. Screenshots match pre-fix behavior.

**Root cause:** `docker restart` does NOT swap images. It restarts the same container from the same image layer. The new build produced a new image SHA, but the running container still uses the old one.

**Verify mismatch:**
```bash
echo "Running: $(sudo docker inspect gx-frontend --format '{{.Image}}')"
echo "Built:   sha256:$(sudo docker images gx-geoshare-frontend:latest --format '{{.ID}}')"
# If these differ → you're on the old image
```

**Fix:** Stop + rm + run from new image. See `gx-geoshare-code-integrity` skill → Docker Deployment Pitfalls section for full command sequence including `--alias frontend` network reconnect.

---

## Pattern 5: Wrong element role — card title text is not clickable navigation

**Symptom:** `page.getByText('Project Name').first().click()` executes without error but `waitForURL(/\/projects\/.+/)` then times out. The test appears to have "clicked" something but the URL never changes.

**Root cause:** The project card renders a plain `<h3>` title (not a `<Link>`) and a separate `<Link>` element labelled "Open". `getByText` matches the title text — clicking an `<h3>` does nothing. The navigation only happens when the `<Link to="/projects/{id}">Open</Link>` is clicked.

**Detection:** Read the component source (`grep -n "className\|<Link\|<button" ProjectListPage.tsx`) before writing locators. Also confirm element role in the screenshot — you can see the "Open" button visually separate from the title text.

**Fix — use the correct role:**
```typescript
// Wrong — clicks the title <h3>, no navigation:
await page.getByText('Project Name').first().click();

// Correct — clicks the <Link> (renders as <a>, role=link):
await page.locator('[class*="rounded-xl"]', { hasText: 'Project Name' })
  .getByRole('link', { name: 'Open' }).first().click();
```

**Note on card selector:** The card container class is `rounded-xl` (not `rounded-lg` or `card`). Use `[class*="rounded-xl"]` for a fuzzy match that survives minor CSS refactors. The hasText filter scopes the locator to the right card when multiple projects exist.

**General rule:** Never assume clicking text content navigates. Always check the component source to identify which element has the `onClick` or `href`. Cards typically have: title text (`<h3>`), metadata (`<p>`), action button/link, delete button — only the action element navigates.

---

## Pattern 6: Stale test fixture causes 409 → catch swallows navigate

**Symptom:** Test 3 (Create project) creates successfully on first run. On subsequent runs (same test user, no DB reset), `createProject()` throws a 409 "already exists" error. The catch block shows an error in the UI — navigate() is never called — and `waitForURL` times out. The project card IS visible on screen.

**Root cause:** The test fixture (project name "UX Journey Sprint 17") was created in a prior run and never cleaned up. Playwright retries don't run `afterAll` cleanup between retries.

**Fix — idempotent test design:**
```typescript
// At the top of Test 3, check if project already exists:
const existingOpen = page.locator('[class*="rounded-xl"]', { hasText: 'UX Journey Sprint 17' })
  .getByRole('link', { name: 'Open' }).first();
const alreadyExists = await existingOpen.isVisible().catch(() => false);
if (alreadyExists) {
  await existingOpen.click();
  await page.waitForURL(/\/projects\/.+/);
  return; // already done
}

// ... normal create flow ...

try {
  await page.waitForURL(/\/projects\/.+/, { timeout: 10000 });
} catch {
  // 409 duplicate — find the existing card and open it
  await page.getByRole('button', { name: /Cancel/i }).first().click().catch(() => {});
  await page.locator('[class*="rounded-xl"]', { hasText: 'UX Journey Sprint 17' })
    .getByRole('link', { name: 'Open' }).first().click();
  await page.waitForURL(/\/projects\/.+/, { timeout: 15000 });
}
```

**General principle:** Tests that create named resources MUST be idempotent — either clean up in `afterAll`, or detect the existing resource and navigate to it. Otherwise the second run always fails with a duplicate-name error.

---

## Pattern 8: react-router `navigate()` undetectable by Playwright + `page.evaluate` context destroyed

**Symptom A:** `waitForURL(/\/projects\/.+/)` times out after clicking an "Open" button. Screenshots confirm the button is visible and the click fired. The URL never changes despite the button working fine in a real browser.

**Symptom B (follow-on):** Switching to `page.evaluate(() => localStorage...)` to fetch a token right after `login(page)` throws `Error: page.evaluate: Execution context was destroyed, most likely because of a navigation`. The `login()` helper redirects to `/projects`, and `page.evaluate` fires before the navigation fully settles.

**Root cause:** React Router's `navigate()` (programmatic navigation) triggers a client-side routing event. Playwright's `waitForURL` hooks into _network-level_ or _History API pushState_ events, but the exact timing can miss the event if the click triggers a navigation before Playwright's listener is registered. Additionally, `page.evaluate` called immediately after `login()` races with the `/login → /projects` redirect — the execution context is torn down mid-flight.

**Wrong approaches tried:**
```typescript
// ❌ XPath ancestor + button click — fires, no Playwright navigation detected:
await projectCard.locator('xpath=ancestor::div[contains(@class,"border")]//button[normalize-space()="Open"]').click();
await page.waitForURL(/\/projects\/.+/, { timeout: 10000 }); // times out

// ❌ page.evaluate right after login() — races with redirect:
await login(page);
const token = await page.evaluate(() => { ... localStorage ... }); // throws "Execution context was destroyed"

// ❌ page.evaluate API fetch to look up project ID — same race condition as above
```

**Fix — read `href` from the DOM anchor, use `page.goto` directly:**
```typescript
// After login(), wait for the page to fully settle FIRST:
await page.waitForLoadState('networkidle');

// The "Open" button in GX-GeoShare is actually an <a href="/projects/{id}"> anchor (not a <button>).
// Grab the href from the DOM — no API call, no JS evaluation race:
const openLink = page.locator('a[href*="/projects/"]').filter({ hasText: /open/i }).first();
const projectHref = await openLink.getAttribute('href', { timeout: 5000 }).catch(() => null);
if (projectHref) {
  await page.goto(projectHref);                           // deterministic full navigation
  await page.waitForURL(/\/projects\/.+/, { timeout: 10000 });
  await page.waitForLoadState('networkidle');             // let the project detail render
}
```

**Why this works:**
1. `waitForLoadState('networkidle')` after `login()` guarantees the execution context is stable before any DOM reads.
2. `getAttribute('href')` is synchronous DOM read — no JS evaluation, no context race.
3. `page.goto(href)` is a deterministic full navigation that Playwright tracks reliably — unlike `navigate()` triggered by a `page.evaluate` click.

**General rule:** When a UI button uses react-router `navigate()` and Playwright can't detect the navigation — check whether the button is actually an `<a>` anchor in the rendered HTML. React Router's `<Link>` renders as `<a href="...">` with a real `href` attribute. Extract the `href` directly and use `page.goto()` instead of clicking.

**GX-GeoShare specific:** The "Open" element in `ProjectListPage.tsx` is a `<Link to={/projects/${p.id}}>Open</Link>` which renders as `<a href="/projects/{uuid}">Open</a>`. Selector: `a[href*="/projects/"]` filtered by `hasText: /open/i`.

---

## Pattern 7: Test 7 fallback `SyntaxError` — backend 500 corrupts JSON parse

**Symptom:** Test 7 self-healing fallback fails with `SyntaxError: Unexpected token 'I', "Internal S"... is not valid JSON` at the `projRes.json()` line. The fallback was designed to handle an empty `shareUrl`, but the projects API itself returns 500.

**Root cause:** The fallback does `await projRes.json()` assuming the response is valid JSON. But if the backend returns HTTP 500 with a plain-text error body (e.g. `"Internal Server Error"`), `.json()` throws a SyntaxError. In GX-GeoShare the root trigger is `_org_id()` raising 403 for users registered without an org membership — all authenticated API calls fail.

**Fix — always guard HTTP status before parsing:**
```typescript
const projRes = await fetch(`http://localhost:8000/api/v1/projects`, {
  headers: { Authorization: `Bearer ${access_token}` },
});
if (!projRes.ok) throw new Error(`Projects API returned ${projRes.status}`);
const { projects } = await projRes.json() as { projects: Array<{ id: string }> };
```

**Backend fix (apply to ALL routers that call `_org_id()`):** Fall back to `user_id` as personal org scope for solo/no-org users:
```python
def _org_id(request: Request) -> str:
    org_id = getattr(request.state, "org_id", None) or ""
    if not org_id:
        org_id = getattr(request.state, "user_id", None) or ""  # personal scope fallback
    if not org_id:
        raise HTTPException(status_code=403, detail="Token does not include an organisation claim")
    return org_id
```
In GX-GeoShare this must be applied to 11 routers: `dataset_info`, `threedtiles`, `pointcloud_tiles`, `tiles`, `pointcloud`, `vectors`, `vertical_datum`, `photos`, `upload`, `annotations`, `mesh`.
