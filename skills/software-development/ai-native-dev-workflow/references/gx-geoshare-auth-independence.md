# GX-GeoShare — Auth Independence Design Reference

_Created 2026-05-17. Based on crew analysis of post-Sprint 9 codebase._

## Project State
- Repo: `~/projects/gx-geoshare` | GitHub: `kevinchan3322/gx-geoshare`
- **9 sprints complete** as of this analysis. Auth sprints are numbered **10–15**.
- Plan file: `AUTH_INDEPENDENCE_PLAN.md` (committed `cc03ad9`, 2127 lines)
- GBrain: `gx-geoshare/auth-independence-plan`

## DroneDB Auth Coupling Points (what to decouple)

| File | Coupling | Action |
|------|----------|--------|
| `app/core/auth.py` | RS256 JWKS fetched from DroneDB Registry URL | Keep HS256 path; disable RS256 |
| `app/core/config.py` | `get_jwks_url()` points to DroneDB Registry | Add `AUTH_PROVIDER` env var |
| `app/models/user.py` | `registry_user_id` field anchors identity to DroneDB | → nullable (Sprint 10), then optional |
| `app/models/user.py` | `OrganisationMember.registry_user_id` | → add `local_user_id` FK in Sprint 13 |
| `services/frontend/src/store/authStore.ts` | Calls DroneDB Registry login API | Replace in Sprint 14 |

## What Stays Unchanged (do NOT touch)
- Data partition: `org_id` is a JWT claim string — any issuer works, no code change needed
- `registry_ds_id` on Dataset model — this is a **storage reference** to DroneDB Registry, not auth
- Upload pipeline: `geotiff_ingest.py`, `registry_client.py` — unchanged
- Tile serving endpoints — unchanged

## Architecture Decisions (locked in)

| Decision | Detail |
|----------|--------|
| Auth mode | HS256 local JWT (already supported in `auth.py`) |
| Access token TTL | 15 minutes (`JWT_ACCESS_EXPIRE_MINUTES=15`) |
| Refresh token TTL | 30 days (`JWT_REFRESH_EXPIRE_DAYS=30`) |
| Password hashing | bcrypt cost 12 (configurable via `BCRYPT_ROUNDS`) |
| Refresh token storage | SHA-256 hash in `refresh_tokens` table; raw token to client only |
| Refresh strategy | Token rotation — old token revoked on each refresh |
| Feature flag | `AUTH_PROVIDER` env var: `dronedb \| local \| dual` |
| org_id in JWT | Embedded as claim — data partition unchanged |

## Sprint Summary (10–15)

| Sprint | Focus | Risk | Est Days |
|--------|-------|------|----------|
| Sprint 10 | DB foundation: `password_hash`, `is_active`, `RefreshToken` model, Alembic | 🔴 | 1.5 |
| Sprint 11 | JWT HS256 engine + `/auth/*` endpoints + dual-mode feature flag | 🟡 | 5 |
| Sprint 12 | `Org` model + `/users/me` + `/orgs/{id}/members` + invite/role APIs | 🟡 | 3 |
| Sprint 13 | Data migration: `local_user_id` backfill, `get_current_user()` cut-over | 🔴 HIGH | 3 |
| Sprint 14 | Frontend: `authClient.ts`, `authStore.ts` refresh queue, `RegisterPage` | 🟡 | 5 |
| Sprint 15 | Hardening: rate limiting (slowapi), password reset, account lockout, audit log | 🟢 | 5 |

## Sprint 13 Rollback (CRITICAL)
Sprint 13 is the riskiest — always take a pg_dump snapshot first:
```bash
mkdir -p ~/projects/gx-geoshare/backups
docker exec gx-postgres pg_dump -U gx gxgeoshare \
  > ~/projects/gx-geoshare/backups/pre_sprint13_$(date +%Y%m%d_%H%M%S).sql
```
If Sprint 13 fails:
1. `docker compose down`
2. Restore: `docker exec -i gx-postgres psql -U gx gxgeoshare < backups/pre_sprint13_TIMESTAMP.sql`
3. Set `AUTH_PROVIDER=dronedb` in `.env`
4. `docker compose up -d`

## New Files Created by Auth Sprints

```
services/gx-api/app/core/feature_flags.py       # Sprint 10
services/gx-api/app/core/security.py            # Sprint 11
services/gx-api/app/services/auth_service.py    # Sprint 11
services/gx-api/app/routers/auth.py             # Sprint 11
services/gx-api/app/models/org.py               # Sprint 12
services/gx-api/app/routers/users.py            # Sprint 12
services/gx-api/app/routers/orgs.py             # Sprint 12
services/gx-api/app/models/password_reset_token.py  # Sprint 15
services/gx-api/app/models/auth_event.py        # Sprint 15
services/gx-api/scripts/migrate_registry_users.py   # Sprint 13
services/frontend/src/api/authClient.ts         # Sprint 14
services/frontend/src/pages/RegisterPage.tsx    # Sprint 14
services/frontend/src/pages/ForgotPasswordPage.tsx  # Sprint 15
services/frontend/src/pages/PasswordResetPage.tsx   # Sprint 15
```

## Sprint 15 Hardening — Implementation Patterns

### Rate Limiting (slowapi + Redis)
- `slowapi>=0.1.9` + Redis backend (shared across workers)
- `@limiter.limit("5/minute")` on login + register, keyed by `get_remote_address`
- `RATE_LIMIT_ENABLED` env var: set `false` to disable (dev/test bypass) — register no-op limiter so decorator doesn't raise at startup
- 429 response: `{"detail": "Rate limit exceeded. Try again in 60 seconds."}` + `Retry-After: 60` header

### Account Lockout (Redis counter)
- Key pattern: `auth:lockout:{email_lowercase}`
- Check BEFORE bcrypt to prevent timing-based bypass
- `INCR` + `EXPIRE` on failure (sliding window); `DEL` on success
- `MAX_LOGIN_ATTEMPTS=5`, `LOCKOUT_MINUTES=15` — both configurable via env
- Lockout (email-based) + rate limit (IP-based) are independent complementary defenses

### Password Reset Flow
- Token: `secrets.token_urlsafe(32)` → stored as `SHA-256` hex digest (never raw token in DB)
- Always return HTTP 200 on reset-request (anti-enumeration — never reveal if email exists)
- SMTP optional: if `SMTP_HOST` not set, log reset URL to console for dev (`logger.info`)
- Token validation order: not-found → already-used → expired → update password
- `PasswordResetToken`: `expires_at = now() + 1hr`, `used` bool, cascade-delete on user

### Audit Log (AuthEvent)
- NO FK constraint on `user_id` — audit history must survive user deletion
- Log `login_failure` with `user_id=None` when email is not found (unknown caller)
- Events: `login_success`, `login_failure`, `logout`, `register`, `password_change`, `password_reset`, `token_refresh`
- Indexes: `(user_id, created_at)` composite + standalone `created_at`

### Production Cut-Over
When ready to switch from DroneDB to local auth:
```bash
# In ~/projects/gx-geoshare/.env
AUTH_PROVIDER=local  # was: dronedb

# Restart API
sudo docker compose restart gx-api
```
