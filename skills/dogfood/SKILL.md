---
name: dogfood
description: "Exploratory QA of web apps: find bugs, evidence, reports."
version: 1.0.0
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [qa, testing, browser, web, dogfood]
    related_skills: []
---

# Dogfood: Systematic Web Application QA Testing

## Overview

This skill covers two modes of web app QA:

1. **Direct browser mode** (Hermes uses browser tools) — best for quick targeted checks or when a CrewAI environment isn't available.
2. **CrewAI UX review crew** (3-agent crew: Planner → Tester → Reviewer) — best for full user journey evidence with screenshots. The tester writes Playwright specs and runs them headlessly; the reviewer produces a bug report with severity ratings. See "CrewAI UX Review Crew" section below.

This skill guides you through systematic exploratory QA testing of web applications using the browser toolset. You will navigate the application, interact with elements, capture evidence of issues, and produce a structured bug report.

> **Scope of this skill:** manual/interactive browser-based QA using Hermes browser tools.
> For **automated CrewAI-driven user journey testing** (Planner→Tester→Reviewer with Playwright),
> see `geospatial-project-setup` → `references/gx-ux-review-crew-pattern.md` and
> `templates/crew_ux_review_template.py`. That pattern uses a 3-agent crew to write and
> run Playwright specs autonomously, producing screenshots + a severity-rated bug report.
>
> **Playwright cascade failure patterns** (one root cause → multiple test failures):
> see `references/playwright-cascade-failure-patterns.md` — navigate-after-create missing,
> login 500 cascade, shareUrl empty string, docker restart stale image.
>
> **Upload wiring patterns** (upload dropzone renders but silently does nothing):
> see `references/upload-wiring-patterns.md` — wrong props (silent no-op), missing
> dataset auto-creation step, progress panel never rendered, dataset list not refreshing.

## Prerequisites

- Browser toolset must be available (`browser_navigate`, `browser_snapshot`, `browser_click`, `browser_type`, `browser_vision`, `browser_console`, `browser_scroll`, `browser_back`, `browser_press`)
- A target URL and testing scope from the user

## Inputs

The user provides:
1. **Target URL** — the entry point for testing
2. **Scope** — what areas/features to focus on (or "full site" for comprehensive testing)
3. **Output directory** (optional) — where to save screenshots and the report (default: `./dogfood-output`)

## Workflow

Follow this 5-phase systematic workflow:

### Phase 1: Plan

1. Create the output directory structure:
   ```
   {output_dir}/
   ├── screenshots/       # Evidence screenshots
   └── report.md          # Final report (generated in Phase 5)
   ```
2. Identify the testing scope based on user input.
3. Build a rough sitemap by planning which pages and features to test:
   - Landing/home page
   - Navigation links (header, footer, sidebar)
   - Key user flows (sign up, login, search, checkout, etc.)
   - Forms and interactive elements
   - Edge cases (empty states, error pages, 404s)

### Phase 2: Explore

For each page or feature in your plan:

1. **Navigate** to the page:
   ```
   browser_navigate(url="https://example.com/page")
   ```

2. **Take a snapshot** to understand the DOM structure:
   ```
   browser_snapshot()
   ```

3. **Check the console** for JavaScript errors:
   ```
   browser_console(clear=true)
   ```
   Do this after every navigation and after every significant interaction. Silent JS errors are high-value findings.

4. **Take an annotated screenshot** to visually assess the page and identify interactive elements:
   ```
   browser_vision(question="Describe the page layout, identify any visual issues, broken elements, or accessibility concerns", annotate=true)
   ```
   The `annotate=true` flag overlays numbered `[N]` labels on interactive elements. Each `[N]` maps to ref `@eN` for subsequent browser commands.

5. **Test interactive elements** systematically:
   - Click buttons and links: `browser_click(ref="@eN")`
   - Fill forms: `browser_type(ref="@eN", text="test input")`
   - Test keyboard navigation: `browser_press(key="Tab")`, `browser_press(key="Enter")`
   - Scroll through content: `browser_scroll(direction="down")`
   - Test form validation with invalid inputs
   - Test empty submissions

