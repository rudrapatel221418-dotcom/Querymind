"""
Initialize the Application Metadata MySQL database (`querymind_app`) for Phase 14.

Purpose:
    Creates the `querymind_app` database (if needed) and creates all ORM tables
    (`conversations`, `conversation_messages`, `query_audit_logs`) using `app_engine`.
"""

import sys
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import settings  # noqa: E402
from app.database.db_connection import app_engine  # noqa: E402
from app.database.models import Base  # noqa: E402


def init_app_database() -> None:
    """Ensure `querymind_app` exists and create all metadata tables."""
    server_url = URL.create(
        drivername="mysql+pymysql",
        username=settings.APP_DB_USER,
        password=settings.APP_DB_PASSWORD,
        host=settings.APP_DB_HOST,
        port=settings.APP_DB_PORT,
        query={"charset": "utf8mb4"},
    )
    temp_engine = create_engine(server_url)
    with temp_engine.begin() as conn:
        conn.execute(
            text(
                f"CREATE DATABASE IF NOT EXISTS `{settings.APP_DB_NAME}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        )
    temp_engine.dispose()

    # Create all tables defined in app/database/models.py
    Base.metadata.create_all(bind=app_engine)


if __name__ == "__main__":
    print(f"Initializing application metadata DB '{settings.APP_DB_NAME}'...")
    init_app_database()
    print("SUCCESS: Application metadata tables created!")
