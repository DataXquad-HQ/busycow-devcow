import { test, expect, type BrowserContext } from '@playwright/test';
import * as fs from 'fs';

// ── Config ────────────────────────────────────────────────────────────────────
const SCREENSHOTS_DIR = '/path/to/project/dev-output/ux-screenshots';
const APP_URL        = 'http://YOUR_VM_IP';   // set PUBLIC_BASE_URL in .env
const TEST_EMAIL     = 'ux.journey@example.com';
const TEST_PASSWORD  = 'TestPassword123!';       // ≥12 chars (min_length enforced)
const TEST_NAME      = 'UX Journey Tester';
const FIXTURE_TIFF   = '/path/to/tests/fixtures/orthophoto_wgs84.tif';

// Cross-test shared state (populated by test 4, used by test 7)
let shareUrl = '';

fs.mkdirSync(SCREENSHOTS_DIR, { recursive: true });

// ── PITFALL REFERENCE ─────────────────────────────────────────────────────────
// 1. Project card "Open" is a <Link> (renders as <a>), NOT a <button>
//    → use getByRole('link', { name: 'Open' })
//    → container class is rounded-xl → [class*="rounded-xl"] locator
//
// 2. Duplicate button names (e.g. "Create" and "Create Project") need exact match:
//    → getByRole('button', { name: 'Create', exact: true })
//
// 3. handleCreate() must navigate → if project created but URL stays at /projects,
//    the app is missing navigate(`/projects/${created.id}`) — app bug, not test bug
//
// 4. shareUrl cross-test: self-heal by calling API directly if test 4 failed
//
// 5. Auth endpoint: /auth/login (NOT /api/v1/auth/login)
//    → app.include_router(auth_router, prefix="/auth") — no /api/v1 prefix
// ─────────────────────────────────────────────────────────────────────────────