6. **After each interaction**, check for:
   - Console errors: `browser_console()`
   - Visual changes: `browser_vision(question="What changed after the interaction?")`
   - Expected vs actual behavior

### Phase 3: Collect Evidence

For every issue found:

1. **Take a screenshot** showing the issue:
   ```
   browser_vision(question="Capture and describe the issue visible on this page", annotate=false)
   ```
   Save the `screenshot_path` from the response — you will reference it in the report.

2. **Record the details**:
   - URL where the issue occurs
   - Steps to reproduce
   - Expected behavior
   - Actual behavior
   - Console errors (if any)
   - Screenshot path

3. **Classify the issue** using the issue taxonomy (see `references/issue-taxonomy.md`):
   - Severity: Critical / High / Medium / Low
   - Category: Functional / Visual / Accessibility / Console / UX / Content

### Phase 4: Categorize

1. Review all collected issues.
2. De-duplicate — merge issues that are the same bug manifesting in different places.
3. Assign final severity and category to each issue.
4. Sort by severity (Critical first, then High, Medium, Low).
5. Count issues by severity and category for the executive summary.

### Phase 5: Report

Generate the final report using the template at `templates/dogfood-report-template.md`.

The report must include:
1. **Executive summary** with total issue count, breakdown by severity, and testing scope
2. **Per-issue sections** with:
   - Issue number and title
   - Severity and category badges
   - URL where observed
   - Description of the issue
   - Steps to reproduce
   - Expected vs actual behavior
   - Screenshot references (use `MEDIA:<screenshot_path>` for inline images)
   - Console errors if relevant
3. **Summary table** of all issues
4. **Testing notes** — what was tested, what was not, any blockers

Save the report to `{output_dir}/report.md`.

## Tools Reference

| Tool | Purpose |
|------|---------|
| `browser_navigate` | Go to a URL |
| `browser_snapshot` | Get DOM text snapshot (accessibility tree) |
| `browser_click` | Click an element by ref (`@eN`) or text |
| `browser_type` | Type into an input field |
| `browser_scroll` | Scroll up/down on the page |
| `browser_back` | Go back in browser history |
| `browser_press` | Press a keyboard key |
| `browser_vision` | Screenshot + AI analysis; use `annotate=true` for element labels |
| `browser_console` | Get JS console output and errors |

## CrewAI-Driven QA Pattern (for larger apps)

When the app is complex enough to warrant a team review (multiple user journeys, backend + frontend), a 3-agent CrewAI crew can be used instead of a single Hermes browser session:

1. **UX Planner (Haiku)** — reads source files, writes test plan with named screenshot list
2. **UX Tester (Sonnet)** — creates test user via API, writes Playwright spec via Claude Code, runs tests
3. **UX Reviewer (Sonnet)** — reads test results + source, writes bug report with CRITICAL/HIGH/MEDIUM/LOW + VERDICT

**Critical: Playwright spec must be written to file, not passed via stdin.**
The tester MUST use Claude Code's `Write` tool to create `tests/ux_journey/journey.spec.ts` first, then call `npx playwright test` separately. Passing a 12KB+ spec via `$()` shell substitution causes Claude Code to print "no stdin data received in 3s" and execute nothing — all verdicts then become static code review, not live browser evidence.

**Verify real evidence was collected:**
- `dev-output/ux-screenshots/` must contain actual PNG files
- `dev-output/ux-test-results.txt` must be non-empty with Playwright output
- If screenshots directory is empty, the crew ran code review only — not browser QA

**Static code review findings are still valuable** even when Playwright doesn't run — the reviewer can surface wired-but-unreachable features (e.g. `ShareDialog` imported nowhere), missing UI components (annotation toolbar), and security gaps (weak password acceptance). Label these clearly as "code review" vs "runtime evidence".

## Evidence Standard: Static Analysis ≠ Live Browser Evidence

