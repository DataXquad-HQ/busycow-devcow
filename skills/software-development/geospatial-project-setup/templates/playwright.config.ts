// GX-GeoShare Playwright config — copy to project root
// playwright.config.ts
import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests',
  use: {
    baseURL: process.env.GX_APP_BASE ?? 'http://YOUR_VM_IP',
    headless: true,
    screenshot: 'on',         // always capture on fail + on pass
    video: 'off',
    trace: 'off',
    viewport: { width: 1280, height: 800 },
  },
  timeout: 60_000,             // 60s per test (Cesium loads slowly)
  retries: 1,                  // one retry before marking failed
  reporter: 'list',
});
