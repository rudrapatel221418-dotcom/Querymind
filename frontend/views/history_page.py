"""Query History & Conversation History screen for QueryMind (Phase 13 & 14)."""

import pandas as pd
import streamlit as st

from frontend.api_client import APIClientError, QueryMindAPIClient


def render_history_page(api: QueryMindAPIClient, token: str) -> None:
    """Display user's query audit history, conversation threads, and usage analytics."""
    st.title("📜 History & Audit Logs")
    st.caption("Review past queries, execution timings, retries, and conversation threads.")

    tab_queries, tab_convs, tab_analytics = st.tabs(
        ["🔎 Query History", "💭 Conversation History", "📊 Usage Analytics"]
    )

    with tab_queries:
        history_items = []
        try:
            history_items = api.get_history(token, limit=100)
        except APIClientError as exc:
            st.error(str(exc))

        if not history_items:
            st.info("No queries executed yet in this session.")
        else:
            df = pd.DataFrame(history_items)[
                [
                    "timestamp",
                    "username",
                    "question",
                    "sql",
                    "success",
                    "row_count",
                    "retry_count",
                    "execution_time_ms",
                ]
            ]
            st.dataframe(df, use_container_width=True, hide_index=True)

    with tab_convs:
        conversations = []
        conv_error = False
        try:
            conversations = api.list_conversations(token)
        except APIClientError as exc:
            st.error(str(exc))
            conv_error = True

        if not conv_error and not conversations:
            st.info("No conversations found yet.")
        elif conversations:
            conv_options = {
                f"{c['title']} [{c.get('username') or 'user'}] ({c['conversation_id']}) — {c['message_count']} msgs": c["conversation_id"]
                for c in conversations
            }
            selected_label = st.selectbox("Select a Conversation", list(conv_options.keys()))
            selected_id = conv_options[selected_label]

            try:
                detail = api.get_conversation(token, selected_id)
                messages = detail.get("messages", [])
                if not messages:
                    st.info("This conversation has no messages yet.")
                else:
                    for msg in messages:
                        with st.chat_message(msg["role"]):
                            st.write(msg["content"])
                            if msg.get("sql"):
                                st.code(msg["sql"], language="sql")
            except APIClientError as exc:
                st.error(str(exc))

    with tab_analytics:
        stats = None
        try:
            stats = api.get_analytics(token)
        except APIClientError as exc:
            st.error(str(exc))

        if stats is not None:
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Total Queries", str(stats.get("total_queries", 0)))
            m2.metric("Successful", str(stats.get("successful_queries", 0)))
            m3.metric("Failed", str(stats.get("failed_queries", 0)))
            m4.metric("Avg Time", f"{stats.get('avg_execution_time_ms', 0.0)} ms")

            top_tables = stats.get("most_frequently_accessed_tables", [])
            if top_tables:
                st.markdown("#### Most Frequently Accessed Tables")
                st.bar_chart(pd.DataFrame(top_tables).set_index("table"))

            activity = stats.get("query_activity_over_time", [])
            if activity:
                st.markdown("#### Query Activity Over Time")
                st.line_chart(pd.DataFrame(activity).set_index("date"))
