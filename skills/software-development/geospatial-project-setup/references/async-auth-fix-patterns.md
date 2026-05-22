# Async Auth Fix Patterns — GX-GeoShare

Recurring failure modes in the FastAPI + SQLAlchemy async + passlib/bcrypt + slowapi stack,
with exact fixes. All confirmed in production on the GX-GeoShare sprint series (May 2026).

---

## 1. SQLAlchemy `MissingGreenlet` on lazy-loaded relationships

**Symptom:** `sqlalchemy.exc.MissingGreenlet: greenlet_spawn has not been called; can't call await_only() here`
traceback going through `sqlalchemy/orm/session.py _connection_for_bind` and `sqlalchemy/orm/strategies.py _emit_lazyload`.

**Root cause:** ORM model has `lazy="select"` relationship. After `await db.commit()` + `await db.refresh(user)`,
calling code accesses `user.organisation_memberships` (or any lazy relationship) outside the async session context.
SQLAlchemy tries to load it synchronously — impossible in async.

**Fix:** Replace `await db.refresh(user)` with an explicit async query using `selectinload`:
```python
from sqlalchemy.orm import selectinload

result2 = await db.execute(
    select(User)
    .options(selectinload(User.organisation_memberships))
    .where(User.id == user.id)
)
user = result2.scalar_one()
# Do NOT call db.refresh() — this replaces it
```

**Apply to:** Every service function that returns a User to code that touches relationships:
- `register_user()` — after `await db.commit()`
- `authenticate_user()` — after `await db.commit()` (last_login_at update)
- Any future function that returns a User object to `issue_token_pair()`

**Why `db.refresh()` doesn't help:** `db.refresh(user)` only reloads scalar columns by default, not relationships.
Even adding `attribute_names=['organisation_memberships']` to `db.refresh()` can fail in some SQLAlchemy versions.
The explicit `select + selectinload` is the only reliable fix.

---

## 2. `passlib 1.7.4 + bcrypt ≥4.x` crash

**Symptom:** `ValueError: password cannot be longer than 72 bytes, truncate manually if necessary`
in `passlib/handlers/bcrypt.py detect_wrap_bug`. Fires at `CryptContext` instantiation, which happens
on every call to `hash_password()` or `verify_password()` when using passlib.

**Root cause:** passlib 1.7.4's internal self-test passes a >72-byte secret to bcrypt. bcrypt 4+ enforces
strict mode and rejects it. Every `CryptContext(schemes=["bcrypt"])` call crashes.

**Fix:** Bypass passlib entirely:
```python
import bcrypt as _bcrypt_lib

def hash_password(plain: str) -> str:
    if not plain:
        raise ValueError("Password must not be empty.")
    rounds = getattr(settings, "BCRYPT_ROUNDS", 12)
    salt = _bcrypt_lib.gensalt(rounds=rounds)
    return _bcrypt_lib.hashpw(plain.encode("utf-8"), salt).decode("utf-8")

def verify_password(plain: str, hashed: str) -> bool:
    try:
        return _bcrypt_lib.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False
```

Remove `from passlib.context import CryptContext` and `_get_pwd_context()`. The `bcrypt` package
is already installed as a passlib dependency — no new pip install needed.

**Verify fix works inside Docker:**
```bash
sudo docker exec gx-api python3 -c "
import bcrypt
h = bcrypt.hashpw(b'TestPassword123', bcrypt.gensalt(rounds=12))
print('hash ok:', bcrypt.checkpw(b'TestPassword123', h))
"
```

---

## 3. `slowapi` rate limiter + async FastAPI + Redis = `MissingGreenlet`

**Symptom:** Same `MissingGreenlet` error, traceback going through the rate limiter decorator
`@limiter.limit("5/minute")`. Fires on auth endpoints that use async DB sessions.

**Root cause:** `slowapi 0.1.9` with Redis storage performs a sync check inside the decorator,
even when `RATE_LIMIT_ENABLED=False`. In async FastAPI endpoints, this triggers the greenlet error.

**Fix:** Remove `@limiter.limit("5/minute")` from auth endpoints that hit the async DB:
- `POST /auth/register`
- `POST /auth/login`
- `POST /auth/password-reset`
- `POST /auth/password-reset-request`

This is acceptable for dev/demo; for production, replace slowapi with an async-compatible rate limiter
(e.g. `fastapi-limiter` backed by Redis with `aioredis`).

**Also set in docker-compose.yml:**
```yaml
environment:
  RATE_LIMIT_ENABLED: "false"
```

