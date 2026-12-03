"""Login page for QueryMind Streamlit UI (Phase 13)."""

import streamlit as st

from frontend.api_client import APIClientError, QueryMindAPIClient


def render_login_page(api: QueryMindAPIClient) -> None:
    """Render a clean enterprise login screen."""
    col_left, col_center, col_right = st.columns([1, 1.4, 1])

    with col_center:
        st.markdown("## 🧠 QueryMind")
        st.caption("Intelligent Database Copilot with Self-Correcting AI Agents")
        st.divider()

        with st.form("login_form"):
            username = st.text_input("Username", placeholder="e.g. admin or analyst")
            password = st.text_input("Password", type="password", placeholder="Enter password")
            submitted = st.form_submit_button("Sign In", use_container_width=True, type="primary")

        if submitted:
            if not username.strip() or not password:
                st.warning("Please enter both username and password.")
                return

            with st.spinner("Authenticating with FastAPI..."):
                try:
                    auth_data = api.login(username.strip(), password)
                    st.session_state["token"] = auth_data["access_token"]
                    st.session_state["user"] = {
                        "username": auth_data["username"],
                        "role": auth_data["role"],
                        "full_name": auth_data["full_name"],
                    }
                    st.success(f"Welcome, {auth_data['full_name']}!")
                    st.rerun()
                except APIClientError as exc:
                    st.error(str(exc))

        with st.expander("Demo Accounts (for testing RBAC)"):
            st.markdown(
                "- **Admin** (`admin` / `admin123`): Full read-only access to all 8 tables\n"
                "- **Analyst** (`analyst` / `analyst123`): Sales, Orders, Products, Payments (no HR)\n"
                "- **HR Viewer** (`hr_user` / `hr123`): Employees & Departments only"
            )
