"""
Integration tests for QueryMind FastAPI Backend (Phase 12).

Uses FastAPI TestClient against the real app, `querymind_db`, and Groq
(mocking only `POST /query` LLM calls if desired, or testing live).
"""

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.models import Base
from app.main import app
from app.services.analytics_service import analytics_service
from app.services.history_store import history_store


client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_history_db():
    """Use an in-memory SQLite DB for history_store/analytics during API tests."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    orig_hist = history_store.session_factory
    orig_anal = analytics_service.session_factory
    history_store.session_factory = TestSession
    analytics_service.session_factory = TestSession
    yield
    history_store.session_factory = orig_hist
    analytics_service.session_factory = orig_anal


def _login(username: str, password: str) -> str:
    res = client.post("/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


def test_health_endpoint_and_request_id():
    res = client.get("/health")
    assert res.status_code == 200
    assert "X-Request-ID" in res.headers
    body = res.json()
    assert body["app_name"] == "QueryMind"
    assert body["business_db_connected"] is True


def test_auth_login_and_rbac_schema():
    # Invalid login
    bad = client.post("/auth/login", json={"username": "admin", "password": "wrong"})
    assert bad.status_code == 401

    # Unauthenticated schema request
    unauth = client.get("/schema")
    assert unauth.status_code == 401

    # Admin sees all 8 tables; analyst sees 6 (no employees/departments)
    admin_token = _login("admin", "admin123")
    analyst_token = _login("analyst", "analyst123")

    res_admin = client.get("/schema", headers={"Authorization": f"Bearer {admin_token}"})
    assert res_admin.status_code == 200
    assert len(res_admin.json()["allowed_tables"]) == 8

    res_analyst = client.get("/schema", headers={"Authorization": f"Bearer {analyst_token}"})
    assert res_analyst.status_code == 200
    allowed = res_analyst.json()["allowed_tables"]
    assert "employees" not in allowed
    assert "customers" in allowed


def test_validate_and_execute_endpoints():
    analyst_token = _login("analyst", "analyst123")
    headers = {"Authorization": f"Bearer {analyst_token}"}

    # Valid SQL
    val_ok = client.post("/validate", json={"sql": "SELECT customer_id, full_name FROM customers LIMIT 3"}, headers=headers)
    assert val_ok.status_code == 200
    assert val_ok.json()["is_valid"] is True

    # Malicious SQL blocked by validate
    val_bad = client.post("/validate", json={"sql": "DROP TABLE customers"}, headers=headers)
    assert val_bad.status_code == 200
    assert val_bad.json()["is_valid"] is False

    # Execute valid SQL on real MySQL DB
    exec_ok = client.post("/execute", json={"sql": "SELECT customer_id, full_name FROM customers LIMIT 3"}, headers=headers)
    assert exec_ok.status_code == 200
    assert exec_ok.json()["success"] is True
    assert exec_ok.json()["row_count"] == 3

    # Execute unauthorized table -> 403 Forbidden
    exec_forbidden = client.post("/execute", json={"sql": "SELECT employee_id FROM employees"}, headers=headers)
    assert exec_forbidden.status_code == 403

    # Execute DELETE as non-admin -> 403 Forbidden with authority error
    exec_bad = client.post("/execute", json={"sql": "DELETE FROM customers"}, headers=headers)
    assert exec_bad.status_code == 403
    assert "permission or authority" in exec_bad.json()["detail"]


def test_conversations_full_query_and_history_flow(monkeypatch):
    from app.ai.gemini_client import gemini_client

    # Mock Gemini responses so API integration tests run reliably offline
    monkeypatch.setattr(
        gemini_client,
        "generate_structured_json",
        lambda **kwargs: (
            {
                "needs_clarification": False,
                "sql": (
                    "SELECT c.customer_id, c.full_name, SUM(o.total_amount) AS total_spent "
                    "FROM customers c JOIN orders o ON c.customer_id = o.customer_id "
                    "GROUP BY c.customer_id, c.full_name ORDER BY total_spent DESC LIMIT 5"
                ),
                "tables_used": ["customers", "orders"],
                "reasoning": "Top 5 customers by total order amount.",
            }
            if "Database Schema:" in kwargs.get("user_prompt", "")
            else {
                "summary": "Lists top 5 customers by spend.",
                "tables_accessed": ["customers", "orders"],
                "columns_used": ["customer_id", "full_name", "total_amount"],
                "uses_join": True,
                "join_explanation": "Joins customers and orders.",
                "uses_aggregation": True,
                "aggregation_explanation": "Sums total_amount.",
                "filtering_and_sorting": "Sorted descending, limited to 5.",
                "main_findings": ["5 customers returned."],
                "numerical_observations": "Top customer spent 16,600.",
                "extremes": "Max 16,600.",
                "trends": "Not applicable.",
                "business_summary": "Top 5 customers retrieved.",
            }
        ),
    )

    admin_token = _login("admin", "admin123")
    headers = {"Authorization": f"Bearer {admin_token}"}

    # 1. Create conversation
    conv_res = client.post("/conversations", json={"title": "Top Customers Analysis"}, headers=headers)
    assert conv_res.status_code == 201
    conv_id = conv_res.json()["conversation_id"]

    # 2. Run full NL-to-SQL pipeline
    query_res = client.post(
        "/query",
        json={
            "question": "Show the top 5 customers by purchase amount.",
            "conversation_id": conv_id,
            "include_explanation": True,
        },
        headers=headers,
    )
    assert query_res.status_code == 200
    q_data = query_res.json()
    assert q_data["success"] is True
    assert q_data["row_count"] == 5
    assert q_data["sql"] is not None
    assert q_data["sql_explanation"] is not None
    assert q_data["result_explanation"] is not None

    # 3. Verify conversation has 2 messages (user + assistant)
    get_conv = client.get(f"/conversations/{conv_id}", headers=headers)
    assert get_conv.status_code == 200
    assert len(get_conv.json()["messages"]) == 2

    # 4. Verify list conversations & query history
    list_conv = client.get("/conversations", headers=headers)
    assert list_conv.status_code == 200
    assert any(c["conversation_id"] == conv_id for c in list_conv.json())

    hist = client.get("/history", headers=headers)
    assert hist.status_code == 200
    assert len(hist.json()) >= 1
    assert hist.json()[0]["question"] == "Show the top 5 customers by purchase amount."

    # 5. Unknown conversation -> 404
    not_found = client.get("/conversations/doesnotexist", headers=headers)
    assert not_found.status_code == 404


def test_explain_endpoint_results_mode():
    admin_token = _login("admin", "admin123")
    headers = {"Authorization": f"Bearer {admin_token}"}

    res = client.post(
        "/explain",
        json={
            "mode": "results",
            "question": "Empty check",
            "columns": ["customer_id"],
            "rows": [],
        },
        headers=headers,
    )
    assert res.status_code == 200
    assert res.json()["mode"] == "results"
    assert res.json()["explanation"]["has_data"] is False
