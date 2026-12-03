"""
End-to-end query orchestration service for QueryMind (Phase 12).

Purpose:
    Coordinates the full `POST /query` workflow:
    1. Loads conversation context (if `conversation_id` provided).
    2. Runs `self_correcting_agent.run()`.
    3. Optionally generates SQL & result explanations via `query_explainer`.
    4. Converts rows into JSON-safe dictionaries and logs history.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from app.ai.explainer import query_explainer
from app.ai.self_corrector import AgentResult, self_correcting_agent
from app.security.auth_handler import UserAccount
from app.services.history_store import history_store


def _build_assistant_summary(
    result_explanation: Optional[Dict[str, Any]],
    error_message: Optional[str],
    row_count: int,
) -> str:
    """Create a short, readable summary string for conversation history."""
    if result_explanation and result_explanation.get("ai_interpretation"):
        return result_explanation["ai_interpretation"].get(
            "business_summary",
            "Query executed.",
        )
    if error_message:
        return error_message
    return f"Returned {row_count} row(s)."


def serialize_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Convert Decimal and date/datetime objects to JSON-serializable values."""
    clean_rows: List[Dict[str, Any]] = []
    for row in rows:
        clean_row: Dict[str, Any] = {}
        for key, value in row.items():
            if isinstance(value, Decimal):
                clean_row[key] = float(value)
            elif isinstance(value, (date, datetime)):
                clean_row[key] = value.isoformat()
            else:
                clean_row[key] = value
        clean_rows.append(clean_row)
    return clean_rows


def run_query_pipeline(
    question: str,
    user: UserAccount,
    conversation_id: Optional[str] = None,
    include_explanation: bool = True,
) -> Dict[str, Any]:
    """Execute the complete NL-to-SQL, validation, execution, and explanation flow."""
    chat_history = history_store.get_recent_chat_history(
        conversation_id=conversation_id,
        username=user.username,
    )

    agent_result: AgentResult = self_correcting_agent.run(
        question=question,
        role_name=user.role,
        chat_history=chat_history or None,
    )

    exec_res = agent_result.execution_result
    columns = exec_res.columns if exec_res else []
    rows = serialize_rows(exec_res.rows) if (exec_res and exec_res.rows) else []
    row_count = exec_res.row_count if exec_res else 0
    exec_ms = exec_res.execution_time_ms if exec_res else 0.0

    sql_explanation: Optional[Dict[str, Any]] = None
    result_explanation: Optional[Dict[str, Any]] = None

    if agent_result.success and agent_result.final_sql and include_explanation:
        sql_explanation = query_explainer.explain_sql(agent_result.final_sql)
        if exec_res is not None:
            result_explanation = query_explainer.explain_results(question, exec_res)

    # Save to query audit history
    history_store.log_query(
        username=user.username,
        role=user.role,
        question=question,
        sql=agent_result.final_sql,
        success=agent_result.success,
        row_count=row_count,
        retry_count=agent_result.retry_count,
        execution_time_ms=exec_ms,
        error_message=agent_result.error_message,
        conversation_id=conversation_id,
        referenced_tables=agent_result.referenced_tables,
    )

    # Save conversation turns if conversation_id is valid
    if conversation_id:
        history_store.add_message(
            conversation_id=conversation_id,
            username=user.username,
            role="user",
            content=question,
        )
        assistant_summary = _build_assistant_summary(
            result_explanation=result_explanation,
            error_message=agent_result.error_message,
            row_count=row_count,
        )
        history_store.add_message(
            conversation_id=conversation_id,
            username=user.username,
            role="assistant",
            content=assistant_summary,
            sql=agent_result.final_sql,
        )

    return {
        "success": agent_result.success,
        "question": agent_result.question,
        "sql": agent_result.final_sql,
        "reasoning": agent_result.reasoning,
        "columns": columns,
        "rows": rows,
        "row_count": row_count,
        "execution_time_ms": exec_ms,
        "retry_count": agent_result.retry_count,
        "sql_explanation": sql_explanation,
        "result_explanation": result_explanation,
        "error_message": agent_result.error_message,
    }
