"""
Unit tests for SQLGenerator (Phase 7).

Uses mocked SchemaManager and GroqClient so tests run offline and fast.
"""

from unittest.mock import MagicMock

import pytest

from app.ai.sql_generator import SQLGenerator
from app.utils.exceptions import LLMResponseError


def test_generate_sql_returns_structured_output():
    mock_schema = MagicMock()
    mock_schema.get_relevant_tables.return_value = ["customers", "orders"]
    mock_schema.format_schema_description.return_value = (
        "Table: customers\n- customer_id: INTEGER (Primary Key)"
    )

    mock_llm = MagicMock()
    mock_llm.generate_structured_json.return_value = {
        "sql": "```sql\nSELECT full_name FROM customers LIMIT 10;\n```",
        "tables_used": ["customers"],
        "reasoning": "Lists customer names.",
    }

    generator = SQLGenerator(llm_client=mock_llm, schema_mgr=mock_schema)
    result = generator.generate_sql("Show 10 customers")

    assert result["question"] == "Show 10 customers"
    assert result["sql"] == "SELECT full_name FROM customers LIMIT 10;"
    assert result["tables_used"] == ["customers"]
    assert result["relevant_schema_tables"] == ["customers", "orders"]
    assert result["reasoning"] == "Lists customer names."


def test_generate_sql_rejects_empty_question():
    generator = SQLGenerator(llm_client=MagicMock(), schema_mgr=MagicMock())
    with pytest.raises(ValueError, match="Question cannot be empty"):
        generator.generate_sql("   ")


def test_generate_sql_raises_when_sql_missing_in_json():
    mock_schema = MagicMock()
    mock_schema.get_relevant_tables.return_value = ["customers"]
    mock_schema.format_schema_description.return_value = "Table: customers"

    mock_llm = MagicMock()
    mock_llm.generate_structured_json.return_value = {"reasoning": "Forgot SQL"}

    generator = SQLGenerator(llm_client=mock_llm, schema_mgr=mock_schema)
    with pytest.raises(LLMResponseError, match="valid 'sql' string"):
        generator.generate_sql("Show customers")
