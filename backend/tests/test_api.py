"""Automated QA test suite for the JWT Auth Task Management API.

Uses an isolated temporary SQLite database so development data (backend/tasks.db)
is never modified.
"""

import base64
from collections.abc import Generator
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import bcrypt
from fastapi.testclient import TestClient
import jwt
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.auth import ACCESS_TOKEN_EXPIRE_MINUTES, ALGORITHM, SECRET_KEY  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Task, User  # noqa: E402


@pytest.fixture()
def test_db_path(tmp_path: Path) -> Path:
    return tmp_path / "test_qa.db"


@pytest.fixture()
def db_session(test_db_path: Path) -> Generator[Session, None, None]:
    db_url = f"sqlite:///{test_db_path.as_posix()}"
    engine = create_engine(db_url, connect_args={"check_same_thread": False})

    @event.listens_for(Engine, "connect")
    def _set_pragma(dbapi_connection, _record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _register(client: TestClient, username: str, email: str, password: str):
    return client.post(
        "/auth/register",
        json={"username": username, "email": email, "password": password},
    )


def _login(client: TestClient, email: str, password: str):
    return client.post("/auth/login", json={"email": email, "password": password})


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def users_and_tokens(client: TestClient):
    ra = _register(client, "user_a", "usera@example.com", "StrongPassA1!")
    rb = _register(client, "user_b", "userb@example.com", "StrongPassB2!")
    assert ra.status_code == 201
    assert rb.status_code == 201

    la = _login(client, "usera@example.com", "StrongPassA1!")
    lb = _login(client, "userb@example.com", "StrongPassB2!")
    assert la.status_code == 200
    assert lb.status_code == 200

    return {
        "user_a": ra.json(),
        "user_b": rb.json(),
        "token_a": la.json()["access_token"],
        "token_b": lb.json()["access_token"],
        "login_a": la.json(),
        "headers_a": _auth_header(la.json()["access_token"]),
        "headers_b": _auth_header(lb.json()["access_token"]),
    }


# ---------------------------------------------------------------------------
# Phase 1: Health & Docs
# ---------------------------------------------------------------------------

def test_root_endpoint(client: TestClient) -> None:
    r = client.get("/")
    assert r.status_code == 200
    assert "docs" in r.json()


def test_health_endpoint(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_swagger_docs_accessible(client: TestClient) -> None:
    r = client.get("/docs")
    assert r.status_code == 200
    assert "swagger" in r.text.lower()


def test_openapi_schema_lists_required_routes(client: TestClient) -> None:
    r = client.get("/openapi.json")
    assert r.status_code == 200
    paths = r.json()["paths"]
    assert "/auth/register" in paths
    assert "/auth/login" in paths
    assert "/tasks" in paths
    assert "/tasks/{task_id}" in paths


# ---------------------------------------------------------------------------
# Phase 2: Registration
# ---------------------------------------------------------------------------

def test_register_valid_user_and_no_password_exposed(client: TestClient) -> None:
    r = _register(client, "alice", "Alice@Example.com", "AlicePass123!")
    assert r.status_code == 201
    data = r.json()
    assert data["username"] == "alice"
    assert data["email"] == "alice@example.com"
    assert "id" in data and "created_at" in data
    assert "password" not in data
    assert "hashed_password" not in data


def test_register_second_user(client: TestClient) -> None:
    assert _register(client, "alice", "alice@example.com", "AlicePass123!").status_code == 201
    assert _register(client, "bob", "bob@example.com", "BobPass123!").status_code == 201


def test_register_duplicate_email_rejected(client: TestClient) -> None:
    assert _register(client, "alice", "alice@example.com", "AlicePass123!").status_code == 201
    r = _register(client, "alice2", "ALICE@example.com", "OtherPass123!")
    assert r.status_code == 409


def test_register_duplicate_username_rejected(client: TestClient) -> None:
    assert _register(client, "alice", "alice@example.com", "AlicePass123!").status_code == 201
    r = _register(client, "ALICE", "alice2@example.com", "OtherPass123!")
    assert r.status_code == 409


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"username": "alice", "email": "alice@example.com"},
        {"username": "alice", "password": "Password123!"},
        {"email": "alice@example.com", "password": "Password123!"},
    ],
)
def test_register_missing_fields_rejected(client: TestClient, payload: dict) -> None:
    r = client.post("/auth/register", json=payload)
    assert r.status_code == 422


