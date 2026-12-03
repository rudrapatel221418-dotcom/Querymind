"""
Live 5-scenario demonstration of QueryExplainer (Phase 11).

Runs:
    1. Simple SELECT
    2. Aggregation
    3. JOIN
    4. Monthly revenue analysis
    5. Empty results
"""

import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.ai.explainer import query_explainer  # noqa: E402
from app.database.query_executor import query_executor  # noqa: E402
from app.security.sql_validator import sql_validator  # noqa: E402


SCENARIOS = [
    (
        "1. Simple SELECT",
        "List the top 5 most expensive products.",
        "SELECT product_name, unit_price FROM products ORDER BY unit_price DESC LIMIT 5",
    ),
    (
        "2. Aggregation",
        "What is the average order value across completed orders?",
        "SELECT COUNT(*) AS completed_orders, AVG(total_amount) AS avg_order_value, SUM(total_amount) AS total_revenue FROM orders WHERE status = 'Completed'",
    ),
    (
        "3. JOIN",
        "Show the top 5 customers by completed purchase amount.",
        "SELECT c.full_name, c.region, SUM(o.total_amount) AS total_spent FROM customers c JOIN orders o ON c.customer_id = o.customer_id WHERE o.status = 'Completed' GROUP BY c.customer_id, c.full_name, c.region ORDER BY total_spent DESC LIMIT 5",
    ),
    (
        "4. Monthly Revenue Analysis",
        "Calculate monthly revenue for completed orders in 2025.",
        "SELECT DATE_FORMAT(order_date, '%Y-%m') AS month, SUM(total_amount) AS revenue FROM orders WHERE status = 'Completed' GROUP BY month ORDER BY month",
    ),
    (
        "5. Empty Results",
        "Find customers located in Atlantis.",
        "SELECT customer_id, full_name, city FROM customers WHERE city = 'Atlantis'",
    ),
]


def main() -> int:
    """Validate, execute, and explain 5 representative scenarios."""
    print("=== QueryMind Phase 11 Explanation Engine Test ===\n")

    for title, question, sql in SCENARIOS:
        print(f"--- {title} ---")
        validation = sql_validator.validate(sql, role_name="admin")
        exec_res = query_executor.execute(validation)

        sql_exp = query_explainer.explain_sql(validation.validated_sql or sql)
        res_exp = query_explainer.explain_results(question, exec_res)

        print(f"SQL Summary       : {sql_exp.get('summary')}")
        print(f"Factual Stats     : {res_exp['factual_summary']}")
        print(f"Business Summary  : {res_exp['ai_interpretation'].get('business_summary')}\n")
        time.sleep(1.0)

    print("SUCCESS: All 5 explanation scenarios completed!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
