"""
Self-correcting SQL AI agent for QueryMind (Phase 10).

Purpose:
    Coordinates SchemaManager, SQLGenerator, GroqClient, SQLValidator, and
    QueryExecutor in a deterministic, bounded loop (max 2 correction retries).
    Every corrected query MUST pass SQLValidator before execution.
"""

from dataclasses import dataclass, field
import re
from typing import Any, Dict, List, Optional

from app.ai.gemini_client import gemini_client
from app.ai.prompts import (
    SQL_CORRECTION_SYSTEM_PROMPT,
    build_sql_correction_prompt,
)
from app.ai.sql_generator import SQLGenerator, sql_generator
from app.config import settings
from app.database.query_executor import (
    QueryExecutionResult,
    QueryExecutor,
    query_executor,
)
from app.database.schema_extractor import SchemaManager, schema_manager
from app.security.rbac import permission_checker
from app.security.sql_validator import SQLValidationResult, SQLValidator, sql_validator
from app.utils.exceptions import LLMServiceError


# Non-recoverable validation prefixes that indicate security/permission blocks
NON_RECOVERABLE_VALIDATION_MARKERS = (
    "Access denied",
    "Prohibited SQL",
    "Multiple SQL statements",
    "Dangerous SQL function",
    "system schema",
)


@dataclass
class AttemptRecord:
    """Tracks a single generation/validation/execution attempt."""

    attempt_number: int
    is_correction: bool
    raw_sql: str
    validated_sql: Optional[str] = None
    validation_passed: bool = False
    execution_succeeded: bool = False
    error_message: Optional[str] = None
    error_stage: Optional[str] = None  # "validation" | "execution" | "llm"


@dataclass
class AgentResult:
    """Structured final result returned by SelfCorrectingSQLAgent.run()."""

    success: bool
    question: str
    final_sql: Optional[str] = None
    reasoning: str = ""
    execution_result: Optional[QueryExecutionResult] = None
    referenced_tables: List[str] = field(default_factory=list)
    retry_count: int = 0
    attempt_history: List[AttemptRecord] = field(default_factory=list)
    error_message: Optional[str] = None
    needs_clarification: bool = False