@pytest.mark.parametrize("bad_email", ["not-an-email", "a@b", "@example.com", "alice@.com", ""])
def test_register_invalid_email_rejected(client: TestClient, bad_email: str) -> None:
    r = _register(client, "alice", bad_email, "Password123!")
    assert r.status_code == 422


@pytest.mark.parametrize("bad_password", ["", "        ", "short", "A" * 73, "🔑" * 20])
def test_register_invalid_password_rejected(client: TestClient, bad_password: str) -> None:
    r = _register(client, "alice", "alice@example.com", bad_password)
    assert r.status_code == 422


@pytest.mark.parametrize("bad_username", ["", "ab", "   ab   ", "bad name", "bad@name", "a" * 51])
def test_register_invalid_username_rejected(client: TestClient, bad_username: str) -> None:
    r = _register(client, bad_username, "alice@example.com", "Password123!")
    assert r.status_code == 422


def test_passwords_hashed_and_salted_in_db(client: TestClient, db_session: Session) -> None:
    shared_pw = "SharedPassword123!"
    assert _register(client, "user1", "u1@example.com", shared_pw).status_code == 201
    assert _register(client, "user2", "u2@example.com", shared_pw).status_code == 201

    u1 = db_session.query(User).filter(User.username == "user1").one()
    u2 = db_session.query(User).filter(User.username == "user2").one()

    assert u1.hashed_password != shared_pw
    assert u2.hashed_password != shared_pw
    assert u1.hashed_password != u2.hashed_password
    assert u1.hashed_password.startswith(("$2b$", "$2a$", "$2y$"))
    assert bcrypt.checkpw(shared_pw.encode("utf-8"), u1.hashed_password.encode("utf-8"))


# ---------------------------------------------------------------------------
# Phase 2: Login
# ---------------------------------------------------------------------------

def test_login_valid_credentials(client: TestClient) -> None:
    _register(client, "alice", "alice@example.com", "AlicePass123!")
    r = _login(client, "ALICE@example.com", "AlicePass123!")
    assert r.status_code == 200
    data = r.json()
    assert data["token_type"] == "bearer"
    assert data["access_token"]
    assert data["expires_in"] > 0
    assert data["expires_at"]
    assert "password" not in data
    assert "hashed_password" not in data


def test_login_wrong_password(client: TestClient) -> None:
    _register(client, "alice", "alice@example.com", "AlicePass123!")
    r = _login(client, "alice@example.com", "WrongPassword123!")
    assert r.status_code == 401
    assert r.headers.get("www-authenticate", "").lower() == "bearer"


def test_login_unregistered_email(client: TestClient) -> None:
    r = _login(client, "ghost@example.com", "Password123!")
    assert r.status_code == 401
    assert r.headers.get("www-authenticate", "").lower() == "bearer"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"email": "alice@example.com"},
        {"password": "Password123!"},
        {"email": "alice@example.com", "password": ""},
    ],
)
def test_login_incomplete_credentials(client: TestClient, payload: dict) -> None:
    r = client.post("/auth/login", json=payload)
    assert r.status_code == 422


def test_login_oversized_password_returns_401_not_500(client: TestClient) -> None:
    _register(client, "alice", "alice@example.com", "AlicePass123!")
    r = _login(client, "alice@example.com", "X" * 200)
    assert r.status_code == 401


