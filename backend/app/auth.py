from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import secrets
from typing import Any

import bcrypt
from dotenv import load_dotenv
import jwt
from jwt import InvalidTokenError

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

ALLOWED_ALGORITHMS = {"HS256", "HS384", "HS512"}


def _get_secret_key() -> str:
    secret_key = os.getenv("SECRET_KEY", "").strip()
    if not secret_key:
        raise RuntimeError(
            "SECRET_KEY environment variable is not set. "
            "Copy backend/.env.example to backend/.env and configure a strong random SECRET_KEY."
        )
    if len(secret_key.encode("utf-8")) < 32:
        raise RuntimeError(
            "SECRET_KEY must be at least 32 bytes long (RFC 7518 Section 3.2). "
            "Generate one with: python -c \"import secrets; print(secrets.token_hex(32))\""
        )
    return secret_key


def _get_algorithm() -> str:
    algorithm = os.getenv("ALGORITHM", "HS256").strip().upper()
    if algorithm not in ALLOWED_ALGORITHMS:
        allowed = ", ".join(sorted(ALLOWED_ALGORITHMS))
        raise RuntimeError(f"Unsupported JWT ALGORITHM '{algorithm}'. Choose one of: {allowed}.")
    return algorithm


def _get_access_token_expire_minutes() -> int:
    raw_value = os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30").strip()
    try:
        minutes = int(raw_value)
    except ValueError as exc:
        raise RuntimeError("ACCESS_TOKEN_EXPIRE_MINUTES must be a positive integer.") from exc
    if minutes <= 0:
        raise RuntimeError("ACCESS_TOKEN_EXPIRE_MINUTES must be greater than 0.")
    return minutes


SECRET_KEY = _get_secret_key()
ALGORITHM = _get_algorithm()
ACCESS_TOKEN_EXPIRE_MINUTES = _get_access_token_expire_minutes()


def hash_password(plain_password: str) -> str:
    """Hash a plain-text password with bcrypt and a random per-password salt."""
    password_bytes = plain_password.encode("utf-8")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password_bytes, salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except ValueError:
        return False


# Used when a login email does not exist to equalize bcrypt verification timing.
DUMMY_PASSWORD_HASH = hash_password(secrets.token_urlsafe(32))


def create_access_token(
    subject: str, expires_delta: timedelta | None = None
) -> tuple[str, datetime, int]:
    """Create a signed JWT access token and return (token, expiration_utc, expires_in_seconds)."""
    now = datetime.now(timezone.utc)
    delta = expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    expire = now + delta
    expires_in = max(0, int(delta.total_seconds()))
    payload: dict[str, Any] = {
        "sub": subject,
        "iat": now,
        "exp": expire,
        "type": "access",
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
    return token, expire, expires_in


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token, raising InvalidTokenError on failure."""
    payload = jwt.decode(
        token,
        SECRET_KEY,
        algorithms=[ALGORITHM],
        options={"require": ["sub", "exp", "iat"]},
    )
    if payload.get("type") != "access":
        raise InvalidTokenError("Invalid token type.")
    return payload