class SelfCorrectingSQLAgent:
    """Orchestrates NL-to-SQL generation, validation, execution, and bounded retries."""

    def __init__(
        self,
        generator: SQLGenerator = sql_generator,
        validator: SQLValidator = sql_validator,
        executor: QueryExecutor = query_executor,
        schema_mgr: SchemaManager = schema_manager,
        llm_client: Any = gemini_client,
        max_retries: int = settings.MAX_CORRECTION_RETRIES,
    ) -> None:
        self.generator = generator
        self.validator = validator
        self.executor = executor
        self.schema_mgr = schema_mgr
        self.llm_client = llm_client
        self.max_retries = max_retries

    def run(
        self,
        question: str,
        role_name: str = "admin",
        chat_history: Optional[List[Dict[str, str]]] = None,
        initial_sql_override: Optional[str] = None,
    ) -> AgentResult:
        """
        Execute the full NL -> SQL -> Validate -> Execute (+ max 2 retries) workflow.

        Args:
            question: Natural-language question from the user.
            role_name: User's RBAC role (controls allowed tables/columns).
            chat_history: Optional recent conversation messages for follow-ups.
            initial_sql_override: Optional SQL string for testing/demonstrating
                recovery from a known broken initial query.
        """
        clean_question = (question or "").strip()
        if not clean_question:
            return AgentResult(
                success=False,
                question="",
                error_message="Question cannot be empty.",
            )

        # Block destructive/delete requests from non-admin users immediately
        if role_name != "admin" and re.search(
            r"\b(delete|drop|truncate|remove|erase|wipe|destroy)\b",
            clean_question,
            flags=re.IGNORECASE,
        ):
            return AgentResult(
                success=False,
                question=clean_question,
                error_message=(
                    "Access denied: you do not have permission or authority "
                    f"to delete or modify database records (role: '{role_name}')."
                ),
            )

        # 1. Determine allowed tables for this role and retrieve relevant schema
        full_schema = self.schema_mgr.get_schema()
        all_table_names = list(full_schema.get("tables", {}).keys())
        allowed_tables = permission_checker.get_allowed_tables(role_name, all_table_names)

        relevant_tables = self.schema_mgr.get_relevant_tables(
            question=clean_question,
            allowed_tables=allowed_tables,
            schema=full_schema,
        )
        schema_context = self.schema_mgr.format_schema_description(
            table_names=relevant_tables,
            schema=full_schema,
        )

        attempt_history: List[AttemptRecord] = []

        # 2. Generate initial SQL (or use override for controlled testing)
        try:
            if initial_sql_override is not None:
                current_sql = initial_sql_override.strip()
                reasoning = "Initial SQL provided for verification."
            else:
                gen_result = self.generator.generate_sql(
                    question=clean_question,
                    allowed_tables=allowed_tables,
                    chat_history=chat_history,
                )
                if gen_result.get("needs_clarification"):
                    return AgentResult(
                        success=False,
                        question=clean_question,
                        reasoning=gen_result.get("clarification_question", ""),
                        error_message=gen_result.get("clarification_question", ""),
                        needs_clarification=True,
                    )
                current_sql = gen_result["sql"]
                reasoning = gen_result.get("reasoning", "")
        except LLMServiceError as exc:
            return AgentResult(
                success=False,
                question=clean_question,
                error_message=str(exc),
            )

        # 3. Controlled loop: 1 initial attempt + up to `self.max_retries` corrections
        max_attempts = 1 + self.max_retries
        for attempt_num in range(1, max_attempts + 1):
            is_correction = attempt_num > 1
            record = AttemptRecord(
                attempt_number=attempt_num,
                is_correction=is_correction,
                raw_sql=current_sql,
            )

            # 3a. Mandatory SQLGlot + RBAC Validation
            validation: SQLValidationResult = self.validator.validate(
                sql=current_sql,
                role_name=role_name,
                schema=full_schema,
            )

            if not validation.is_valid:
                record.validation_passed = False
                record.error_stage = "validation"
                record.error_message = validation.rejection_reason
                attempt_history.append(record)

                if not self._is_recoverable_validation_error(validation.rejection_reason):
                    return AgentResult(
                        success=False,
                        question=clean_question,
                        final_sql=current_sql,
                        reasoning=reasoning,
                        retry_count=attempt_num - 1,
                        attempt_history=attempt_history,
                        error_message=validation.rejection_reason,
                    )

                if attempt_num == max_attempts:
                    return AgentResult(
                        success=False,
                        question=clean_question,
                        final_sql=current_sql,
                        reasoning=reasoning,
                        retry_count=attempt_num - 1,
                        attempt_history=attempt_history,
                        error_message=(
                            f"Query validation failed after {self.max_retries} "
                            f"correction attempt(s): {validation.rejection_reason}"
                        ),
                    )

                # Ask Groq to fix the recoverable validation error
                current_sql, err = self._request_correction(
                    clean_question, schema_context, current_sql, validation.rejection_reason or ""
                )
                if err:
                    return AgentResult(
                        success=False,
                        question=clean_question,
                        final_sql=record.raw_sql,
                        reasoning=reasoning,
                        retry_count=attempt_num - 1,
                        attempt_history=attempt_history,
                        error_message=err,
                    )
                continue

            # Validation passed
            record.validation_passed = True
            record.validated_sql = validation.validated_sql

            # 3b. Execute validated SQL on read-only MySQL connection
            exec_result: QueryExecutionResult = self.executor.execute(validation)
            if exec_result.success:
                record.execution_succeeded = True
                attempt_history.append(record)
                return AgentResult(
                    success=True,
                    question=clean_question,
                    final_sql=validation.validated_sql,
                    reasoning=reasoning,
                    execution_result=exec_result,
                    referenced_tables=validation.referenced_tables,
                    retry_count=attempt_num - 1,
                    attempt_history=attempt_history,
                )

            # Execution failed
            record.execution_succeeded = False
            record.error_stage = "execution"
            record.error_message = exec_result.error_message
            attempt_history.append(record)

            if not self._is_recoverable_execution_error(exec_result):
                return AgentResult(
                    success=False,
                    question=clean_question,
                    final_sql=validation.validated_sql,
                    reasoning=reasoning,
                    execution_result=exec_result,
                    retry_count=attempt_num - 1,
                    attempt_history=attempt_history,
                    error_message=exec_result.error_message,
                )

            if attempt_num == max_attempts:
                return AgentResult(
                    success=False,
                    question=clean_question,
                    final_sql=validation.validated_sql,
                    reasoning=reasoning,
                    execution_result=exec_result,
                    retry_count=attempt_num - 1,
                    attempt_history=attempt_history,
                    error_message=(
                        f"Query failed after {self.max_retries} correction "
                        f"attempt(s): {exec_result.error_message}"
                    ),
                )

            # Ask Groq to fix the recoverable SQL execution error
            current_sql, err = self._request_correction(
                clean_question, schema_context, validation.validated_sql or current_sql, exec_result.error_message or ""
            )
            if err:
                return AgentResult(
                    success=False,
                    question=clean_question,
                    final_sql=validation.validated_sql,
                    reasoning=reasoning,
                    execution_result=exec_result,
                    retry_count=attempt_num - 1,
                    attempt_history=attempt_history,
                    error_message=err,
                )

        return AgentResult(
            success=False,
            question=clean_question,
            retry_count=self.max_retries,
            attempt_history=attempt_history,
            error_message="Maximum correction attempts reached.",
        )

    def _request_correction(
        self,
        question: str,
        schema_context: str,
        failed_sql: str,
        error_message: str,
    ) -> tuple[str, Optional[str]]:
        """Send failed SQL + sanitized error + schema to Groq for correction."""
        system_prompt = SQL_CORRECTION_SYSTEM_PROMPT.format(
            max_rows=settings.MAX_QUERY_ROWS
        )
        user_prompt = build_sql_correction_prompt(
            question=question,
            schema_context=schema_context,
            failed_sql=failed_sql,
            error_message=error_message,
        )
        try:
            response = self.llm_client.generate_structured_json(
                user_prompt=user_prompt,
                system_prompt=system_prompt,
                temperature=0.0,
                max_tokens=1024,
            )
            corrected_sql = SQLGenerator._extract_sql(response)
            return corrected_sql, None
        except LLMServiceError as exc:
            return "", str(exc)

    @staticmethod
    def _is_recoverable_validation_error(reason: Optional[str]) -> bool:
        """Security/permission blocks are NOT recoverable; syntax/column typos are."""
        if not reason:
            return False
        return not any(marker in reason for marker in NON_RECOVERABLE_VALIDATION_MARKERS)

    @staticmethod
    def _is_recoverable_execution_error(exec_result: QueryExecutionResult) -> bool:
        """Only SQL execution errors are recoverable; timeouts & DB disconnects are not."""
        return exec_result.error_type == "sql_error"


# Shared default agent instance
self_correcting_agent = SelfCorrectingSQLAgent()