# ---------------------------------------------------------------------------
# Phase 2: JWT Validation
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "method,path,kwargs",
    [
        ("POST", "/tasks", {"json": {"title": "No auth"}}),
        ("GET", "/tasks", {}),
        ("GET", "/tasks/1", {}),
        ("PUT", "/tasks/1", {"json": {"completed": True}}),
        ("DELETE", "/tasks/1", {}),
    ],
)
def test_all_crud_endpoints_require_jwt(client: TestClient, method: str, path: str, kwargs: dict) -> None:
    r = client.request(method, path, **kwargs)
    assert r.status_code == 401


def test_jwt_invalid_signature_rejected(client: TestClient) -> None:
    now = datetime.now(timezone.utc)
    bad = jwt.encode(
        {"sub": "1", "iat": now, "exp": now + timedelta(minutes=10), "type": "access"},
        "wrong-secret-key-at-least-32-bytes-long!!",
        algorithm=ALGORITHM,
    )
    assert client.get("/tasks", headers=_auth_header(bad)).status_code == 401


@pytest.mark.parametrize(
    "header_value",
    [
        "Bearer not-a-jwt",
        "Bearer a.b.c",
        "Basic dXNlcjpwYXNz",
        "Bearer ",
        "InvalidFormat",
    ],
)
def test_jwt_malformed_headers_rejected(client: TestClient, header_value: str) -> None:
    assert client.get("/tasks", headers={"Authorization": header_value}).status_code == 401