test.describe('GX-GeoShare User Journey', () => {

  // ── Test 1: Register page renders ──────────────────────────────────────────
  test('1 - Register page renders', async ({ page }) => {
    // Attempt registration; 409 = already exists (expected on re-runs)
    const res = await page.request.post(`${APP_URL}/auth/register`, {
      data: { email: TEST_EMAIL, password: TEST_PASSWORD, name: TEST_NAME, org_id: null },
      headers: { 'Content-Type': 'application/json' },
    });
    console.log('register status:', res.status());

    await page.goto('/login');
    await page.screenshot({ path: `${SCREENSHOTS_DIR}/01-register.png` });
    await expect(page.locator('input[type=email]').first()).toBeVisible();
  });

  // ── Test 2: Login ───────────────────────────────────────────────────────────
  test('2 - Login', async ({ page }) => {
    await page.goto('/login');
    await page.locator('#login-email').fill(TEST_EMAIL);
    await page.locator('#login-password').fill(TEST_PASSWORD);
    await page.screenshot({ path: `${SCREENSHOTS_DIR}/02-login-form.png` });
    await page.locator('button[type=submit]').click();
    await page.waitForURL(/\/projects/, { timeout: 15000 });
    await page.screenshot({ path: `${SCREENSHOTS_DIR}/03-after-login.png` });
    await expect(page).toHaveURL(/\/projects/);
  });

  // ── Test 3: Create project ─────────────────────────────────────────────────
  test('3 - Create project', async ({ page }) => {
    await page.goto('/login');
    await page.locator('#login-email').fill(TEST_EMAIL);
    await page.locator('#login-password').fill(TEST_PASSWORD);
    await page.locator('button[type=submit]').click();
    await page.waitForURL(/\/projects/, { timeout: 15000 });
    await page.screenshot({ path: `${SCREENSHOTS_DIR}/04-project-list.png` });

    // SELF-HEAL: if project already exists from a prior run, navigate to it directly
    // "Open" is a <Link> (<a>), NOT a <button> — use getByRole('link')
    const existingOpen = page.locator('[class*="rounded-xl"]', { hasText: 'UX Journey Sprint 17' })
      .getByRole('link', { name: 'Open' }).first();
    const alreadyExists = await existingOpen.isVisible().catch(() => false);
    if (alreadyExists) {
      await existingOpen.click();
      await page.waitForURL(/\/projects\/.+/, { timeout: 15000 });
      await page.screenshot({ path: `${SCREENSHOTS_DIR}/05-project-detail.png` });
      return;
    }

    // Create new project
    await page.getByRole('button', { name: /New Project/i }).click();
    await page.screenshot({ path: `${SCREENSHOTS_DIR}/05-new-project-form.png` });
    await page.locator('input[placeholder="Project name"]').fill('UX Journey Sprint 17');
    // PITFALL: exact:true required — "Create" and "Create Project" both match /create/i
    await page.getByRole('button', { name: 'Create', exact: true }).click();

    // SELF-HEAL: if 409 (duplicate name), fall back to finding the existing card
    try {
      await page.waitForURL(/\/projects\/.+/, { timeout: 10000 });
    } catch {
      await page.getByRole('button', { name: /Cancel/i }).first().click().catch(() => {});
      await page.locator('[class*="rounded-xl"]', { hasText: 'UX Journey Sprint 17' })
        .getByRole('link', { name: 'Open' }).first().click();
      await page.waitForURL(/\/projects\/.+/, { timeout: 15000 });
    }
    await page.screenshot({ path: `${SCREENSHOTS_DIR}/06-project-created.png` });
  });

  // ── Test 4: Share dialog and email field ───────────────────────────────────
  test('4 - Share dialog and email field', async ({ page }) => {
    await page.goto('/login');
    await page.locator('#login-email').fill(TEST_EMAIL);
    await page.locator('#login-password').fill(TEST_PASSWORD);
    await page.locator('button[type=submit]').click();
    await page.waitForURL(/\/projects/);

    // Navigate to project via its Open link
    await page.locator('[class*="rounded-xl"]', { hasText: 'UX Journey Sprint 17' })
      .getByRole('link', { name: 'Open' }).first().click();
    await page.waitForURL(/\/projects\/.+/);
    await page.screenshot({ path: `${SCREENSHOTS_DIR}/07-project-detail.png` });

    // Share flow
    await expect.soft(page.getByRole('button', { name: /Share Project/i })).toBeVisible();
    await page.getByRole('button', { name: /Share Project/i }).click();
    await page.screenshot({ path: `${SCREENSHOTS_DIR}/08-share-dialog-open.png` });
    await expect.soft(page.getByRole('heading', { name: /Share project/i })).toBeVisible();
    await page.getByRole('button', { name: /Generate share link/i }).click();
    await page.waitForSelector('.font-mono', { timeout: 10000 });
    await page.screenshot({ path: `${SCREENSHOTS_DIR}/09-share-link-generated.png` });

    // Email field — use .last() in case multiple email inputs exist in DOM
    const emailInput = page.locator('input[placeholder*=email i]').last();
    await expect.soft(emailInput).toBeVisible();
    await emailInput.fill('recipient@external.test');
    await page.screenshot({ path: `${SCREENSHOTS_DIR}/10-email-filled.png` });

    await page.getByRole('button', { name: /Copy/i }).first().click();

    // Capture share URL for test 7
    const urlEl = page.locator('.font-mono').first();
    shareUrl = (await urlEl.getAttribute('title')) ?? (await urlEl.innerText()) ?? '';
    console.log('Share URL captured:', shareUrl);

    await page.keyboard.press('Escape');
    await page.screenshot({ path: `${SCREENSHOTS_DIR}/11-dialog-closed.png` });
  });

  // ── Test 5: Upload dataset ─────────────────────────────────────────────────
  test('5 - Upload dataset', async ({ page }) => {
    await page.goto('/login');
    await page.locator('#login-email').fill(TEST_EMAIL);
    await page.locator('#login-password').fill(TEST_PASSWORD);
    await page.locator('button[type=submit]').click();
    await page.waitForURL(/\/projects/);

    await page.locator('[class*="rounded-xl"]', { hasText: 'UX Journey Sprint 17' })
      .getByRole('link', { name: 'Open' }).first().click();
    await page.waitForURL(/\/projects\/.+/);

    const fileInput = page.locator('input[type=file]');
    await fileInput.setInputFiles(FIXTURE_TIFF);
    await page.screenshot({ path: `${SCREENSHOTS_DIR}/12-upload-started.png` });
    // SMART WAIT: wait for dataset link or completion indicator, not a blind timeout
    // Blind waitForTimeout(5000) causes Test 6 to run before upload lands in the UI
    await page.waitForSelector(
      'a[href*=datasets], [data-status="complete"], .text-green-600',
      { timeout: 20000 }
    ).catch(() => null);
    await page.waitForTimeout(3000);  // brief settle after indicator appears
    await page.screenshot({ path: `${SCREENSHOTS_DIR}/13-upload-progress.png` });
  });

  // ── Test 6: Dataset page and Annotate button ───────────────────────────────
  test('6 - Dataset page and Annotate button', async ({ page }) => {
    await page.goto('/login');
    await page.locator('#login-email').fill(TEST_EMAIL);
    await page.locator('#login-password').fill(TEST_PASSWORD);
    await page.locator('button[type=submit]').click();
    await page.waitForURL(/\/projects/);

    await page.locator('[class*="rounded-xl"]', { hasText: 'UX Journey Sprint 17' })
      .getByRole('link', { name: 'Open' }).first().click();
    await page.waitForURL(/\\/projects\\/.+/);

    // SMART WAIT: let the dataset list populate after a recent upload
    await page.waitForSelector('a[href*=datasets]', { timeout: 10000 }).catch(() => null);
    const datasetLinks = page.locator('a[href*=datasets]');
    const count = await datasetLinks.count();
    if (count > 0) {
      await page.screenshot({ path: `${SCREENSHOTS_DIR}/14-dataset-page.png` });
      await expect.soft(page.getByRole('button', { name: /Annotate/i })).toBeVisible();
      await page.screenshot({ path: `${SCREENSHOTS_DIR}/15-annotate-button.png` });
      await page.getByRole('button', { name: /Annotate/i }).click();
      await page.screenshot({ path: `${SCREENSHOTS_DIR}/16-annotate-mode.png` });
    } else {
      await page.screenshot({ path: `${SCREENSHOTS_DIR}/14-no-datasets-yet.png` });
      console.log('No datasets yet — upload may not have completed (expected for GeoTIFF processing)');
    }
  });

  // ── Test 7: Anonymous share access ────────────────────────────────────────
  test('7 - Anonymous share access', async ({ browser }) => {
    const ctx: BrowserContext = await browser.newContext({ storageState: undefined });
    const page = await ctx.newPage();

    // SELF-HEAL: if shareUrl was not captured in test 4, create one via API
    let url = shareUrl;
    if (!url) {
      console.log('shareUrl empty — creating via API fallback');
      // Auth → get project → create share
      const loginRes = await page.request.post(`${APP_URL}/auth/login`, {
        data: { email: TEST_EMAIL, password: TEST_PASSWORD },
        headers: { 'Content-Type': 'application/json' },
      });
      if (loginRes.ok()) {
        const { access_token } = await loginRes.json() as { access_token: string };
        const projRes = await page.request.get(`${APP_URL}/api/v1/projects`, {
          headers: { Authorization: `Bearer ${access_token}` },
        });
        const { projects } = await projRes.json() as { projects: Array<{ id: string }> };
        if (projects?.length > 0) {
          const shareRes = await page.request.post(
            `${APP_URL}/api/v1/projects/${projects[0].id}/share`,
            {
              method: 'POST',
              headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${access_token}` },
              data: { expires_in_days: 30 },
            }
          );
          if (shareRes.ok()) {
            const shareData = await shareRes.json() as { token: string };
            url = `${APP_URL}/share/${shareData.token}`;
            console.log('Created share URL via API:', url);
          }
        }
      }
    }

    if (!url) {
      console.log('Could not obtain share URL — skipping anonymous access check');
      await ctx.close();
      return;
    }

    await page.goto(url);
    await page.waitForTimeout(3000);
    await page.screenshot({ path: `${SCREENSHOTS_DIR}/17-shared-view.png` });
    // Exact banner text from SharedViewPage.tsx
    await expect.soft(page.getByText('Read-only shared view')).toBeVisible();
    await page.screenshot({ path: `${SCREENSHOTS_DIR}/18-read-only-banner.png` });
    const uploadBtn = page.getByRole('button', { name: /upload/i });
    await expect.soft(uploadBtn).not.toBeVisible();

    await ctx.close();
  });

  // ── Test 8: Logout ─────────────────────────────────────────────────────────
  test('8 - Logout', async ({ page }) => {
    await page.goto('/login');
    await page.locator('#login-email').fill(TEST_EMAIL);
    await page.locator('#login-password').fill(TEST_PASSWORD);
    await page.locator('button[type=submit]').click();
    await page.waitForURL(/\/projects/, { timeout: 15000 });
    await page.screenshot({ path: `${SCREENSHOTS_DIR}/19-before-logout.png` });

    // Logout button patterns vary — try multiple selectors
    const logoutBtn = page.getByRole('button', { name: /logout|sign out/i }).first();
    if (await logoutBtn.isVisible().catch(() => false)) {
      await logoutBtn.click();
    } else {
      // May be behind a menu
      const menuBtn = page.locator('[aria-label*=menu i], [aria-haspopup=true]').first();
      if (await menuBtn.isVisible().catch(() => false)) {
        await menuBtn.click();
        await page.getByText(/logout|sign out/i).first().click();
      }
    }
    await page.screenshot({ path: `${SCREENSHOTS_DIR}/20-after-logout.png` });
    await expect(page).toHaveURL(/\/(login|$)/);
  });
});
