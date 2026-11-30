"""
Unit tests for GroqClient (Phase 6).

Uses mocked Groq SDK responses so tests run offline and deterministically.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.ai.groq_client import GroqClient
from app.utils.exceptions import (
    LLMResponseError,
    LLMServiceError,
)


def _make_completion(content: str):
    """Build a minimal fake Groq ChatCompletion response object."""
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
    )


def test_missing_api_key_raises_llm_service_error():
    client = GroqClient(api_key="", model="llama-3.3-70b-versatile")
    with pytest.raises(LLMServiceError, match="GROQ_API_KEY is not configured"):
        client.generate_response("Hello")


def test_generate_response_returns_trimmed_text():
    client = GroqClient(api_key="test_key", model="llama-3.3-70b-versatile")
    mock_sdk = MagicMock()
    mock_sdk.chat.completions.create.return_value = _make_completion("  SELECT 1;  ")
    client._client = mock_sdk

    result = client.generate_response("Test prompt", temperature=0.0, max_tokens=50)
    assert result == "SELECT 1;"


def test_generate_structured_json_parses_valid_json():
    client = GroqClient(api_key="test_key", model="llama-3.3-70b-versatile")
    mock_sdk = MagicMock()
    mock_sdk.chat.completions.create.return_value = _make_completion(
        '{"sql": "SELECT * FROM customers LIMIT 5;", "summary": "Top 5"}'
    )
    client._client = mock_sdk

    result = client.generate_structured_json(
        user_prompt="Top 5 customers",
        system_prompt="Return JSON.",
    )
    assert result["sql"] == "SELECT * FROM customers LIMIT 5;"
    assert result["summary"] == "Top 5"


def test_generate_structured_json_rejects_malformed_json():
    client = GroqClient(api_key="test_key", model="llama-3.3-70b-versatile")
    mock_sdk = MagicMock()
    mock_sdk.chat.completions.create.return_value = _make_completion("not valid json {")
    client._client = mock_sdk

    with pytest.raises(LLMResponseError, match="invalid JSON"):
        client.generate_structured_json("Test", "Return JSON.")


def test_empty_response_raises_llm_response_error():
    client = GroqClient(api_key="test_key", model="llama-3.3-70b-versatile")
    mock_sdk = MagicMock()
    mock_sdk.chat.completions.create.return_value = _make_completion("   ")
    client._client = mock_sdk

    with pytest.raises(LLMResponseError, match="empty message body"):
        client.generate_response("Test")
