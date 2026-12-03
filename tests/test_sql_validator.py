"""
Comprehensive unit tests for SQLValidator and SQLPermissionChecker (Phase 8).

Tests both valid read-only queries and malicious / unauthorized queries.
"""

from app.security.sql_validator import SQLValidator
from tests.test_schema_manager import SAMPLE_SCHEMA


def _validator(max_rows: int = 100) -> SQLValidator:
    return SQLValidator(max_rows=max_rows)


# --- Valid Query Tests ---

def test_valid_simple_select_injects_limit():
    result = _validator(max_rows=100).validate(
        "SELECT customer_id, full_name FROM customers",
        schema=SAMPLE_SCHEMA,
    )
    assert result.is_valid is True
    assert result.limit_applied == 100
    assert "LIMIT 100" in result.validated_sql


def test_valid_join_and_group_by_with_comment():
    sql = """
    -- Top customers by revenue
    SELECT c.customer_id, c.full_name, SUM(o.total_amount) AS total_spent
    FROM customers c
    JOIN orders o ON c.customer_id = o.customer_id
    GROUP BY c.customer_id, c.full_name
    ORDER BY total_spent DESC
    LIMIT 10
    """
    result = _validator(max_rows=100).validate(sql, schema=SAMPLE_SCHEMA)
    assert result.is_valid is True
    assert result.limit_applied == 10
    assert result.referenced_tables == ["customers", "orders"]


def test_valid_subquery():
    sql = """
    SELECT full_name
    FROM customers
    WHERE customer_id IN (SELECT customer_id FROM orders WHERE total_amount > 1000)
    """
    result = _validator().validate(sql, schema=SAMPLE_SCHEMA)
    assert result.is_valid is True


def test_valid_cte():
    sql = """
    WITH dept_avg AS (
        SELECT department_id, AVG(salary) AS avg_sal
        FROM employees
        GROUP BY department_id
    )
    SELECT d.department_name, da.avg_sal
    FROM departments d
    JOIN dept_avg da ON d.department_id = da.department_id
    """
    result = _validator().validate(sql, schema=SAMPLE_SCHEMA)
    assert result.is_valid is True
    assert result.referenced_tables == ["departments", "employees"]


def test_excessive_limit_is_capped():
    result = _validator(max_rows=50).validate(
        "SELECT customer_id FROM customers LIMIT 5000",
        schema=SAMPLE_SCHEMA,
    )
    assert result.is_valid is True
    assert result.limit_applied == 50
    assert "LIMIT 50" in result.validated_sql


# --- Malicious & Prohibited Query Tests ---

def test_rejects_multiple_statements():
    result = _validator().validate(
        "SELECT full_name FROM customers; DROP TABLE customers;",
        schema=SAMPLE_SCHEMA,
    )
    assert result.is_valid is False
    assert "Multiple SQL statements" in result.rejection_reason


def test_rejects_delete():
    result = _validator().validate("DELETE FROM customers WHERE customer_id = 1", schema=SAMPLE_SCHEMA)
    assert result.is_valid is False


def test_rejects_drop():
    result = _validator().validate("DROP TABLE customers", schema=SAMPLE_SCHEMA)
    assert result.is_valid is False


def test_rejects_update():
    result = _validator().validate("UPDATE customers SET region = 'East'", schema=SAMPLE_SCHEMA)
    assert result.is_valid is False


def test_rejects_insert():
    result = _validator().validate(
        "INSERT INTO customers (customer_id, full_name, region) VALUES (99, 'Evil', 'East')",
        schema=SAMPLE_SCHEMA,
    )
    assert result.is_valid is False


def test_rejects_truncate_and_grant():
    for bad_sql in ["TRUNCATE TABLE orders", "GRANT ALL ON *.* TO 'hacker'@'localhost'"]:
        result = _validator().validate(bad_sql, schema=SAMPLE_SCHEMA)
        assert result.is_valid is False


def test_rejects_dangerous_functions():
    for bad_sql in [
        "SELECT SLEEP(10) FROM customers",
        "SELECT BENCHMARK(1000000, MD5('a')) FROM customers",
        "SELECT LOAD_FILE('/etc/passwd') FROM customers",
    ]:
        result = _validator().validate(bad_sql, schema=SAMPLE_SCHEMA)
        assert result.is_valid is False
        assert "Dangerous SQL function" in result.rejection_reason


def test_rejects_system_schema_access():
    result = _validator().validate(
        "SELECT table_name FROM information_schema.tables",
        schema=SAMPLE_SCHEMA,
    )
    assert result.is_valid is False
    assert "system schema" in result.rejection_reason


def test_rejects_unknown_table_and_column():
    res_tbl = _validator().validate("SELECT id FROM non_existent_table", schema=SAMPLE_SCHEMA)
    assert res_tbl.is_valid is False
    assert "Unknown table" in res_tbl.rejection_reason

    res_col = _validator().validate("SELECT fake_col FROM customers", schema=SAMPLE_SCHEMA)
    assert res_col.is_valid is False
    assert "Unknown column" in res_col.rejection_reason


def test_rejects_unauthorized_table_for_role():
    # 'analyst' role is not allowed to query 'employees'
    result = _validator().validate(
        "SELECT employee_id, salary FROM employees",
        role_name="analyst",
        schema=SAMPLE_SCHEMA,
    )
    assert result.is_valid is False
    assert "Access denied" in result.rejection_reason


def test_rejects_invalid_sql_syntax():
    result = _validator().validate("SELECT FROM WHERE ???", schema=SAMPLE_SCHEMA)
    assert result.is_valid is False
    assert "Invalid MySQL syntax" in result.rejection_reason
