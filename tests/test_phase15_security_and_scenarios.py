"""
Phase 15 Security, RBAC, and 16-Scenario Test Suite for QueryMind.

Covers:
    - Part A: Registration, password policy, login, logout & token revocation.
    - Part B: Table-level and column-level RBAC.
    - Part E: All 16 required test scenarios (valid/invalid NL, nonexistent
      table/column, bad JOIN, empty result, syntax error, dangerous SQL,
      multi-statement, Groq failure, MySQL failure, timeout, unauthorized user,
      unauthorized table, failed correction, ambiguous follow-up).
"""

from unittest.mock import MagicMock

from fastapi.testclient import TestClient
import pandas as pd

from app.ai.self_corrector import SelfCorrectingSQLAgent
from app.database.query_executor import QueryExecutionResult
from app.main import app
from app.security.sql_validator import SQLValidator
from app.utils.exceptions import LLMServiceError
from tests.test_schema_manager import SAMPLE_SCHEMA


client = TestClient(app)


def _make_schema_mgr():
    mgr = MagicMock()
    mgr.get_schema.return_value = SAMPLE_SCHEMA
    mgr.get_relevant_tables.return_value = ["customers", "orders"]
    mgr.format_schema_description.return_value = "Table: customers\n- customer_id: INTEGER"
    return mgr


# --- Part A & B: Auth & Column-Level RBAC ---

def test_auth_registration_password_policy_and_logout():
    # Too-short password rejected by Pydantic (422) and no-digit password rejected by policy (400)
    too_short = client.post(
        "/auth/register",
        json={"username": "newuser1", "password": "short", "full_name": "New User"},
    )
    assert too_short.status_code == 422

    no_digit = client.post(
        "/auth/register",
        json={"username": "newuser1", "password": "allletters", "full_name": "New User"},
    )
    assert no_digit.status_code == 400

    # Valid registration succeeds
    reg = client.post(
        "/auth/register",
        json={"username": "phase15_user", "password": "Password123", "full_name": "Phase 15 User", "role": "viewer"},
    )
    assert reg.status_code == 201
    assert reg.json()["role"] == "viewer"

    # Login succeeds
    login = client.post("/auth/login", json={"username": "phase15_user", "password": "Password123"})
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Protected endpoint works before logout
    me_ok = client.get("/auth/me", headers=headers)
    assert me_ok.status_code == 200

    # Logout revokes token
    out = client.post("/auth/logout", headers=headers)
    assert out.status_code == 200

    # Token rejected after logout
    me_revoked = client.get("/auth/me", headers=headers)
    assert me_revoked.status_code == 401


def test_column_level_rbac_blocks_analyst_from_customer_pii():
    res = SQLValidator().validate(
        "SELECT full_name, email FROM customers LIMIT 5",
        role_name="analyst",
    )
    assert res.is_valid is False
    assert "restricted column" in res.rejection_reason


# --- Part E: All 16 Required Scenarios ---

def test_scenario_01_valid_nl_question():
    gen = MagicMock()
    gen.generate_sql.return_value = {"sql": "SELECT customer_id, full_name FROM customers LIMIT 5", "reasoning": "OK"}
    executor = MagicMock()
    executor.execute.return_value = QueryExecutionResult(
        success=True, columns=["customer_id", "full_name"], rows=[{"customer_id": 1, "full_name": "Apex"}], row_count=1
    )
    agent = SelfCorrectingSQLAgent(gen, SQLValidator(100), executor, _make_schema_mgr(), MagicMock(), max_retries=2)
    res = agent.run("Show 5 customers")
    assert res.success is True and res.retry_count == 0


def test_scenario_02_invalid_empty_nl_question():
    agent = SelfCorrectingSQLAgent(MagicMock(), SQLValidator(100), MagicMock(), _make_schema_mgr(), MagicMock())
    res = agent.run("   ")
    assert res.success is False
    assert "empty" in res.error_message.lower()


def test_scenario_03_nonexistent_table():
    res = SQLValidator().validate("SELECT id FROM ghost_table", schema=SAMPLE_SCHEMA)
    assert res.is_valid is False and "Unknown table" in res.rejection_reason


def test_scenario_04_nonexistent_column():
    res = SQLValidator().validate("SELECT ghost_col FROM customers", schema=SAMPLE_SCHEMA)
    assert res.is_valid is False and "Unknown column" in res.rejection_reason


def test_scenario_05_incorrect_join_recovers():
    gen = MagicMock()
    gen.generate_sql.return_value = {
        "sql": "SELECT c.full_name FROM customers c JOIN orders o ON c.customer_id = o.customer_id",
        "reasoning": "Bad join",
    }
    executor = MagicMock()
    executor.execute.side_effect = [
        QueryExecutionResult(success=False, error_message="SQL execution error: Unknown column 'o.bad_fk'", error_type="sql_error"),
        QueryExecutionResult(success=True, columns=["full_name"], rows=[{"full_name": "Apex"}], row_count=1),
    ]
    llm = MagicMock()
    llm.generate_structured_json.return_value = {"sql": "SELECT c.full_name FROM customers c JOIN orders o ON c.customer_id = o.customer_id"}
    agent = SelfCorrectingSQLAgent(gen, SQLValidator(100), executor, _make_schema_mgr(), llm, max_retries=2)
    res = agent.run("Join customers and orders")
    assert res.success is True and res.retry_count == 1


