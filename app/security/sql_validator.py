"""
SQLGlot-based SQL syntax and security validator for QueryMind (Phase 8).

Purpose:
    Parses LLM-generated SQL into an Abstract Syntax Tree (AST) using the
    MySQL dialect, rejects unsafe or invalid queries, verifies schema and RBAC
    permissions, and enforces a strict row LIMIT before execution.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

from app.config import settings
from app.database.schema_extractor import schema_manager
from app.security.rbac import SQLPermissionChecker, permission_checker


# Functions that can cause DoS, file reads, or system probing
DANGEROUS_FUNCTIONS: Set[str] = {
    "SLEEP",
    "BENCHMARK",
    "LOAD_FILE",
    "GET_LOCK",
    "RELEASE_LOCK",
    "IS_FREE_LOCK",
    "MASTER_POS_WAIT",
    "WAIT_FOR_EXECUTED_GTID_SET",
    "SYS_EXEC",
    "SYS_EVAL",
}

# System schemas that AI queries must never access
RESTRICTED_SCHEMAS: Set[str] = {
    "mysql",
    "information_schema",
    "performance_schema",
    "sys",
}

# AST node types that are never allowed anywhere in a query
PROHIBITED_AST_TYPES = tuple(
    t
    for t in (
        getattr(exp, "Insert", None),
        getattr(exp, "Update", None),
        getattr(exp, "Delete", None),
        getattr(exp, "Drop", None),
        getattr(exp, "Alter", None),
        getattr(exp, "Create", None),
        getattr(exp, "TruncateTable", None),
        getattr(exp, "Grant", None),
        getattr(exp, "Revoke", None),
        getattr(exp, "Command", None),
        getattr(exp, "Set", None),
        getattr(exp, "Use", None),
        getattr(exp, "Lock", None),
        getattr(exp, "Commit", None),
        getattr(exp, "Rollback", None),
        getattr(exp, "Into", None),
    )
    if t is not None
)


@dataclass
class SQLValidationResult:
    """Structured result returned by SQLValidator.validate()."""

    is_valid: bool
    validated_sql: Optional[str] = None
    rejection_reason: Optional[str] = None
    referenced_tables: List[str] = field(default_factory=list)
    limit_applied: Optional[int] = None


class SQLValidator:
    """Validates MySQL queries using SQLGlot AST inspection and RBAC rules."""

    def __init__(
        self,
        max_rows: int = settings.MAX_QUERY_ROWS,
        rbac_checker: SQLPermissionChecker = permission_checker,
    ) -> None:
        self.max_rows = max_rows
        self.rbac_checker = rbac_checker

    def validate(
        self,
        sql: str,
        role_name: str = "admin",
        schema: Optional[Dict[str, Any]] = None,
    ) -> SQLValidationResult:
        """
        Validate a SQL string for syntax, read-only safety, schema existence,
        RBAC permissions, and row limit compliance.
        """
        raw_sql = (sql or "").strip()
        if not raw_sql:
            return SQLValidationResult(
                is_valid=False,
                rejection_reason="SQL query is empty.",
            )

        # 1. Parse with SQLGlot using MySQL dialect
        try:
            statements = sqlglot.parse(raw_sql, read="mysql")
        except ParseError as exc:
            return SQLValidationResult(
                is_valid=False,
                rejection_reason=f"Invalid MySQL syntax: {exc}",
            )

        # Filter out empty trailing statements from a single trailing semicolon
        non_empty = [stmt for stmt in statements if stmt is not None]
        if len(non_empty) == 0:
            return SQLValidationResult(
                is_valid=False,
                rejection_reason="SQL query contains no executable statement.",
            )

        # 2. Reject multiple SQL statements
        if len(non_empty) > 1:
            return SQLValidationResult(
                is_valid=False,
                rejection_reason=(
                    "Multiple SQL statements are not allowed. "
                    "Only a single SELECT query may be executed."
                ),
            )

        expression = non_empty[0]

        # 3. Root node must be a read-only SELECT or UNION (CTEs attach to Select/Union)
        if not isinstance(expression, (exp.Select, exp.Union)):
            if role_name != "admin":
                return SQLValidationResult(
                    is_valid=False,
                    rejection_reason=(
                        "Access denied: you do not have permission or authority "
                        f"to delete or modify database records (role: '{role_name}')."
                    ),
                )
            return SQLValidationResult(
                is_valid=False,
                rejection_reason=(
                    f"Prohibited SQL operation '{type(expression).__name__}'. "
                    "Only read-only SELECT queries are permitted."
                ),
            )

        # 4. Walk the entire AST to block nested writes, DDL, or INTO OUTFILE
        for node in expression.walk():
            if isinstance(node, PROHIBITED_AST_TYPES):
                if role_name != "admin":
                    return SQLValidationResult(
                        is_valid=False,
                        rejection_reason=(
                            "Access denied: you do not have permission or authority "
                            f"to delete or modify database records (role: '{role_name}')."
                        ),
                    )
                return SQLValidationResult(
                    is_valid=False,
                    rejection_reason=(
                        f"Prohibited SQL construct '{type(node).__name__}' detected."
                    ),
                )

            # 5. Block dangerous SQL functions
            if isinstance(node, (exp.Func, exp.Anonymous)):
                func_name = (
                    node.name.upper()
                    if isinstance(node, exp.Anonymous)
                    else node.sql_name().upper()
                )
                if func_name in DANGEROUS_FUNCTIONS:
                    return SQLValidationResult(
                        is_valid=False,
                        rejection_reason=(
                            f"Dangerous SQL function '{func_name}()' is prohibited."
                        ),
                    )

        # 6. Collect CTE names so they are not mistaken for physical DB tables
        cte_names: Set[str] = {
            cte.alias_or_name.lower()
            for cte in expression.find_all(exp.CTE)
            if cte.alias_or_name
        }

        # 7. Extract physical tables and alias map
        referenced_tables, alias_to_table, schema_err = self._extract_tables(
            expression, cte_names
        )
        if schema_err:
            return SQLValidationResult(is_valid=False, rejection_reason=schema_err)

        # 8. Check table existence against discovered MySQL schema
        schema_data = schema if schema is not None else schema_manager.get_schema()
        known_tables: Dict[str, Any] = schema_data.get("tables", {})

        missing_tables = sorted(t for t in referenced_tables if t not in known_tables)
        if missing_tables:
            return SQLValidationResult(
                is_valid=False,
                rejection_reason=(
                    f"Unknown table(s) referenced: {', '.join(missing_tables)}."
                ),
            )

        # 9. Extract & verify column existence (where practical)
        qualified_cols, unqualified_cols = self._extract_columns(
            expression, alias_to_table, cte_names
        )
        col_err = self._validate_columns_exist(
            referenced_tables, qualified_cols, unqualified_cols, known_tables
        )
        if col_err:
            return SQLValidationResult(is_valid=False, rejection_reason=col_err)

        # 10. Check RBAC table & column permissions
        perm_err = self.rbac_checker.check_permissions(
            role_name=role_name,
            referenced_tables=referenced_tables,
            qualified_columns=qualified_cols,
            unqualified_columns=unqualified_cols,
        )
        if perm_err:
            return SQLValidationResult(is_valid=False, rejection_reason=perm_err)

        # 11. Enforce maximum row LIMIT
        limit_applied = self._enforce_limit(expression, self.max_rows)
        safe_sql = expression.sql(dialect="mysql")

        return SQLValidationResult(
            is_valid=True,
            validated_sql=safe_sql,
            referenced_tables=sorted(referenced_tables),
            limit_applied=limit_applied,
        )

    @staticmethod
    def _extract_tables(
        expression: exp.Expression,
        cte_names: Set[str],
    ) -> Tuple[Set[str], Dict[str, str], Optional[str]]:
        """Extract real table names and table-alias mappings from the AST."""
        referenced_tables: Set[str] = set()
        alias_to_table: Dict[str, str] = {}

        for tbl in expression.find_all(exp.Table):
            db_name = (tbl.db or "").lower()
            if db_name in RESTRICTED_SCHEMAS:
                return (
                    set(),
                    {},
                    f"Access to system schema '{db_name}' is prohibited.",
                )

            table_name = tbl.name.lower()
            if not table_name or table_name in cte_names:
                continue

            referenced_tables.add(table_name)
            alias = (tbl.alias or table_name).lower()
            alias_to_table[alias] = table_name
            alias_to_table[table_name] = table_name

        return referenced_tables, alias_to_table, None

    @staticmethod
    def _extract_columns(
        expression: exp.Expression,
        alias_to_table: Dict[str, str],
        cte_names: Set[str],
    ) -> Tuple[Dict[str, Set[str]], Set[str]]:
        """Separate qualified (table.col) and unqualified column references."""
        # Collect SELECT aliases so ORDER BY/GROUP BY alias doesn't trigger false positives
        select_aliases: Set[str] = {
            alias.alias.lower()
            for alias in expression.find_all(exp.Alias)
            if alias.alias
        }

        qualified: Dict[str, Set[str]] = {}
        unqualified: Set[str] = set()

        for col in expression.find_all(exp.Column):
            if isinstance(col.this, exp.Star):
                continue
            col_name = col.name.lower()
            if not col_name:
                continue

            tbl_ref = (col.table or "").lower()
            if tbl_ref:
                if tbl_ref in cte_names:
                    continue
                real_table = alias_to_table.get(tbl_ref, tbl_ref)
                qualified.setdefault(real_table, set()).add(col_name)
            else:
                if col_name not in select_aliases:
                    unqualified.add(col_name)

        return qualified, unqualified

    @staticmethod
    def _validate_columns_exist(
        referenced_tables: Set[str],
        qualified_cols: Dict[str, Set[str]],
        unqualified_cols: Set[str],
        known_tables: Dict[str, Any],
    ) -> Optional[str]:
        """Verify referenced columns exist in the known schema."""
        table_columns_map: Dict[str, Set[str]] = {
            t: {c["name"].lower() for c in known_tables[t]["columns"]}
            for t in referenced_tables
            if t in known_tables
        }

        for tbl, cols in qualified_cols.items():
            if tbl not in table_columns_map:
                continue
            unknown = sorted(cols - table_columns_map[tbl])
            if unknown:
                return f"Unknown column(s) on '{tbl}': {', '.join(unknown)}."

        if unqualified_cols and table_columns_map:
            all_available = set().union(*table_columns_map.values())
            unknown_unq = sorted(unqualified_cols - all_available)
            if unknown_unq:
                return f"Unknown column(s) referenced: {', '.join(unknown_unq)}."

        return None

    @staticmethod
    def _enforce_limit(expression: exp.Expression, max_rows: int) -> int:
        """Ensure the top-level query has a LIMIT <= max_rows."""
        limit_node = expression.args.get("limit")
        if limit_node is not None and isinstance(limit_node.expression, exp.Literal):
            try:
                requested = int(limit_node.expression.this)
                if 1 <= requested <= max_rows:
                    return requested
            except (ValueError, TypeError):
                pass

        expression.set("limit", exp.Limit(expression=exp.Literal.number(max_rows)))
        return max_rows


# Shared default validator instance
sql_validator = SQLValidator()
