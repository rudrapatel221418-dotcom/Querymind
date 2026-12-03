"""Schema discovery routes for QueryMind (Phase 12)."""

from fastapi import APIRouter, Depends

from app.api.dependencies import get_current_user
from app.api.schemas import SchemaResponse
from app.database.schema_extractor import schema_manager
from app.security.auth_handler import UserAccount
from app.security.rbac import permission_checker


router = APIRouter(tags=["Schema"])


@router.get("/schema", response_model=SchemaResponse)
def get_schema(current_user: UserAccount = Depends(get_current_user)) -> SchemaResponse:
    """Retrieve database schema metadata permitted for the current user's role."""
    full_schema = schema_manager.get_schema()
    all_tables = list(full_schema.get("tables", {}).keys())
    allowed_tables = permission_checker.get_allowed_tables(current_user.role, all_tables)
    allowed_set = set(allowed_tables)

    filtered_tables = {
        tbl: info
        for tbl, info in full_schema["tables"].items()
        if tbl in allowed_set
    }
    filtered_rels = [
        rel
        for rel in full_schema["relationships"]
        if rel["from_table"] in allowed_set and rel["to_table"] in allowed_set
    ]
    description = schema_manager.format_schema_description(
        table_names=allowed_tables,
        schema=full_schema,
    )

    return SchemaResponse(
        role=current_user.role,
        allowed_tables=allowed_tables,
        schema_description=description,
        tables=filtered_tables,
        relationships=filtered_rels,
    )


@router.post("/schema/refresh")
def refresh_schema(current_user: UserAccount = Depends(get_current_user)) -> dict:
    """Refresh the cached database schema from MySQL."""
    refreshed = schema_manager.refresh_schema()
    all_tables = list(refreshed.get("tables", {}).keys())
    allowed = permission_checker.get_allowed_tables(current_user.role, all_tables)
    return {
        "status": "refreshed",
        "total_tables_discovered": len(all_tables),
        "permitted_tables": allowed,
    }
