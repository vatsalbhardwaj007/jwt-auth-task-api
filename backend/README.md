# JWT Auth Task Management API

A secure REST API built with **FastAPI**, **SQLAlchemy**, **SQLite**, and **JWT authentication**. Users can register accounts, log in to obtain signed JWT access tokens, and perform full CRUD operations on their own tasks.

---

## 1. Project Overview

This backend service provides stateless authentication using JSON Web Tokens (JWT) and enforces strict per-user ownership on all task resources. The SQLite database is automatically initialized on server startup, and interactive API documentation is exposed via Swagger UI.

```
backend/
├── app/
│   ├── __init__.py
│   ├── main.py           # FastAPI application entrypoint & DB initialization
│   ├── database.py       # SQLAlchemy engine, session factory, SQLite pragma setup
│   ├── models.py         # User and Task ORM models
│   ├── schemas.py        # Pydantic request/response schemas & validation
│   ├── auth.py           # bcrypt password hashing & JWT encode/decode utilities
│   ├── dependencies.py   # Bearer token extraction & current user dependency
│   └── routers/
│       ├── __init__.py
│       ├── users.py      # /auth/register and /auth/login endpoints
│       └── tasks.py      # Protected /tasks CRUD endpoints
├── .env.example          # Environment variable template
├── .gitignore            # Ignores .env, venv, databases, caches
├── requirements.txt      # Python dependencies
└── README.md
```

---

## 2. Features

- **User registration** with email/username validation, uniqueness enforcement (case-insensitive), and salted `bcrypt` password hashing.
- **User login** issuing signed JWT access tokens with explicit expiration (`exp`, `iat`, `sub`, `type`).
- **Protected task CRUD API** (`POST`, `GET`, `GET /{id}`, `PUT /{id}`, `DELETE /{id}`) requiring valid Bearer JWT tokens.
- **Strict ownership enforcement** so users can only view, update, or delete their own tasks. Returning `404 Not Found` for tasks owned by another user avoids leaking resource existence (IDOR protection).
- **Consistent error handling** with proper HTTP status codes (`200`, `201`, `204`, `401`, `404`, `409`, `422`).
- **Automatic schema initialization** on startup with SQLite foreign key constraints enabled.
- **No password hash exposure** in API responses.
- **Interactive Swagger UI** at `/docs` and ReDoc at `/redoc`.

---

## 3. Technologies Used

- **Python 3**
- **FastAPI** — Web framework & OpenAPI/Swagger generation
- **Uvicorn** — ASGI server
- **SQLAlchemy 2.0** — ORM and database session management
- **SQLite** — Embedded relational database
- **Pydantic v2** (with `email-validator`) — Request/response validation
- **PyJWT** — Signing and verifying JWT access tokens
- **bcrypt** — Secure adaptive password hashing with per-password salts
- **python-dotenv** — Environment variable loading from `.env`

> **Note on password hashing:** `bcrypt` is used directly instead of `passlib` to ensure clean compatibility with modern Python (3.12–3.14+) and `bcrypt` 4.x/5.x releases.

---

## 4. Installation Instructions

From the `backend/` directory:

### Windows (PowerShell)

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

*(For runtime dependencies only, use `pip install -r requirements.txt`.)*

### macOS / Linux

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

---

## 5. Environment Variable Configuration

Copy `.env.example` to `.env`:

**PowerShell:**
```powershell
Copy-Item .env.example .env
```

**macOS / Linux:**
```bash
cp .env.example .env
```

Generate a strong secret key:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Update `backend/.env`:

| Variable | Description | Example |
|---|---|---|
| `SECRET_KEY` | **Required (≥ 32 bytes).** Secret key used to sign/verify JWT tokens. Never commit this value. | Output of `secrets.token_hex(32)` |
| `ALGORITHM` | JWT signing algorithm (`HS256`, `HS384`, or `HS512`). | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Token lifetime in minutes (positive integer). | `30` |
| `DATABASE_URL` | SQLAlchemy database connection URL. | `sqlite:///./tasks.db` |

---

## 6. How to Run the Server

With the virtual environment activated inside `backend/`:

```bash
uvicorn app.main:app --reload
```

The API will be available at:
- **Base URL:** `http://127.0.0.1:8000`
- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **ReDoc:** `http://127.0.0.1:8000/redoc`
- **Health Check:** `http://127.0.0.1:8000/health`

The SQLite database file (`backend/tasks.db`) and tables are created automatically on startup.

---

## 7. API Endpoint Documentation

### Health

| Method | Endpoint | Auth Required | Description | Success Status |
|---|---|---|---|---|
| `GET` | `/` | No | API status and docs path | `200 OK` |
| `GET` | `/health` | No | Health check | `200 OK` |

### Authentication

| Method | Endpoint | Auth Required | Description | Status Codes |
|---|---|---|---|---|
| `POST` | `/auth/register` | No | Register a new user | `201`, `409`, `422` |
| `POST` | `/auth/login` | No | Log in and receive JWT token | `200`, `401`, `422` |

### Tasks (All Require `Authorization: Bearer <token>`)

| Method | Endpoint | Auth Required | Description | Status Codes |
|---|---|---|---|---|
| `POST` | `/tasks` | Yes | Create a new task | `201`, `401`, `422` |
| `GET` | `/tasks` | Yes | List the authenticated user's tasks | `200`, `401` |
| `GET` | `/tasks/{task_id}` | Yes | Get a specific owned task | `200`, `401`, `404`, `422` |
| `PUT` | `/tasks/{task_id}` | Yes | Update one or more fields of an owned task | `200`, `401`, `404`, `422` |
| `DELETE` | `/tasks/{task_id}` | Yes | Delete an owned task | `204`, `401`, `404`, `422` |

