"""
Unit tests for QueryExecutor (Phase 9).

Uses an in-memory SQLite database for deterministic SELECT/JOIN/aggregation/empty
tests and mocked SQLAlchemy engines for timeout and connection-failure tests.
"""

from unittest.mock import MagicMock

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError, ProgrammingError

from app.database.query_executor import QueryExecutor
from app.security.sql_validator import SQLValidationResult


def _make_sqlite_engine():
    """Create a small in-memory SQLite DB with customers and orders tables."""
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE customers (customer_id INT PRIMARY KEY, full_name TEXT, region TEXT)"))
        conn.execute(text("CREATE TABLE orders (order_id INT PRIMARY KEY, customer_id INT, total_amount REAL)"))
        conn.execute(text("INSERT INTO customers VALUES (1, 'Apex Global', 'East'), (2, 'BrightStar', 'North')"))
        conn.execute(text("INSERT INTO orders VALUES (10, 1, 500.0), (11, 1, 300.0), (12, 2, 200.0)"))
    return engine


def test_refuses_unvalidated_or_failed_validation_result():
    executor = QueryExecutor(engine=_make_sqlite_engine())

    res_raw = executor.execute("SELECT * FROM customers")  # type: ignore[arg-type]
    assert res_raw.success is False
    assert res_raw.error_type == "validation_error"

    res_invalid = executor.execute(
        SQLValidationResult(is_valid=False, rejection_reason="DROP is prohibited")
    )
    assert res_invalid.success is False
    assert "DROP is prohibited" in res_invalid.error_message


def test_executes_valid_select_and_returns_dataframe():
    executor = QueryExecutor(engine=_make_sqlite_engine(), max_rows=10)
    valid = SQLValidationResult(
        is_valid=True,
        validated_sql="SELECT customer_id, full_name FROM customers ORDER BY customer_id",
    )
    res = executor.execute(valid)
    assert res.success is True
    assert res.row_count == 2
    assert res.columns == ["customer_id", "full_name"]
    assert isinstance(res.dataframe, pd.DataFrame)
    assert res.dataframe.iloc[0]["full_name"] == "Apex Global"


def test_executes_join_and_aggregation():
    executor = QueryExecutor(engine=_make_sqlite_engine())
    valid = SQLValidationResult(
        is_valid=True,
        validated_sql=(
            "SELECT c.full_name, SUM(o.total_amount) AS total_spent "
            "FROM customers c JOIN orders o ON c.customer_id = o.customer_id "
            "GROUP BY c.customer_id, c.full_name ORDER BY total_spent DESC"
        ),
    )
    res = executor.execute(valid)
    assert res.success is True
    assert res.row_count == 2
    assert res.rows[0]["full_name"] == "Apex Global"
    assert res.rows[0]["total_spent"] == 800.0


def test_handles_empty_results_cleanly():
    executor = QueryExecutor(engine=_make_sqlite_engine())
    valid = SQLValidationResult(
        is_valid=True,
        validated_sql="SELECT customer_id, full_name FROM customers WHERE region = 'Mars'",
    )
    res = executor.execute(valid)
    assert res.success is True
    assert res.row_count == 0
    assert res.rows == []
    assert res.columns == ["customer_id", "full_name"]
    assert isinstance(res.dataframe, pd.DataFrame)
    assert res.dataframe.empty


def test_handles_sql_execution_error():
    mock_engine = MagicMock()
    mock_conn = MagicMock()
    mock_conn.dialect.name = "mysql"
    mock_conn.execute.side_effect = [
        None,  # SET SESSION max_execution_time
        ProgrammingError("stmt", {}, Exception("Unknown column 'bad_col' in 'field list'")),
    ]
    mock_engine.connect.return_value.__enter__.return_value = mock_conn

    executor = QueryExecutor(engine=mock_engine)
    res = executor.execute(SQLValidationResult(is_valid=True, validated_sql="SELECT bad_col FROM customers"))
    assert res.success is False
    assert res.error_type == "sql_error"
    assert "Unknown column" in res.error_message


def test_handles_timeout_and_connection_failure():
    mock_engine = MagicMock()
    mock_conn = MagicMock()
    mock_conn.dialect.name = "mysql"
    mock_conn.execute.side_effect = [
        None,
        OperationalError("stmt", {}, Exception("Query execution was interrupted, maximum statement execution time exceeded")),
    ]
    mock_engine.connect.return_value.__enter__.return_value = mock_conn

    executor = QueryExecutor(engine=mock_engine, timeout_seconds=5)
    res_timeout = executor.execute(SQLValidationResult(is_valid=True, validated_sql="SELECT 1"))
    assert res_timeout.success is False
    assert res_timeout.error_type == "timeout"

    # Connection failure
    mock_engine.connect.side_effect = OperationalError(
        "connect", {}, Exception("(2003, \"Can't connect to MySQL server on 'localhost'\")")
    )
    res_conn = executor.execute(SQLValidationResult(is_valid=True, validated_sql="SELECT 1"))
    assert res_conn.success is False
    assert res_conn.error_type == "connection_error"
