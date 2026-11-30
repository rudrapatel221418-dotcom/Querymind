"""
Live 20-question Text-to-SQL evaluation script for QueryMind (Phase 7).

Purpose:
    Tests `sql_generator.generate_sql()` across 20+ diverse natural-language
    questions (simple SELECT, filtering, sorting, GROUP BY, aggregations, JOINs,
    date queries, multi-table queries, and subqueries) WITHOUT executing SQL.
"""

import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.ai.sql_generator import sql_generator  # noqa: E402
from app.utils.exceptions import LLMServiceError  # noqa: E402


TEST_QUESTIONS = [
    # 1-2: Simple SELECT & Filtering
    ("Simple SELECT", "List all product names and their unit prices."),
    ("Filtering", "Show all Enterprise customers located in the West region."),
    # 3-4: Sorting & Filtering
    ("Sorting", "Show the 5 highest-paid employees ordered by salary descending."),
    ("Status Filter", "Identify all cancelled orders with their order date and total amount."),
    # 5-7: GROUP BY & Aggregations
    ("GROUP BY Count", "How many customers are in each customer segment?"),
    ("Aggregation", "Calculate the average order value across all completed orders."),
    ("GROUP BY Sum", "Show total payment amounts broken down by payment method."),
    # 8-12: JOIN Operations
    ("2-Table JOIN", "List all employees along with their department name."),
    ("JOIN + GROUP BY", "What is the average salary in each department?"),
    ("Customer JOIN", "Show the top 10 customers by total purchase amount."),
    ("Region Revenue", "Which region generates the highest total revenue from completed orders?"),
    ("Sales Rep JOIN", "Which employee handled the highest total revenue from completed orders?"),
    # 13-15: Date-Based Queries
    ("Monthly Revenue", "Calculate monthly revenue for each month in 2025."),
    ("Monthly Comparison", "Compare monthly sales between Q1 and Q2 of 2025."),
    ("Hire Date Filter", "List employees hired after January 1, 2023."),
    # 16-18: Multi-Table Queries
    ("3-Table JOIN", "Find the best-selling products by total quantity sold."),
    ("4-Table JOIN", "Show total sales revenue by product category."),
    ("Payment + Customer", "List all failed or refunded payments with customer name and order date."),
    # 19-20: Subqueries / Anti-Join
    ("Subquery / Never Ordered", "Find customers who have never placed an order."),
    ("Subquery Above Avg", "Find products whose unit price is above the average product unit price."),
]


def main() -> int:
    """Generate SQL for 20 test questions and print results."""
    print("=== QueryMind Phase 7: 20-Question Text-to-SQL Test ===\n")
    failures = 0

    for idx, (category, question) in enumerate(TEST_QUESTIONS, start=1):
        print(f"[{idx:02d}] ({category}) {question}")
        try:
            result = sql_generator.generate_sql(question)
            print(f"     Schema Tables : {result['relevant_schema_tables']}")
            print(f"     Generated SQL : {result['sql']}")
            print(f"     Reasoning     : {result['reasoning']}\n")
        except LLMServiceError as exc:
            failures += 1
            print(f"     ERROR         : {exc}\n")

        # Small pause to be gentle on free-tier Groq rate limits
        time.sleep(0.5)

    print(f"Completed {len(TEST_QUESTIONS)} questions with {failures} API error(s).")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
