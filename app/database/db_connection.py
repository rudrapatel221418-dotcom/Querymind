"""
SQLAlchemy engine, connection pooling, and session management for QueryMind.

Purpose:
    Provides separate engines and session factories for:
    - `biz_engine`: Read-only access to the business database (`querymind_db`).
    - `app_engine`: Read/write access to the application metadata database (`querymind_app`).
"""

from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.database.db_config import (
    MAX_OVERFLOW,
    POOL_RECYCLE_SECONDS,
    POOL_SIZE,
    POOL_TIMEOUT_SECONDS,
    get_app_db_url,
    get_biz_db_url,
    get_safe_db_label,
)


def create_mysql_engine(db_url, query_timeout_seconds: int = 10) -> Engine:
    """
    Create a SQLAlchemy Engine with connection pooling and health checks.

    Args:
        db_url: SQLAlchemy URL object built by `db_config.py`.
        query_timeout_seconds: Read/write socket timeout for PyMySQL.

    Returns:
        Configured SQLAlchemy Engine instance.
    """
    return create_engine(
        db_url,
        pool_size=POOL_SIZE,
        max_overflow=MAX_OVERFLOW,
        pool_timeout=POOL_TIMEOUT_SECONDS,
        pool_recycle=POOL_RECYCLE_SECONDS,
        pool_pre_ping=True,
        echo=False,  # Never log raw SQL/params in production
        connect_args={
            "connect_timeout": 10,
            "read_timeout": query_timeout_seconds,
        },
    )


# Separate engines: business DB (read-only) vs. application metadata DB
biz_engine = create_mysql_engine(
    get_biz_db_url(),
    query_timeout_seconds=settings.QUERY_TIMEOUT_SECONDS,
)
app_engine = create_mysql_engine(
    get_app_db_url(),
    query_timeout_seconds=settings.QUERY_TIMEOUT_SECONDS,
)

# Session factories bound to their respective engines
BizSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=biz_engine)
AppSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=app_engine)


def get_biz_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency that yields a business DB session and closes it safely.
    """
    db = BizSessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_app_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency that yields an application metadata DB session.
    """
    db = AppSessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def get_biz_session() -> Generator[Session, None, None]:
    """
    Context manager for using a business DB session in scripts or services.

    Example:
        with get_biz_session() as db:
            db.execute(text("SELECT 1"))
    """
    db = BizSessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def get_app_session() -> Generator[Session, None, None]:
    """Context manager for using an application metadata DB session."""
    db = AppSessionLocal()
    try:
        yield db
    finally:
        db.close()


def _test_engine_connection(engine: Engine, label: str) -> dict:
    """
    Verify connectivity to a given SQLAlchemy engine without leaking secrets.

    Returns:
        Dictionary with `connected` (bool), `target` (masked URL), and `message`.
    """
    safe_target = get_safe_db_label(engine.url)
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {
            "connected": True,
            "target": safe_target,
            "message": f"Successfully connected to {label}.",
        }
    except SQLAlchemyError as exc:
        # Extract only the driver error class/message without exposing credentials
        error_detail = type(exc).__name__
        if exc.orig is not None:
            error_detail = f"{type(exc.orig).__name__}: {exc.orig}"
        return {
            "connected": False,
            "target": safe_target,
            "message": f"Failed to connect to {label} ({error_detail}).",
        }


def test_biz_connection() -> dict:
    """Test connectivity to the read-only business MySQL database."""
    return _test_engine_connection(biz_engine, "Business DB")


def test_app_connection() -> dict:
    """Test connectivity to the application metadata MySQL database."""
    return _test_engine_connection(app_engine, "Application Metadata DB")
