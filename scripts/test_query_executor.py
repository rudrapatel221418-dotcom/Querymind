"""
Live end-to-end verification script for Phase 9 (SQLValidator -> QueryExecutor).

Purpose:
    Validates and executes real SELECT, JOIN, Aggregation, and Empty-result
    queries against `querymind_db` using the read-only MySQL connection.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.database.query_executor import query_executor  # noqa: E402
from app.security.sql_validator import sql_validator  # noqa: E402


TEST_QUERIES = [
    (
        "Top 5 Customers (JOIN + GROUP BY)",
        """
        SELECT c.full_name, c.region, SUM(o.total_amount) AS total_spent
        FROM customers c
        JOIN orders o ON c.customer_id = o.customer_id
        WHERE o.status = 'Completed'
        GROUP BY c.customer_id, c.full_name, c.region
        ORDER BY total_spent DESC
        LIMIT 5
        """,
    ),
    (
        "Monthly Revenue (Aggregation)",
        """
        SELECT DATE_FORMAT(order_date, '%Y-%m') AS month, SUM(total_amount) AS revenue
        FROM orders
        WHERE status = 'Completed'
        GROUP BY month
        ORDER BY month
        """,
    ),
    (
        "Empty Result Check",
        "SELECT customer_id, full_name FROM customers WHERE city = 'Atlantis'",
    ),
    (
        "Blocked Malicious Query",
        "DROP TABLE customers",
    ),
]


def main() -> int:
    """Validate and safely execute test queries."""
    print("=== QueryMind Phase 9 Safe SQL Execution Test ===\n")

    for label, sql in TEST_QUERIES:
        print(f"--- {label} ---")
        validation = sql_validator.validate(sql, role_name="admin")
        if not validation.is_valid:
            print(f"Blocked by Validator: {validation.rejection_reason}\n")
            continue

        result = query_executor.execute(validation)
        print(f"Success   : {result.success}")
        print(f"Rows      : {result.row_count} | Time: {result.execution_time_ms} ms")
        if result.success and result.dataframe is not None and not result.dataframe.empty:
            print(result.dataframe.to_string(index=False))
        elif result.success:
            print("(Empty result set)")
        else:
            print(f"Error     : {result.error_message}")
        print()

    print("SUCCESS: Safe SQL execution checks completed!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
