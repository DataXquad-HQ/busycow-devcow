# SPA Screenshot Pattern — Authenticated Pages

## Problem

Chromium headless (`--screenshot`) cannot hold a login session across redirects
for a React SPA. A data-URI shim that sets `localStorage` and then redirects
does not survive because `--virtual-time-budget` fires before React hydrates.
The screenshot always shows the login page, not the authenticated content.

## Solution — Playwright with `storageState`

Playwright (v1.60+) supports injecting `localStorage` directly into a browser context
before navigation, so the SPA's `zustand` (or any localStorage-based) auth store is
pre-seeded before the first React render.

### Install (one-time)

```bash
cd /tmp
npm install playwright 2>&1 | tail -3
npx playwright install chromium 2>&1 | tail -3
```

### Script Template (`/tmp/screenshot_pages.js`)

```js
const { chromium } = require('playwright');

const BASE = 'http://<VM_IP>';
const TOKEN = process.env.GX_TOKEN;

// Build the auth state that the SPA reads from localStorage
const AUTH_STATE = JSON.stringify({
  state: {
    token: TOKEN,
    user: { username: 'admin', email: 'admin@example.com' },
    isAuthenticated: true
  },
  version: 0   // zustand persist version field
});

async function screenshotPage(page, url, outPath, waitMs = 2500) {
  await page.goto(url, { waitUntil: 'networkidle', timeout: 15000 }).catch(() => {});
  await page.waitForTimeout(waitMs);
  await page.screenshot({ path: outPath });
  console.log(`✓ ${outPath}`);
}

(async () => {
  const browser = await chromium.launch({ args: ['--no-sandbox'] });

  // Authenticated context — localStorage pre-seeded
  const authCtx = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    storageState: {
      origins: [{
        origin: BASE,
        localStorage: [{ name: 'gx-auth', value: AUTH_STATE }]
      }]
    }
  });
  const page = await authCtx.newPage();

  // 1. Unauthenticated page (login) — fresh context
  const anonCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await screenshotPage(await anonCtx.newPage(), `${BASE}/`, '/tmp/ss_login.png', 1500);
  await anonCtx.close();

  // 2. Authenticated pages
  await screenshotPage(page, `${BASE}/projects`,                '/tmp/ss_projects.png', 3000);
  await screenshotPage(page, `${BASE}/projects/<PROJECT_ID>`,   '/tmp/ss_project.png',  3000);

  await browser.close();
})();
```

### Run

```bash
# 1. Get a token via the auth API
TOKEN=$(sudo docker exec gx-registry curl -s -X POST \
  http://localhost:5000/users/authenticate \
  -F 'Username=admin' -F 'Password=password123' \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['token'])")

# 2. Run the screenshot script
GX_TOKEN=$TOKEN node /tmp/screenshot_pages.js
```

## Key Points

- `storageState.origins[].localStorage` is the correct Playwright API for injecting
  `localStorage` before navigation. This matches the key name used by `zustand`'s
  `persist` middleware (usually `'gx-auth'` or whatever `name:` is in the store config).
- Use separate `BrowserContext` instances for authenticated vs unauthenticated pages
  (different contexts = different localStorage).
- `waitUntil: 'networkidle'` + `waitForTimeout(2500)` gives the SPA enough time to
  render data fetched from the API after hydration.
- The script must run from a directory that has `playwright` installed
  (e.g. `/tmp` after `npm install playwright` there, or the project root if it's a dep).

## Zustand Store Key Discovery

If you don't know the localStorage key name, read it from the store:
```bash
grep -r "name:" services/frontend/src/store/*.ts
# → name: "gx-auth"   ← this is the localStorage key
```

## Limitation

Screenshots taken on the server VM via headless Chromium always render at the
breakpoint for 1440×900 viewport. Tailwind utility classes render correctly
in a real browser — the screenshot is accurate but may look slightly different
from Chrome DevTools due to font anti-aliasing differences.
