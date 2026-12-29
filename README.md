# JWT Auth Task Management API

A secure, production-style REST API built with **FastAPI**, **SQLAlchemy**, **SQLite**, and **JWT (JSON Web Token) authentication**. It allows users to register accounts, log in to receive signed access tokens, and perform full CRUD (Create, Read, Update, Delete) operations on personal tasks with strict per-user ownership isolation.

---

## Table of Contents

1. [Project Introduction](#1-project-introduction)
2. [Technology Stack](#2-technology-stack)
3. [Prerequisites](#3-prerequisites)
4. [Installation From Scratch](#4-installation-from-scratch)
5. [Running the Application](#5-running-the-application)
6. [API Usage Guide](#6-api-usage-guide)
7. [JWT Authentication Guide](#7-jwt-authentication-guide)
8. [Testing](#8-testing)
9. [Troubleshooting](#9-troubleshooting)
10. [Project Structure](#10-project-structure)
11. [Security Notes](#11-security-notes)
12. [Known Limitations](#12-known-limitations)

---

## 1. Project Introduction

### What It Does
This backend service exposes a RESTful HTTP API for user account management and personal task tracking. Every task belongs to the user who created it, and every task endpoint requires a valid signed JWT access token.

### Why It Was Developed
Modern web and mobile backends need stateless authentication and strict authorization so users cannot access data that does not belong to them. This project demonstrates those fundamentals cleanly using FastAPI and SQLAlchemy without unnecessary abstractions or external infrastructure.

### Core Functionality
- **User Registration (`POST /auth/register`)**: Validates input, normalizes emails to lowercase, enforces case-insensitive uniqueness on both username and email, and hashes passwords with salted `bcrypt`.
- **User Login (`POST /auth/login`)**: Verifies credentials against the database (with timing equalization for unregistered emails) and issues a signed, expiring JWT access token.
- **Task CRUD (`/tasks`)**: Create, list, retrieve, update (partial or full), and delete personal tasks.
- **Interactive API Docs**: Built-in Swagger UI (`/docs`), ReDoc (`/redoc`), and OpenAPI JSON schema (`/openapi.json`).

### How JWT Authentication Works
Authentication is **stateless**: the server does not store session IDs in memory or in the database. Instead, upon successful login, the server creates a signed token containing the user's ID (`sub`), issued-at time (`iat`), expiration time (`exp`), and token type (`type: "access"`). On every protected request, the client sends that token in the `Authorization: Bearer <token>` header. The server verifies the signature and expiration before loading the user from the database.

### How the CRUD API Works
Authenticated users interact with `/tasks` endpoints to manage records stored in SQLite. Each task contains `id`, `title`, `description`, `completed`, `created_at` (UTC ISO-8601), and `owner_id`.

### Why User-Specific Resource Ownership Matters
Authentication alone only confirms *who* you are—not *what* you are allowed to access. Every task query in this API filters by **both** `Task.id` and `Task.owner_id == current_user.id`. Attempting to read, update, or delete another user's task returns `404 Not Found` (preventing Broken Object Level Authorization / IDOR and avoiding leaking whether a given task ID exists).

---

## 2. Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| Language | **Python 3** | Core runtime (uses `str \| None` union syntax; verified on Python 3.14.2) |
| Web Framework | **FastAPI** | High-performance async REST framework with automatic OpenAPI/Swagger docs |
| ASGI Server | **Uvicorn** (`uvicorn[standard]`) | Runs the FastAPI application locally with optional auto-reload |
| Database | **SQLite** | Lightweight embedded relational database (no separate DB server required) |
| ORM | **SQLAlchemy 2.0** | Models, parameterized queries, sessions, foreign keys, and functional unique indexes |
| Authentication | **PyJWT** | Encodes, signs, decodes, and validates JWT access tokens (`HS256`/`HS384`/`HS512`) |
| Password Hashing | **bcrypt** | Adaptive password hashing with random per-password salts (used directly for Python 3.14 compatibility) |
| Validation | **Pydantic v2** + **`email-validator`** | Request/response schema validation, normalization, and UTC timestamp serialization |
| Config Loading | **python-dotenv** | Reads environment variables from `backend/.env` |
| Testing | **pytest** + **HTTPX** | Automated API tests against isolated temporary SQLite databases |

---

## 3. Prerequisites

Install the following before setting up the project:

- **Python 3.10 or newer** (required for `str | None` type annotations used throughout the codebase; tested on Python 3.14.2)
- **pip** (bundled with standard Python installations)
- **Git** (to clone the repository)
- **A terminal** (Windows PowerShell, macOS Terminal, or Linux shell)

Verify your installations:

```bash
python --version
pip --version
git --version
```

> **macOS / Linux note:** On some systems `python` points to Python 2 or is unavailable. Use `python3 --version` and `pip3 --version` if needed.

---

## 4. Installation From Scratch

Follow these steps to run the project on a fresh machine.

### Step 1: Clone the Repository

```bash
git clone https://github.com/vatsalbhardwaj007/jwt-auth-task-api.git
```

### Step 2: Enter the Project Directory

The repository root holds documentation, `.gitignore`, and the `backend/` folder containing the FastAPI application:

```bash
cd jwt-auth-task-api/backend
```

All subsequent setup, run, and test commands below assume your terminal is inside `backend/` unless noted otherwise.

### Step 3: Create a Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv venv
```

**macOS / Linux:**
```bash
python3 -m venv venv
```

### Step 4: Activate the Virtual Environment

**Windows (PowerShell):**
```powershell
.\venv\Scripts\Activate.ps1
```

> If PowerShell blocks script execution, run this once in the current terminal and retry:
> ```powershell
> Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
> ```

**macOS / Linux:**
```bash
source venv/bin/activate
```

When activated, your prompt will display `(venv)`.

### Step 5: Install Dependencies

To run the API (runtime dependencies only):

```bash
pip install -r requirements.txt
```

To run both the API **and** the automated `pytest` test suite:

```bash
pip install -r requirements-dev.txt
```

*(Optionally confirm everything installed cleanly with `pip list`.)*

### Step 6: Configure Environment Variables

Copy `backend/.env.example` to `backend/.env`:

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

**macOS / Linux:**
```bash
cp .env.example .env
```

Generate your own cryptographically strong `SECRET_KEY` (must be **at least 32 bytes** per RFC 7518 Section 3.2—never use a shared or placeholder key):

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Open `backend/.env` in any text editor and replace the placeholder value with the output from the command above:

```env
SECRET_KEY=<paste-your-generated-64-character-hex-key-here>
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
DATABASE_URL=sqlite:///./tasks.db
```

#### Environment Variables Reference

| Variable | Required | Default | Description |
|---|---|---|---|
| `SECRET_KEY` | **Yes** | *(none)* | Secret key used to sign and verify JWTs. Must be non-empty and **at least 32 UTF-8 bytes**. The server refuses to start if missing or too short. |
| `ALGORITHM` | No | `HS256` | Signing algorithm. Allowed values: `HS256`, `HS384`, `HS512`. Any other value causes a startup error. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | No | `30` | JWT access token lifetime in minutes. Must be a positive integer (`> 0`). |
| `DATABASE_URL` | No | `sqlite:///./tasks.db` | SQLAlchemy database connection URL. |

> **Tip:** Save `.env` as plain **UTF-8 (without BOM)** so it stays portable across all tools and editors.

### Step 7: Database Configuration

- **How SQLite is configured:** Managed by `backend/app/database.py` using SQLAlchemy 2.0 with `check_same_thread=False` and `PRAGMA foreign_keys=ON` enabled on every SQLite connection.
- **Automatic table creation:** Yes. FastAPI's `lifespan` hook in `backend/app/main.py` calls `Base.metadata.create_all(bind=engine)` automatically on startup, creating the `users` table (including case-insensitive unique indexes on `username` and `email`) and the `tasks` table.
- **Where the database file is stored:** Relative `sqlite:///./...` URLs are resolved against the `backend/` directory regardless of where you launch Uvicorn. With the default `DATABASE_URL=sqlite:///./tasks.db`, the database file is created at **`backend/tasks.db`**.
- **Manual setup required?** **No.** Just start the server.

---

## 5. Running the Application

Run this command from the **`backend/`** directory with `(venv)` activated:

```bash
uvicorn app.main:app --reload
```

- **Host / Port:** By default, Uvicorn binds to `http://127.0.0.1:8000` (port `8000`). No custom port is hardcoded in the app.
- **Confirm successful startup:** Look for output similar to:
  ```text
  INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
  INFO:     Application startup complete.
  ```
  You can also open `http://127.0.0.1:8000/health` and confirm it returns `{"status":"ok"}`.
- **Stop the server:** Press `Ctrl + C` in the terminal running Uvicorn.
- **Custom port (optional):** If port `8000` is busy, pass `--port 8001` (or any free port).

### API Documentation URLs

| Interface | URL | Description |
|---|---|---|
| **Swagger UI** | `http://127.0.0.1:8000/docs` | Interactive API explorer with built-in JWT **Authorize** button |
| **ReDoc** | `http://127.0.0.1:8000/redoc` | Clean, readable API reference documentation |
| **OpenAPI JSON** | `http://127.0.0.1:8000/openapi.json` | Machine-readable OpenAPI schema |

---

## 6. API Usage Guide

All task endpoints use `/tasks` (no trailing slash). Sending a request to `/tasks/` triggers FastAPI's default `307 Temporary Redirect` to `/tasks`.

### Summary Table

| Method | Endpoint | Auth Required | Purpose | Status Codes |
|---|---|---|---|---|
| `GET` | `/` | No | API status and docs path | `200` |
| `GET` | `/health` | No | Health check | `200` |
| `POST` | `/auth/register` | No | Register a new user | `201`, `409`, `422` |
| `POST` | `/auth/login` | No | Log in and get a JWT access token | `200`, `401`, `422` |
| `POST` | `/tasks` | **Yes (Bearer JWT)** | Create a task | `201`, `401`, `422` |
| `GET` | `/tasks` | **Yes (Bearer JWT)** | List current user's tasks | `200`, `401` |
| `GET` | `/tasks/{task_id}` | **Yes (Bearer JWT)** | Get a specific owned task | `200`, `401`, `404`, `422` |
| `PUT` | `/tasks/{task_id}` | **Yes (Bearer JWT)** | Update an owned task | `200`, `401`, `404`, `422` |
| `DELETE` | `/tasks/{task_id}` | **Yes (Bearer JWT)** | Delete an owned task | `204`, `401`, `404`, `422` |

---

### Health Endpoints

#### `GET /`
- **Auth:** None
- **Purpose:** Verify the API is running and locate Swagger UI.
- **Response (`200 OK`):**
  ```json
  {
    "message": "JWT Auth Task Management API is running.",
    "docs": "/docs"
  }
  ```

#### `GET /health`
- **Auth:** None
- **Purpose:** Simple health check endpoint.
- **Response (`200 OK`):**
  ```json
  {
    "status": "ok"
  }
  ```

---

### Authentication Endpoints

#### `POST /auth/register`
- **Auth:** None
- **Purpose:** Create a new user account.
- **Request Body (required JSON fields):**
  - `username`: string, 3–50 characters, letters/numbers/underscores/hyphens only (`^[a-zA-Z0-9_-]+$`), trimmed.
  - `email`: valid email address, trimmed and normalized to lowercase.
  - `password`: string, 8–72 characters (max 72 UTF-8 bytes), not blank, must contain **at least one letter and one number**.
- **Example Request:**
  ```json
  {
    "username": "alice",
    "email": "alice@example.com",
    "password": "StrongPassword123!"
  }
  ```
- **Expected Response (`201 Created`):** *(password hash is never returned)*
  ```json
  {
    "id": 1,
    "username": "alice",
    "email": "alice@example.com",
    "created_at": "2026-12-29T17:40:20.018487Z"
  }
  ```
- **Status Codes:**
  - `201 Created` — User created successfully.
  - `409 Conflict` — Email or username already exists (case-insensitive check).
  - `422 Unprocessable Entity` — Missing field, invalid email, bad username, or weak/oversized password.

---

#### `POST /auth/login`
- **Auth:** None
- **Purpose:** Authenticate an existing user and receive a signed JWT access token. Response includes `Cache-Control: no-store` and `Pragma: no-cache` headers.
- **Request Body (required JSON fields):**
  - `email`: valid email address (normalized to lowercase).
  - `password`: non-empty string.
- **Example Request:**
  ```json
  {
    "email": "alice@example.com",
    "password": "StrongPassword123!"
  }
  ```
- **Expected Response (`200 OK`):**
  ```json
  {
    "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "token_type": "bearer",
    "expires_in": 1800,
    "expires_at": "2026-12-29T18:10:22.638649Z"
  }
  ```
- **Status Codes:**
  - `200 OK` — Authentication succeeded.
  - `401 Unauthorized` — Invalid email or password (includes `WWW-Authenticate: Bearer`).
  - `422 Unprocessable Entity` — Missing or malformed JSON fields.

---

### Task CRUD Endpoints (Protected)

All requests below **require** the header:

```http
Authorization: Bearer <access_token>
```

Extra fields such as `owner_id` or `id` in request bodies are ignored to prevent mass assignment.

#### `POST /tasks`
- **Auth:** Bearer JWT required
- **Purpose:** Create a new task owned by the authenticated user.
- **Request Body (JSON):**
  - `title` *(required)*: string, 1–200 characters, non-blank after trimming.
  - `description` *(optional, default `null`)*: string up to 2000 characters, or `null`.
  - `completed` *(optional, default `false`)*: boolean.
- **Example Request:**
  ```json
  {
    "title": "Finish API assignment",
    "description": "Implement JWT authentication and task CRUD endpoints",
    "completed": false
  }
  ```
- **Expected Response (`201 Created`):**
  ```json
  {
    "id": 1,
    "title": "Finish API assignment",
    "description": "Implement JWT authentication and task CRUD endpoints",
    "completed": false,
    "created_at": "2026-12-29T17:41:00.123456Z",
    "owner_id": 1
  }
  ```
- **Status Codes:** `201 Created`, `401 Unauthorized`, `422 Unprocessable Entity`.

---

#### `GET /tasks`
- **Auth:** Bearer JWT required
- **Purpose:** List all tasks owned by the authenticated user, ordered newest first (`created_at DESC`, `id DESC`).
- **Request Body:** None
- **Expected Response (`200 OK`):**
  ```json
  [
    {
      "id": 1,
      "title": "Finish API assignment",
      "description": "Implement JWT authentication and task CRUD endpoints",
      "completed": false,
      "created_at": "2026-12-29T17:41:00.123456Z",
      "owner_id": 1
    }
  ]
  ```
  *(Returns `[]` if the user has no tasks.)*
- **Status Codes:** `200 OK`, `401 Unauthorized`.

---

#### `GET /tasks/{task_id}`
- **Auth:** Bearer JWT required
- **Purpose:** Retrieve a single task by ID if it belongs to the authenticated user.
- **Path Parameter:** `task_id` — positive integer (`>= 1`).
- **Request Body:** None
- **Expected Response (`200 OK`):**
  ```json
  {
    "id": 1,
    "title": "Finish API assignment",
    "description": "Implement JWT authentication and task CRUD endpoints",
    "completed": false,
    "created_at": "2026-12-29T17:41:00.123456Z",
    "owner_id": 1
  }
  ```
- **Status Codes:**
  - `200 OK` — Task found and owned by the caller.
  - `401 Unauthorized` — Missing, expired, malformed, or invalid token.
  - `404 Not Found` — Task does not exist **or** belongs to another user (`{"detail": "Task not found."}`).
  - `422 Unprocessable Entity` — `task_id` is not a positive integer (e.g., `0`, `-1`, `abc`).

---

#### `PUT /tasks/{task_id}`
- **Auth:** Bearer JWT required
- **Purpose:** Update one or more fields of an owned task.
- **Path Parameter:** `task_id` — positive integer (`>= 1`).
- **Request Body (JSON):** At least one of the following fields must be supplied:
  - `title` *(optional)*: non-blank string, 1–200 characters. Cannot be `null`.
  - `description` *(optional)*: string up to 2000 characters, or `null` to clear the description.
  - `completed` *(optional)*: boolean. Cannot be `null`.
- **Example Request:**
  ```json
  {
    "title": "Finish API assignment (reviewed)",
    "description": "Verified all endpoints in Swagger UI",
    "completed": true
  }
  ```
- **Expected Response (`200 OK`):**
  ```json
  {
    "id": 1,
    "title": "Finish API assignment (reviewed)",
    "description": "Verified all endpoints in Swagger UI",
    "completed": true,
    "created_at": "2026-12-29T17:41:00.123456Z",
    "owner_id": 1
  }
  ```
- **Status Codes:** `200 OK`, `401 Unauthorized`, `404 Not Found`, `422 Unprocessable Entity` (including empty `{}` body or `null` for `title`/`completed`).

---

#### `DELETE /tasks/{task_id}`
- **Auth:** Bearer JWT required
- **Purpose:** Permanently delete a task owned by the authenticated user.
- **Path Parameter:** `task_id` — positive integer (`>= 1`).
- **Request Body:** None
- **Expected Response (`204 No Content`):** Empty response body.
- **Status Codes:** `204 No Content`, `401 Unauthorized`, `404 Not Found`, `422 Unprocessable Entity`.

---

## 7. JWT Authentication Guide

Follow this end-to-end flow:

1. **Register an account:** Send `POST /auth/register` with a unique `username`, `email`, and valid `password` (`201 Created`).
2. **Log in:** Send `POST /auth/login` with that same `email` and `password` (`200 OK`).
3. **Receive the JWT access token:** Find the `access_token` field in the JSON response (along with `token_type`, `expires_in` in seconds, and UTC `expires_at`).
4. **Copy the token:** Copy only the JWT string value—do **not** include surrounding quotes.
5. **Authorize requests in Swagger UI:**
   - Open `http://127.0.0.1:8000/docs`.
   - Click the **Authorize** button (padlock icon) in the top-right corner.
   - Paste the token into the **Value** field (do **not** type `Bearer `—Swagger adds it automatically).
   - Click **Authorize**, then **Close**.
6. **Access protected endpoints:** All `/tasks` requests now automatically include the header below.
   - **Bearer Token Format:**
     ```http
     Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
     ```
     There must be a single space between `Bearer` and the token.
7. **Token expiration:** Tokens expire after `ACCESS_TOKEN_EXPIRE_MINUTES` (default: `30` minutes / `1800` seconds). When a token expires, protected endpoints return `401 Unauthorized` with `{"detail": "Access token has expired."}`. Simply call `POST /auth/login` again to obtain a fresh token.

---

## 8. Testing

### Option A: Automated Tests (`pytest`)

The suite in `backend/tests/test_api.py` contains **79 tests** covering health checks, Swagger/OpenAPI, registration validation, salted `bcrypt` storage, login, JWT attacks (`alg: none`, expired, tampered, missing claims, deleted user), all five CRUD endpoints, mass assignment, SQL injection safety, ownership isolation, security headers, and startup checks.

It uses **isolated temporary SQLite databases**, so your local `backend/tasks.db` is never altered.

Ensure dev dependencies are installed (`pip install -r requirements-dev.txt`), then run:

```bash
# From inside backend/ with (venv) activated
pytest tests/test_api.py -v
```

Or from the repository root:

```powershell
# Windows (PowerShell)
backend\venv\Scripts\pytest.exe backend\tests\test_api.py -v
```

```bash
# macOS / Linux
backend/venv/bin/pytest backend/tests/test_api.py -v
```

See [TEST_REPORT.md](TEST_REPORT.md) for the recorded QA verification report (`79 passed, 0 failed`).

### Option B: Manual Testing with Swagger UI

1. **Registration & Login:**
   - Execute `POST /auth/register` for User A (`201`).
   - Re-submit the same email or username to confirm `409 Conflict`.
   - Execute `POST /auth/login` with a wrong password to confirm `401 Unauthorized`.
   - Execute `POST /auth/login` with valid credentials (`200`) and copy `access_token`.
2. **Verify Unauthorized Access Is Rejected:**
   - Before clicking **Authorize**, run `GET /tasks` and confirm `401 Unauthorized`.
3. **Test CRUD Operations:**
   - Authorize with User A's token.
   - `POST /tasks` → note the returned `id` (`201`).
   - `GET /tasks` → verify the task appears (`200`).
   - `GET /tasks/{id}` → verify task details (`200`).
   - `PUT /tasks/{id}` → update `title`, `description`, or `completed` (`200`).
   - `DELETE /tasks/{id}` → confirm `204`, then `GET /tasks/{id}` → confirm `404`.
4. **Verify Cross-User Isolation:**
   - Create a task as User A and note its `id`.
   - Register and log in as User B.
   - Click **Authorize → Logout**, then authorize with User B's token.
   - `GET /tasks` should not show User A's task (`[]`).
   - `GET`, `PUT`, and `DELETE` on User A's task ID must all return `404 Not Found`.

### Option C: Quick `curl` Examples

```bash
# Register
curl -X POST http://127.0.0.1:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","email":"alice@example.com","password":"StrongPassword123!"}'

# Login (copy access_token from the response)
curl -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"alice@example.com","password":"StrongPassword123!"}'

# Create a task
curl -X POST http://127.0.0.1:8000/tasks \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"title":"Verify API","description":"Created via curl","completed":false}'

# List tasks
curl http://127.0.0.1:8000/tasks \
  -H "Authorization: Bearer <access_token>"

# Update task 1
curl -X PUT http://127.0.0.1:8000/tasks/1 \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"completed":true}'

# Delete task 1
curl -X DELETE http://127.0.0.1:8000/tasks/1 \
  -H "Authorization: Bearer <access_token>"
```

---

## 9. Troubleshooting

| Problem | Cause | Solution |
|---|---|---|
| **`python` not recognized** | Python not installed or not on `PATH` | Install Python 3.10+ (on Windows, check **"Add Python to PATH"**). On macOS/Linux, try `python3`. |
| **`pip` not recognized** | `pip` not on `PATH` | Run `python -m pip install -r requirements.txt` (or `python3 -m pip ...` on macOS/Linux). |
| **`uvicorn` not recognized** | Virtual environment not activated or packages not installed | Activate `venv`, run `pip install -r requirements.txt`, or invoke `python -m uvicorn app.main:app --reload`. |
| **PowerShell blocks `Activate.ps1`** | Default Windows execution policy | Run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, then re-run `.\venv\Scripts\Activate.ps1`. |
| **`RuntimeError: SECRET_KEY environment variable is not set`** | `backend/.env` missing or `SECRET_KEY` blank | Copy `.env.example` to `.env` inside `backend/` and set a generated secret key. |
| **`RuntimeError: SECRET_KEY must be at least 32 bytes long`** | Key is too short for RFC 7518 §3.2 | Generate a 64-hex-character key with `python -c "import secrets; print(secrets.token_hex(32))"`. |
| **Port `8000` already in use** | Another process is bound to port `8000` | Stop the other process or run `uvicorn app.main:app --reload --port 8001` (update the docs URL to `:8001/docs`). |
| **`ModuleNotFoundError: No module named 'app'`** | Command launched from the wrong directory | Run `cd backend` before `uvicorn app.main:app --reload` (or pass `--app-dir backend`). |
| **`ModuleNotFoundError` for a third-party package** | Running system Python instead of `venv` | Activate `venv` and reinstall with `pip install -r requirements-dev.txt`. |
| **Database errors / schema mismatch after pulling updates** | Old `backend/tasks.db` lacks newly added indexes/columns | Back up any data you need, delete `backend/tasks.db`, and restart Uvicorn to recreate the schema automatically. Also confirm you have write permission to `backend/`. |
| **`401 Unauthorized` / Invalid or expired JWT** | Token expired, copied with quotes, includes `Bearer ` twice in Swagger, or `SECRET_KEY` changed | Call `POST /auth/login` to get a new token. In Swagger UI, paste only the raw token string. With `curl`, use `Authorization: Bearer <token>` (one space). |

---

## 10. Project Structure

```text
jwt-auth-task-api/
├── backend/
│   ├── app/
│   │   ├── __init__.py          # Marks app as a Python package
│   │   ├── main.py              # FastAPI app, lifespan DB init, security headers, / and /health
│   │   ├── database.py          # SQLAlchemy engine, relative SQLite path resolution, foreign keys pragma
│   │   ├── models.py            # User & Task ORM models + case-insensitive unique indexes
│   │   ├── schemas.py           # Pydantic v2 validation schemas & UTC 'Z' timestamp serializers
│   │   ├── auth.py              # Env config checks, bcrypt hashing, dummy hash, JWT encode/decode
│   │   ├── dependencies.py      # HTTPBearer(auto_error=False) & get_current_user dependency
│   │   └── routers/
│   │       ├── __init__.py      # Marks routers as a Python package
│   │       ├── users.py         # /auth/register and /auth/login endpoints
│   │       └── tasks.py         # Protected /tasks CRUD endpoints with ownership filtering
│   ├── tests/
│   │   └── test_api.py          # 79 automated pytest tests using isolated temp SQLite DBs
│   ├── .env.example             # Environment variable template (safe to commit)
│   ├── .gitignore               # Ignores .env, venv/, *.db, and Python caches inside backend/
│   ├── README.md                # Backend-level quick reference
│   ├── requirements.txt         # Runtime dependencies
│   └── requirements-dev.txt     # Runtime dependencies + pytest
├── .gitignore                   # Root ignore rules (.env, venv/, *.db, .pytest_cache/, caches)
├── README.md                    # Complete project documentation (this file)
└── TEST_REPORT.md               # QA findings, fixes applied, and final verification results
```

---

## 11. Security Notes

- **Password Hashing:** Passwords are never stored in plain text. Every password is hashed with `bcrypt` using a unique random salt per user. Password hashes are never returned in API responses or embedded in JWT payloads.
- **Timing Attack Mitigation:** When a login email does not exist, the API performs a dummy `bcrypt` check against a randomly generated hash generated at startup, keeping response timing consistent with wrong-password checks.
- **JWT Security & Expiration:** Tokens use an explicit allowlist (`HS256`, `HS384`, `HS512`), require `sub`, `iat`, `exp`, and `type="access"` claims, reject `alg: none`, and expire after `ACCESS_TOKEN_EXPIRE_MINUTES`. Login responses send `Cache-Control: no-store` and `Pragma: no-cache`.
- **Environment-Based Secrets:** `SECRET_KEY` is never hardcoded; the app fails fast if it is missing or shorter than 32 bytes.
- **Protected Routes & Ownership Isolation:** Every `/tasks` route depends on `get_current_user` (returning `401` on any missing/invalid credential) and filters every query by `Task.owner_id == current_user.id` (returning `404` for other users' task IDs). Extra fields like `owner_id` and `id` in payloads are ignored.
- **SQL Injection Protection:** All database operations use parameterized SQLAlchemy ORM queries—no raw string interpolation.
- **Defensive HTTP Headers:** Middleware adds `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: no-referrer`.
- **Never Commit `.env`:** `backend/.env` holds your private `SECRET_KEY`. Committing it exposes your signing key and lets anyone forge valid JWTs for any user. Both `.gitignore` and `backend/.gitignore` exclude `.env`, virtual environments, SQLite databases, and cache files. Always commit only `.env.example` with placeholder values.

---

## 12. Known Limitations

- **Rate limiting** is not implemented at the application layer. For public deployments, add brute-force throttling via a reverse proxy/API gateway or middleware such as `slowapi`.
- **CORS** is not enabled by default (blocking arbitrary cross-origin browser requests). If connecting a separate browser frontend, configure FastAPI `CORSMiddleware` with explicit allowed origins.
- **Token revocation / refresh tokens** are out of scope; the API issues stateless short-lived access tokens only.
- **Pytest deprecation warning:** `starlette.testclient` currently prints a `StarletteDeprecationWarning` noting future migration from `httpx` to `httpx2`. All tests still pass.
