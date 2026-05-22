# FastAPI Async Pitfalls — GX-GeoShare Production Lessons

Bugs encountered and fixed during Sprint 15 (2026-05-18). All involve async/sync boundary violations in a FastAPI + SQLAlchemy asyncpg stack.

---

## Pitfall 1: passlib 1.7.4 + bcrypt ≥4.x Incompatibility

**Stack:** `passlib[bcrypt]==1.7.4` + `bcrypt==5.0.0` + Python 3.12

**Symptom:**
```
passlib.handlers.bcrypt: (trapped) error reading bcrypt version
AttributeError: module 'bcrypt' has no attribute '__about__'
ValueError: password cannot be longer than 72 bytes
```
Every `CryptContext.hash()` call crashes because passlib's internal self-test passes a >72-byte secret, which bcrypt 4+ rejects in strict mode.

**Why it's silent until auth is enabled:** The `CryptContext` is instantiated at call time (`_get_pwd_context()`). If the code path was never reached (e.g., `AUTH_PROVIDER=dronedb` blocking `/auth/register`), the bug never fires.

**Fix — bypass passlib entirely:**
```python
import bcrypt as _bcrypt_lib

def hash_password(plain: str) -> str:
    if not plain: raise ValueError("Password must not be empty.")
    rounds = getattr(settings, "BCRYPT_ROUNDS", 12)
    salt = _bcrypt_lib.gensalt(rounds=rounds)
    return _bcrypt_lib.hashpw(plain.encode("utf-8"), salt).decode("utf-8")

def verify_password(plain: str, hashed: str) -> bool:
    try:
        return _bcrypt_lib.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False
```

**Verify fix works inside container:**
```bash
sudo docker exec gx-api python3 -c "
from app.core.security import hash_password
print(hash_password('TestPass123!'))
"
# Should print $2b$12$... hash, not raise
```

---

## Pitfall 2: SQLAlchemy Lazy Load in Async Context (MissingGreenlet)

**Stack:** SQLAlchemy 2.x async + asyncpg + FastAPI async endpoints

**Symptom:**
```
sqlalchemy.exc.MissingGreenlet: greenlet_spawn has not been called;
can't call await_only() here.
```
Traceback goes through `sqlalchemy/orm/strategies.py _emit_lazyload` and `sqlalchemy/orm/session.py _connection_for_bind`.

**Why direct asyncio test passes but HTTP fails:** `asyncio.run()` sets up a proper greenlet context. FastAPI's async handler chain does NOT — lazy loads that happen outside the session context fail.

**Root pattern:** Any ORM object with `lazy="select"` relationships (the SQLAlchemy default) will crash if those relationships are accessed after the async session commits/closes.

**Common trigger in GX-GeoShare:**
```python
# register_user() commits, returns user
# Then caller does:
tokens = await issue_token_pair(db=db, user=user, org_id=org_id)
# issue_token_pair accesses user.organisation_memberships → lazy load → crash
```

**Fix — eager load with selectinload after commit:**
```python
from sqlalchemy.orm import selectinload

await db.commit()
# Eagerly reload with the relationship we'll need
result2 = await db.execute(
    select(User)
    .options(selectinload(User.organisation_memberships))
    .where(User.id == new_user.id)
)
new_user = result2.scalar_one()
```

**Rule:** Any code path that: (1) creates/modifies a User, (2) commits, (3) passes the User to `issue_token_pair()` MUST use `selectinload`. Check: `register_user`, `authenticate_user`, `refresh_token_pair`.

**Defensive pattern for all handlers:** Use `selectinload` on every `select(User)` query that will return objects accessed outside the query call:
```python
result = await db.execute(
    select(User)
    .options(selectinload(User.organisation_memberships))
    .where(User.email == email)
)
```

---

## Pitfall 3: slowapi Rate Limiter + asyncpg = MissingGreenlet

**Stack:** `slowapi==0.1.9` + Redis backend + FastAPI async

