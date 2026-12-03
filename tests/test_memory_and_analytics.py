"""
Unit tests for persistent HistoryStore, AnalyticsService, and follow-up isolation (Phase 14).

Uses an in-memory SQLite database with SQLAlchemy ORM models so tests run
fast and cleanly without mutating production MySQL records.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.models import Base
from app.services.analytics_service import AnalyticsService
from app.services.history_store import HistoryStore


def _make_test_session_factory():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


def test_conversation_memory_isolation_and_sql_context():
    SessionLocal = _make_test_session_factory()
    store = HistoryStore(session_factory=SessionLocal)

    c1 = store.create_conversation("analyst", title="Revenue")
    c2 = store.create_conversation("analyst", title="Employees")
    c_other = store.create_conversation("admin", title="Admin Secret")

    store.add_message(c1["conversation_id"], "analyst", "user", "Show total revenue by category.")
    store.add_message(
        c1["conversation_id"],
        "analyst",
        "assistant",
        "Electronics leads revenue.",
        sql="SELECT category_name, SUM(amount) FROM categories ... LIMIT 100",
    )

    # Conversation 1 includes previous SQL for follow-ups
    hist1 = store.get_recent_chat_history(c1["conversation_id"], "analyst")
    assert len(hist1) == 2
    assert "[Previous SQL:" in hist1[1]["content"]

    # Conversation 2 has no leaked context from Conversation 1
    assert store.get_recent_chat_history(c2["conversation_id"], "analyst") == []

    # Another user cannot read c1
    assert store.get_conversation(c1["conversation_id"], "admin") is None
    assert store.get_conversation(c_other["conversation_id"], "analyst") is None


def test_query_history_and_analytics_aggregation():
    SessionLocal = _make_test_session_factory()
    store = HistoryStore(session_factory=SessionLocal)
    analytics = AnalyticsService(session_factory=SessionLocal)

    store.log_query(
        username="analyst",
        role="analyst",
        question="Top customers",
        sql="SELECT full_name FROM customers",
        success=True,
        row_count=5,
        retry_count=0,
        execution_time_ms=12.0,
        referenced_tables=["customers", "orders"],
    )
    store.log_query(
        username="analyst",
        role="analyst",
        question="Bad query",
        sql="SELECT bad FROM customers",
        success=False,
        row_count=0,
        retry_count=2,
        execution_time_ms=28.0,
        error_message="Unknown column",
        referenced_tables=["customers"],
    )

    history = store.get_user_history("analyst")
    assert len(history) == 2
    assert history[0]["question"] == "Bad query"  # newest first

    summary = analytics.get_summary(username="analyst")
    assert summary["total_queries"] == 2
    assert summary["successful_queries"] == 1
    assert summary["failed_queries"] == 1
    assert summary["success_rate_pct"] == 50.0
    assert summary["avg_execution_time_ms"] == 20.0
    assert summary["most_frequently_accessed_tables"][0] == {"table": "customers", "count": 2}
    assert len(summary["query_activity_over_time"]) == 1
