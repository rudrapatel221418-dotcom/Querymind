"""
Main Dashboard & AI Chat Interface for QueryMind (Phase 13).

Includes:
    - Natural-language chat input & conversation history
    - SQL Preview with validation status & optional approval step before execution
    - Query execution results table & KPI cards
    - Plain-English SQL explanation & grounded result explanation
    - Automatic Plotly visualizations
"""

from typing import Any, Dict

import streamlit as st

from frontend.api_client import APIClientError, QueryMindAPIClient
from frontend.chart_helper import build_dataframe, create_auto_chart, extract_kpis


QUICK_PROMPTS = [
    "Show the top 5 customers by purchase amount.",
    "Calculate monthly revenue for completed orders in 2025.",
    "Show total sales revenue by product category.",
    "Find customers who have never placed an order.",
]


def _render_result_panel(result: Dict[str, Any], key_prefix: str) -> None:
    """Render SQL preview, validation/execution status, table, explanations, and chart."""
    sql = result.get("sql")
    success = result.get("success", False)
    retries = result.get("retry_count", 0)
    exec_ms = result.get("execution_time_ms", 0.0)
    err = result.get("error_message")

    # 1. Status badges
    col_s1, col_s2, col_s3 = st.columns(3)
    col_s1.metric("Execution Status", "Success" if success else "Failed")
    col_s2.metric("Self-Correction Retries", str(retries))
    col_s3.metric("Execution Time", f"{exec_ms} ms")

    if err and not success:
        st.error(f"Error: {err}")

    # 2. SQL Preview
    if sql:
        with st.expander("Generated & Validated SQL", expanded=True):
            st.code(sql, language="sql")
            if result.get("reasoning"):
                st.caption(f"AI Reasoning: {result['reasoning']}")

    if not success:
        return

    # 3. Results DataFrame + KPIs
    columns = result.get("columns", [])
    rows = result.get("rows", [])
    df = build_dataframe(columns, rows)

    kpis = extract_kpis(df)
    if kpis:
        kpi_cols = st.columns(len(kpis))
        for idx, (label, val) in enumerate(kpis):
            kpi_cols[idx].metric(label, val)

    tab_table, tab_chart, tab_explain = st.tabs(
        ["📋 Query Results", "📊 Visualization", "💡 Explanations"]
    )

    with tab_table:
        if df.empty:
            st.info("Query succeeded and returned 0 matching rows.")
        else:
            st.dataframe(df, use_container_width=True, hide_index=True)

    with tab_chart:
        chart_type = st.selectbox(
            "Chart Type",
            ["Auto", "Bar", "Line", "Pie"],
            key=f"{key_prefix}_chart_type",
        )
        fig, chart_note = create_auto_chart(df, preferred_type=chart_type)
        if fig is not None:
            st.caption(chart_note)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info(chart_note)

    with tab_explain:
        sql_exp = result.get("sql_explanation")
        res_exp = result.get("result_explanation")

        if sql_exp:
            st.markdown("#### 🔍 SQL Explanation")
            st.write(sql_exp.get("summary", ""))
            st.markdown(
                f"- **Tables:** `{', '.join(sql_exp.get('tables_accessed', []))}`\n"
                f"- **JOINs:** {sql_exp.get('join_explanation', 'None')}\n"
                f"- **Aggregation:** {sql_exp.get('aggregation_explanation', 'None')}\n"
                f"- **Filtering & Sorting:** {sql_exp.get('filtering_and_sorting', 'None')}"
            )

        if res_exp:
            st.markdown("#### 📈 Result Summary")
            ai_interp = res_exp.get("ai_interpretation", {})
            st.success(ai_interp.get("business_summary", ""))
            for finding in ai_interp.get("main_findings", []):
                st.markdown(f"- {finding}")
            if ai_interp.get("numerical_observations"):
                st.caption(f"Numbers: {ai_interp['numerical_observations']}")


