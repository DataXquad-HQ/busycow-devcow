# Independent Auth Sprint Pattern
_Verified across GX-GeoShare Sprints 10–14, 2026-05-17_

## Architecture decisions that apply to any FastAPI + React independent auth migration

### Backend JWT setup (HS256)
- **python-jose[cryptography]** for JWT, **passlib[bcrypt]** for passwords, **email-validator** for Pydantic EmailStr
- `JWT_SECRET_KEY` in config (Optional[str] = None — must be set when AUTH_PROVIDER=local)
- Access token: 15 min TTL, Refresh token: 30 days, stored as SHA-256 hash in DB
- Token claims: `sub` (user UUID), `org_id` (data partition key), `roles`, `jti`, `type`
- Refresh token rotation: revoke old before issuing new (prevents token reuse)
- `algorithm` pinned to `["HS256"]` in decode functions — reject RS256 via local path

### Feature flag pattern for zero-downtime migration
```python
# app/core/feature_flags.py
class AuthProvider(str, Enum):
    DRONEDB = "dronedb"   # default — existing auth untouched
    LOCAL   = "local"     # local HS256 only
    DUAL    = "dual"      # try local first, fall back to old auth

# config.py
AUTH_PROVIDER: str = "dronedb"  # safe default
```
`get_current_user()` in `auth.py` checks the flag and routes to the right decode path.
DroneDB code is never deleted — only dormant.

### Data migration pattern (registry_user_id → local UUID)
1. Add `local_user_id` as nullable FK with `ondelete="SET NULL"` to membership table
2. Write idempotent backfill script (WHERE local_user_id IS NULL guard)
3. Run backfill, validate counts
4. Switch to `AUTH_PROVIDER=dual` and test both token types return same data
5. Only then cut over to `AUTH_PROVIDER=local`

### Frontend auth replacement
- `authClient.ts`: dedicated axios instance, no interceptors (avoid circular import with gxClient)
- FastAPI OAuth2PasswordRequestForm: `/auth/login` **MUST** send `application/x-www-form-urlencoded` with fields `username` (not `email`) and `password`
- Silent refresh + request queue pattern in `gxClient.ts` (not authClient) — prevents parallel refresh races
- `authStore`: persist `accessToken` + `refreshToken` to localStorage; derive `orgId` from JWT claims via `jwtDecode`
- Keep backward-compat `token` alias on store state until all consumers updated

### Sprint ordering (proven)
| Sprint | What | Key risk |
|--------|------|----------|
| S10 | DB foundation: auth fields, RefreshToken model, migrations | Migration ordering (registry_user_id nullable FIRST) |
| S11 | JWT engine + /auth/* endpoints | EmailStr needs email-validator; login endpoint needs URLSearchParams |
| S12 | Org model + /users/me + /orgs/* | Last-owner guard; cross-org isolation in role middleware |
| S13 | Data migration: local_user_id FK + backfill | Always DB snapshot first; idempotent backfill |
| S14 | Frontend cut-over | Split 6 tasks into ≤3 per Claude Code pass; URLSearchParams for login |
| S15 | Hardening: rate limit, reset flow, audit log | slowapi + Redis; token hash for reset tokens |

### Migration chain note
Sprint migrations must chain correctly: S10_001 → S10_002 → S13_001 → S12_001 (orgs added after data migration in this project). `down_revision` must match the actual previous head — always check with `alembic current` before writing migration files.

### Pydantic EmailStr — requires email-validator package
Any model using `EmailStr` will raise `ImportError` at class definition time if `email-validator` is not installed. Add `email-validator==2.2.0` to `requirements.txt` alongside passlib and python-jose.
