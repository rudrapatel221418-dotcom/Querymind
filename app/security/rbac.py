"""
Role-Based Access Control (RBAC) SQL permission checker for QueryMind (Phase 8).

Purpose:
    Defines which tables and columns each user role may access and verifies
    parsed SQL references against those permissions before execution.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set


@dataclass(frozen=True)
class RolePermissions:
    """Defines allowed tables and optionally restricted columns for a role."""

    role_name: str
    allowed_tables: Optional[Set[str]] = None  # None means all business tables allowed
    denied_columns: Dict[str, Set[str]] = field(default_factory=dict)


# Default role definitions (can be extended from DB in Phase 10/Auth)
DEFAULT_ROLES: Dict[str, RolePermissions] = {
    "admin": RolePermissions(
        role_name="admin",
        allowed_tables=None,  # Full read-only access to all business tables
        denied_columns={},
    ),
    "analyst": RolePermissions(
        role_name="analyst",
        allowed_tables={
            "customers",
            "orders",
            "order_items",
            "products",
            "categories",
            "payments",
        },
        denied_columns={"customers": {"email", "phone"}},  # Protect customer PII
    ),
    "hr_viewer": RolePermissions(
        role_name="hr_viewer",
        allowed_tables={"employees", "departments"},
        denied_columns={},
    ),
    "viewer": RolePermissions(
        role_name="viewer",
        allowed_tables={"products", "categories"},
        denied_columns={},
    ),
}


class SQLPermissionChecker:
    """Checks whether a user role is permitted to access referenced tables and columns."""

    def __init__(self, roles: Optional[Dict[str, RolePermissions]] = None) -> None:
        self.roles = roles or DEFAULT_ROLES

    def get_allowed_tables(self, role_name: str, all_tables: List[str]) -> List[str]:
        """Return the list of tables a given role is allowed to see."""
        role = self.roles.get(role_name)
        if role is None:
            return []
        if role.allowed_tables is None:
            return list(all_tables)
        return [t for t in all_tables if t in role.allowed_tables]

    def check_permissions(
        self,
        role_name: str,
        referenced_tables: Set[str],
        qualified_columns: Dict[str, Set[str]],
        unqualified_columns: Set[str],
    ) -> Optional[str]:
        """
        Verify table and column access for a role.

        Returns:
            None if permitted, or a clear rejection reason string if denied.
        """
        role = self.roles.get(role_name)
        if role is None:
            return f"Access denied: unknown role '{role_name}'."

        # 1. Check table-level permissions
        if role.allowed_tables is not None:
            forbidden_tables = sorted(referenced_tables - role.allowed_tables)
            if forbidden_tables:
                return (
                    f"Access denied for role '{role_name}': "
                    f"not permitted to query table(s): {', '.join(forbidden_tables)}."
                )

        # 2. Check column-level restrictions
        if role.denied_columns:
            for table, cols in qualified_columns.items():
                blocked = role.denied_columns.get(table, set())
                hit = sorted(cols & blocked)
                if hit:
                    return (
                        f"Access denied for role '{role_name}': "
                        f"restricted column(s) on '{table}': {', '.join(hit)}."
                    )

            for table in referenced_tables:
                blocked = role.denied_columns.get(table, set())
                hit = sorted(unqualified_columns & blocked)
                if hit:
                    return (
                        f"Access denied for role '{role_name}': "
                        f"restricted column(s): {', '.join(hit)}."
                    )

        return None


permission_checker = SQLPermissionChecker()