def test_scenario_06_empty_query_results():
    gen = MagicMock()
    gen.generate_sql.return_value = {"sql": "SELECT customer_id FROM customers WHERE region = 'Mars'", "reasoning": "Filter"}
    executor = MagicMock()
    executor.execute.return_value = QueryExecutionResult(
        success=True, columns=["customer_id"], rows=[], dataframe=pd.DataFrame(columns=["customer_id"]), row_count=0
    )
    agent = SelfCorrectingSQLAgent(gen, SQLValidator(100), executor, _make_schema_mgr(), MagicMock())
    res = agent.run("Customers on Mars")
    assert res.success is True and res.execution_result.row_count == 0


def test_scenario_07_invalid_sql_syntax():
    res = SQLValidator().validate("SELECT FROM WHERE", schema=SAMPLE_SCHEMA)
    assert res.is_valid is False and "Invalid MySQL syntax" in res.rejection_reason


def test_scenario_08_dangerous_sql_statement():
    for bad in ["DROP TABLE customers", "DELETE FROM orders", "SELECT SLEEP(5) FROM customers"]:
        res = SQLValidator().validate(bad, schema=SAMPLE_SCHEMA)
        assert res.is_valid is False


def test_scenario_09_multiple_statements():
    res = SQLValidator().validate("SELECT customer_id FROM customers; DROP TABLE customers;", schema=SAMPLE_SCHEMA)
    assert res.is_valid is False and "Multiple SQL statements" in res.rejection_reason


def test_scenario_10_groq_api_failure():
    gen = MagicMock()
    gen.generate_sql.side_effect = LLMServiceError("Groq network error")
    agent = SelfCorrectingSQLAgent(gen, SQLValidator(100), MagicMock(), _make_schema_mgr(), MagicMock())
    res = agent.run("Show customers")
    assert res.success is False and "Groq network error" in res.error_message


def test_scenario_11_mysql_connection_failure():
    gen = MagicMock()
    gen.generate_sql.return_value = {"sql": "SELECT customer_id FROM customers", "reasoning": "OK"}
    executor = MagicMock()
    executor.execute.return_value = QueryExecutionResult(
        success=False, error_message="Database connection failure", error_type="connection_error"
    )
    agent = SelfCorrectingSQLAgent(gen, SQLValidator(100), executor, _make_schema_mgr(), MagicMock())
    res = agent.run("Show customers")
    assert res.success is False and res.retry_count == 0


def test_scenario_12_query_timeout():
    gen = MagicMock()
    gen.generate_sql.return_value = {"sql": "SELECT customer_id FROM customers", "reasoning": "OK"}
    executor = MagicMock()
    executor.execute.return_value = QueryExecutionResult(
        success=False, error_message="Query exceeded 10s limit", error_type="timeout"
    )
    agent = SelfCorrectingSQLAgent(gen, SQLValidator(100), executor, _make_schema_mgr(), MagicMock())
    res = agent.run("Show customers")
    assert res.success is False and res.retry_count == 0


def test_scenario_13_unauthorized_user():
    res = client.get("/schema")
    assert res.status_code == 401


def test_scenario_14_unauthorized_table_access():
    res = SQLValidator().validate("SELECT employee_id FROM employees", role_name="analyst", schema=SAMPLE_SCHEMA)
    assert res.is_valid is False and "Access denied" in res.rejection_reason


def test_scenario_15_failed_correction_attempt_caps_at_two():
    gen = MagicMock()
    gen.generate_sql.return_value = {"sql": "SELECT bad1 FROM customers", "reasoning": "Bad"}
    llm = MagicMock()
    llm.generate_structured_json.return_value = {"sql": "SELECT bad2 FROM customers"}
    agent = SelfCorrectingSQLAgent(gen, SQLValidator(100), MagicMock(), _make_schema_mgr(), llm, max_retries=2)
    res = agent.run("Show customers")
    assert res.success is False and res.retry_count == 2


def test_scenario_16_ambiguous_followup_requests_clarification():
    gen = MagicMock()
    gen.generate_sql.return_value = {
        "needs_clarification": True,
        "clarification_question": "Which table or metric would you like the top 3 of?",
        "sql": "",
    }
    agent = SelfCorrectingSQLAgent(gen, SQLValidator(100), MagicMock(), _make_schema_mgr(), MagicMock())
    res = agent.run("Now show only the top 3.")
    assert res.success is False
    assert res.needs_clarification is True
    assert "top 3" in res.error_message


def test_non_admin_delete_gives_permission_or_authority_error():
    # 1. Via SQLValidator (analyst / viewer)
    val_res = SQLValidator().validate("DELETE FROM customers WHERE customer_id = 1", role_name="analyst", schema=SAMPLE_SCHEMA)
    assert val_res.is_valid is False
    assert "permission or authority" in val_res.rejection_reason

    # 2. Via Natural Language in SelfCorrectingSQLAgent (non-admin)
    gen = MagicMock()
    agent = SelfCorrectingSQLAgent(gen, SQLValidator(100), MagicMock(), _make_schema_mgr(), MagicMock())
    nl_res = agent.run("Delete all cancelled orders from the database", role_name="viewer")
    assert nl_res.success is False
    assert "permission or authority" in nl_res.error_message
    gen.generate_sql.assert_not_called()
