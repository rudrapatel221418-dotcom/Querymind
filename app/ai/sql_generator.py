"""
Natural-language-to-SQL generation service for QueryMind (Phase 7).

Purpose:
    Connects Phase 5 (`schema_manager`) and Phase 6 (`gemini_client`) to turn a
    plain-English business question into a structured, MySQL-compatible SQL
    payload ready for Phase 8/validation (does NOT execute SQL).
"""

import re
from typing import Any, Dict, List, Optional

from app.ai.gemini_client import GeminiClient, gemini_client
from app.ai.prompts import (
    SQL_GENERATION_SYSTEM_PROMPT,
    build_sql_generation_prompt,
)
from app.config import settings
from app.database.schema_extractor import SchemaManager, schema_manager
from app.utils.exceptions import LLMResponseError


class SQLGenerator:
    """Generates MySQL SELECT queries from natural language using schema context."""

    def __init__(
        self,
        llm_client: Any = gemini_client,
        schema_mgr: SchemaManager = schema_manager,
    ) -> None:
        self.llm_client = llm_client
        self.schema_mgr = schema_mgr

    def generate_sql(
        self,
        question: str,
        allowed_tables: Optional[List[str]] = None,
        chat_history: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        """
        Generate a MySQL SELECT query for a natural-language question.

        Steps:
            1. Validate input question is non-empty.
            2. Retrieve relevant tables and relationships from SchemaManager.
            3. Build a schema-aware prompt.
            4. Request structured JSON from Groq.
            5. Extract and clean the SQL string safely.
        """
        clean_question = (question or "").strip()
        if not clean_question:
            raise ValueError("Question cannot be empty.")

        # 1. Retrieve relevant tables and readable schema + relationships
        relevant_tables = self.schema_mgr.get_relevant_tables(
            question=clean_question,
            allowed_tables=allowed_tables,
        )
        schema_context = self.schema_mgr.format_schema_description(
            table_names=relevant_tables
        )

        # 2. Construct prompts
        system_prompt = SQL_GENERATION_SYSTEM_PROMPT.format(
            max_rows=settings.MAX_QUERY_ROWS
        )
        user_prompt = build_sql_generation_prompt(
            question=clean_question,
            schema_context=schema_context,
        )

        # 3. Call Groq for structured JSON output
        raw_result = self.llm_client.generate_structured_json(
            user_prompt=user_prompt,
            system_prompt=system_prompt,
            temperature=0.0,
            max_tokens=1024,
            chat_history=chat_history,
        )

        # 4. Handle ambiguous questions requesting clarification
        if raw_result.get("needs_clarification"):
            clarification = str(
                raw_result.get("clarification_question")
                or "Could you please clarify which metric or table you want to query?"
            ).strip()
            return {
                "question": clean_question,
                "needs_clarification": True,
                "clarification_question": clarification,
                "sql": "",
                "tables_used": [],
                "relevant_schema_tables": relevant_tables,
                "reasoning": clarification,
            }

        # 5. Safely extract SQL from the structured response
        sql = self._extract_sql(raw_result)
        tables_used = raw_result.get("tables_used") or []
        if not isinstance(tables_used, list):
            tables_used = []

        reasoning = str(raw_result.get("reasoning") or "").strip()

        return {
            "question": clean_question,
            "needs_clarification": False,
            "clarification_question": "",
            "sql": sql,
            "tables_used": tables_used,
            "relevant_schema_tables": relevant_tables,
            "reasoning": reasoning,
        }

    @staticmethod
    def _extract_sql(response_data: Dict[str, Any]) -> str:
        """Safely extract and normalize the SQL string from Groq's JSON dict."""
        raw_sql = response_data.get("sql")
        if not isinstance(raw_sql, str) or not raw_sql.strip():
            raise LLMResponseError(
                "Groq response did not contain a valid 'sql' string."
            )

        cleaned = raw_sql.strip()
        # Remove optional markdown code fences like ```sql ... ```
        cleaned = re.sub(r"^```(?:sql)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        return cleaned.strip()


# Shared default instance
sql_generator = SQLGenerator()
