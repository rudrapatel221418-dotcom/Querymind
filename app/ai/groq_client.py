"""
Reusable Groq API client for QueryMind (Phase 6).

Purpose:
    Wraps the official Groq Python SDK to provide:
    - Centralized API key and model configuration from `.env` (`settings`).
    - Plain-text chat completion (`generate_response`).
    - Structured JSON chat completion (`generate_structured_json`).
    - Clean handling of rate limits, timeouts, network errors, and empty/bad JSON.
"""

import json
from typing import Any, Dict, List, Optional

from groq import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AuthenticationError,
    Groq,
    RateLimitError,
)

from app.config import settings
from app.utils.exceptions import (
    LLMRateLimitError,
    LLMResponseError,
    LLMServiceError,
)


class GroqClient:
    """Reusable wrapper around the official Groq Python SDK."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        self._api_key = api_key if api_key is not None else settings.GROQ_API_KEY
        self.model = model or settings.GROQ_MODEL
        self.timeout_seconds = timeout_seconds
        self._client: Optional[Groq] = None

    def _get_client(self) -> Groq:
        """Lazily initialize and return the Groq SDK client."""
        if not self._api_key or self._api_key == "your_groq_api_key_here":
            raise LLMServiceError(
                "GROQ_API_KEY is not configured. Please set it in your .env file."
            )
        if self._client is None:
            self._client = Groq(
                api_key=self._api_key,
                timeout=self.timeout_seconds,
                max_retries=1,
            )
        return self._client

    def generate_response(
        self,
        user_prompt: str,
        system_prompt: str = "You are a helpful AI assistant.",
        temperature: float = 0.1,
        max_tokens: int = 1024,
        chat_history: Optional[List[Dict[str, str]]] = None,
    ) -> str:
        """
        Send a prompt to Groq and return the assistant's text response.

        Args:
            user_prompt: The current user message.
            system_prompt: Instructions guiding the model's behavior.
            temperature: Randomness control (0.0 = deterministic, 1.0 = creative).
            max_tokens: Maximum number of tokens the model may generate.
            chat_history: Optional list of prior {"role": ..., "content": ...} dicts.
        """
        messages = self._build_messages(system_prompt, user_prompt, chat_history)
        return self._call_groq(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=False,
        )

    def generate_structured_json(
        self,
        user_prompt: str,
        system_prompt: str,
        temperature: float = 0.0,
        max_tokens: int = 1024,
        chat_history: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        """
        Request a JSON object from Groq, parse it, and return a Python dict.

        Note:
            Groq's JSON mode requires the word "JSON" to appear in the prompt.
        """
        if "json" not in system_prompt.lower() and "json" not in user_prompt.lower():
            system_prompt = f"{system_prompt}\nRespond strictly in valid JSON."

        messages = self._build_messages(system_prompt, user_prompt, chat_history)
        raw_text = self._call_groq(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=True,
        )

        cleaned = self._strip_markdown_fences(raw_text)
        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise LLMResponseError(
                f"Groq returned invalid JSON: {exc.msg}"
            ) from exc

        if not isinstance(parsed, dict):
            raise LLMResponseError("Expected a JSON object from Groq, got another type.")
        return parsed

    def _call_groq(
        self,
        messages: List[Dict[str, str]],
        temperature: float,
        max_tokens: int,
        json_mode: bool,
    ) -> str:
        """Execute the Groq chat completion request with full error handling."""
        client = self._get_client()
        kwargs: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        try:
            response = client.chat.completions.create(**kwargs)
        except AuthenticationError as exc:
            raise LLMServiceError(
                "Groq authentication failed. Verify GROQ_API_KEY in .env."
            ) from exc
        except RateLimitError as exc:
            raise LLMRateLimitError(
                "Groq rate limit reached. Please wait a moment and try again."
            ) from exc
        except APITimeoutError as exc:
            raise LLMServiceError(
                f"Groq request timed out after {self.timeout_seconds}s."
            ) from exc
        except APIConnectionError as exc:
            raise LLMServiceError(
                "Network error while connecting to Groq API. Check your internet connection."
            ) from exc
        except APIError as exc:
            raise LLMServiceError(
                f"Groq API error (status {getattr(exc, 'status_code', 'unknown')})."
            ) from exc

        # Validate that choices and content are present and non-empty
        if not response or not getattr(response, "choices", None):
            raise LLMResponseError("Groq returned an empty choices list.")

        content = response.choices[0].message.content
        if not content or not content.strip():
            raise LLMResponseError("Groq returned an empty message body.")

        return content.strip()

    @staticmethod
    def _build_messages(
        system_prompt: str,
        user_prompt: str,
        chat_history: Optional[List[Dict[str, str]]] = None,
    ) -> List[Dict[str, str]]:
        """Assemble the OpenAI-style messages list expected by Groq."""
        messages: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]
        if chat_history:
            messages.extend(chat_history)
        messages.append({"role": "user", "content": user_prompt})
        return messages

    @staticmethod
    def _strip_markdown_fences(text: str) -> str:
        """Remove optional ```json ... ``` wrappers if present."""
        stripped = text.strip()
        if stripped.startswith("```"):
            lines = stripped.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            return "\n".join(lines).strip()
        return stripped


# Shared default instance used across the application
groq_client = GroqClient()
