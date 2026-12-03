"""
Environment verification script for QueryMind (Phase 2).

Purpose:
    1. Confirms that `app.config` loads `.env` settings properly.
    2. Confirms that every required third-party library is installed.
"""

import importlib
import sys
from pathlib import Path

# Ensure the project root is on Python's module search path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config import settings  # noqa: E402


REQUIRED_PACKAGES = [
    ("fastapi", "FastAPI"),
    ("uvicorn", "Uvicorn"),
    ("streamlit", "Streamlit"),
    ("httpx", "HTTPX"),
    ("google.genai", "Google GenAI SDK"),
    ("groq", "Groq SDK (Backup)"),
    ("langchain", "LangChain"),
    ("sqlalchemy", "SQLAlchemy"),
    ("pymysql", "PyMySQL"),
    ("sqlglot", "SQLGlot"),
    ("pandas", "Pandas"),
    ("plotly", "Plotly"),
    ("dotenv", "python-dotenv"),
    ("pytest", "Pytest"),
]


def main() -> int:
    """Run configuration and dependency checks."""
    print("=== QueryMind Phase 2 Environment Check ===\n")

    # 1. Display non-sensitive configuration
    print(f"App Name        : {settings.APP_NAME}")
    print(f"Environment     : {settings.APP_ENV}")
    print(f"Gemini Model    : {settings.GEMINI_MODEL}")
    gemini_status = "Configured (hidden)" if settings.is_gemini_configured() else "NOT SET (placeholder or empty)"
    print(f"Gemini API Key  : {gemini_status}")
    print(f"Max Query Rows  : {settings.MAX_QUERY_ROWS}")
    print(f"Query Timeout   : {settings.QUERY_TIMEOUT_SECONDS}s")
    print(f"Max AI Retries  : {settings.MAX_CORRECTION_RETRIES}\n")

    # 2. Check package imports
    print("Checking required packages:")
    missing_count = 0
    for module_name, label in REQUIRED_PACKAGES:
        try:
            importlib.import_module(module_name)
            print(f"  [OK]      {label}")
        except ImportError:
            print(f"  [MISSING] {label} (module: {module_name})")
            missing_count += 1

    print()
    if missing_count == 0:
        print("SUCCESS: All required packages are installed!")
        return 0

    print(f"WARNING: {missing_count} package(s) missing. Run: pip install -r requirements.txt")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
