"""
Interactive schema discovery verification script for QueryMind (Phase 5).

Purpose:
    Connects to `querymind_db` using `schema_manager`, prints the full
    discovered schema, tests caching/refresh, and demonstrates relevant
    table retrieval for sample natural-language questions.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.database.schema_extractor import schema_manager  # noqa: E402


def main() -> int:
    """Run live schema extraction and retrieval checks."""
    print("=== QueryMind Phase 5 Schema Intelligence Test ===\n")

    # 1. Extract and cache schema
    schema = schema_manager.get_schema()
    print(f"Discovered Tables       : {len(schema['tables'])}")
    print(f"Discovered Relationships: {len(schema['relationships'])}\n")

    # 2. Print full readable schema
    print("--- Full Readable Schema ---")
    print(schema_manager.format_schema_description())
    print("\n----------------------------\n")

    # 3. Test schema refresh
    refreshed = schema_manager.refresh_schema()
    print(f"Schema Refresh Check    : OK ({len(refreshed['tables'])} tables reloaded)\n")

    # 4. Test relevant schema retrieval
    sample_questions = [
        "Show the top 10 customers by purchase amount.",
        "Find employees by department.",
        "Show sales by category.",
        "Which payment method is most popular?",
    ]

    print("--- Relevant Table Retrieval Tests ---")
    for question in sample_questions:
        relevant = schema_manager.get_relevant_tables(question)
        print(f"Q: {question}")
        print(f"   Selected Tables: {relevant}\n")

    print("SUCCESS: Schema intelligence checks completed!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
