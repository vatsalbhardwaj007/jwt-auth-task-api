# QA & Final Verification Report — JWT Auth Task Management API

**Date:** 2026-12-29  
**Environment:** Python 3.14.2, FastAPI 0.170.3, Starlette 1.11.2, SQLAlchemy 2.1.10, PyJWT 2.15.1, bcrypt 5.1.0, pytest 9.2.0, Uvicorn 0.58.0, Windows.  
**Database Isolation:** All automated tests executed against isolated temporary SQLite databases (`tmp_path` / `tempfile`). `backend/tasks.db` is excluded from Git and remains clean.

---

## Final Summary (After Fixes)

| Metric | Initial QA Run | Final Verified Run |
|---|---|---|
| Automated `pytest` tests executed | 73 | **79** |
| Passed | 68 | **79** |
| Failed | 5 | **0** |
| Skipped | 0 | **0** |

All bugs and security findings targeted for this release have been resolved and verified by both automated `pytest` tests and live HTTP probes against Uvicorn.

---

## Bugs & Security Issues Fixed

| # | Priority | Issue Identified | Resolution | Verification |
|---|---|---|---|---|
| 1 | Medium | Weak `SECRET_KEY` accepted (< 32 bytes) | Enforced `len(secret_key.encode("utf-8")) >= 32` in `backend/app/auth.py` (RFC 7518 §3.2) | `test_weak_secret_key_fails_startup` PASS; live subprocess exit `1` |
| 2 | Medium | Case-sensitive SQLite `UNIQUE` constraint on `users.username` (race condition window) | Added functional unique indexes `ix_users_username_lower` and `ix_users_email_lower` on `func.lower(...)` in `backend/app/models.py` | `test_sqlite_username_case_sensitivity_constraint` PASS |
| 3 | Medium | Login timing side-channel (`2.7 ms` vs `187.3 ms`, ~69× gap) | Added module-level random `DUMMY_PASSWORD_HASH` and executed `verify_password()` when `user is None` in `backend/app/routers/users.py` | Live 5-req avg: `236.2 ms` (missing) vs `234.0 ms` (wrong pw) |
| 4 | Low | Off-by-one `expires_in` drift (`1799` instead of `1800`) | Computed `expires_in` from the single `now` timestamp inside `create_access_token()` | `test_expires_in_exact_configured_duration` PASS; live `expires_in=1800` |
| 5 | Low | Naive `created_at` timestamps on SQLite (no UTC suffix) | Added `_serialize_utc` Pydantic `@field_serializer` on `UserResponse`, `TaskResponse`, and `TokenResponse` | `test_created_at_includes_timezone_info` & `test_task_created_at_includes_timezone_info` PASS (`...Z`) |
| 6 | Low | Missing HTTP security headers & token cache headers | Added middleware in `backend/app/main.py` (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`) and `Cache-Control: no-store` / `Pragma: no-cache` on `POST /auth/login` | `test_security_headers_present`, `test_login_sets_no_store_cache_headers`, & live probe PASS |
| 7 | Low | Negative/zero `task_id` returned `404` instead of `422` | Added `Path(..., ge=1)` on `GET`, `PUT`, and `DELETE /tasks/{task_id}` in `backend/app/routers/tasks.py` | `test_negative_task_id_validation` PASS |
| 8 | Low | Weak password complexity (`"aaaaaaaa"`, `"12345678"`) accepted | Required at least one letter and one digit in `UserCreate.validate_password` | `test_register_weak_password_policy_rejected` PASS (3/3); live probe `422` |
| 9 | Low | UTF-8 BOM in local `backend/.env` | Stripped `EF BB BF` header bytes from `backend/.env` | Verified `BOM present after strip: False` |
| 10 | Info | No root `.gitignore` / dev test requirements file | Added root `.gitignore` and `backend/requirements-dev.txt` (`-r requirements.txt` + `pytest>=8.0.0`) | Files present and verified via `git status` |

---

## Automated Test Suite Results (`backend/tests/test_api.py` — 79/79 Passed)

| Category | Tests | Expected | Actual | Status |
|---|---|---|---|---|
| Health, Root, Swagger UI (`/docs`), OpenAPI | 4 | HTTP 200, routes documented | HTTP 200, all routes present | PASS |
| Registration (valid, duplicates, missing/invalid fields, weak passwords, bcrypt salting) | 26 | `201` / `409` / `422`, distinct `$2b$` hashes, no secrets exposed | All matched | PASS |
| Login (valid, wrong pw, missing email, incomplete, oversized pw, `no-store` headers) | 9 | `200` / `401` / `422`, `WWW-Authenticate: Bearer`, `Cache-Control: no-store` | All matched | PASS |
| JWT Validation (missing on all 5 routes, invalid sig, malformed, expired, `alg: none`, missing `exp`/`iat`, wrong `type`, deleted user, claim hygiene) | 18 | `401` on invalid/missing, valid claims only | All matched | PASS |
| Task CRUD & Ownership Isolation (create, read, update, delete, invalid payloads, mass assignment, cross-user `404`, nonexistent `404`, `Path(ge=1)`) | 14 | `201` / `200` / `204` / `404` / `422`, strict isolation | All matched | PASS |
| Security & Hardening (SQLi, missing/weak `SECRET_KEY`, DB case-insensitive index, UTC `Z` timestamps, exact `expires_in=1800`, security headers) | 8 | All hardening checks enforced | All matched | PASS |

---

## Live HTTP & Security Probes (Post-Fix)

| Probe | Result | Status |
|---|---|---|
| `GET /health` headers | `200`; `x-content-type-options: nosniff`, `x-frame-options: DENY`, `referrer-policy: no-referrer` | PASS |
| `GET /docs` | `200` (Swagger UI accessible) | PASS |
| `POST /auth/register` `created_at` | `201`; `'2026-12-29T17:40:20.018487Z'` | PASS |
| `POST /auth/register` weak password (`"aaaaaaaa"`) | `422 Unprocessable Entity` | PASS |
| Login timing comparison (5-req avg) | Missing email: `236.2 ms` (`401`) vs wrong password: `234.0 ms` (`401`) | PASS |
| `POST /auth/login` token response | `200`; `expires_in=1800`, `expires_at=...Z`, `cache-control: no-store` | PASS |
| Malformed JSON body | `422 Unprocessable Entity` | PASS |
| CORS preflight (`https://evil.example`) | `405`; no `Access-Control-Allow-Origin` | PASS |
| Weak `SECRET_KEY="weak"` startup | Process exited `1` | PASS |
| Trailing slash (`/tasks/`) | `307 Temporary Redirect` → `/tasks` (FastAPI default) | NOTE |
| Rapid failed login rate limiting (15×) | All `401`, no `429` | NOTE (see below) |

---

## Security Checklist

- Plain-text passwords stored? **No** (salted `bcrypt`).
- Hardcoded production secrets? **No** (env-loaded, ≥ 32-byte check enforced).
- `.env`, `venv/`, `*.db`, `__pycache__/` excluded from Git? **Yes** (root and `backend/.gitignore`).
- Token expiration enforced? **Yes** (`exp` required and verified).
- All CRUD endpoints protected? **Yes** (Bearer JWT required).
- Cross-user task access prevented? **Yes** (`404 Not Found` on GET/PUT/DELETE).
- Mass assignment (`owner_id` / `id`) blocked? **Yes**.
- SQL injection safe? **Yes** (SQLAlchemy parameterized queries).
- Password/hash/secret exposure in responses or JWT? **None**.

---

## Known Limitations (Out of Scope for Current Release)

1. **No application-level rate limiting** on `/auth/login` or `/auth/register` — enforce at the reverse proxy/API gateway or add `slowapi` in production.
2. **No CORS middleware** configured — safe default; enable explicitly if a browser frontend runs on a different origin.
3. **No refresh tokens / server-side token revocation** — stateless short-lived access tokens only.
4. **Trailing-slash `307` redirects** on `/tasks/` — use `/tasks` directly.
5. **Deprecation warning in pytest** — `StarletteDeprecationWarning` regarding `httpx` vs `httpx2` inside `starlette.testclient`.
