"""
Safe SQL execution engine for QueryMind (Phase 9).

Purpose:
    Executes ONLY SQL queries that have passed `SQLValidator` (`SQLValidationResult`),
    using the dedicated read-only MySQL engine (`biz_engine`), enforcing row
    limits, statement timeouts, and structured Pandas DataFrame output.
"""

from dataclasses import dataclass, field
import time
from typing import Any, Dict, List, Optional

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError, ProgrammingError, SQLAlchemyError

from app.config import settings
from app.database.db_connection import biz_engine
from app.security.sql_validator import SQLValidationResult


@dataclass
class QueryExecutionResult:
    """Structured result returned by QueryExecutor.execute()."""

    success: bool
    columns: List[str] = field(default_factory=list)
    rows: List[Dict[str, Any]] = field(default_factory=list)
    dataframe: Optional[pd.DataFrame] = None
    row_count: int = 0
    execution_time_ms: float = 0.0
    error_message: Optional[str] = None
    error_type: Optional[str] = None  # e.g. "validation_error", "timeout", "connection_error", "sql_error"


class QueryExecutor:
    """Executes validated read-only SQL queries against the business database."""

    def __init__(
        self,
        engine: Engine = biz_engine,
        max_rows: int = settings.MAX_QUERY_ROWS,
        timeout_seconds: int = settings.QUERY_TIMEOUT_SECONDS,
    ) -> None:
        self.engine = engine
        self.max_rows = max_rows
        self.timeout_seconds = timeout_seconds

    def execute(self, validation_result: SQLValidationResult) -> QueryExecutionResult:
        """
        Execute a validated SQL query safely.

        Security:
            Refuses to execute anything unless `validation_result` is a valid
            `SQLValidationResult` with `is_valid=True`.
        """
        if (
            not isinstance(validation_result, SQLValidationResult)
            or not validation_result.is_valid
            or not validation_result.validated_sql
        ):
            reason = (
                validation_result.rejection_reason
                if isinstance(validation_result, SQLValidationResult) and validation_result.rejection_reason
                else "Unvalidated or invalid SQL cannot be executed."
            )
            return QueryExecutionResult(
                success=False,
                error_message=reason,
                error_type="validation_error",
            )

        sql = validation_result.validated_sql
        start_time = time.perf_counter()

        try:
            with self.engine.connect() as connection:
                # Apply MySQL-level statement timeout (milliseconds) when running on MySQL
                if connection.dialect.name == "mysql":
                    timeout_ms = max(1, int(self.timeout_seconds * 1000))
                    connection.execute(
                        text("SET SESSION max_execution_time = :timeout_ms"),
                        {"timeout_ms": timeout_ms},
                    )

                result = connection.execute(text(sql))
                columns = list(result.keys())

                # Bound memory usage by fetching at most `max_rows`
                fetched_rows = result.fetchmany(self.max_rows)
                rows_as_dicts = [dict(zip(columns, row)) for row in fetched_rows]
                df = pd.DataFrame(rows_as_dicts, columns=columns)

                elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
                return QueryExecutionResult(
                    success=True,
                    columns=columns,
                    rows=rows_as_dicts,
                    dataframe=df,
                    row_count=len(rows_as_dicts),
                    execution_time_ms=elapsed_ms,
                )

        except OperationalError as exc:
            elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
            detail = self._safe_error_detail(exc)
            lower_detail = detail.lower()

            if (
                "max_execution_time" in lower_detail
                or "maximum statement execution time" in lower_detail
                or "execution time exceeded" in lower_detail
                or "timeout" in lower_detail
                or "timed out" in lower_detail
            ):
                err_type = "timeout"
                msg = f"Query exceeded the {self.timeout_seconds}s execution time limit."
            elif "can't connect" in lower_detail or "lost connection" in lower_detail or "access denied" in lower_detail:
                err_type = "connection_error"
                msg = f"Database connection failure: {detail}"
            else:
                err_type = "sql_error"
                msg = f"Database operational error: {detail}"

            return QueryExecutionResult(
                success=False,
                execution_time_ms=elapsed_ms,
                error_message=msg,
                error_type=err_type,
            )

        except ProgrammingError as exc:
            elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
            detail = self._safe_error_detail(exc)
            return QueryExecutionResult(
                success=False,
                execution_time_ms=elapsed_ms,
                error_message=f"SQL execution error: {detail}",
                error_type="sql_error",
            )

        except SQLAlchemyError as exc:
            elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
            detail = self._safe_error_detail(exc)
            return QueryExecutionResult(
                success=False,
                execution_time_ms=elapsed_ms,
                error_message=f"Database error: {detail}",
                error_type="sql_error",
            )

    @staticmethod
    def _safe_error_detail(exc: SQLAlchemyError) -> str:
        """Extract driver error text without exposing connection strings or credentials."""
        if getattr(exc, "orig", None) is not None:
            return str(exc.orig)
        return type(exc).__name__


# Shared default executor instance
query_executor = QueryExecutor()
