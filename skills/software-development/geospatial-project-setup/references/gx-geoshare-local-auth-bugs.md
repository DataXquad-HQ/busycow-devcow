# GX-GeoShare Local Auth Bug Diagnostics (Sprint 15-17, May 2026)

When `AUTH_PROVIDER=dual` was enabled, a chain of 5 cascading bugs was discovered.
All are fixed in the codebase. This file documents root causes + fixes for future reference.

---

## BUG A: `passlib 1.7.4 + bcrypt ≥4.x` — `hash_password()` always crashes

**Symptom:** `POST /auth/register` → HTTP 500.  
**Log:** `ValueError: password cannot be longer than 72 bytes` inside `passlib/handlers/bcrypt.py`.  
**Root cause:** passlib's internal self-test runs a >72-byte secret through bcrypt 4.x strict mode.
This crashes every `CryptContext()` instantiation, not just edge cases.

**Fix:** Replace `passlib.context.CryptContext` with direct `bcrypt` calls in `security.py`:
```python
import bcrypt as _bcrypt_lib

def hash_password(plain: str) -> str:
    rounds = getattr(settings, "BCRYPT_ROUNDS", 12)
    salt = _bcrypt_lib.gensalt(rounds=rounds)
    return _bcrypt_lib.hashpw(plain.encode("utf-8"), salt).decode("utf-8")

def verify_password(plain: str, hashed: str) -> bool:
    try:
        return _bcrypt_lib.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False
```
`bcrypt` is already installed (`bcrypt==5.0.0`) — no new dependency needed.

---

## BUG B: SQLAlchemy `MissingGreenlet` from lazy relationship access after `db.refresh()`

**Symptom:** `POST /auth/register` or `POST /auth/login` → HTTP 500 after hash fix.  
**Log:** `sqlalchemy.exc.MissingGreenlet: greenlet_spawn has not been called`  
**Stack frame:** `sqlalchemy/orm/strategies.py _load_for_state → _emit_lazyload → session.execute`  
**Root cause:** `db.refresh(user)` does NOT eagerly load `user.organisation_memberships`.
When `issue_token_pair()` accesses `user.organisation_memberships` (to collect roles),
SQLAlchemy tries to fire a sync lazy-load inside the async context — impossible.

**Fix:** Replace `await db.refresh(user)` with explicit `selectinload` query in **every** endpoint
that passes the user to `issue_token_pair()`:
```python
from sqlalchemy.orm import selectinload

result2 = await db.execute(
    select(User)
    .options(selectinload(User.organisation_memberships))
    .where(User.id == user.id)
)
user = result2.scalar_one()
```
Applied to: `auth_service.register_user()` AND `auth_service.authenticate_user()`.

---

## BUG C: `slowapi` rate limiter triggers `MissingGreenlet` in async endpoints

**Symptom:** `POST /auth/register` still 500 after bug B fix, but ONLY via HTTP (not direct asyncio test).  
**Root cause:** `@limiter.limit("5/minute")` decorator on async FastAPI endpoints uses `limits`
library with sync Redis storage — fires sync DB/Redis calls inside async context.

**Fix (dev):** Set `RATE_LIMIT_ENABLED=false` in `docker-compose.yml` environment block:
```yaml
environment:
  RATE_LIMIT_ENABLED: "false"
```
AND remove `@limiter.limit()` from `/register` and `/login` endpoints.

**Critical:** Setting `RATE_LIMIT_ENABLED=false` in the project root `.env` file does NOT work —
the container environment block in `docker-compose.yml` takes precedence and `.env` is not
automatically loaded into running containers. Must be in the `environment:` YAML block.

---

## BUG D: `request.state.org_id` / `user_id` never populated for local JWT auth

**Symptom:** `GET /api/v1/projects` → HTTP 500 `'State' object has no attribute 'org_id'`  
**Root cause:** All routers read `request.state.org_id` directly (set by the DroneDB JWT middleware).
The local DUAL-auth path in `get_current_user()` decodes the JWT and returns the payload dict,
but never writes to `request.state`. Result: every router call crashes.

**Fix:** In `core/auth.py`, DUAL path, after successful `decode_access_token`:
```python
payload = decode_access_token(token)
# Populate request.state so routers can read org_id / user_id directly
request.state.user_id = payload.get("sub", "")
request.state.org_id  = payload.get("org_id", "")
request.state.email   = payload.get("email", "")
return payload
```

---

## BUG E: `authClient.ts` login sends `URLSearchParams` but backend expects JSON

**Symptom:** Playwright login test: page shows alert `Input should be a valid dictionary or object`.  
**Root cause:** `authClient.ts` was written with `URLSearchParams + body.append("username", email)`.
The FastAPI `LoginRequest` Pydantic model requires JSON `{email, password}`.
Form-encoded body returns HTTP 422.

**Fix:**
```typescript
// WRONG:
const body = new URLSearchParams();
body.append("username", email);
body.append("password", password);
await authAxios.post("/auth/login", body, { headers: { "Content-Type": "application/x-www-form-urlencoded" } });

// CORRECT:
await authAxios.post("/auth/login", { email, password }, { headers: { "Content-Type": "application/json" } });
```

---

## Pre-flight checklist before enabling `AUTH_PROVIDER=dual`

Run these checks in order. Each one depends on the prior:

1. `bcrypt` version: `pip show bcrypt | grep Version` — if ≥4.x, apply Bug A fix
2. Rebuild image: `docker compose build gx-api`
3. Test registration: `curl -X POST .../auth/register -H 'Content-Type: application/json' -d '{"email":"test@example.com","password":"LongPass123!","name":"Test","org_id":null}'` — expect `{"access_token":...}`
4. Test login: same pattern with `/auth/login` and `{"email":..., "password":...}` — expect token
5. Test projects: `curl .../api/v1/projects -H "Authorization: Bearer <token>"` — expect `{"projects":[...]}`
6. Test share URL: create a project, create a share link, verify URL contains the public IP not `gx-api:8000`

---

## Docker env var injection — reliable pattern

```bash
# DOES NOT WORK: setting in .env only
echo "RATE_LIMIT_ENABLED=false" >> .env  # container won't see it

# WORKS: explicit environment block in docker-compose.yml
# Then force-recreate (stop+rm+up, not --force-recreate which silently fails):
sudo docker stop gx-api && sudo docker rm gx-api
sudo docker compose -f docker-compose.yml -f docker-compose.override.yml up -d gx-api

# Verify:
sudo docker inspect gx-api --format '{{json .Config.Env}}' | python3 -c "import sys,json; [print(e) for e in json.load(sys.stdin) if 'RATE' in e or 'AUTH' in e]"
```