def render_chat_dashboard(api: QueryMindAPIClient, token: str) -> None:
    """Render the main AI chat, SQL preview/approval, and analytics dashboard."""
    st.title("💬 AI Database Copilot")
    st.caption("Ask questions in plain English. QueryMind generates, validates, executes, and explains MySQL queries.")

    # Ensure an active conversation exists
    if not st.session_state.get("active_conversation_id"):
        try:
            conv = api.create_conversation(token, title="Interactive Session")
            st.session_state["active_conversation_id"] = conv["conversation_id"]
        except APIClientError as exc:
            st.error(str(exc))
            return

    # Controls bar
    ctrl_col1, ctrl_col2 = st.columns([2, 1])
    with ctrl_col1:
        require_approval = st.toggle(
            "Review & approve SQL before execution",
            value=st.session_state.get("require_sql_approval", False),
            help="When enabled, QueryMind previews and validates the SQL first and waits for your approval.",
        )
        st.session_state["require_sql_approval"] = require_approval
    with ctrl_col2:
        if st.button("➕ New Conversation", use_container_width=True):
            try:
                conv = api.create_conversation(token, title="New Chat")
                st.session_state["active_conversation_id"] = conv["conversation_id"]
                st.session_state["chat_turns"] = []
                st.session_state["pending_preview"] = None
                st.rerun()
            except APIClientError as exc:
                st.error(str(exc))

    # Quick sample questions
    st.markdown("**Try a sample question:**")
    q_cols = st.columns(len(QUICK_PROMPTS))
    for i, sample_q in enumerate(QUICK_PROMPTS):
        if q_cols[i].button(sample_q, key=f"quick_q_{i}", use_container_width=True):
            st.session_state["draft_question"] = sample_q

    # Render past chat turns in this session
    for idx, turn in enumerate(st.session_state.get("chat_turns", [])):
        with st.chat_message("user"):
            st.write(turn["question"])
        with st.chat_message("assistant"):
            _render_result_panel(turn["result"], key_prefix=f"turn_{idx}")

    # Pending SQL approval preview (when require_approval is ON)
    pending = st.session_state.get("pending_preview")
    if pending:
        st.info("SQL Preview Ready — Review and approve before execution:")
        st.code(pending.get("validated_sql") or pending.get("generated_sql", ""), language="sql")
        if pending.get("is_valid"):
            st.success(
                f"SQLGlot Validation Passed | Tables: {', '.join(pending.get('referenced_tables', []))}"
            )
            col_app, col_can = st.columns(2)
            if col_app.button("✅ Approve & Execute SQL", type="primary", use_container_width=True):
                with st.spinner("Executing approved SQL and generating explanations..."):
                    try:
                        approved_sql = pending["validated_sql"]
                        exec_res = api.execute_sql(
                            token,
                            approved_sql,
                            question=pending["question"],
                            conversation_id=st.session_state.get("active_conversation_id"),
                        )
                        sql_exp = api.explain_sql(token, approved_sql).get("explanation")
                        res_exp = api.explain_results(
                            token,
                            pending["question"],
                            exec_res.get("columns", []),
                            exec_res.get("rows", []),
                        ).get("explanation")
                        combined = {
                            **exec_res,
                            "sql": approved_sql,
                            "reasoning": pending.get("reasoning", ""),
                            "retry_count": 0,
                            "sql_explanation": sql_exp,
                            "result_explanation": res_exp,
                        }
                        st.session_state["chat_turns"].append(
                            {"question": pending["question"], "result": combined}
                        )
                        st.session_state["pending_preview"] = None
                        st.rerun()
                    except APIClientError as exc:
                        st.error(str(exc))
            if col_can.button("❌ Cancel", use_container_width=True):
                st.session_state["pending_preview"] = None
                st.rerun()
        else:
            st.error(f"SQLGlot Validation Rejected: {pending.get('rejection_reason')}")
            if st.button("Dismiss"):
                st.session_state["pending_preview"] = None
                st.rerun()

    # Question Input Form
    with st.form("ask_question_form", clear_on_submit=True):
        default_text = st.session_state.pop("draft_question", "")
        question = st.text_input(
            "Ask a business question about your data:",
            value=default_text,
            placeholder="e.g. Show monthly revenue by region in 2025",
        )
        send_clicked = st.form_submit_button("🚀 Send", type="primary")

    if send_clicked and question.strip():
        conv_id = st.session_state["active_conversation_id"]
        if require_approval:
            with st.spinner("Generating & validating SQL preview..."):
                try:
                    preview = api.generate_sql_preview(token, question.strip(), conv_id)
                    st.session_state["pending_preview"] = preview
                    st.rerun()
                except APIClientError as exc:
                    st.error(str(exc))
        else:
            with st.spinner("Running QueryMind AI Agent..."):
                try:
                    result = api.ask_query(
                        token=token,
                        question=question.strip(),
                        conversation_id=conv_id,
                        include_explanation=True,
                    )
                    st.session_state["chat_turns"].append(
                        {"question": question.strip(), "result": result}
                    )
                    st.rerun()
                except APIClientError as exc:
                    st.error(str(exc))