---

## 4. Login endpoint: JSON body, not URLSearchParams

**Symptom:** Frontend login returns 422 `model_attributes_type: Input should be a valid dictionary`.

**Root cause:** FastAPI's `LoginRequest` Pydantic model reads JSON. Sending
`Content-Type: application/x-www-form-urlencoded` with `username=` returns 422 because Pydantic
can't parse a form-encoded string as a dict.

**Fix in `authClient.ts`:**
```typescript
export async function login(email: string, password: string): Promise<AuthTokens> {
  const response = await authAxios.post<AuthTokens>(
    "/auth/login",
    { email, password },
    { headers: { "Content-Type": "application/json" } },
  );
  return response.data;
}
```

**NOT** `new URLSearchParams()` with `body.append("username", email)` — that is the OAuth2 pattern,
not what a plain Pydantic `LoginRequest` accepts.

---

## 5. Docker Compose named containers: env vars require full stop+rm+up

**Symptom:** New env vars added to `docker-compose.yml environment:` block don't appear in
`docker inspect <name> --format '{{json .Config.Env}}'` after `docker compose restart` or
`docker compose up -d --force-recreate`.

**Root cause:** When a service has `container_name: gx-api`, Docker Compose reuses the existing
container rather than recreating it. `restart` only restarts the process; `up -d` may silently
no-op if the container already exists.

**Fix — the only reliable sequence:**
```bash
sudo docker stop gx-api
sudo docker rm gx-api
sudo docker compose -f docker-compose.yml -f docker-compose.override.yml up -d gx-api
# Wait for health check
sleep 12
# Verify
sudo docker inspect gx-api --format '{{json .Config.Env}}' | python3 -c \
  "import sys,json; [print(e) for e in json.load(sys.stdin) if 'NEW_VAR' in e]"
```

**Note on `.env` vs `environment:` block:** `docker-compose.yml` uses `${VAR}` substitution from
the project root `.env` file. Adding a var to `.env` makes it available for substitution (`${VAR}`)
but does NOT automatically inject it into the container unless there's a matching `environment:` entry
that references it. Add both:
```env
# .env
JWT_SECRET_KEY=${JWT_SECRET}   # variable substitution uses JWT_SECRET value
```
```yaml
# docker-compose.yml
environment:
  JWT_SECRET_KEY: ${JWT_SECRET}   # injects resolved value into container
```

---

## 6. Annotation router double-prefix

**Symptom:** OpenAPI shows `/api/v1/api/v1/datasets/{id}/annotations` instead of
`/api/v1/datasets/{id}/annotations`.

**Root cause:**
```python
# annotations.py — WRONG:
router = APIRouter(prefix="/api/v1/datasets", tags=["annotations"])

# main.py:
app.include_router(annotations_router.router, prefix="/api/v1")
# Result: /api/v1 + /api/v1/datasets = /api/v1/api/v1/datasets
```

**Fix:**
```python
# annotations.py — CORRECT:
router = APIRouter(prefix="/datasets", tags=["annotations"])
# main.py prefix="/api/v1" supplies the version → /api/v1/datasets
```

**Verify:**
```bash
curl -s http://localhost:8000/openapi.json | python3 -c \
  "import sys,json; d=json.load(sys.stdin); [print(p) for p in d['paths'] if 'annot' in p]"
# Expected: /api/v1/datasets/{dataset_id}/annotations
# NOT:      /api/v1/api/v1/datasets/{dataset_id}/annotations
```

---

## 7. Playwright spec: never pass large content via `$()` substitution

**Symptom:** Claude Code prints `"no stdin data received in 3s, proceeding without it"` and
generates an empty or skeleton response. The spec is never written.

**Root cause:** Shell `$()` substitution for large strings (>5KB) causes stdin timeout when
passed to Claude Code via `-p "$(cat file.md)"`.

**Fix pattern:**
```python
# WRONG — causes stdin timeout:
bash(command=f'{CLAUDE} -p "$(cat /tmp/big_spec_prompt.md)" ...')

# CORRECT — write file via Claude Code Write tool, run separately:
bash(command=f'{CLAUDE} -p "Write a complete Playwright spec to {SPEC_PATH} with these tests: ..." '
     f'--allowedTools Write,Bash,Read --max-turns 40 2>&1 | tee {BUILD_LOG}')
# Then in a separate bash call:
bash(command=f'npx playwright test {SPEC_PATH} --reporter=list 2>&1 | tee {RESULTS}')
```
