"""
Unit tests for SelfCorrectingSQLAgent (Phase 10).

Tests first-try success, recoverable validation/execution retries, hard 2-retry
cap, and immediate stop on non-recoverable errors (RBAC, security, timeout, DB down).
"""

from unittest.mock import MagicMock

from app.ai.self_corrector import SelfCorrectingSQLAgent
from app.database.query_executor import QueryExecutionResult
from app.security.sql_validator import SQLValidator
from tests.test_schema_manager import SAMPLE_SCHEMA


def _make_schema_mgr():
    mgr = MagicMock()
    mgr.get_schema.return_value = SAMPLE_SCHEMA
    mgr.get_relevant_tables.return_value = ["customers", "orders"]
    mgr.format_schema_description.return_value = "Table: customers\n- customer_id: INTEGER"
    return mgr


def test_first_attempt_succeeds_with_zero_retries():
    gen = MagicMock()
    gen.generate_sql.return_value = {
        "sql": "SELECT customer_id, full_name FROM customers LIMIT 5",
        "reasoning": "Lists 5 customers.",
    }
    executor = MagicMock()
    executor.execute.return_value = QueryExecutionResult(
        success=True, columns=["customer_id", "full_name"], rows=[{"customer_id": 1, "full_name": "Apex"}], row_count=1
    )

    agent = SelfCorrectingSQLAgent(
        generator=gen,
        validator=SQLValidator(max_rows=100),
        executor=executor,
        schema_mgr=_make_schema_mgr(),
        llm_client=MagicMock(),
        max_retries=2,
    )
    res = agent.run("Show 5 customers")
    assert res.success is True
    assert res.retry_count == 0
    assert len(res.attempt_history) == 1
    assert res.attempt_history[0].execution_succeeded is True


def test_recovers_from_execution_error_within_two_retries():
    gen = MagicMock()
    gen.generate_sql.return_value = {
        "sql": "SELECT customer_id, full_name FROM customers LIMIT 5",
        "reasoning": "Initial SQL.",
    }
    executor = MagicMock()
    executor.execute.side_effect = [
        QueryExecutionResult(
            success=False,
            error_message="SQL execution error: Unknown column 'bad_alias'",
            error_type="sql_error",
        ),
        QueryExecutionResult(
            success=True,
            columns=["customer_id", "full_name"],
            rows=[{"customer_id": 1, "full_name": "Apex"}],
            row_count=1,
        ),
    ]
    llm = MagicMock()
    llm.generate_structured_json.return_value = {
        "sql": "SELECT customer_id, full_name FROM customers LIMIT 5",
        "fix_explanation": "Removed bad alias.",
    }

    agent = SelfCorrectingSQLAgent(
        generator=gen,
        validator=SQLValidator(max_rows=100),
        executor=executor,
        schema_mgr=_make_schema_mgr(),
        llm_client=llm,
        max_retries=2,
    )
    res = agent.run("Show 5 customers")
    assert res.success is True
    assert res.retry_count == 1
    assert len(res.attempt_history) == 2
    assert res.attempt_history[0].execution_succeeded is False
    assert res.attempt_history[1].is_correction is True
    assert res.attempt_history[1].execution_succeeded is True


def test_stops_after_max_two_retries():
    gen = MagicMock()
    gen.generate_sql.return_value = {
        "sql": "SELECT wrong_col FROM customers",
        "reasoning": "Initial bad SQL.",
    }
    llm = MagicMock()
    llm.generate_structured_json.return_value = {
        "sql": "SELECT still_wrong_col FROM customers",
    }

    agent = SelfCorrectingSQLAgent(
        generator=gen,
        validator=SQLValidator(max_rows=100),
        executor=MagicMock(),
        schema_mgr=_make_schema_mgr(),
        llm_client=llm,
        max_retries=2,
    )
    res = agent.run("Show customers")
    assert res.success is False
    assert res.retry_count == 2
    assert len(res.attempt_history) == 3  # 1 initial + 2 retries
    assert "after 2 correction attempt(s)" in res.error_message


def test_stops_immediately_on_security_or_rbac_violation():
    gen = MagicMock()
    gen.generate_sql.return_value = {
        "sql": "DROP TABLE customers",
        "reasoning": "Malicious SQL.",
    }
    llm = MagicMock()
    executor = MagicMock()

    agent = SelfCorrectingSQLAgent(
        generator=gen,
        validator=SQLValidator(max_rows=100),
        executor=executor,
        schema_mgr=_make_schema_mgr(),
        llm_client=llm,
        max_retries=2,
    )
    res = agent.run("Drop customers")
    assert res.success is False
    assert res.retry_count == 0
    assert len(res.attempt_history) == 1
    llm.generate_structured_json.assert_not_called()
    executor.execute.assert_not_called()


def test_stops_immediately_on_timeout_and_connection_error():
    gen = MagicMock()
    gen.generate_sql.return_value = {
        "sql": "SELECT customer_id FROM customers",
        "reasoning": "Valid SQL.",
    }
    llm = MagicMock()
    executor = MagicMock()
    executor.execute.return_value = QueryExecutionResult(
        success=False,
        error_message="Query exceeded the 10s execution time limit.",
        error_type="timeout",
    )

    agent = SelfCorrectingSQLAgent(
        generator=gen,
        validator=SQLValidator(max_rows=100),
        executor=executor,
        schema_mgr=_make_schema_mgr(),
        llm_client=llm,
        max_retries=2,
    )
    res = agent.run("Show customers")
    assert res.success is False
    assert res.retry_count == 0
    llm.generate_structured_json.assert_not_called()
