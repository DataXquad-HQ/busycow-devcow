# Caddy Static Serving with Vite + vite-plugin-cesium

## The Problem

When a Vite project uses `base: '/infra/'` and `vite-plugin-cesium`, the build output has a nested structure:

```
dist/
  index.html          ← references /infra/cesium/Cesium.js
  assets/
    index-XXX.js
  infra/              ← vite-plugin-cesium copies here because base='/infra/'
    cesium/
      Cesium.js
      Workers/
      Assets/
      Widgets/
```

Caddy's `handle_path /infra/*` strips the `/infra` prefix. So a browser request for `/infra/cesium/Cesium.js` becomes a file lookup for `cesium/Cesium.js` relative to the Caddy root directory.

If you only `rsync dist/` to the Caddy root, Cesium.js lives at `infra/cesium/Cesium.js` — but Caddy looks for `cesium/Cesium.js` (no `infra/` prefix) and falls through to `index.html`. Result: Cesium.js returns HTML, app crashes with `Cesium is not defined`.

## The Fix: Two-rsync Pattern

```bash
# 1. Sync the full dist/ tree (preserves index.html, assets/, infra/ subdir)
rsync -a --delete /home/hunter_lin/projects/infra-inspect/dist/ \
    /home/hunter_lin/projects/gx-geoshare/services/caddy/infra-inspect/

# 2. Also flatten the infra/ subdir contents to the root
#    (so cesium/ lands at /srv/infra-inspect/cesium/ not /srv/infra-inspect/infra/cesium/)
rsync -a /home/hunter_lin/projects/infra-inspect/dist/infra/ \
    /home/hunter_lin/projects/gx-geoshare/services/caddy/infra-inspect/

echo "Verify:"
curl -s http://YOUR_VM_IP/infra/cesium/Cesium.js | head -3
# Should show: /** @license  Cesium ...  (NOT html doctype)
```

## Verification

```bash
# If this returns HTML, the two-rsync wasn't done
curl -s http://<host>/infra/cesium/Cesium.js | head -1
# Correct:  /** @license
# Broken:   <!doctype html>
```

## Why Not Fix the Caddy Config?

Alternative is `handle /infra/*` (without `handle_path`) so the prefix isn't stripped — then serve from a dir that contains `infra/` as a subdir. But this breaks other `/infra/api/*` proxy rules. The two-rsync approach is simpler and doesn't touch Caddy config.

## Impact on E2E Tests

Cesium not loading crashes the entire React app (not just the map page) because `Cesium.js` is loaded via a `<script>` tag in `index.html` before the React bundle. ALL Playwright tests that navigate to any `/infra/` page will fail with `Cesium is not defined` errors. The symptom is: `input#email` not found even on `/infra/login` — the form never renders.

Debugging path: `curl /infra/cesium/Cesium.js | head -1` → if HTML, apply two-rsync fix.
