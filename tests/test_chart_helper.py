"""Unit tests for Pandas + Plotly chart_helper (Phase 13)."""

from frontend.chart_helper import build_dataframe, create_auto_chart, extract_kpis


def test_extract_kpis_for_single_row_aggregation():
    df = build_dataframe(["completed_orders", "total_revenue"], [{"completed_orders": 17, "total_revenue": 59110.0}])
    kpis = extract_kpis(df)
    assert len(kpis) == 2
    assert kpis[0][0] == "Completed Orders"
    assert "59,110.00" in kpis[1][1]


def test_auto_chart_selects_line_for_monthly_data():
    df = build_dataframe(
        ["month", "revenue"],
        [{"month": "2025-01", "revenue": 7960.0}, {"month": "2025-02", "revenue": 1840.0}],
    )
    fig, note = create_auto_chart(df)
    assert fig is not None
    assert "Line Chart" in note


def test_auto_chart_selects_bar_for_categorical_data():
    df = build_dataframe(
        ["category_name", "total_revenue"],
        [{"category_name": "Electronics", "total_revenue": 30050.0}, {"category_name": "Furniture", "total_revenue": 17920.0}],
    )
    fig, note = create_auto_chart(df)
    assert fig is not None
    assert "Bar Chart" in note


def test_auto_chart_handles_empty_or_text_only_gracefully():
    empty_df = build_dataframe(["full_name"], [])
    fig_empty, note_empty = create_auto_chart(empty_df)
    assert fig_empty is None
    assert "Not enough rows" in note_empty

    text_df = build_dataframe(["full_name", "city"], [{"full_name": "A", "city": "NY"}, {"full_name": "B", "city": "LA"}])
    fig_text, note_text = create_auto_chart(text_df)
    assert fig_text is None
    assert "No numeric metric" in note_text