def test_jwt_expired_token_rejected(client: TestClient, users_and_tokens: dict) -> None:
    now = datetime.now(timezone.utc)
    expired = jwt.encode(
        {
            "sub": str(users_and_tokens["user_a"]["id"]),
            "iat": now - timedelta(minutes=10),
            "exp": now - timedelta(minutes=5),
            "type": "access",
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    assert client.get("/tasks", headers=_auth_header(expired)).status_code == 401


def test_jwt_alg_none_attack_rejected(client: TestClient, users_and_tokens: dict) -> None:
    def _b64(obj: dict) -> str:
        return base64.urlsafe_b64encode(json.dumps(obj).encode()).rstrip(b"=").decode()

    now = int(datetime.now(timezone.utc).timestamp())
    header = _b64({"alg": "none", "typ": "JWT"})
    payload = _b64(
        {"sub": str(users_and_tokens["user_a"]["id"]), "iat": now, "exp": now + 300, "type": "access"}
    )
    forged = f"{header}.{payload}."
    assert client.get("/tasks", headers=_auth_header(forged)).status_code == 401


def test_jwt_missing_exp_rejected(client: TestClient, users_and_tokens: dict) -> None:
    now = datetime.now(timezone.utc)
    tok = jwt.encode(
        {"sub": str(users_and_tokens["user_a"]["id"]), "iat": now, "type": "access"},
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    assert client.get("/tasks", headers=_auth_header(tok)).status_code == 401


def test_jwt_missing_iat_rejected(client: TestClient, users_and_tokens: dict) -> None:
    now = datetime.now(timezone.utc)
    tok = jwt.encode(
        {"sub": str(users_and_tokens["user_a"]["id"]), "exp": now + timedelta(minutes=5), "type": "access"},
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    assert client.get("/tasks", headers=_auth_header(tok)).status_code == 401


def test_jwt_wrong_type_rejected(client: TestClient, users_and_tokens: dict) -> None:
    now = datetime.now(timezone.utc)
    tok = jwt.encode(
        {
            "sub": str(users_and_tokens["user_a"]["id"]),
            "iat": now,
            "exp": now + timedelta(minutes=5),
            "type": "refresh",
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    assert client.get("/tasks", headers=_auth_header(tok)).status_code == 401


def test_jwt_deleted_user_rejected(client: TestClient, db_session: Session, users_and_tokens: dict) -> None:
    user = db_session.query(User).filter(User.id == users_and_tokens["user_a"]["id"]).one()
    db_session.delete(user)
    db_session.commit()
    assert client.get("/tasks", headers=users_and_tokens["headers_a"]).status_code == 401


def test_jwt_claims_contain_expiration_and_no_secrets(users_and_tokens: dict) -> None:
    payload = jwt.decode(users_and_tokens["token_a"], SECRET_KEY, algorithms=[ALGORITHM])
    assert "sub" in payload and "iat" in payload and "exp" in payload and payload["type"] == "access"
    assert "password" not in payload and "hashed_password" not in payload and "email" not in payload


# ---------------------------------------------------------------------------
# Phase 3: CRUD & Ownership Isolation
# ---------------------------------------------------------------------------

def test_create_tasks_for_both_users(client: TestClient, users_and_tokens: dict) -> None:
    ra = client.post(
        "/tasks",
        headers=users_and_tokens["headers_a"],
        json={"title": "Task A", "description": "Owned by A", "completed": False},
    )
    rb = client.post(
        "/tasks",
        headers=users_and_tokens["headers_b"],
        json={"title": "Task B", "description": "Owned by B", "completed": True},
    )
    assert ra.status_code == 201 and rb.status_code == 201
    assert ra.json()["owner_id"] == users_and_tokens["user_a"]["id"]
    assert rb.json()["owner_id"] == users_and_tokens["user_b"]["id"]


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"title": ""},
        {"title": "   "},
        {"title": "T" * 201},
        {"title": "Valid", "description": "D" * 2001},
        {"title": "Valid", "completed": "not-a-bool"},
    ],
)
def test_create_task_invalid_payloads(client: TestClient, users_and_tokens: dict, payload: dict) -> None:
    r = client.post("/tasks", headers=users_and_tokens["headers_a"], json=payload)
    assert r.status_code == 422


def test_create_task_prevents_mass_assignment(client: TestClient, users_and_tokens: dict) -> None:
    r = client.post(
        "/tasks",
        headers=users_and_tokens["headers_a"],
        json={"title": "Attempt", "owner_id": users_and_tokens["user_b"]["id"], "id": 9999},
    )
    assert r.status_code == 201
    assert r.json()["owner_id"] == users_and_tokens["user_a"]["id"]
    assert r.json()["id"] != 9999


def test_read_tasks_isolation_and_not_found(client: TestClient, users_and_tokens: dict) -> None:
    ta = client.post("/tasks", headers=users_and_tokens["headers_a"], json={"title": "A only"}).json()
    tb = client.post("/tasks", headers=users_and_tokens["headers_b"], json={"title": "B only"}).json()

    list_a = client.get("/tasks", headers=users_and_tokens["headers_a"])
    list_b = client.get("/tasks", headers=users_and_tokens["headers_b"])
    assert list_a.status_code == 200 and [t["id"] for t in list_a.json()] == [ta["id"]]
    assert list_b.status_code == 200 and [t["id"] for t in list_b.json()] == [tb["id"]]

    assert client.get(f"/tasks/{ta['id']}", headers=users_and_tokens["headers_a"]).status_code == 200
    assert client.get(f"/tasks/{ta['id']}", headers=users_and_tokens["headers_b"]).status_code == 404
    assert client.get("/tasks/999999", headers=users_and_tokens["headers_a"]).status_code == 404
    assert client.get("/tasks/not-an-int", headers=users_and_tokens["headers_a"]).status_code == 422


def test_update_tasks_and_isolation(client: TestClient, users_and_tokens: dict) -> None:
    ta = client.post(
        "/tasks",
        headers=users_and_tokens["headers_a"],
        json={"title": "Original", "description": "Original desc", "completed": False},
    ).json()

    r = client.put(
        f"/tasks/{ta['id']}",
        headers=users_and_tokens["headers_a"],
        json={"title": "Updated Title", "description": "Updated desc"},
    )
    assert r.status_code == 200
    assert r.json()["title"] == "Updated Title"
    assert r.json()["description"] == "Updated desc"
    assert r.json()["completed"] is False

    r2 = client.put(
        f"/tasks/{ta['id']}",
        headers=users_and_tokens["headers_a"],
        json={"completed": True, "owner_id": users_and_tokens["user_b"]["id"]},
    )
    assert r2.status_code == 200
    assert r2.json()["completed"] is True
    assert r2.json()["owner_id"] == users_and_tokens["user_a"]["id"]

    # Clear description with null
    r3 = client.put(
        f"/tasks/{ta['id']}",
        headers=users_and_tokens["headers_a"],
        json={"description": None},
    )
    assert r3.status_code == 200 and r3.json()["description"] is None

    # Invalid updates
    assert client.put(f"/tasks/{ta['id']}", headers=users_and_tokens["headers_a"], json={}).status_code == 422
    assert client.put(f"/tasks/{ta['id']}", headers=users_and_tokens["headers_a"], json={"title": None}).status_code == 422
    assert client.put(f"/tasks/{ta['id']}", headers=users_and_tokens["headers_a"], json={"completed": None}).status_code == 422

    # Cross-user and nonexistent
    assert client.put(f"/tasks/{ta['id']}", headers=users_and_tokens["headers_b"], json={"title": "Hacked"}).status_code == 404
    assert client.get(f"/tasks/{ta['id']}", headers=users_and_tokens["headers_a"]).json()["title"] == "Updated Title"
    assert client.put("/tasks/999999", headers=users_and_tokens["headers_a"], json={"title": "Nope"}).status_code == 404


def test_delete_tasks_and_isolation(client: TestClient, users_and_tokens: dict) -> None:
    ta = client.post("/tasks", headers=users_and_tokens["headers_a"], json={"title": "Delete me"}).json()

    # Cross-user delete must fail and leave task intact
    assert client.delete(f"/tasks/{ta['id']}", headers=users_and_tokens["headers_b"]).status_code == 404
    assert client.get(f"/tasks/{ta['id']}", headers=users_and_tokens["headers_a"]).status_code == 200

    # Nonexistent delete
    assert client.delete("/tasks/999999", headers=users_and_tokens["headers_a"]).status_code == 404

    # Owner delete succeeds and task is gone
    r = client.delete(f"/tasks/{ta['id']}", headers=users_and_tokens["headers_a"])
    assert r.status_code == 204
    assert r.content == b""
    assert client.get(f"/tasks/{ta['id']}", headers=users_and_tokens["headers_a"]).status_code == 404
    assert client.get("/tasks", headers=users_and_tokens["headers_a"]).json() == []


# ---------------------------------------------------------------------------
# Phase 4: Security & Edge-Case Probes
# ---------------------------------------------------------------------------

def test_sql_injection_attempts_safe(client: TestClient, users_and_tokens: dict) -> None:
    sqli_email = "' OR '1'='1' --@example.com"
    assert _login(client, sqli_email, "' OR '1'='1' --").status_code in (401, 422)
    assert _register(client, "admin' --", "sqli@example.com", "Password123!").status_code == 422

    payload = "'; DROP TABLE tasks; --"
    r = client.post(
        "/tasks",
        headers=users_and_tokens["headers_a"],
        json={"title": payload, "description": payload},
    )
    assert r.status_code == 201
    assert r.json()["title"] == payload
    assert len(client.get("/tasks", headers=users_and_tokens["headers_a"]).json()) == 1


def test_missing_secret_key_fails_startup(tmp_path: Path) -> None:
    env = os.environ.copy()
    env["SECRET_KEY"] = ""
    env["DATABASE_URL"] = f"sqlite:///{(tmp_path / 'x.db').as_posix()}"
    proc = subprocess.run(
        [sys.executable, "-c", "import app.auth"],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0
    assert "SECRET_KEY" in proc.stderr


def test_sqlite_username_case_sensitivity_constraint(test_db_path: Path, db_session: Session) -> None:
    """Checks whether the DB schema itself enforces case-insensitive username uniqueness."""
    u1 = User(username="CaseUser", email="c1@example.com", hashed_password="h")
    u2 = User(username="caseuser", email="c2@example.com", hashed_password="h")
    db_session.add(u1)
    db_session.commit()
    db_session.add(u2)
    try:
        db_session.commit()
        case_enforced_by_db = False
    except Exception:
        db_session.rollback()
        case_enforced_by_db = True
    # Record actual finding as assertion so QA sees clearly whether DB enforces it
    assert case_enforced_by_db, (
        "DB schema allows duplicate case-variant usernames ('CaseUser' vs 'caseuser') "
        "during concurrent requests; UNIQUE constraint is case-sensitive in SQLite."
    )


def test_created_at_includes_timezone_info(client: TestClient) -> None:
    r = _register(client, "tz_user", "tz@example.com", "Password123!")
    assert r.status_code == 201
    created_at = r.json()["created_at"]
    assert created_at.endswith("Z") or "+" in created_at[10:], (
        f"created_at lacks timezone offset (naive SQLite datetime): {created_at!r}"
    )


def test_expires_in_exact_configured_duration(client: TestClient) -> None:
    _register(client, "exp_user", "exp@example.com", "Password123!")
    r = _login(client, "exp@example.com", "Password123!")
    assert r.status_code == 200
    expected = ACCESS_TOKEN_EXPIRE_MINUTES * 60
    assert r.json()["expires_in"] == expected, (
        f"Expected exact expires_in={expected}, got {r.json()['expires_in']} (off-by-one microsecond drift)"
    )


def test_negative_task_id_validation(client: TestClient, users_and_tokens: dict) -> None:
    headers = users_and_tokens["headers_a"]
    assert client.get("/tasks/-1", headers=headers).status_code == 422
    assert client.get("/tasks/0", headers=headers).status_code == 422
    assert client.put("/tasks/-1", headers=headers, json={"title": "Nope"}).status_code == 422
    assert client.delete("/tasks/0", headers=headers).status_code == 422


def test_security_headers_present(client: TestClient) -> None:
    r = client.get("/health")
    assert r.headers.get("x-content-type-options") == "nosniff"
    assert r.headers.get("x-frame-options") == "DENY"
    assert r.headers.get("referrer-policy") == "no-referrer"


def test_login_sets_no_store_cache_headers(client: TestClient) -> None:
    _register(client, "cache_user", "cache@example.com", "Password123!")
    r = _login(client, "cache@example.com", "Password123!")
    assert r.status_code == 200
    assert r.headers.get("cache-control") == "no-store"
    assert r.headers.get("pragma") == "no-cache"


def test_weak_secret_key_fails_startup(tmp_path: Path) -> None:
    env = os.environ.copy()
    env["SECRET_KEY"] = "too-short-secret"
    env["DATABASE_URL"] = f"sqlite:///{(tmp_path / 'weak.db').as_posix()}"
    proc = subprocess.run(
        [sys.executable, "-c", "import app.auth"],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0
    assert "32 bytes" in proc.stderr


@pytest.mark.parametrize("weak_pw", ["aaaaaaaa", "12345678", "password"])
def test_register_weak_password_policy_rejected(client: TestClient, weak_pw: str) -> None:
    r = _register(client, "weak_user", "weak@example.com", weak_pw)
    assert r.status_code == 422


def test_task_created_at_includes_timezone_info(client: TestClient, users_and_tokens: dict) -> None:
    r = client.post("/tasks", headers=users_and_tokens["headers_a"], json={"title": "TZ check"})
    assert r.status_code == 201
    created_at = r.json()["created_at"]
    assert created_at.endswith("Z"), f"Expected UTC 'Z' suffix, got {created_at!r}"