A code review that says "the code looks correct" is NOT a QA pass. The reviewer must require:
1. **`ux-test-results.txt` is non-empty** and contains actual test execution lines (passed/failed counts, timing)
2. **Screenshot directory contains ≥10 PNG files** for a full user journey — screenshots are the only proof the browser actually ran
3. **`beforeAll` shows HTTP status** (e.g. `register status: 201/409`) — proves the test harness connected to the backend

If screenshots are missing or the results file only shows build output (not test runs), mark it FAIL with root cause. Do not mark it PASS because "the spec is structurally sound."

**When delegating Playwright to a CrewAI agent:**
- Never pass a >5KB spec prompt via `$()` shell substitution — causes stdin timeout where Claude Code receives nothing and writes a skeleton. The fix: agent writes the spec via the `Write` tool, then runs `npx playwright test` in a separate bash call.
- Gate reviewer approval on screenshot count ≥ 10, not just "spec exists".

## CrewAI UX Review Crew

For full user-journey evidence with real browser screenshots, use a 3-agent CrewAI crew.
This is more robust than Hermes running browser tools directly for long multi-step flows.

### Architecture (validated 2026-05-18)

```python
# 3 agents: Planner (haiku) → Tester (sonnet) → Reviewer (sonnet)
# Planner reads source files and writes a 15-step test plan
# Tester: writes Playwright spec via Claude Code Write tool, then runs npx playwright test
# Reviewer: reads test results + screenshots, writes bug report with severity ratings
```

### Critical lessons

**NEVER pass Playwright spec via `$()` shell substitution** — large prompts (>5KB) cause
Claude Code stdin timeout ("no stdin data received in 3s"). Always write the spec file
first via Claude Code `Write` tool, then run `npx playwright test` separately.

**Test user must use real TLD** — Pydantic `EmailStr` rejects `.test` / `.local` TLDs.
Use `@example.com` for test accounts.

**Check frontend serve mode first** — if the container runs `serve -s dist` (not Vite dev
server), source edits require `docker compose build + recreate`. Playwright will see stale
bundle silently.

**Make each test self-contained** — tests that depend on state from prior tests cascade-fail.
Each test should login fresh. Tests needing a share URL should have a self-healing fallback
that creates the resource via API if the prior test didn't capture it.

**Strict mode on button selectors** — `getByRole('button', { name: /create/i })` fails when
multiple buttons match. Use `{ name: 'Create', exact: true }` or a more specific locator.

**Banner text must match exactly** — `getByText(/read.?only/i)` fails if the actual DOM text
is "Read-only shared view". Use the exact string from the component source: `getByText('Read-only shared view')`.

### Reviewer verdict criteria

