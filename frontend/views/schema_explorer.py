"""Database Schema Explorer screen for QueryMind (Phase 13)."""

import pandas as pd
import streamlit as st

from frontend.api_client import APIClientError, QueryMindAPIClient


def render_schema_explorer(api: QueryMindAPIClient, token: str) -> None:
    """Display permitted tables, columns, keys, and relationships."""
    col_title, col_btn = st.columns([3, 1])
    with col_title:
        st.title("🗄️ Database Schema Explorer")
        st.caption("Live metadata discovered from MySQL, filtered by your RBAC role.")
    with col_btn:
        if st.button("🔄 Refresh Schema", use_container_width=True):
            with st.spinner("Refreshing schema from MySQL..."):
                try:
                    api.refresh_schema(token)
                    st.success("Schema refreshed!")
                except APIClientError as exc:
                    st.error(str(exc))

    try:
        schema_data = api.get_schema(token)
    except APIClientError as exc:
        st.error(str(exc))
        return

    tables = schema_data.get("tables", {})
    relationships = schema_data.get("relationships", [])

    m1, m2, m3 = st.columns(3)
    m1.metric("Your Role", schema_data.get("role", "unknown"))
    m2.metric("Accessible Tables", str(len(tables)))
    m3.metric("Relationships (FKs)", str(len(relationships)))

    st.divider()
    for table_name, table_info in tables.items():
        with st.expander(f"📁 Table: {table_name} ({len(table_info['columns'])} columns)", expanded=False):
            col_rows = []
            for col in table_info["columns"]:
                key_type = []
                if col.get("is_pk"):
                    key_type.append("PK")
                if col.get("is_fk"):
                    key_type.append("FK")
                col_rows.append(
                    {
                        "Column": col["name"],
                        "Type": col["type"],
                        "Nullable": "Yes" if col.get("nullable") else "No",
                        "Keys": ", ".join(key_type) if key_type else "-",
                    }
                )
            st.dataframe(pd.DataFrame(col_rows), use_container_width=True, hide_index=True)

    if relationships:
        st.subheader("🔗 Table Relationships")
        rel_df = pd.DataFrame(relationships)
        st.dataframe(rel_df, use_container_width=True, hide_index=True)
