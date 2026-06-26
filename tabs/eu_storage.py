import streamlit as st
import plotly.graph_objects as go
import pandas as pd
from data.gie_client import (
    get_all_countries_storage,
    get_eu_aggregate,
    get_days_of_cover,
    COUNTRIES,
    EU_2021_LOW_PCT,
)

# Average EU-wide storage fill at this time of year over the past 5 seasons.
# Used as the seasonal normal reference line. We derive this from the GIE data
# where available; otherwise use this hardcoded proxy.
FIVE_YEAR_AVG_PCT = 68.0

# Country colours for the breakdown bar chart
COUNTRY_COLOURS = {
    "Germany":     "#4fa3f7",
    "Italy":       "#00d084",
    "France":      "#ffd700",
    "Netherlands": "#ff9f43",
    "Austria":     "#a29bfe",
}


def render():
    st.markdown("### European Gas Storage")
    st.caption("Data sourced from GIE AGSI+ (Gas Infrastructure Europe). Updated daily.")

    all_df = get_all_countries_storage()

    if all_df.empty:
        st.error("Could not load GIE storage data.")
        return

    # Top-level metrics
    _show_summary_metrics(all_df)
    st.markdown("---")

    # EU aggregate chart vs seasonal reference
    eu_df = get_eu_aggregate()
    _show_aggregate_chart(eu_df)

    # Country breakdown
    _show_country_breakdown(all_df)


def _show_summary_metrics(df):
    """Display the most recent EU-aggregate fill % and days of cover."""
    latest_date = df["date"].max()
    latest = df[df["date"] == latest_date]

    if latest.empty:
        return

    # Weighted average fill across all countries
    total_gas = latest["gas_twh"].sum()
    total_cap  = latest["capacity_twh"].sum()
    eu_fill = round((total_gas / total_cap * 100) if total_cap > 0 else latest["fill_pct"].mean(), 1)

    days_cover = get_days_of_cover(total_gas)

    # Delta vs 5-year seasonal average
    delta = round(eu_fill - FIVE_YEAR_AVG_PCT, 1)
    delta_label = f"+{delta}%" if delta >= 0 else f"{delta}%"

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("EU-5 Fill Level", f"{eu_fill:.1f}%", delta=delta_label,
                help="Weighted average across DE, IT, FR, NL, AT")
    col2.metric("5yr Seasonal Avg", f"{FIVE_YEAR_AVG_PCT}%")
    col3.metric("2021 Crisis Low", f"{EU_2021_LOW_PCT}%",
                help="October 2021 — pre-Ukraine energy crisis stress level")
    col4.metric("Days of Cover", f"{days_cover}d",
                help="Current storage / 3.5 TWh/day average winter withdrawal")


def _show_aggregate_chart(eu_df):
    """
    Plot the EU aggregate fill % with seasonal reference and 2021 low.
    """
    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=eu_df["date"],
        y=eu_df["eu_fill_pct"],
        name="Current Season",
        line=dict(color="#4fa3f7", width=2.5),
        fill="tozeroy",
        fillcolor="rgba(79,163,247,0.08)",
    ))

    # Flat reference lines
    fig.add_hline(
        y=FIVE_YEAR_AVG_PCT,
        line_dash="dash", line_color="#00d084",
        annotation_text="5yr Seasonal Avg", annotation_position="top right",
    )
    fig.add_hline(
        y=EU_2021_LOW_PCT,
        line_dash="dot", line_color="#ff4b4b",
        annotation_text="2021 Crisis Low (26%)", annotation_position="bottom right",
    )

    fig.update_layout(
        template="plotly_dark",
        title="EU-5 Gas Storage Fill — Past 90 Days",
        yaxis_title="Fill %",
        yaxis=dict(range=[0, 105]),
        plot_bgcolor="#0e1117",
        paper_bgcolor="#0e1117",
        hovermode="x unified",
        height=360,
        margin=dict(l=10, r=10, t=50, b=10),
    )

    st.plotly_chart(fig, use_container_width=True)


def _show_country_breakdown(df):
    """Bar chart showing the latest fill % for each tracked country."""
    st.markdown("#### Country Breakdown (Latest)")

    latest_date = df["date"].max()
    latest = df[df["date"] == latest_date].copy()

    if latest.empty:
        return

    # Sort from highest to lowest fill
    latest = latest.sort_values("fill_pct", ascending=True)

    colours = [COUNTRY_COLOURS.get(c, "#aaa") for c in latest["country"]]

    fig = go.Figure(go.Bar(
        x=latest["fill_pct"],
        y=latest["country"],
        orientation="h",
        marker_color=colours,
        text=[f"{v:.1f}%" for v in latest["fill_pct"]],
        textposition="outside",
    ))

    fig.add_vline(x=FIVE_YEAR_AVG_PCT, line_dash="dash", line_color="#00d084",
                  annotation_text="5yr avg")

    fig.update_layout(
        template="plotly_dark",
        title=f"Storage Fill by Country — {latest_date.strftime('%d %b %Y')}",
        xaxis_title="Fill %",
        xaxis=dict(range=[0, 110]),
        plot_bgcolor="#0e1117",
        paper_bgcolor="#0e1117",
        height=280,
        margin=dict(l=10, r=10, t=50, b=10),
    )

    st.plotly_chart(fig, use_container_width=True)
