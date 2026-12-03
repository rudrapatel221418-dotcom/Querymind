"""
Environment configuration module for QueryMind.

Purpose:
    Loads environment variables from a `.env` file and exposes them through
    a single `settings` object so the rest of the application never needs to
    call `os.getenv()` directly or hardcode secrets.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Resolve the project root directory (two levels up from app/config.py)
BASE_DIR = Path(__file__).resolve().parent.parent

# Load variables from `<project_root>/.env` into os.environ.
# If `.env` does not exist yet, load_dotenv() safely does nothing.
ENV_FILE_PATH = BASE_DIR / ".env"
load_dotenv(dotenv_path=ENV_FILE_PATH)


class Settings:
    """Stores application configuration loaded from environment variables."""

    def __init__(self) -> None:
        # Application metadata
        self.APP_NAME: str = os.getenv("APP_NAME", "QueryMind")
        self.APP_ENV: str = os.getenv("APP_ENV", "development")
        self.LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

        # Gemini AI settings (primary LLM, configurable via env)
        self.GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
        self.GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

        # Groq AI settings (optional backup)
        self.GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
        self.GROQ_MODEL: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

        # Business MySQL database settings (dedicated read-only user)
        self.BIZ_DB_HOST: str = os.getenv("BIZ_DB_HOST", "localhost")
        self.BIZ_DB_PORT: int = int(os.getenv("BIZ_DB_PORT", "3306"))
        self.BIZ_DB_NAME: str = os.getenv("BIZ_DB_NAME", "querymind_business")
        self.BIZ_DB_USER: str = os.getenv("BIZ_DB_USER", "querymind_readonly")
        self.BIZ_DB_PASSWORD: str = os.getenv("BIZ_DB_PASSWORD", "")

        # Application metadata MySQL database settings
        self.APP_DB_HOST: str = os.getenv("APP_DB_HOST", "localhost")
        self.APP_DB_PORT: int = int(os.getenv("APP_DB_PORT", "3306"))
        self.APP_DB_NAME: str = os.getenv("APP_DB_NAME", "querymind_app")
        self.APP_DB_USER: str = os.getenv("APP_DB_USER", "querymind_admin")
        self.APP_DB_PASSWORD: str = os.getenv("APP_DB_PASSWORD", "")

        # Security and self-correction limits
        self.MAX_QUERY_ROWS: int = int(os.getenv("MAX_QUERY_ROWS", "1000"))
        self.QUERY_TIMEOUT_SECONDS: int = int(os.getenv("QUERY_TIMEOUT_SECONDS", "10"))
        self.MAX_CORRECTION_RETRIES: int = int(os.getenv("MAX_CORRECTION_RETRIES", "2"))

    def is_gemini_configured(self) -> bool:
        """Return True if a real Gemini API key appears to be set."""
        return bool(
            self.GEMINI_API_KEY
            and self.GEMINI_API_KEY != "your_gemini_api_key_here"
        )

    def is_groq_configured(self) -> bool:
        """Return True if a real Groq API key appears to be set."""
        return bool(
            self.GROQ_API_KEY
            and self.GROQ_API_KEY != "your_groq_api_key_here"
        )


# Create a single shared settings instance for import across modules
settings = Settings()
