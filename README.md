# JWT Auth Task Management API

A secure REST API built with **FastAPI**, **SQLAlchemy**, **SQLite**, and **JWT authentication**. Users can register accounts, log in to receive signed JWT access tokens, and perform full CRUD operations on their own tasks with strict per-user ownership isolation.

---

## 1. Key Features

- **User registration** with validation, email normalization, case-insensitive uniqueness enforced at both API and database levels, and salted `bcrypt` password hashing.
- **User login** issuing signed JWT access tokens (`sub`, `iat`, `exp`, `type="access"`), exact `expires_in`, `Cache-Control: no-store`, and constant-time-equalized verification for nonexistent emails.
- **Strict JWT validation** rejecting missing, non-Bearer, malformed, expired, tampered, `alg: none`, wrong-type, missing-claim, and deleted-user tokens with `401 Unauthorized`.
- **Protected Task CRUD API** (`POST`, `GET`, `GET /{id}`, `PUT /{id}`, `DELETE /{id}`) with `Path(ge=1)` validation and strict ownership isolation (`404` on other users' tasks to prevent ID enumeration).
- **Security hardening** including minimum 32-byte `SECRET_KEY` enforcement, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, explicit UTC ISO-8601 (`Z`) timestamps, and mass-assignment protection.
- **Automatic SQLite schema initialization** on startup with foreign key constraints enabled.
- **Interactive OpenAPI documentation** via Swagger UI (`/docs`) and ReDoc (`/redoc`).
- **Automated `pytest` suite** with 79 tests running on isolated temporary SQLite databases.

---

## 2. Technology Stack

- **Python 3** (verified on Python 3.14.2)
- **FastAPI** — Web framework & OpenAPI/Swagger generation
- **Uvicorn** — ASGI server
- **SQLAlchemy 2.0** — ORM & functional unique indexes
- **SQLite** — Relational database with `PRAGMA foreign_keys=ON`
- **Pydantic v2** (with `email-validator`) — Request/response validation & UTC serialization
- **PyJWT** — JWT signing and verification
- **bcrypt** — Salted password hashing (used directly for Python 3.14 compatibility)
- **python-dotenv** — Environment variable loading
- **pytest** & **HTTPX** — Automated API testing

---

## 3. Project Structure

```text
jwt-auth-task-api/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py             # FastAPI app, security header middleware, DB init
│   │   ├── database.py         # SQLAlchemy engine, session factory, SQLite pragmas
│   │   ├── models.py           # User & Task models + case-insensitive unique indexes
│   │   ├── schemas.py          # Pydantic schemas, password rules, UTC serializers
│   │   ├── auth.py             # bcrypt hashing, dummy hash, JWT encode/decode
│   │   ├── dependencies.py     # Bearer token extraction & get_current_user
│   │   └── routers/
│   │       ├── __init__.py
│   │       ├── users.py        # /auth/register and /auth/login
│   │       └── tasks.py        # Protected /tasks CRUD endpoints
│   ├── tests/
│   │   └── test_api.py         # 79 automated pytest tests (isolated temp DB)
│   ├── .env.example            # Environment variable template
│   ├── .gitignore              # Backend ignore rules
│   ├── README.md               # Backend-focused reference guide
│   ├── requirements.txt        # Runtime dependencies
│   └── requirements-dev.txt    # Runtime + test dependencies
├── .gitignore                  # Root ignore rules
├── README.md                   # Project documentation
└── TEST_REPORT.md              # Final QA & verification report
```

---

## 4. Installation Instructions

### Windows (PowerShell)

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

*(Install only runtime dependencies with `pip install -r requirements.txt`.)*

### macOS / Linux

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements-dev.txt
```

---

## 5. Environment Configuration

Copy the template to `backend/.env`:

```powershell
# PowerShell
Copy-Item .env.example .env
```

```bash
# macOS / Linux
cp .env.example .env
```

Generate a cryptographically strong secret (minimum **32 bytes**, per RFC 7518 §3.2):

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

| Variable | Description | Example |
|---|---|---|
| `SECRET_KEY` | **Required (≥ 32 bytes).** Secret used to sign and verify JWTs. Never commit. | Output of `secrets.token_hex(32)` |
| `ALGORITHM` | Allowed JWT algorithm: `HS256`, `HS384`, or `HS512`. | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Positive integer token lifetime in minutes. | `30` |
| `DATABASE_URL` | SQLAlchemy database connection URL. | `sqlite:///./tasks.db` |

---

## 6. How to Start the Application

From `backend/` with the virtual environment activated:

```bash
uvicorn app.main:app --reload
```

- **API Base URL:** `http://127.0.0.1:8000`
- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **ReDoc:** `http://127.0.0.1:8000/redoc`
- **Health Check:** `http://127.0.0.1:8000/health`

Tables and indexes in `backend/tasks.db` are created automatically on startup.

---

## 7. API Endpoint Reference

### Health

| Method | Endpoint | Auth | Description | Status Codes |
|---|---|---|---|---|
| `GET` | `/` | No | API status and docs path | `200` |
| `GET` | `/health` | No | Health check | `200` |

### Authentication

| Method | Endpoint | Auth | Description | Status Codes |
|---|---|---|---|---|
| `POST` | `/auth/register` | No | Register a new user | `201`, `409`, `422` |
| `POST` | `/auth/login` | No | Authenticate and receive a JWT | `200`, `401`, `422` |

### Tasks (Require `Authorization: Bearer <access_token>`)

| Method | Endpoint | Auth | Description | Status Codes |
|---|---|---|---|---|
| `POST` | `/tasks` | Yes | Create a task for the current user | `201`, `401`, `422` |
| `GET` | `/tasks` | Yes | List tasks owned by the current user | `200`, `401` |
| `GET` | `/tasks/{task_id}` | Yes | Retrieve a specific owned task (`task_id >= 1`) | `200`, `401`, `404`, `422` |
| `PUT` | `/tasks/{task_id}` | Yes | Update one or more fields of an owned task | `200`, `401`, `404`, `422` |
| `DELETE` | `/tasks/{task_id}` | Yes | Delete an owned task | `204`, `401`, `404`, `422` |

---

## 8. Authentication Workflow

1. Client calls `POST /auth/register` with `username` (3–50 chars, alphanumeric/`_`/`-`), valid `email`, and `password` (8–72 UTF-8 bytes, at least one letter and one number).
2. Server normalizes `email` to lowercase, enforces case-insensitive uniqueness on both `email` and `username` (in the query and via DB functional unique indexes), hashes the password with salted `bcrypt`, and returns the user without password fields.
3. Client calls `POST /auth/login` with `email` and `password`. If the email is not registered, a dummy `bcrypt` verification runs to prevent timing-based user enumeration.
4. On valid credentials, the server signs a JWT containing `sub` (user ID), `iat`, `exp`, and `type="access"` using `SECRET_KEY` and `ALGORITHM`, and returns it with `Cache-Control: no-store`.
5. Client includes `Authorization: Bearer <access_token>` on all `/tasks` requests. Missing, expired, malformed, tampered, or wrong-type tokens return `401 Unauthorized`.
6. Every task operation filters by both `Task.id` and `Task.owner_id == current_user.id`, returning `404 Not Found` if missing or owned by another user.

---

## 9. Example API Requests

### Register — `POST /auth/register`

```bash
curl -X POST http://127.0.0.1:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","email":"alice@example.com","password":"StrongPassword123!"}'
```

Response (`201 Created`):
```json
{
  "id": 1,
  "username": "alice",
  "email": "alice@example.com",
  "created_at": "2026-12-29T17:40:20.018487Z"
}
```

### Login — `POST /auth/login`

```bash
curl -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"alice@example.com","password":"StrongPassword123!"}'
```

Response (`200 OK`):
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 1800,
  "expires_at": "2026-12-29T18:10:22.638649Z"
}
```

### Create Task — `POST /tasks`

```bash
curl -X POST http://127.0.0.1:8000/tasks \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"title":"Finish API assignment","description":"Test JWT and CRUD endpoints","completed":false}'
```

Response (`201 Created`):
```json
{
  "id": 1,
  "title": "Finish API assignment",
  "description": "Test JWT and CRUD endpoints",
  "completed": false,
  "created_at": "2026-12-29T17:41:00.123456Z",
  "owner_id": 1
}
```

### Update Task — `PUT /tasks/1`

```bash
curl -X PUT http://127.0.0.1:8000/tasks/1 \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"completed":true}'
```

### Delete Task — `DELETE /tasks/1`

```bash
curl -X DELETE http://127.0.0.1:8000/tasks/1 \
  -H "Authorization: Bearer <access_token>"
