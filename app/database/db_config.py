"""
Dedicated database configuration module for QueryMind.

Purpose:
    Builds safe SQLAlchemy connection URLs and pooling settings from
    environment variables (`app.config.settings`) for both:
    1. Business database (`querymind_db`) using the read-only account.
    2. Application metadata database (`querymind_app`) for users & history.
"""

from sqlalchemy.engine import URL

from app.config import settings


# Connection pool settings shared by SQLAlchemy engines
POOL_SIZE = 5
MAX_OVERFLOW = 10
POOL_TIMEOUT_SECONDS = 30
POOL_RECYCLE_SECONDS = 1800  # Recycle connections every 30 minutes


def get_biz_db_url() -> URL:
    """
    Build the SQLAlchemy URL for the business database (read-only user).

    Using `URL.create()` automatically escapes special characters in passwords
    and avoids exposing credentials in plain strings.
    """
    return URL.create(
        drivername="mysql+pymysql",
        username=settings.BIZ_DB_USER,
        password=settings.BIZ_DB_PASSWORD,
        host=settings.BIZ_DB_HOST,
        port=settings.BIZ_DB_PORT,
        database=settings.BIZ_DB_NAME,
        query={"charset": "utf8mb4"},
    )


def get_app_db_url() -> URL:
    """Build the SQLAlchemy URL for the application metadata database."""
    return URL.create(
        drivername="mysql+pymysql",
        username=settings.APP_DB_USER,
        password=settings.APP_DB_PASSWORD,
        host=settings.APP_DB_HOST,
        port=settings.APP_DB_PORT,
        database=settings.APP_DB_NAME,
        query={"charset": "utf8mb4"},
    )


def get_safe_db_label(url: URL) -> str:
    """Return a connection string with the password masked for safe logging."""
    return url.render_as_string(hide_password=True)
