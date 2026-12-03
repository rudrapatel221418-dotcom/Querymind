"""
Unit tests for QueryExplainer (Phase 11).

Tests SQL explanation, empty result handling, PII redaction, row capping,
and separation of factual stats vs AI interpretation.
"""

from decimal import Decimal
import json
from unittest.mock import MagicMock

import pandas as pd
import pytest

from app.ai.explainer import QueryExplainer
from app.database.query_executor import QueryExecutionResult


def test_explain_sql_rejects_empty_string():
    explainer = QueryExplainer(llm_client=MagicMock())
    with pytest.raises(ValueError, match="cannot be empty"):
        explainer.explain_sql("   ")


def test_explain_sql_returns_structured_explanation():
    mock_llm = MagicMock()
    mock_llm.generate_structured_json.return_value = {
        "summary": "Lists the top 5 products.",
        "tables_accessed": ["products"],
        "columns_used": ["product_name", "unit_price"],
        "uses_join": False,
        "join_explanation": "None",
        "uses_aggregation": False,
        "aggregation_explanation": "None",
        "filtering_and_sorting": "Sorted by unit_price descending, limited to 5.",
    }
    explainer = QueryExplainer(llm_client=mock_llm)
    res = explainer.explain_sql("SELECT product_name, unit_price FROM products ORDER BY unit_price DESC LIMIT 5")
    assert res["uses_join"] is False
    assert res["tables_accessed"] == ["products"]


def test_explain_results_handles_empty_result_without_calling_llm():
    mock_llm = MagicMock()
    explainer = QueryExplainer(llm_client=mock_llm)
    empty_exec = QueryExecutionResult(
        success=True,
        columns=["customer_id", "full_name"],
        rows=[],
        dataframe=pd.DataFrame(columns=["customer_id", "full_name"]),
        row_count=0,
    )

    res = explainer.explain_results("Find customers in Mars", empty_exec)
    assert res["has_data"] is False
    assert res["factual_summary"]["row_count"] == 0
    assert "0 matching rows" in res["ai_interpretation"]["main_findings"][0]
    mock_llm.generate_structured_json.assert_not_called()


def test_explain_results_caps_rows_redacts_pii_and_computes_stats():
    mock_llm = MagicMock()
    mock_llm.generate_structured_json.return_value = {
        "main_findings": ["25 customers returned."],
        "numerical_observations": "Total spend sums to 3250.0.",
        "extremes": "Max 250.0, Min 10.0.",
        "trends": "Not applicable.",
        "business_summary": "Steady customer spend.",
    }

    rows = [
        {"full_name": f"Cust {i}", "email": f"user{i}@example.com", "spend": Decimal(str(i * 10))}
        for i in range(1, 26)
    ]
    df = pd.DataFrame(rows)
    exec_res = QueryExecutionResult(
        success=True,
        columns=list(df.columns),
        rows=rows,
        dataframe=df,
        row_count=len(df),
    )

    explainer = QueryExplainer(llm_client=mock_llm)
    res = explainer.explain_results("Show customer spend", exec_res)

    assert res["has_data"] is True
    assert res["factual_summary"]["row_count"] == 25
    assert res["factual_summary"]["numeric_stats"]["spend"]["min"] == 10.0
    assert res["factual_summary"]["numeric_stats"]["spend"]["max"] == 250.0
    assert res["factual_summary"]["numeric_stats"]["spend"]["sum"] == 3250.0

    # Verify prompt sent to Groq had capped rows (10) and redacted emails
    sent_prompt = mock_llm.generate_structured_json.call_args.kwargs["user_prompt"]
    assert "user1@example.com" not in sent_prompt
    assert "[REDACTED]" in sent_prompt
    assert "Showing 10 of 25 total row(s)" in sent_prompt
