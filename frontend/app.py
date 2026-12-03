"""
Main Streamlit entry point for QueryMind (Phase 13).

Run with:
    streamlit run frontend/app.py
"""

import os
import sys
from pathlib import Path

import streamlit as st

# Ensure project root is on sys.path when launched via `streamlit run frontend/app.py`
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from frontend.api_client import QueryMindAPIClient  # noqa: E402
from frontend.views.chat_dashboard import render_chat_dashboard  # noqa: E402
from frontend.views.history_page import render_history_page  # noqa: E402
from frontend.views.login_page import render_login_page  # noqa: E402
from frontend.views.schema_explorer import render_schema_explorer  # noqa: E402
from frontend.views.settings_page import render_settings_page  # noqa: E402


st.set_page_config(
    page_title="QueryMind – AI Database Copilot",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _init_session_state() -> None:
    """Initialize default Streamlit session state keys."""
    defaults = {
        "api_base_url": os.getenv("API_BASE_URL", "http://127.0.0.1:8000"),
        "token": None,
        "user": None,
        "active_conversation_id": None,
        "chat_turns": [],
        "pending_preview": None,
        "require_sql_approval": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def main() -> None:
    """Render either the Login screen or the authenticated QueryMind workspace."""
    _init_session_state()
    api = QueryMindAPIClient(base_url=st.session_state["api_base_url"])

    if not st.session_state["token"]:
        render_login_page(api)
        return

    user = st.session_state.get("user") or {}

    # Sidebar Navigation
    with st.sidebar:
        st.markdown("## 🧠 QueryMind")
        st.caption(f"Signed in as **{user.get('full_name', '')}** (`{user.get('role', '')}`)")
        st.divider()

        page = st.radio(
            "Navigation",
            [
                "💬 AI Chat & Analytics",
                "🗄️ Schema Explorer",
                "📜 History & Audit Logs",
                "⚙️ Settings",
            ],
            label_visibility="collapsed",
        )

        st.divider()
        if st.button("🚪 Sign Out", use_container_width=True):
            for key in ("token", "user", "active_conversation_id", "chat_turns", "pending_preview"):
                st.session_state[key] = None if key != "chat_turns" else []
            st.rerun()

    token = st.session_state["token"]
    if page == "💬 AI Chat & Analytics":
        render_chat_dashboard(api, token)
    elif page == "🗄️ Schema Explorer":
        render_schema_explorer(api, token)
    elif page == "📜 History & Audit Logs":
        render_history_page(api, token)
    elif page == "⚙️ Settings":
        render_settings_page(api, token)


if __name__ == "__main__":
    main()
