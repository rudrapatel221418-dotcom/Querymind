"""
Reusable Google Gemini API client for QueryMind.

Purpose:
    Wraps the official `google-genai` Python SDK with the same clean interface
    as `GroqClient` (`generate_response` and `generate_structured_json`), so
    the rest of QueryMind switches to Gemini seamlessly.
"""

import json
from typing import Any, Dict, List, Optional

from google import genai
from google.genai import errors, types

from app.config import settings
from app.utils.exceptions import (
    LLMRateLimitError,
    LLMResponseError,
    LLMServiceError,
)


class GeminiClient:
    """Reusable wrapper around the official Google GenAI (`google-genai`) SDK."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        self._api_key = api_key if api_key is not None else settings.GEMINI_API_KEY
        self.model = model or settings.GEMINI_MODEL
        self.timeout_seconds = timeout_seconds
        self._client: Optional[genai.Client] = None

    def _get_client(self) -> genai.Client:
        """Lazily initialize and return the Google GenAI client."""
        if not self._api_key or self._api_key == "your_gemini_api_key_here":
            raise LLMServiceError(
                "GEMINI_API_KEY is not configured. Please set it in your .env file."
            )
        if self._client is None:
            self._client = genai.Client(
                api_key=self._api_key,
                http_options={"timeout": int(self.timeout_seconds * 1000)},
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
        """Send a prompt to Gemini and return the assistant's plain-text response."""
        contents = self._build_contents(user_prompt, chat_history)
        return self._call_gemini(
            contents=contents,
            system_prompt=system_prompt,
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
        """Request a JSON object from Gemini, parse it, and return a Python dict."""
        contents = self._build_contents(user_prompt, chat_history)
        raw_text = self._call_gemini(
            contents=contents,
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=True,
        )

        cleaned = self._strip_markdown_fences(raw_text)
        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise LLMResponseError(
                f"Gemini returned invalid JSON: {exc.msg}"
            ) from exc

        if not isinstance(parsed, dict):
            raise LLMResponseError("Expected a JSON object from Gemini, got another type.")
        return parsed

    def _call_gemini(
        self,
        contents: List[types.Content],
        system_prompt: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
    ) -> str:
        """Execute the Gemini generate_content call with full error handling."""
        client = self._get_client()
        config_kwargs: Dict[str, Any] = {
            "system_instruction": system_prompt,
            "temperature": temperature,
            "max_output_tokens": max_tokens,
        }
        if json_mode:
            config_kwargs["response_mime_type"] = "application/json"

        config = types.GenerateContentConfig(**config_kwargs)

        try:
            response = client.models.generate_content(
                model=self.model,
                contents=contents,
                config=config,
            )
        except errors.APIError as exc:
            code = getattr(exc, "code", None)
            if code == 429:
                raise LLMRateLimitError(
                    "Gemini rate limit reached. Please wait a moment and try again."
                ) from exc
            if code in (401, 403):
                raise LLMServiceError(
                    "Gemini authentication failed. Verify GEMINI_API_KEY in .env."
                ) from exc
            detail = getattr(exc, "message", None) or ""
            raise LLMServiceError(
                f"Gemini API error (status {code or 'unknown'}): {detail}".strip(": ")
            ) from exc
        except Exception as exc:
            raise LLMServiceError(
                f"Network or client error while connecting to Gemini API ({type(exc).__name__})."
            ) from exc

        text = getattr(response, "text", None)
        if not text or not text.strip():
            raise LLMResponseError("Gemini returned an empty response.")

        return text.strip()

    @staticmethod
    def _build_contents(
        user_prompt: str,
        chat_history: Optional[List[Dict[str, str]]] = None,
    ) -> List[types.Content]:
        """Convert OpenAI-style chat history + current prompt into Gemini Contents."""
        contents: List[types.Content] = []
        if chat_history:
            for msg in chat_history:
                role = "model" if msg.get("role") == "assistant" else "user"
                contents.append(
                    types.Content(
                        role=role,
                        parts=[types.Part.from_text(text=msg.get("content", ""))],
                    )
                )
        contents.append(
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=user_prompt)],
            )
        )
        return contents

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


# Shared default Gemini client instance
gemini_client = GeminiClient()