---

## 8. Example Requests and Responses

### Register User — `POST /auth/register`

Request:
```json
{
  "username": "alice",
  "email": "alice@example.com",
  "password": "StrongPassword123!"
}
```

Response (`201 Created`):
```json
{
  "id": 1,
  "username": "alice",
  "email": "alice@example.com",
  "created_at": "2026-12-29T17:30:00.123456Z"
}
```

Duplicate email/username returns `409 Conflict`:
```json
{
  "detail": "An account with this email already exists."
}
```

### Login — `POST /auth/login`

Request:
```json
{
  "email": "alice@example.com",
  "password": "StrongPassword123!"
}
```

Response (`200 OK`):
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 1800,
  "expires_at": "2026-12-29T18:00:00.123456Z"
}
```

Invalid credentials return `401 Unauthorized`:
```json
{
  "detail": "Invalid email or password."
}
```

### Create Task — `POST /tasks`

Headers:
```
Authorization: Bearer <access_token>
```

Request:
```json
{
  "title": "Finish API assignment",
  "description": "Implement JWT authentication and task CRUD endpoints",
  "completed": false
}
```

Response (`201 Created`):
```json
{
  "id": 1,
  "title": "Finish API assignment",
  "description": "Implement JWT authentication and task CRUD endpoints",
  "completed": false,
  "created_at": "2026-12-29T17:31:00.123456Z",
  "owner_id": 1
}
```

### List Tasks — `GET /tasks`

Response (`200 OK`):
```json
[
  {
    "id": 1,
    "title": "Finish API assignment",
    "description": "Implement JWT authentication and task CRUD endpoints",
    "completed": false,
    "created_at": "2026-12-29T17:31:00.123456Z",
    "owner_id": 1
  }
]
```

### Get Task — `GET /tasks/1`

Response (`200 OK`): returns the task object. Missing or another user's task returns `404 Not Found`:
```json
{
  "detail": "Task not found."
}
```

### Update Task — `PUT /tasks/1`

Request (provide one or more of `title`, `description`, `completed`):
```json
{
  "title": "Finish API assignment (reviewed)",
  "completed": true
}
```

Response (`200 OK`):
```json
{
  "id": 1,
  "title": "Finish API assignment (reviewed)",
  "description": "Implement JWT authentication and task CRUD endpoints",
  "completed": true,
  "created_at": "2026-12-29T17:31:00.123456Z",
  "owner_id": 1
}
```

### Delete Task — `DELETE /tasks/1`

Response: `204 No Content` (empty body).

---

## 9. How JWT Authentication Works

1. **Registration:** The user submits `username`, `email`, and `password`. The server hashes the password with `bcrypt` and a unique random salt before storing it in SQLite.
2. **Login:** The user submits `email` and `password`. After verifying the password against the stored hash, the server creates a signed JWT containing:
   - `sub`: string ID of the authenticated user
   - `iat`: issued-at UTC timestamp
   - `exp`: expiration UTC timestamp (`ACCESS_TOKEN_EXPIRE_MINUTES` after issuance)
   - `type`: `"access"`
3. **Signing:** The token is signed with `SECRET_KEY` using `ALGORITHM` (default `HS256`).
4. **Authorized Requests:** The client includes the token in the HTTP header:
   ```
   Authorization: Bearer <access_token>
   ```
5. **Verification:** On every `/tasks` endpoint, the `get_current_user` dependency:
   - Rejects missing or non-Bearer headers with `401 Unauthorized`.
   - Verifies signature, allowed algorithm, required claims (`sub`, `exp`, `iat`), token type, and expiration.
   - Rejects expired, malformed, or tampered tokens with `401 Unauthorized`.
   - Loads the corresponding user from SQLite; rejects with `401 Unauthorized` if the user no longer exists.
6. **Ownership Checks:** Every task query filters by both `Task.id` and `Task.owner_id == current_user.id`.

---

## 10. How to Test the API Using Swagger UI

1. Start the server (`uvicorn app.main:app --reload`).
2. Open `http://127.0.0.1:8000/docs` in your browser.
3. Expand **`POST /auth/register`**, click **Try it out**, submit a new user, and execute. Confirm you receive `201 Created`.
4. Expand **`POST /auth/login`**, click **Try it out**, submit the same `email` and `password`, and execute. Copy the `access_token` string from the response (without quotes).
5. Click the **Authorize** button (lock icon) at the top right of Swagger UI.
6. Paste the copied token into the **Value** field (do **not** type `Bearer ` manually) and click **Authorize**, then **Close**.
7. Test the protected **`/tasks`** endpoints:
   - `POST /tasks` to create a task.
   - `GET /tasks` to list your tasks.
   - `GET /tasks/{task_id}` to fetch a specific task.
   - `PUT /tasks/{task_id}` to update a task.
   - `DELETE /tasks/{task_id}` to remove a task.
8. To verify access control:
   - Click **Authorize** → **Logout** and call `GET /tasks` — confirm `401 Unauthorized`.
   - Register and log in as a second user, authorize with the second user's token, and try accessing the first user's task ID — confirm `404 Not Found`.
