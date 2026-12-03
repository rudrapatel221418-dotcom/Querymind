"""
Unit tests for GeminiClient.

Uses mocked `google-genai` responses so tests run offline and deterministically.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock

from google.genai import errors
import pytest

from app.ai.gemini_client import GeminiClient
from app.utils.exceptions import (
    LLMRateLimitError,
    LLMResponseError,
    LLMServiceError,
)


def test_missing_gemini_api_key_raises_llm_service_error():
    client = GeminiClient(api_key="", model="gemini-2.5-flash")
    with pytest.raises(LLMServiceError, match="GEMINI_API_KEY is not configured"):
        client.generate_response("Hello")


def test_generate_response_returns_trimmed_text():
    client = GeminiClient(api_key="test_key", model="gemini-2.5-flash")
    mock_sdk = MagicMock()
    mock_sdk.models.generate_content.return_value = SimpleNamespace(text="  SELECT 1;  ")
    client._client = mock_sdk

    result = client.generate_response("Test prompt", temperature=0.0, max_tokens=50)
    assert result == "SELECT 1;"


def test_generate_structured_json_parses_valid_json():
    client = GeminiClient(api_key="test_key", model="gemini-2.5-flash")
    mock_sdk = MagicMock()
    mock_sdk.models.generate_content.return_value = SimpleNamespace(
        text='{"sql": "SELECT * FROM customers LIMIT 5;", "summary": "Top 5"}'
    )
    client._client = mock_sdk

    result = client.generate_structured_json(
        user_prompt="Top 5 customers",
        system_prompt="Return JSON.",
    )
    assert result["sql"] == "SELECT * FROM customers LIMIT 5;"
    assert result["summary"] == "Top 5"


def test_generate_structured_json_rejects_malformed_json():
    client = GeminiClient(api_key="test_key", model="gemini-2.5-flash")
    mock_sdk = MagicMock()
    mock_sdk.models.generate_content.return_value = SimpleNamespace(text="not json {")
    client._client = mock_sdk

    with pytest.raises(LLMResponseError, match="invalid JSON"):
        client.generate_structured_json("Test", "Return JSON.")


def test_empty_response_raises_llm_response_error():
    client = GeminiClient(api_key="test_key", model="gemini-2.5-flash")
    mock_sdk = MagicMock()
    mock_sdk.models.generate_content.return_value = SimpleNamespace(text="   ")
    client._client = mock_sdk

    with pytest.raises(LLMResponseError, match="empty response"):
        client.generate_response("Test")


def test_rate_limit_error_maps_to_llm_rate_limit_error():
    client = GeminiClient(api_key="test_key", model="gemini-2.5-flash")
    mock_sdk = MagicMock()
    mock_sdk.models.generate_content.side_effect = errors.APIError(
        429, {"error": {"message": "Quota exceeded"}}
    )
    client._client = mock_sdk

    with pytest.raises(LLMRateLimitError, match="Gemini rate limit"):
        client.generate_response("Test")
