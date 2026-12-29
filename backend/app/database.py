from collections.abc import Generator
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _build_database_url() -> str:
    raw_url = os.getenv("DATABASE_URL", "sqlite:///./tasks.db").strip()
    if not raw_url:
        raw_url = "sqlite:///./tasks.db"

    # Resolve relative SQLite file paths against backend/ so the DB location is consistent
    # regardless of the working directory used to launch uvicorn.
    sqlite_prefix = "sqlite:///./"
    if raw_url.startswith(sqlite_prefix):
        db_rel_path = raw_url[len(sqlite_prefix) :]
        db_abs_path = (BASE_DIR / db_rel_path).resolve()
        return f"sqlite:///{db_abs_path.as_posix()}"

    return raw_url


DATABASE_URL = _build_database_url()
IS_SQLITE = DATABASE_URL.startswith("sqlite")

engine_kwargs = {}
if IS_SQLITE:
    engine_kwargs["connect_args"] = {"check_same_thread": False}

engine = create_engine(DATABASE_URL, **engine_kwargs)


if IS_SQLITE:
    @event.listens_for(Engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request and ensure cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