**Symptom:** HTTP 500 on every request to `@limiter.limit("5/minute")` decorated endpoints. Traceback goes through slowapi internals → sync SQLAlchemy session.

**Root cause:** slowapi 0.1.9 uses the `limits` library for storage. The `limits` Redis backend uses sync IO internally. When called from an async FastAPI handler, it triggers a sync connection attempt inside the async event loop.

**Fix for dev/demo:** Disable rate limiting:
```yaml
# docker-compose.yml
environment:
  RATE_LIMIT_ENABLED: "false"
```

**Fix for production:** Either:
- Pin to slowapi version with async Redis support
- Use a different rate limiter (`fastapi-limiter` with aioredis is fully async)

**Important:** `RATE_LIMIT_ENABLED=false` must be in `docker-compose.yml`'s `environment:` block OR in the root `.env` (which compose reads for `${VAR}` substitution but does NOT automatically pass to containers). After changing, you must recreate the container (not just restart).

---

## Pitfall 4: JWT_SECRET vs JWT_SECRET_KEY — Two Different Settings Fields

**Stack:** FastAPI + python-jose + dual auth mode

**Symptom:**
```
RuntimeError: JWT_SECRET_KEY is not configured.
Set it via the JWT_SECRET_KEY environment variable when using local auth.
```
...even though `JWT_SECRET` is clearly set in the container env.

**Root cause:** The codebase has TWO separate settings fields:
- `JWT_SECRET` — used by DroneDB auth path (HS256 shared secret for verifying DroneDB tokens)
- `JWT_SECRET_KEY` — used by local auth path (`security.py:_secret_key()`)

Both can/should point to the same value, but they are separate settings.

**Fix:** Add both to `docker-compose.yml`:
```yaml
environment:
  JWT_SECRET: ${JWT_SECRET}
  JWT_SECRET_KEY: ${JWT_SECRET}   # ← add this for local/dual auth
```
And in root `.env`:
```bash
JWT_SECRET=<long-random-string>
JWT_SECRET_KEY=${JWT_SECRET}  # or repeat the value
```

---

## Pitfall 5: docker compose env var changes don't propagate without full recreation

**Symptom:** Added env vars to `docker-compose.yml`. Ran `docker compose restart` or `docker compose up -d`. `docker inspect` shows the old env, new vars missing.

**Root cause:** `restart` never changes env. `up -d` skips recreation when the container already exists with the same compose config-hash. The config-hash is stored in a container label and may be stale.

**Fix — kill, remove, recreate:**
```bash
sudo docker kill gx-api
sudo docker rm gx-api
sudo docker compose -f docker-compose.yml -f docker-compose.override.yml up -d gx-api
# Wait ~15s for health check, then verify:
sudo docker inspect gx-api --format '{{json .Config.Env}}' \
  | python3 -c "import sys,json; [print(e) for e in json.load(sys.stdin)]"
```

**Never use `docker compose restart` to pick up env var changes.** It is only useful for restarting a container whose code changed via hot-reload.

**Root `.env` vs container env:** The root `.env` file serves TWO purposes:
1. Shell variable substitution for `${VAR}` in docker-compose.yml at parse time
2. Does NOT automatically pass vars into containers (unlike an `env_file:` directive)

To pass a new var to a container: put it in the `environment:` block of docker-compose.yml, referencing `${VAR}` if it needs substitution from `.env`.

---

## Pitfall 6: Pydantic password Field validation — add to schema, not service

**Pattern:** When enabling local registration, password strength validation belongs on the **Pydantic schema** (`RegisterRequest`, `PasswordResetBody`), not in the service layer or `hash_password`.

```python
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=12, description="Minimum 12 characters")
    name: str
    org_id: Optional[str] = None
```

This returns a clean HTTP 422 with a helpful message (`"String should have at least 12 characters"`) instead of a 500 from deeper validation. FastAPI serializes Pydantic validation errors automatically.

**Don't forget `PasswordResetBody.new_password`** — the same constraint must apply to password reset, or users can reset to a weak password after strong registration is enforced.
