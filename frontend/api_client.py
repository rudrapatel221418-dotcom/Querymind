"""
HTTP API client for Streamlit -> FastAPI communication (Phase 13).

Purpose:
    Keeps all HTTP calls, Bearer token headers, and error parsing in one place
    so Streamlit pages never talk directly to MySQL or Groq.
"""

from typing import Any, Dict, List, Optional

import httpx


class APIClientError(Exception):
    """Raised when a FastAPI request fails or returns an HTTP error."""


class QueryMindAPIClient:
    """Thin HTTPX client for QueryMind's FastAPI backend."""

    def __init__(self, base_url: str = "http://127.0.0.1:8000", timeout: float = 45.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _request(
        self,
        method: str,
        path: str,
        token: Optional[str] = None,
        json_body: Optional[Dict[str, Any]] = None,
    ) -> Any:
        headers: Dict[str, str] = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"

        url = f"{self.base_url}{path}"
        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.request(method, url, headers=headers, json=json_body)
        except httpx.ConnectError as exc:
            raise APIClientError(
                f"Cannot reach FastAPI backend at {self.base_url}. "
                "Make sure `uvicorn app.main:app --reload` is running."
            ) from exc
        except httpx.TimeoutException as exc:
            raise APIClientError("Request to FastAPI timed out. Please try again.") from exc

        if response.status_code >= 400:
            try:
                detail = response.json().get("detail", response.text)
            except Exception:
                detail = response.text
            raise APIClientError(f"HTTP {response.status_code}: {detail}")

        return response.json()

    def health(self) -> Dict[str, Any]:
        return self._request("GET", "/health")

    def login(self, username: str, password: str) -> Dict[str, Any]:
        return self._request(
            "POST",
            "/auth/login",
            json_body={"username": username, "password": password},
        )

    def get_schema(self, token: str) -> Dict[str, Any]:
        return self._request("GET", "/schema", token=token)

    def refresh_schema(self, token: str) -> Dict[str, Any]:
        return self._request("POST", "/schema/refresh", token=token)

    def create_conversation(self, token: str, title: str = "New Chat") -> Dict[str, Any]:
        return self._request(
            "POST",
            "/conversations",
            token=token,
            json_body={"title": title},
        )

    def list_conversations(self, token: str) -> List[Dict[str, Any]]:
        return self._request("GET", "/conversations", token=token)

    def get_conversation(self, token: str, conversation_id: str) -> Dict[str, Any]:
        return self._request("GET", f"/conversations/{conversation_id}", token=token)

    def ask_query(
        self,
        token: str,
        question: str,
        conversation_id: Optional[str] = None,
        include_explanation: bool = True,
    ) -> Dict[str, Any]:
        return self._request(
            "POST",
            "/query",
            token=token,
            json_body={
                "question": question,
                "conversation_id": conversation_id,
                "include_explanation": include_explanation,
            },
        )

    def generate_sql_preview(
        self,
        token: str,
        question: str,
        conversation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        return self._request(
            "POST",
            "/generate",
            token=token,
            json_body={
                "question": question,
                "conversation_id": conversation_id,
            },
        )

    def execute_sql(
        self,
        token: str,
        sql: str,
        question: Optional[str] = None,
        conversation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        return self._request(
            "POST",
            "/execute",
            token=token,
            json_body={
                "sql": sql,
                "question": question,
                "conversation_id": conversation_id,
            },
        )

    def explain_sql(self, token: str, sql: str) -> Dict[str, Any]:
        return self._request(
            "POST",
            "/explain",
            token=token,
            json_body={"mode": "sql", "sql": sql},
        )

    def explain_results(
        self,
        token: str,
        question: str,
        columns: List[str],
        rows: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        return self._request(
            "POST",
            "/explain",
            token=token,
            json_body={
                "mode": "results",
                "question": question,
                "columns": columns,
                "rows": rows,
            },
        )

    def get_history(self, token: str, limit: int = 50) -> List[Dict[str, Any]]:
        return self._request("GET", f"/history?limit={limit}", token=token)

    def get_analytics(self, token: str) -> Dict[str, Any]:
        return self._request("GET", "/analytics", token=token)
