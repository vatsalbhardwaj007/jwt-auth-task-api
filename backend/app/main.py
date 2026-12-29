from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response

from app.database import Base, engine
from app.routers import tasks, users


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Automatically initialize database tables on application startup."""
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="JWT Auth Task Management API",
    description=(
        "A secure REST API built with FastAPI, SQLAlchemy, SQLite, and JWT authentication. "
        "Register an account, log in to obtain a Bearer token, and manage personal tasks."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(users.router)
app.include_router(tasks.router)


@app.middleware("http")
async def add_security_headers(request: Request, call_next) -> Response:
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response


@app.get("/", tags=["Health"], summary="API root endpoint")
def root() -> dict[str, str]:
    return {
        "message": "JWT Auth Task Management API is running.",
        "docs": "/docs",
    }


@app.get("/health", tags=["Health"], summary="Health check endpoint")
def health_check() -> dict[str, str]:
    return {"status": "ok"}
