"""
Unit tests for SchemaManager (Phase 5).

Uses an in-memory mock schema dictionary so tests run fast without requiring
a live MySQL connection.
"""

from app.database.schema_extractor import SchemaManager


SAMPLE_SCHEMA = {
    "tables": {
        "customers": {
            "columns": [
                {"name": "customer_id", "type": "INTEGER", "nullable": False, "is_pk": True, "is_fk": False},
                {"name": "full_name", "type": "VARCHAR(120)", "nullable": False, "is_pk": False, "is_fk": False},
                {"name": "region", "type": "ENUM('North','South','East','West')", "nullable": False, "is_pk": False, "is_fk": False},
            ],
            "primary_keys": ["customer_id"],
            "foreign_keys": [],
        },
        "orders": {
            "columns": [
                {"name": "order_id", "type": "INTEGER", "nullable": False, "is_pk": True, "is_fk": False},
                {"name": "customer_id", "type": "INTEGER", "nullable": False, "is_pk": False, "is_fk": True},
                {"name": "total_amount", "type": "DECIMAL(12, 2)", "nullable": False, "is_pk": False, "is_fk": False},
            ],
            "primary_keys": ["order_id"],
            "foreign_keys": [
                {"column": "customer_id", "referred_table": "customers", "referred_column": "customer_id"}
            ],
        },
        "departments": {
            "columns": [
                {"name": "department_id", "type": "INTEGER", "nullable": False, "is_pk": True, "is_fk": False},
                {"name": "department_name", "type": "VARCHAR(100)", "nullable": False, "is_pk": False, "is_fk": False},
            ],
            "primary_keys": ["department_id"],
            "foreign_keys": [],
        },
        "employees": {
            "columns": [
                {"name": "employee_id", "type": "INTEGER", "nullable": False, "is_pk": True, "is_fk": False},
                {"name": "department_id", "type": "INTEGER", "nullable": False, "is_pk": False, "is_fk": True},
                {"name": "salary", "type": "DECIMAL(10, 2)", "nullable": False, "is_pk": False, "is_fk": False},
            ],
            "primary_keys": ["employee_id"],
            "foreign_keys": [
                {"column": "department_id", "referred_table": "departments", "referred_column": "department_id"}
            ],
        },
    },
    "relationships": [
        {"from_table": "orders", "from_column": "customer_id", "to_table": "customers", "to_column": "customer_id"},
        {"from_table": "employees", "from_column": "department_id", "to_table": "departments", "to_column": "department_id"},
    ],
}


def test_format_schema_description_includes_keys_and_relationships():
    manager = SchemaManager()
    output = manager.format_schema_description(
        table_names=["customers", "orders"],
        schema=SAMPLE_SCHEMA,
    )
    assert "Table: customers" in output
    assert "- customer_id: INTEGER (Primary Key)" in output
    assert "- customer_id: INTEGER (Foreign Key)" in output
    assert "orders.customer_id -> customers.customer_id" in output
    assert "departments" not in output


def test_get_relevant_tables_expands_fk_neighbors():
    manager = SchemaManager()
    # Question mentions "customer" and "amount" -> matches customers + orders
    tables = manager.get_relevant_tables(
        "Show top customers by total amount",
        schema=SAMPLE_SCHEMA,
    )
    assert tables == ["customers", "orders"]


def test_get_relevant_tables_isolates_hr_domain():
    manager = SchemaManager()
    tables = manager.get_relevant_tables(
        "What is the average salary per department?",
        schema=SAMPLE_SCHEMA,
    )
    assert tables == ["departments", "employees"]


def test_get_relevant_tables_respects_allowed_tables():
    manager = SchemaManager()
    tables = manager.get_relevant_tables(
        "Show customers and orders",
        allowed_tables=["customers"],
        schema=SAMPLE_SCHEMA,
    )
    assert tables == ["customers"]


def test_get_relevant_tables_falls_back_when_no_keywords_match():
    manager = SchemaManager()
    tables = manager.get_relevant_tables(
        "Give me a quick overview",
        schema=SAMPLE_SCHEMA,
    )
    assert tables == ["customers", "departments", "employees", "orders"]
