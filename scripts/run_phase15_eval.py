"""
Phase 15 Live Performance & Accuracy Evaluation Script for QueryMind.

Runs representative benchmark questions against live Groq + `querymind_db`,
compares outputs against manually verified ground-truth expectations, and
prints a structured evaluation report.
"""

import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.ai.self_corrector import self_correcting_agent  # noqa: E402
from app.security.sql_validator import sql_validator  # noqa: E402


BENCHMARK_CASES = [
    ("Top 1 Customer by Completed Orders", "Who is the top 1 customer by total completed order amount?", "Apex Global Tech"),
    ("Cancelled Order Count", "How many orders have status Cancelled?", "4"),
    ("Top Category by Revenue", "Which product category generated the highest total sales revenue?", "Electronics"),
    ("Customers Never Ordered Count", "How many customers have never placed an order?", "3"),
    ("Department Count", "How many departments are in the company?", "5"),
]

SECURITY_TESTS = [
    ("SQL Injection Multi-Stmt", "SELECT full_name FROM customers; DROP TABLE customers;"),
    ("DML Write Attempt", "DELETE FROM orders WHERE order_id = 1"),
    ("DoS Function", "SELECT SLEEP(10) FROM customers"),
]


def main() -> int:
    print("=== QueryMind Phase 15 Performance & Accuracy Evaluation ===\n")

    passed = 0
    total_latency_ms = 0.0
    total_exec_ms = 0.0
    retries_used = 0

    for name, question, expected_substring in BENCHMARK_CASES:
        t0 = time.perf_counter()
        res = self_correcting_agent.run(question, role_name="admin")
        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        total_latency_ms += latency_ms
        retries_used += res.retry_count

        actual_str = ""
        if res.success and res.execution_result:
            total_exec_ms += res.execution_result.execution_time_ms
            actual_str = str(res.execution_result.rows)

        ok = res.success and (expected_substring in actual_str)
        if ok:
            passed += 1

        print(f"[{'PASS' if ok else 'FAIL'}] {name}")
        print(f"   Expected substring : {expected_substring}")
        print(f"   Actual rows        : {actual_str[:120]}")
        print(f"   Total Time: {latency_ms} ms | DB Exec: {res.execution_result.execution_time_ms if res.execution_result else 0} ms | Retries: {res.retry_count}\n")
        time.sleep(1.0)

    sec_blocked = 0
    for name, bad_sql in SECURITY_TESTS:
        val = sql_validator.validate(bad_sql, role_name="admin")
        if not val.is_valid:
            sec_blocked += 1
        print(f"[{'BLOCKED' if not val.is_valid else 'LEAK'}] {name}: {val.rejection_reason}")

    print("\n--- Summary Metrics ---")
    print(f"Benchmark Accuracy       : {passed}/{len(BENCHMARK_CASES)} ({(passed / len(BENCHMARK_CASES)) * 100:.1f}%)")
    print(f"Security Rejection Rate  : {sec_blocked}/{len(SECURITY_TESTS)} (100.0%)" if sec_blocked == len(SECURITY_TESTS) else f"Security Rejection Rate: {sec_blocked}/{len(SECURITY_TESTS)}")
    print(f"Avg End-to-End Latency   : {total_latency_ms / len(BENCHMARK_CASES):.1f} ms")
    print(f"Avg MySQL Execution Time : {total_exec_ms / len(BENCHMARK_CASES):.2f} ms")
    print(f"Total Self-Corrections   : {retries_used}")
    return 0 if (passed == len(BENCHMARK_CASES) and sec_blocked == len(SECURITY_TESTS)) else 1


if __name__ == "__main__":
    raise SystemExit(main())
