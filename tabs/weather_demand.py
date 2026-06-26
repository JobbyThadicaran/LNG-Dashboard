import streamlit as st
import plotly.graph_objects as go
from data.noaa_client import get_hdd_data, get_hdd_summary, MONTHLY_HDD_NORMALS

# Industry rule of thumb: every 10 HDD above normal = ~2 Bcf/day extra gas burn
BCF_PER_10_HDD = 2.0


def render():
    st.markdown("### Weather & Demand")
    st.caption(
        "HDD from NOAA CDO — 5 US stations averaged (NYC, Chicago, Boston, Atlanta, Dallas). "
        "Climate normals: NOAA 1991-2020 baseline."
    )

    hh_df = get_hdd_data(days=40)
    current, normal, deviation, uplift = get_hdd_summary(hh_df)

    # Summary metrics first
    _show_metrics(current, normal, deviation, uplift)
    st.markdown("---")

    # HDD bar chart
    _show_hdd_chart(hh_df)

    # Interpretation
    _show_demand_text(deviation, uplift)


def _show_metrics(current, normal, deviation, uplift):
    """Four quick-look KPIs at the top of the tab."""
    delta = f"+{deviation}" if deviation > 0 else str(deviation)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("7-Day Avg HDD", f"{current}", help="Observed heating degree days (base 65°F)")
    col2.metric("Climate Normal", f"{normal}", help="NOAA 1991-2020 monthly average HDD/day")
    col3.metric("Deviation", f"{delta} HDD", delta=delta,
                help="Positive = colder than normal = more gas burn")
    col4.metric("Implied Demand Uplift", f"+{uplift:.1f} Bcf/d" if uplift > 0 else "None",
                help=f"Every 10 HDD above normal ≈ {BCF_PER_10_HDD} Bcf/day incremental burn")


def _show_hdd_chart(df):
    """
    Bar chart of daily HDD over the past 40 days.
    Bars are coloured by whether the day was above or below normal.
    The climate normal is overlaid as a step line.
    """
    bar_colours = []
    for _, row in df.iterrows():
        if row["hdd"] > row["hdd_normal"] * 1.15:
            bar_colours.append("#ff4b4b")   # much colder than normal
        elif row["hdd"] > row["hdd_normal"]:
            bar_colours.append("#ffa500")   # slightly colder
        else:
            bar_colours.append("#4fa3f7")   # at or below normal

    fig = go.Figure()

    fig.add_trace(go.Bar(
        x=df["date"],
        y=df["hdd"],
        name="Observed HDD",
        marker_color=bar_colours,
    ))

    fig.add_trace(go.Scatter(
        x=df["date"],
        y=df["hdd_normal"],
        name="Climate Normal",
        line=dict(color="#00d084", width=2, dash="dash"),
        mode="lines",
    ))

    fig.update_layout(
        template="plotly_dark",
        title="Daily HDD — Observed vs Climate Normal",
        yaxis_title="Heating Degree Days (base 65°F)",
        plot_bgcolor="#0e1117",
        paper_bgcolor="#0e1117",
        hovermode="x unified",
        legend=dict(orientation="h", y=1.1),
        height=380,
        margin=dict(l=10, r=10, t=50, b=10),
    )

    st.plotly_chart(fig, use_container_width=True)


def _show_demand_text(deviation, uplift):
    """
    Auto-generated 2-sentence text interpreting the HDD deviation.
    The implied uplift calculation is shown explicitly so the reader can verify it.
    """
    if deviation >= 5:
        verdict = "significantly colder than seasonal norms"
        direction = "bullish for Henry Hub"
    elif deviation > 0:
        verdict = "modestly above seasonal norms"
        direction = "slightly supportive of prices"
    elif deviation > -5:
        verdict = "in line with seasonal norms"
        direction = "broadly neutral for gas prices"
    else:
        verdict = "materially warmer than seasonal norms"
        direction = "bearish for gas demand"

    uplift_text = (
        f"Applying the 10-HDD = {BCF_PER_10_HDD} Bcf/day rule of thumb, "
        f"the deviation implies **+{uplift:.1f} Bcf/day** incremental gas burn above baseline."
        if uplift > 0
        else f"With HDD at or below normal, there is no incremental demand uplift from weather."
    )

    text = (
        f"Current US temperatures are **{verdict}**, with a 7-day average HDD deviation of "
        f"**{deviation:+.1f}** from the NOAA 1991-2020 baseline — which is **{direction}**. "
        f"{uplift_text}"
    )

    st.markdown(
        f"""
        <div style='background:#1a1f2e; border-left:4px solid #4fa3f7;
                    border-radius:6px; padding:16px 20px; margin-top:8px;'>
            <p style='color:#8892a4; font-size:11px; letter-spacing:1.5px;
                      text-transform:uppercase; margin-bottom:6px;'>Demand Interpretation</p>
            <p style='color:#c8d6e5; font-size:14px; line-height:1.7; margin:0;'>{text}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
