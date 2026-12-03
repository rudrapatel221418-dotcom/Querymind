"""Settings & System Status screen for QueryMind (Phase 13)."""

import streamlit as st

from frontend.api_client import APIClientError, QueryMindAPIClient


def render_settings_page(api: QueryMindAPIClient, token: str) -> None:
    """Display backend health, RBAC permissions, and UI preferences."""
    st.title("⚙️ Settings & Permissions")
    st.caption("Configure backend connection, SQL approval workflow, and view RBAC access.")

    user = st.session_state.get("user", {})
    st.subheader("👤 Current User Profile")
    c1, c2, c3 = st.columns(3)
    c1.metric("Username", user.get("username", "-"))
    c2.metric("Full Name", user.get("full_name", "-"))
    c3.metric("RBAC Role", user.get("role", "-"))

    st.divider()
    st.subheader("🔌 FastAPI Backend Connection")
    new_url = st.text_input(
        "FastAPI Base URL",
        value=st.session_state.get("api_base_url", "http://127.0.0.1:8000"),
    )
    if st.button("Save & Check Health"):
        st.session_state["api_base_url"] = new_url.strip().rstrip("/")
        test_api = QueryMindAPIClient(base_url=st.session_state["api_base_url"])
        try:
            health = test_api.health()
            st.success(
                f"Status: {health['status']} | Business DB Connected: {health['business_db_connected']} | Gemini Configured: {health.get('gemini_configured', False)}"
            )
        except APIClientError as exc:
            st.error(str(exc))

    st.divider()
    st.subheader("🛡️ Permitted Tables for Your Role")
    try:
        schema = api.get_schema(token)
        allowed = schema.get("allowed_tables", [])
        st.write(", ".join(f"`{t}`" for t in allowed) if allowed else "No tables permitted.")
    except APIClientError as exc:
        st.error(str(exc))
