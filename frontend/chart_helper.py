"""
Automatic Pandas + Plotly visualization helper for QueryMind (Phase 13).

Purpose:
    Inspects query result DataFrames and automatically builds appropriate
    Plotly charts (Line, Bar, Pie, Scatter) and summary KPI cards, while
    handling empty or text-only datasets gracefully.
"""

from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


DATE_COLUMN_HINTS = ("date", "month", "year", "quarter", "week", "day", "time")


def build_dataframe(columns: List[str], rows: List[Dict[str, Any]]) -> pd.DataFrame:
    """Convert JSON rows into a Pandas DataFrame with numeric coercion."""
    if not rows:
        return pd.DataFrame(columns=columns)
    df = pd.DataFrame(rows)
    for col in df.columns:
        if df[col].dtype == object or str(df[col].dtype) == "str":
            # Convert numeric strings without breaking text columns (Pandas 2 & 3 safe)
            try:
                df[col] = pd.to_numeric(df[col], errors="raise")
            except (ValueError, TypeError):
                pass
    return df


def extract_kpis(df: pd.DataFrame) -> List[Tuple[str, str]]:
    """Extract up to 3 meaningful KPI (label, value) pairs from a DataFrame."""
    if df.empty:
        return []

    numeric_cols = [
        c for c in df.columns
        if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])
    ]
    kpis: List[Tuple[str, str]] = []

    # Single-row aggregate result (e.g. COUNT, AVG, SUM)
    if len(df) == 1 and numeric_cols:
        for col in numeric_cols[:3]:
            val = df[col].iloc[0]
            label = col.replace("_", " ").title()
            kpis.append((label, f"{val:,.2f}" if isinstance(val, float) else f"{val:,}"))
        return kpis

    # Multi-row result: show total rows + sum/max of first non-ID numeric metric
    kpis.append(("Returned Rows", f"{len(df):,}"))
    metric_cols = [c for c in numeric_cols if not c.lower().endswith("_id")]
    if metric_cols:
        primary = metric_cols[0]
        label = primary.replace("_", " ").title()
        kpis.append((f"Total {label}", f"{df[primary].sum():,.2f}"))
        kpis.append((f"Max {label}", f"{df[primary].max():,.2f}"))
    return kpis[:3]


def create_auto_chart(
    df: pd.DataFrame,
    preferred_type: str = "Auto",
) -> Tuple[Optional[go.Figure], str]:
    """
    Choose and build the best Plotly figure for the given DataFrame.

    Returns:
        (fig, description_or_reason)
    """
    if df.empty or len(df) < 2:
        return None, "Not enough rows to render a chart (minimum 2 rows required)."

    numeric_cols = [
        c for c in df.columns
        if pd.api.types.is_numeric_dtype(df[c])
        and not pd.api.types.is_bool_dtype(df[c])
        and not c.lower().endswith("_id")
    ]
    if not numeric_cols:
        return None, "No numeric metric columns found to plot."

    y_col = numeric_cols[0]
    non_numeric_cols = [c for c in df.columns if c not in numeric_cols and not c.lower().endswith("_id")]
    date_cols = [
        c for c in df.columns
        if any(hint in c.lower() for hint in DATE_COLUMN_HINTS)
    ]

    # 1. Explicit chart override if user picked one
    if preferred_type == "Bar" and non_numeric_cols:
        x_col = non_numeric_cols[0]
        fig = px.bar(df.head(25), x=x_col, y=y_col, text_auto=".2s", template="plotly_white")
        fig.update_layout(margin=dict(t=30, b=20, l=20, r=20))
        return fig, f"Bar chart of {y_col} by {x_col}"

    if preferred_type == "Line" and (date_cols or non_numeric_cols):
        x_col = date_cols[0] if date_cols else non_numeric_cols[0]
        fig = px.line(df, x=x_col, y=y_col, markers=True, template="plotly_white")
        fig.update_layout(margin=dict(t=30, b=20, l=20, r=20))
        return fig, f"Line trend of {y_col} over {x_col}"

    if preferred_type == "Pie" and non_numeric_cols and (df[y_col] >= 0).all():
        x_col = non_numeric_cols[0]
        fig = px.pie(df.head(10), names=x_col, values=y_col, hole=0.4, template="plotly_white")
        fig.update_layout(margin=dict(t=30, b=20, l=20, r=20))
        return fig, f"Distribution of {y_col} by {x_col}"

    # 2. Automatic heuristic selection
    if date_cols:
        x_col = date_cols[0]
        fig = px.line(df, x=x_col, y=y_col, markers=True, template="plotly_white")
        fig.update_layout(margin=dict(t=30, b=20, l=20, r=20))
        return fig, f"Auto-selected Line Chart ({y_col} over {x_col})"

    if non_numeric_cols:
        x_col = non_numeric_cols[0]
        if df[x_col].nunique() <= 25:
            fig = px.bar(df.head(25), x=x_col, y=y_col, text_auto=".2s", template="plotly_white")
            fig.update_layout(margin=dict(t=30, b=20, l=20, r=20))
            return fig, f"Auto-selected Bar Chart ({y_col} by {x_col})"

    if len(numeric_cols) >= 2:
        fig = px.scatter(df, x=numeric_cols[0], y=numeric_cols[1], template="plotly_white")
        fig.update_layout(margin=dict(t=30, b=20, l=20, r=20))
        return fig, f"Auto-selected Scatter Plot ({numeric_cols[1]} vs {numeric_cols[0]})"

    return None, "Dataset is text-heavy or has too many unique categories for a chart."