```

Returns `204 No Content`.

---

## 10. Testing Instructions

Run the automated test suite (uses isolated temporary SQLite databases and does not modify `backend/tasks.db`):

```powershell
# From repository root (Windows PowerShell)
backend\venv\Scripts\pytest.exe backend\tests\test_api.py -v
```

```bash
# From backend/ (macOS / Linux)
pytest tests/test_api.py -v
```

See [TEST_REPORT.md](TEST_REPORT.md) for the complete QA verification report (`79 passed, 0 failed`).

---

## 11. Swagger UI Testing

1. Start the server (`uvicorn app.main:app --reload`).
2. Open `http://127.0.0.1:8000/docs`.
3. Run **`POST /auth/register`** with a new user (`201 Created`).
4. Run **`POST /auth/login`** with the same credentials (`200 OK`) and copy `access_token` (without quotes).
5. Click **Authorize** (top right), paste the token into **Value** (without typing `Bearer `), click **Authorize**, and close the modal.
6. Exercise all five **`/tasks`** endpoints directly in the browser.
7. Log out via **Authorize → Logout** to confirm `401 Unauthorized` on protected routes, or authorize as a second user to confirm `404 Not Found` on the first user's tasks.

---

## Notes & Production Limitations

- **Rate limiting** is not implemented at the application layer; deploy behind a reverse proxy or add middleware (e.g., `slowapi`) for brute-force protection in production.
- **CORS** is disabled by default (safe against arbitrary origins); add explicit `CORSMiddleware` origins if serving a browser frontend from another domain.
- **Token revocation / refresh tokens** are out of scope for this stateless access-token API.
- **Trailing slashes** on `/tasks/` issue FastAPI's default `307` redirect to `/tasks`; use `/tasks` directly in clients.
