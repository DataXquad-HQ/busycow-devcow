# GX-GeoShare — Known Bugs Tracker
_Updated after Sprint 20 (2026-05-19)_

Track confirmed bugs here so crew scripts can reference them and avoid re-discovering.

---

## B1 — `/auth/me` returns empty strings for email/name/role
**Severity:** Medium  
**Sprint Origin:** Sprint 10–15 (auth independence)  
**Status:** Open — documented, not yet fixed  

**Root cause:** GX-GeoShare's JWT access token only embeds `sub` (user UUID) and `org_id`
claims. The `/me` endpoint in `auth.py` reads profile fields from the JWT claims dict, not
from the database. Because email/name/role are not in the token, all return as empty string.

```python
# auth.py — current (broken)
@router.get("/me")
async def me(current_user: Dict[str, Any] = Depends(get_current_user)):
    return UserProfile(
        id=str(current_user.get("sub", "")),
        email=str(current_user.get("email", "")),    # always "" — not in JWT
        name=str(current_user.get("name", "")),      # always "" — not in JWT
        org_id=str(current_user.get("org_id", "")),  # present in JWT
        role=str(current_user.get("role", "")),      # always "" — not in JWT
    )
```

**Fix pattern:** Look up user from DB by `sub` claim:
```python
async def me(current_user: Dict[str, Any] = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user_id = current_user.get("sub")
    user = await db.get(User, uuid.UUID(user_id))
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return UserProfile(id=str(user.id), email=user.email, name=user.name, ...)
```

**Impact:** UI shows blank user display name. Does NOT block login redirect
(the auth store sets `isAuthenticated=true` regardless of empty profile).

---

## B2 — Playwright E2E login fails when pointing at `:3000` (no Caddy)
**Severity:** Medium (E2E environment issue)  
**Sprint Origin:** Sprint 20 E2E run  
**Status:** Open — fix is a config change  

**Root cause:** `authClient.ts` uses `baseURL: ""` (relative URLs). When Playwright
targets `localhost:3000` (raw Vite static server), `/auth/login` returns the SPA HTML
not the API. Login silently fails → page stays at `/login`.

**Fix:** Point Playwright at `:80` (Caddy port) and ensure Caddy container is running.
See `references/gui-feature-sprint-orchestration.md` → "E2E: Caddy Proxy Is Required for Auth".

---

## B3 — `infoMap` fetches bypass `gxClient` auth interceptor (Sprint 19)
**Severity:** Low (inconsistency, not a crash)  
**Sprint Origin:** Sprint 19  
**Status:** Open — non-blocking, flagged in review notes  

**Root cause:** The `infoMap` useEffect in `ProjectDetailPage.tsx` constructs its own `fetch`
call with a manually-assembled `Authorization` header, rather than going through `gxClient`
(the axios instance with token-refresh interceptors). If the access token expires mid-session,
the info fetch will 401 silently while other API calls auto-refresh.

**Fix pattern:** Add a `getDatasetInfoAll(ids: string[])` helper to `gxClient.ts` that uses
the axios instance, then call that in the useEffect.

---

## B4 — Backend search/sort params not wired to frontend (Sprint 19)
**Severity:** Low  
**Sprint Origin:** Sprint 19  
**Status:** Open — client-side filtering is fine for current dataset counts  

**Root cause:** `listDatasets()` in `gxClient.ts` doesn't pass `search` and `sort` query
params yet. The backend supports them (`?search=&sort=`) but the frontend only filters
client-side over the already-fetched list.

**Fix:** Add `search?: string; sort?: string` to `listDatasets()` params and pass them
through. Becomes important when projects have 50+ datasets.

---

## Sprint 18–20 Delivery Summary (for context)
| Sprint | Feature | Status |
|--------|---------|--------|
| 18 | Spatial metadata (bbox/centroid/area/resolution/location) on datasets | ✅ Shipped |
| 18 | Nominatim reverse geocoding | ✅ Shipped |
| 18 | SharedViewPage fly-to via CameraControls | ✅ Shipped |
| 19 | Dataset search bar + sort dropdown | ✅ Shipped |
| 19 | Colored letter avatars + location/area on cards | ✅ Shipped |
| 19 | Backend search/sort query params | ✅ Shipped |
| 20 | ProjectMapOverview mini Cesium globe | ✅ Shipped |
| 20 | Dataset download button + backend endpoint | ✅ Shipped |
