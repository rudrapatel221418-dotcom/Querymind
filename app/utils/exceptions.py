"""
Custom exception classes for QueryMind.

Using specific exception types lets FastAPI routes and services return clear,
user-friendly messages instead of crashing with raw tracebacks.
"""


class QueryMindError(Exception):
    """Base exception for all QueryMind application errors."""


class LLMServiceError(QueryMindError):
    """Raised when the Groq LLM service fails, times out, or is misconfigured."""


class LLMRateLimitError(LLMServiceError):
    """Raised when Groq API rate limits are exceeded."""


class LLMResponseError(LLMServiceError):
    """Raised when Groq returns an empty or malformed response."""