Playwright runtime failures (test assertions, locator timeouts) are **not blockers** when
the spec itself is structurally sound. Evidence that ALL tests RAN (pass or fail) satisfies
the "evidence of test execution" gate. Only structural spec bugs (import errors, syntax
errors, spec doesn't collect) are blockers.

---

## Tips

- **Always check `browser_console()` after navigating and after significant interactions.** Silent JS errors are among the most valuable findings.
- **Use `annotate=true` with `browser_vision`** when you need to reason about interactive element positions or when the snapshot refs are unclear.
- **Test with both valid and invalid inputs** — form validation bugs are common.
- **Scroll through long pages** — content below the fold may have rendering issues.
- **Test navigation flows** — click through multi-step processes end-to-end.
- **Check responsive behavior** by noting any layout issues visible in screenshots.
- **Don't forget edge cases**: empty states, very long text, special characters, rapid clicking.
- When reporting screenshots to the user, include `MEDIA:<screenshot_path>` so they can see the evidence inline.

## Playwright E2E Crew Pitfalls (learned May 2026)

These apply when dispatching a CrewAI crew to write and run Playwright tests:

1. **NEVER pass a large spec via `$()` shell substitution** — passing >5KB as `claude -p "$(cat spec.md)"` causes a stdin timeout: Claude Code prints "no stdin data received in 3s, proceeding without it" and runs with an empty prompt. Fix: write the spec to disk via Claude Code's `Write` tool first, then run `npx playwright test` separately.

2. **Use real TLDs in test user emails** — Pydantic `EmailStr` rejects `.test`, `.local`, `.gx` TLDs with "special-use or reserved name". Use `@example.com` for all test users. The `beforeAll` registration call should also target the direct API (`http://localhost:8000/auth/register`), not the Caddy proxy, for reliability.

3. **Frontend static bundle requires Docker rebuild AND container swap after TS source changes** — if the frontend container runs `serve -s dist` (not Vite dev server), editing any `.ts`/`.tsx` file has NO effect until: (a) `sudo docker compose build frontend`, then (b) stop + rm + recreate the container from the new image. **`docker restart` keeps the OLD image** — it does NOT pick up the new build. The correct sequence:
   ```bash
   sudo docker compose build frontend          # build new image
   sudo docker stop gx-frontend && sudo docker rm gx-frontend
   sudo docker run -d --name gx-frontend \
     --network gx-network \
     -e VITE_API_URL=http://YOUR_VM_IP ... \
     gx-geoshare-frontend:latest serve -s dist -l 3000
   # Re-add the DNS alias Caddy expects:
   sudo docker network disconnect gx-network gx-frontend
   sudo docker network connect --alias frontend gx-network gx-frontend
   ```
   Verify: `sudo docker inspect gx-frontend --format '{{.Image}}'` — SHA must match `sudo docker images gx-geoshare-frontend:latest --format '{{.ID}}'`. If they differ, the old image is still running.
   Also: if using a named Docker network with a hostname alias (`frontend:3000` in Caddy config), you MUST reconnect with `--alias frontend` after a manual `docker run`. The alias is not preserved across container recreates.

4. **Read `error-context.md` not just test output** — each Playwright test failure writes a `dev-output/playwright-test-results/<test-name>/error-context.md` with the full YAML page snapshot at time of failure. This is far more useful than the generic timeout message. The snapshot shows exactly what was on screen (including form error alerts).

5. **Strict-mode violations require exact button selectors** — `getByRole('button', { name: /create/i })` fails when multiple buttons match. Use `{ name: 'Create', exact: true }` for exact text match. Always check the strict-mode error output — it lists all matching elements.

6. **Cross-test `shareUrl` variable needs a self-healing fallback** — if an earlier test fails to capture a share URL into a module-level variable, later tests that depend on it will get an empty string. The fallback must be API-based (login → list projects → create share link), NOT a fake URL like `/share/testtoken` which renders a 404 page with no banner.

7. **`waitForURL` timeout is a symptom, not the root cause** — the login endpoint returning 500 will keep the browser on `/login`, causing every `waitForURL(/\/projects/)` call to time out. Always diagnose backend health first: `curl -X POST .../auth/login -H 'Content-Type: application/json' -d '{"email":...}'` before re-running Playwright.

8. **Dual auth path must populate `request.state`** — in apps with both DroneDB + local JWT auth, the local JWT decode path may verify the token and `return` the payload without ever writing to `request.state`. All downstream routers read `request.state.org_id` / `request.state.user_id` directly — they all 500 silently. Fix: after JWT decode succeeds on the local path, explicitly set `request.state.user_id`, `request.state.org_id`, and `request.state.email` from the token claims before returning. Symptom: login API returns 200 and a real token, but every subsequent authenticated API call (GET /projects, POST /datasets, etc.) returns 500 with "Invalid or missing authorization".

8. **Baseline screenshot count should be per-test, not total** — the UX crew target of "≥10 screenshots" is met even when several tests fail, because `test.retries: 1` doubles screenshot count. A better gate: "≥3 screenshots from login/register tests" as the minimum evidence bar.

9. **Check element ROLE before writing locators** — card title text (`<h3>`) is NOT clickable navigation. Before writing `getByText('Name').click()`, grep the component for `<Link` vs `<button` vs `<a` to find what actually navigates. Cards typically have: title (no nav) + "Open" link + delete button. Use `getByRole('link', { name: 'Open' })` scoped inside `locator('[class*="card-class"]', { hasText: 'Name' })`. See Pattern 5 in `references/playwright-cascade-failure-patterns.md`.

11. **react-router `navigate()` invisible to Playwright + `page.evaluate` race after login** — if clicking a button using react-router `navigate()` doesn't trigger `waitForURL`, check if the button is actually a `<Link>` (renders as `<a href="...">`). Extract the `href` with `getAttribute('href')` after `waitForLoadState('networkidle')` and use `page.goto(href)` instead of clicking. Also: NEVER call `page.evaluate` immediately after `login()` — the `/login → /projects` redirect destroys the execution context mid-flight. Always `await page.waitForLoadState('networkidle')` first. See Pattern 8 in `references/playwright-cascade-failure-patterns.md`.

    **Preferred pattern — extract href from anchor, no API fetch needed:**
    ```typescript
    await login(page);
    await page.waitForLoadState('networkidle');  // ← MUST wait before any evaluate/locator
    // React Router <Link> renders as <a href="/projects/uuid"> — grab the href directly
    const openLink = page.locator('a[href*="/projects/"]').filter({ hasText: /open/i }).first();
    const projectHref = await openLink.getAttribute('href', { timeout: 5000 }).catch(() => null);
    if (projectHref) {
      await page.goto(projectHref);
      await page.waitForURL(/\/projects\/.+/, { timeout: 10000 });
      await page.waitForLoadState('networkidle');
    }
    ```
    **Why not `page.evaluate` for API fetch?** — calling `page.evaluate` immediately after `login()` throws `"Execution context was destroyed, most likely because of a navigation"` because the redirect from `/login → /projects` is still in flight. The `waitForLoadState('networkidle')` guard prevents this. But the simplest approach is the anchor href extraction above — no fetch, no token extraction, no async evaluate.

10. **Tests that create named resources must be idempotent** — if the test user's org already has "UX Journey Sprint 17" from a prior run, `createProject()` throws 409 and the catch block prevents navigation. Fix: check for the card first, navigate if found, else create. See Pattern 6 in `references/playwright-cascade-failure-patterns.md`.

## CrewAI-Driven UX Review Pattern

When dogfood QA is delegated to a CrewAI crew (Planner → Tester → Reviewer), a critical failure mode exists:

### Playwright stdin timeout (CRITICAL pitfall)
**Symptom:** Claude Code prints `"no stdin data received in 3s, proceeding without it"` and the Playwright spec is never written. `ux-test-results.txt` contains only a warning. `ux-screenshots/` is empty. The reviewer then produces a **static code analysis only** — all "PASS" verdicts mean "code looks correct", not "user can do it."

**Root cause:** Tester agent passes a 12KB+ Playwright task prompt via `$()` shell substitution:
```bash
claude -p "$(cat prompt.md)" ...   # ← FAILS for prompts >~4KB
```
The shell substitution is slow enough that Claude Code's stdin timeout fires first.

**Fix — always write spec to file first, then invoke:**
```bash
# Step 1: write the spec via Claude Code normally
claude -p "Write tests to /tmp/journey.spec.ts ..." --allowedTools Write,Bash --max-turns 20

# Step 2: run Playwright directly — no prompt stdin needed
npx playwright test /tmp/journey.spec.ts --reporter=list 2>&1 | tee results.txt
```

### Static analysis ≠ runtime evidence
A reviewer that only reads source files MUST clearly label every verdict as "code review only" and flag BUG-5-class: **"Playwright did not run — zero runtime evidence."** This is a CRITICAL bug, not a low-severity note. The distinction matters enormously for demo readiness decisions.

### Pre-flight: verify features exist before writing tests
Before the Tester writes any Playwright spec, the Planner should verify which features are actually importable/reachable in the app:
```bash
# Check ShareDialog is actually wired into a page (not just implemented in isolation)
grep -r "ShareDialog" services/frontend/src/pages/   # must return results
# Check annotation tool exists
grep -r "annotate\|AnnotationPanel" services/frontend/src/pages/DatasetPage.tsx
```
If a feature component exists but is not imported by any page, it is **unreachable** and tests for it will always fail. Flag this as CRITICAL in the test plan before writing specs.
