"""
Live Groq API verification script for QueryMind (Phase 6).

Purpose:
    1. Tests a basic plain-text prompt using the configured `GROQ_MODEL`.
    2. Tests structured JSON output handling.
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.ai.groq_client import groq_client  # noqa: E402
from app.utils.exceptions import LLMServiceError  # noqa: E402


def main() -> int:
    """Run basic and structured Groq API tests."""
    print("=== QueryMind Phase 6 Groq API Test ===\n")
    print(f"Configured Model: {groq_client.model}\n")

    try:
        # 1. Basic text prompt
        text_reply = groq_client.generate_response(
            system_prompt="You are a concise technical assistant.",
            user_prompt="In one sentence, what does SQL SELECT do?",
            temperature=0.0,
            max_tokens=100,
        )
        print("1. Basic Prompt Response:")
        print(f"   {text_reply}\n")

        # 2. Structured JSON prompt
        json_reply = groq_client.generate_structured_json(
            system_prompt=(
                "You are a SQL assistant. Return a JSON object with keys "
                "'intent' and 'tables_needed' (a list of strings)."
            ),
            user_prompt="Show the top 5 customers by total order amount.",
            temperature=0.0,
            max_tokens=150,
        )
        print("2. Structured JSON Response:")
        print(f"   {json_reply}\n")

    except LLMServiceError as exc:
        print(f"ERROR: {exc}")
        return 1

    print("SUCCESS: Groq API responded successfully!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
