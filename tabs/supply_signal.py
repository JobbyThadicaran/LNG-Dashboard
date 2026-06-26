import streamlit as st
import plotly.graph_objects as go
import pandas as pd
from data.eia_client import get_feedgas_by_facility, TERMINALS

# If any single facility drops more than this percentage in one day, flag it red
DROP_THRESHOLD = 0.15   # 15%

# One colour per terminal — chosen to be distinct on a dark background
TERMINAL_COLOURS = {
    "Sabine Pass":    "#4fa3f7",
    "Freeport":       "#00d084",
    "Corpus Christi": "#ffd700",
    "Cameron":        "#ff9f43",
    "Calcasieu Pass": "#a29bfe",
    "Cove Point":     "#fd79a8",
}


def render():
    st.markdown("### US LNG Feed Gas Signal")
    st.caption(
        "EIA monthly export data disaggregated by terminal nameplate capacity. "
        "True daily nominations are a paid data product (Genscape/Platts)."
    )

    df = get_feedgas_by_facility(days=35)

    if df.empty:
        st.error("Could not load feed gas data.")
        return

    # Summary metrics at the top
    _show_summary_metrics(df)
    st.markdown("---")

    # Stacked bar chart + 7-day MA trend line
    _show_stacked_bar(df)

    # Alert section for large day-on-day drops
    _show_dod_alerts(df)


def _show_summary_metrics(df):
    """Show today's total and the 7-day average send-out."""
    latest_date = df["date"].max()
    today_total = df[df["date"] == latest_date]["volume"].sum()

    # 7-day rolling total
    daily_totals = df.groupby("date")["volume"].sum().reset_index()
    avg_7d = daily_totals["volume"].tail(7).mean()

    col1, col2, col3 = st.columns(3)
    col1.metric("Today's Total Send-out", f"{today_total:.1f} Bcf/d")
    col2.metric("7-Day Rolling Average", f"{avg_7d:.1f} Bcf/d")
    col3.metric("Facilities Tracked", len(TERMINALS))


def _show_stacked_bar(df):
    """
    Stacked bar chart: one bar per day, one stack per facility.
    Overlays the 7-day rolling average as a line.
    """
    # Sort facilities consistently
    facility_order = list(TERMINALS.keys())
    dates = sorted(df["date"].unique())

    fig = go.Figure()

    for facility in facility_order:
        fac_df = df[df["facility"] == facility].sort_values("date")
        fig.add_trace(go.Bar(
            x=fac_df["date"],
            y=fac_df["volume"],
            name=facility,
            marker_color=TERMINAL_COLOURS.get(facility, "#aaa"),
        ))

    # Compute and overlay 7-day rolling average across all facilities
    daily_totals = df.groupby("date")["volume"].sum().reset_index().sort_values("date")
    daily_totals["ma7"] = daily_totals["volume"].rolling(7, min_periods=1).mean()

    fig.add_trace(go.Scatter(
        x=daily_totals["date"],
        y=daily_totals["ma7"],
        name="7-Day MA (Total)",
        line=dict(color="#ffffff", width=2.5, dash="dot"),
        mode="lines",
    ))

    fig.update_layout(
        barmode="stack",
        template="plotly_dark",
        title="US LNG Feed Gas by Terminal — Last 35 Days",
        yaxis_title="Bcf/day",
        plot_bgcolor="#0e1117",
        paper_bgcolor="#0e1117",
        hovermode="x unified",
        legend=dict(orientation="h", y=1.12, x=0),
        height=420,
        margin=dict(l=10, r=10, t=60, b=10),
    )

    st.plotly_chart(fig, use_container_width=True)


def _show_dod_alerts(df):
    """
    Check each facility for a day-on-day drop exceeding 15%.
    If found, show a red alert card. If all clear, show a green status.
    """
    alerts = []

    for facility in TERMINALS:
        fac_df = df[df["facility"] == facility].sort_values("date").tail(2)
        if len(fac_df) < 2:
            continue

        prev_vol = fac_df.iloc[0]["volume"]
        curr_vol = fac_df.iloc[1]["volume"]

        if prev_vol > 0:
            change = (curr_vol - prev_vol) / prev_vol
            if change <= -DROP_THRESHOLD:
                alerts.append({
                    "facility": facility,
                    "prev": prev_vol,
                    "curr": curr_vol,
                    "change_pct": change * 100,
                })

    st.markdown("#### Day-on-Day Alerts")

    if not alerts:
        st.markdown(
            "<div style='background:#00d08422; border:1px solid #00d084; border-radius:6px;"
            "padding:12px 16px; color:#00d084;'>✅ No facility dropped more than 15% overnight."
            "</div>",
            unsafe_allow_html=True,
        )
    else:
        for alert in alerts:
            st.markdown(
                f"""
                <div style='background:#ff4b4b22; border:1px solid #ff4b4b; border-radius:6px;
                            padding:12px 16px; margin-bottom:8px;'>
                    <strong style='color:#ff4b4b;'>⚠️ {alert['facility']}</strong>
                    <span style='color:#c8d6e5;'>
                        dropped {abs(alert['change_pct']):.1f}% overnight
                        ({alert['prev']:.2f} → {alert['curr']:.2f} Bcf/d)
                    </span>
                </div>
                """,
                unsafe_allow_html=True,
            )
