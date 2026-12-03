"""Query, validation, execution, explanation, and history routes (Phase 12)."""

from typing import List

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, status

from app.ai.explainer import query_explainer
from app.ai.sql_generator import sql_generator
from app.api.dependencies import get_current_user
from app.api.schemas import (
    AnalyticsResponse,
    ExecuteRequest,
    ExecuteResponse,
    ExplainRequest,
    ExplainResponse,
    GenerateSQLRequest,
    GenerateSQLResponse,
    HistoryItem,
    QueryRequest,
    QueryResponse,
    ValidateRequest,
    ValidateResponse,
)
from app.database.query_executor import QueryExecutionResult, query_executor
from app.database.schema_extractor import schema_manager
from app.security.auth_handler import UserAccount
from app.security.rbac import permission_checker
from app.security.sql_validator import sql_validator
from app.services.analytics_service import analytics_service
from app.services.history_store import history_store
from app.services.query_service import run_query_pipeline, serialize_rows


router = APIRouter(tags=["Query & Execution"])


@router.post("/generate", response_model=GenerateSQLResponse)
def generate_sql_preview(
    payload: GenerateSQLRequest,
    current_user: UserAccount = Depends(get_current_user),
) -> GenerateSQLResponse:
    """Generate and validate SQL without executing it (for user preview/approval)."""
    full_schema = schema_manager.get_schema()
    allowed_tables = permission_checker.get_allowed_tables(
        current_user.role,
        list(full_schema.get("tables", {}).keys()),
    )
    chat_history = history_store.get_recent_chat_history(
        conversation_id=payload.conversation_id,
        username=current_user.username,
    )
    gen = sql_generator.generate_sql(
        question=payload.question,
        allowed_tables=allowed_tables,
        chat_history=chat_history or None,
    )
    validation = sql_validator.validate(
        sql=gen["sql"],
        role_name=current_user.role,
        schema=full_schema,
    )
    return GenerateSQLResponse(
        question=payload.question,
        generated_sql=gen["sql"],
        validated_sql=validation.validated_sql,
        is_valid=validation.is_valid,
        rejection_reason=validation.rejection_reason,
        referenced_tables=validation.referenced_tables,
        reasoning=gen.get("reasoning", ""),
    )


@router.post("/query", response_model=QueryResponse)
def ask_query(
    payload: QueryRequest,
    current_user: UserAccount = Depends(get_current_user),
) -> QueryResponse:
    """Run the full QueryMind NL-to-SQL, validation, self-correction, execution, and explanation flow."""
    result = run_query_pipeline(
        question=payload.question,
        user=current_user,
        conversation_id=payload.conversation_id,
        include_explanation=payload.include_explanation,
    )
    return QueryResponse(**result)


@router.post("/validate", response_model=ValidateResponse)
def validate_sql(
    payload: ValidateRequest,
    current_user: UserAccount = Depends(get_current_user),
) -> ValidateResponse:
    """Validate a SQL query with SQLGlot and RBAC without executing it."""
    validation = sql_validator.validate(
        sql=payload.sql,
        role_name=current_user.role,
    )
    return ValidateResponse(
        is_valid=validation.is_valid,
        validated_sql=validation.validated_sql,
        rejection_reason=validation.rejection_reason,
        referenced_tables=validation.referenced_tables,
        limit_applied=validation.limit_applied,
    )


@router.post("/execute", response_model=ExecuteResponse)
def execute_sql(
    payload: ExecuteRequest,
    current_user: UserAccount = Depends(get_current_user),
) -> ExecuteResponse:
    """Validate and safely execute an approved SQL query on the read-only DB."""
    validation = sql_validator.validate(
        sql=payload.sql,
        role_name=current_user.role,
    )
    if not validation.is_valid:
        reason = validation.rejection_reason or "SQL validation failed."
        code = (
            status.HTTP_403_FORBIDDEN
            if "Access denied" in reason
            else status.HTTP_400_BAD_REQUEST
        )
        raise HTTPException(status_code=code, detail=reason)

    exec_result = query_executor.execute(validation)

    if payload.question or payload.conversation_id:
        history_store.log_query(
            username=current_user.username,
            role=current_user.role,
            question=payload.question or "Manual/Approved SQL",
            sql=validation.validated_sql,
            success=exec_result.success,
            row_count=exec_result.row_count,
            retry_count=0,
            execution_time_ms=exec_result.execution_time_ms,
            error_message=exec_result.error_message,
            conversation_id=payload.conversation_id,
            referenced_tables=validation.referenced_tables,
        )
        if payload.conversation_id and payload.question:
            history_store.add_message(
                conversation_id=payload.conversation_id,
                username=current_user.username,
                role="user",
                content=payload.question,
            )
            history_store.add_message(
                conversation_id=payload.conversation_id,
                username=current_user.username,
                role="assistant",
                content=(
                    f"Returned {exec_result.row_count} row(s)."
                    if exec_result.success
                    else (exec_result.error_message or "Execution failed.")
                ),
                sql=validation.validated_sql,
            )

    return ExecuteResponse(
        success=exec_result.success,
        validated_sql=validation.validated_sql,
        columns=exec_result.columns,
        rows=serialize_rows(exec_result.rows),
        row_count=exec_result.row_count,
        execution_time_ms=exec_result.execution_time_ms,
        error_message=exec_result.error_message,
    )


@router.post("/explain", response_model=ExplainResponse)
def explain(
    payload: ExplainRequest,
    current_user: UserAccount = Depends(get_current_user),
) -> ExplainResponse:
    """Explain either a validated SQL query or query results in plain English."""
    if payload.mode == "sql":
        if not payload.sql or not payload.sql.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="'sql' is required when mode is 'sql'.",
            )
        validation = sql_validator.validate(sql=payload.sql, role_name=current_user.role)
        if not validation.is_valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=validation.rejection_reason or "Invalid SQL.",
            )
        explanation = query_explainer.explain_sql(validation.validated_sql or payload.sql)
        return ExplainResponse(mode="sql", explanation=explanation)

    # mode == "results"
    rows = payload.rows or []
    columns = payload.columns or (list(rows[0].keys()) if rows else [])
    df = pd.DataFrame(rows, columns=columns)
    exec_result = QueryExecutionResult(
        success=True,
        columns=columns,
        rows=rows,
        dataframe=df,
        row_count=len(rows),
    )
    explanation = query_explainer.explain_results(
        question=payload.question or "Query results",
        exec_result=exec_result,
    )
    return ExplainResponse(mode="results", explanation=explanation)


@router.get("/history", response_model=List[HistoryItem])
def get_query_history(
    limit: int = 50,
    current_user: UserAccount = Depends(get_current_user),
) -> List[HistoryItem]:
    """Retrieve the authenticated user's query execution history."""
    logs = history_store.get_user_history(
        username=current_user.username,
        limit=max(1, min(limit, 200)),
        is_admin=(current_user.role == "admin"),
    )
    return [HistoryItem(**item) for item in logs]


@router.get("/analytics", response_model=AnalyticsResponse, tags=["Analytics"])
def get_analytics(
    current_user: UserAccount = Depends(get_current_user),
) -> AnalyticsResponse:
    """Return query usage and performance analytics (admin sees all, others see own)."""
    scope_user = None if current_user.role == "admin" else current_user.username
    summary = analytics_service.get_summary(username=scope_user)
    return AnalyticsResponse(**summary)
