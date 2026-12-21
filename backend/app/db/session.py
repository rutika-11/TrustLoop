"""SQLAlchemy engine and session management tailored for Neon PostgreSQL."""

from collections.abc import Generator
import logging

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailableError

logger = logging.getLogger(__name__)

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_engine() -> Engine | None:
    """Lazily initialize and return the SQLAlchemy engine when DATABASE_URL is configured."""
    global _engine, _session_factory
    if _engine is not None:
        return _engine

    settings = get_settings()
    if not settings.is_database_configured:
        return None

    db_url = settings.sqlalchemy_database_url
    connect_args: dict[str, object] = {}
    engine_kwargs: dict[str, object] = {
        "echo": settings.db_echo,
        "pool_pre_ping": True,
        "future": True,
    }

    if db_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    else:
        # Tuned for Neon serverless PostgreSQL connection lifecycle
        engine_kwargs["pool_size"] = settings.db_pool_size
        engine_kwargs["max_overflow"] = settings.db_max_overflow
        engine_kwargs["pool_recycle"] = settings.db_pool_recycle
        connect_args["connect_timeout"] = 10

    _engine = create_engine(db_url, connect_args=connect_args, **engine_kwargs)
    _session_factory = sessionmaker(
        bind=_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    return _engine


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session."""
    if _session_factory is None:
        get_engine()

    if _session_factory is None:
        raise ServiceUnavailableError(
            "PostgreSQL is not configured. Set DATABASE_URL in backend/.env with your Neon connection string."
        )

    db = _session_factory()
    try:
        yield db
    finally:
        db.close()


def check_db_connection() -> dict[str, str]:
    """Probe the configured database without exposing credentials."""
    settings = get_settings()
    if not settings.is_database_configured:
        return {
            "status": "unconfigured",
            "dialect": "postgresql",
            "message": "DATABASE_URL is not configured yet. Add your Neon PostgreSQL URL to backend/.env.",
        }

    try:
        engine = get_engine()
        if engine is None:
            return {
                "status": "unconfigured",
                "dialect": "postgresql",
                "message": "Database engine is unavailable.",
            }
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {
            "status": "connected",
            "dialect": engine.dialect.name,
            "message": "Database connection verified.",
        }
    except SQLAlchemyError as exc:
        logger.error("Database connectivity check failed: %s", exc.__class__.__name__)
        return {
            "status": "error",
            "dialect": "postgresql",
            "message": f"Database connection failed ({exc.__class__.__name__}). Verify Neon DATABASE_URL and network access.",
        }


def dispose_engine() -> None:
    """Cleanly dispose connection pool on application shutdown."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
        _engine = None
        _session_factory = None
