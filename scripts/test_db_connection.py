"""
Database connection verification script for QueryMind (Phase 4).

Purpose:
    1. Tests connectivity to the read-only Business DB (`querymind_db`).
    2. Runs a sample read-only SELECT query to confirm table access works.
    3. Optionally checks the Application Metadata DB (`querymind_app`) status.
"""

import sys
from pathlib import Path

from sqlalchemy import text

# Ensure the project root is on Python's module search path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.database.db_connection import (  # noqa: E402
    get_biz_session,
    test_app_connection,
    test_biz_connection,
)


def main() -> int:
    """Run database connection and basic query checks."""
    print("=== QueryMind Phase 4 Database Connection Test ===\n")

    # 1. Test Business DB (Required)
    biz_result = test_biz_connection()
    print(f"Business DB Target : {biz_result['target']}")
    print(f"Status             : {biz_result['message']}")

    if not biz_result["connected"]:
        print("\nERROR: Business DB connection failed. Check your .env credentials.")
        return 1

    # 2. Verify read-only query execution via session
    with get_biz_session() as db:
        customer_count = db.execute(text("SELECT COUNT(*) FROM customers")).scalar()
        order_count = db.execute(text("SELECT COUNT(*) FROM orders")).scalar()
        print(f"Sample Query Check : {customer_count} customers, {order_count} orders found.\n")

    # 3. Check Application Metadata DB (Created in Phase 8)
    app_result = test_app_connection()
    print(f"App Metadata Target: {app_result['target']}")
    print(f"Status             : {app_result['message']}")
    if not app_result["connected"]:
        print("  (Note: `querymind_app` will be created in Phase 8 for users & history.)")

    print("\nSUCCESS: Business database connection is working!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
