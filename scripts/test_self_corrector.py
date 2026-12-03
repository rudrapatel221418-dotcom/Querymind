"""
Live end-to-end demonstration of the Self-Correcting SQL AI Agent (Phase 10).

Demonstrates:
    1. A live natural-language question ("Show the top 5 customers by purchase amount.")
       starting with an intentionally broken SQL query (`customer_name` & `o.amount`),
       showing error capture -> Groq correction -> SQLGlot re-validation -> MySQL execution.
    2. A normal end-to-end question generated from scratch by Groq.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.ai.self_corrector import self_correcting_agent  # noqa: E402


def print_agent_report(title: str, result) -> None:
    """Print a clear step-by-step trace of the agent's execution."""
    print(f"=== {title} ===")
    print(f"Question      : {result.question}")
    print(f"Success       : {result.success}")
    print(f"Retries Used  : {result.retry_count}\n")

    for step in result.attempt_history:
        label = "Correction" if step.is_correction else "Initial"
        print(f"  [Attempt {step.attempt_number} - {label}]")
        print(f"    Raw SQL       : {step.raw_sql}")
        print(f"    Validated     : {step.validation_passed}")
        print(f"    Executed      : {step.execution_succeeded}")
        if step.error_message:
            print(f"    Error ({step.error_stage}): {step.error_message}")
        print()

    if result.success and result.execution_result and result.execution_result.dataframe is not None:
        print(f"Final Validated SQL:\n  {result.final_sql}\n")
        print("Returned Rows:")
        print(result.execution_result.dataframe.to_string(index=False))
    elif result.error_message:
        print(f"Final Error: {result.error_message}")
    print("\n" + "=" * 60 + "\n")


def main() -> int:
    """Run live self-correction and normal end-to-end checks."""
    # 1. Forced broken initial SQL -> AI correction -> Revalidation -> Execution
    broken_sql = (
        "SELECT c.customer_name, SUM(o.amount) AS total_purchase "
        "FROM customers c JOIN orders o ON c.customer_id = o.customer_id "
        "GROUP BY c.customer_name ORDER BY total_purchase DESC LIMIT 5"
    )
    res_recovery = self_correcting_agent.run(
        question="Show the top 5 customers by purchase amount.",
        role_name="admin",
        initial_sql_override=broken_sql,
    )
    print_agent_report("Demo 1: Self-Correction Recovery", res_recovery)

    # 2. Normal end-to-end question
    res_normal = self_correcting_agent.run(
        question="Show total sales revenue by product category.",
        role_name="admin",
    )
    print_agent_report("Demo 2: Normal End-to-End Query", res_normal)

    return 0 if (res_recovery.success and res_normal.success) else 1


if __name__ == "__main__":
    raise SystemExit(main())
