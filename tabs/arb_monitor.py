import streamlit as st
import plotly.graph_objects as go
from data.prices_client import get_all_prices, get_current_spread

# Freight cost assumption: $1.80/MMBtu is typical for a standard LNG voyage.
# This is the breakeven margin a trader needs before routing a cargo to Asia vs Europe.
FREIGHT = 1.80

# Spread thresholds for the traffic light signal
RED_THRESHOLD   = 3.50   # Strong Asia economics — cargoes clearly go East
AMBER_THRESHOLD = 2.00   # Marginal — depends on ship availability and credit


def render():
    st.markdown("### Arbitrage Monitor")
    st.caption(
        "JKM is estimated as TTF ($/MMBtu) + $2.00/MMBtu Asia premium. "
        "Platts JKM is a paid product — this is a methodology-grade proxy."
    )

    price_df = get_all_prices(days=35)

    if price_df.empty:
        st.error("Could not load price data. Check your internet connection.")
        return

    # Traffic light at the top so it's the first thing you see
    spread, hh_now, jkm_now = get_current_spread()
    _show_traffic_light(spread, hh_now, jkm_now)

    st.markdown("---")

    # Price comparison chart
    _show_price_chart(price_df)

    # Spread chart below
    _show_spread_chart(price_df)

    # Auto-generated market interpretation
    _show_auto_text(spread)


def _show_traffic_light(spread, hh, jkm):
    """Displays a colour-coded signal card and the key metrics."""
    if spread is None:
        st.warning("Spread data unavailable.")
        return

    # Decide the signal colour and message
    if spread >= RED_THRESHOLD:
        colour = "#ff4b4b"
        signal = "ASIA PULL — STRONG"
        emoji = "🔴"
    elif spread >= AMBER_THRESHOLD:
        colour = "#ffa500"
        signal = "MARGINAL ARB"
        emoji = "🟡"
    else:
        colour = "#00d084"
        signal = "NO CLEAR PULL"
        emoji = "🟢"

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Henry Hub", f"${hh:.2f}", help="$/MMBtu — NYMEX front month")
    col2.metric("JKM (est.)", f"${jkm:.2f}", help="$/MMBtu — TTF-based estimate")
    col3.metric("Net Spread (less freight)", f"${spread:.2f}", help=f"JKM – HH – ${FREIGHT}/MMBtu freight")

    with col4:
        st.markdown(
            f"""
            <div style='background:{colour}22; border:2px solid {colour};
                        border-radius:8px; padding:14px; text-align:center;'>
                <div style='font-size:22px;'>{emoji}</div>
                <div style='color:{colour}; font-weight:700; font-size:13px;
                            letter-spacing:1px;'>{signal}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _show_price_chart(df):
    """30-day rolling price comparison for JKM, TTF, Henry Hub."""
    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=df["date"], y=df["jkm_est"],
        name="JKM (est.)", line=dict(color="#ffd700", width=2),
    ))
    fig.add_trace(go.Scatter(
        x=df["date"], y=df["ttf_usd"],
        name="TTF ($/MMBtu)", line=dict(color="#4fa3f7", width=2),
    ))
    fig.add_trace(go.Scatter(
        x=df["date"], y=df["hh"],
        name="Henry Hub", line=dict(color="#00d084", width=2),
    ))

    fig.update_layout(
        template="plotly_dark",
        title="LNG Price Benchmarks — 30 Day",
        yaxis_title="$/MMBtu",
        plot_bgcolor="#0e1117",
        paper_bgcolor="#0e1117",
        hovermode="x unified",
        legend=dict(orientation="h", y=1.1),
        height=360,
        margin=dict(l=10, r=10, t=50, b=10),
    )

    st.plotly_chart(fig, use_container_width=True)


def _show_spread_chart(df):
    """JKM-HH spread net of freight, with threshold reference lines."""
    df = df.copy()
    df["spread_net"] = df["jkm_est"] - df["hh"] - FREIGHT

    fig = go.Figure()

    # Colour bars by whether spread is above red threshold
    bar_colours = ["#ff4b4b" if v >= RED_THRESHOLD else "#4fa3f7"
                   for v in df["spread_net"]]

    fig.add_trace(go.Bar(
        x=df["date"], y=df["spread_net"],
        name="JKM–HH Net Spread",
        marker_color=bar_colours,
    ))

    # Add threshold reference lines
    fig.add_hline(y=RED_THRESHOLD, line_dash="dash", line_color="#ff4b4b",
                  annotation_text="Red threshold ($3.50)", annotation_position="top right")
    fig.add_hline(y=AMBER_THRESHOLD, line_dash="dot", line_color="#ffa500",
                  annotation_text="Amber threshold ($2.00)", annotation_position="top right")
    fig.add_hline(y=0, line_color="#4a5568", line_width=1)

    fig.update_layout(
        template="plotly_dark",
        title=f"Net Spread: JKM – HH – ${FREIGHT}/MMBtu Freight",
        yaxis_title="$/MMBtu",
        plot_bgcolor="#0e1117",
        paper_bgcolor="#0e1117",
        height=280,
        margin=dict(l=10, r=10, t=50, b=10),
    )

    st.plotly_chart(fig, use_container_width=True)


def _show_auto_text(spread):
    """
    Auto-generates a 2-sentence market interpretation based on the current spread.
    No GPT needed — pure conditional logic on the spread value.
    """
    if spread is None:
        return

    freight = FREIGHT

    if spread >= RED_THRESHOLD:
        text = (
            f"The JKM–Henry Hub net spread of **${spread:.2f}/MMBtu** (after ${freight} freight) "
            f"is firmly above the ${RED_THRESHOLD} threshold, signalling strong economics for US LNG cargoes "
            f"to route to East Asia rather than Europe. "
            f"Expect Atlantic Basin cargo availability to tighten and European buyers to face competition from Asian demand."
        )
    elif spread >= AMBER_THRESHOLD:
        text = (
            f"The net spread of **${spread:.2f}/MMBtu** sits in the marginal zone between ${AMBER_THRESHOLD} and ${RED_THRESHOLD}. "
            f"Cargo direction at these levels is driven by ship availability, port scheduling, and buyer credit — "
            f"traders will be evaluating deal-by-deal rather than making a structural call."
        )
    else:
        text = (
            f"The net spread of **${spread:.2f}/MMBtu** is below the ${AMBER_THRESHOLD} threshold. "
            f"There is no clear economic incentive to pull US cargoes to Asia at these levels. "
            f"European and domestic demand are likely absorbing available supply, "
            f"and East Asian buyers may be relying on existing term contracts."
        )

    st.markdown(
        f"""
        <div style='background:#1a1f2e; border-left:4px solid #4fa3f7;
                    border-radius:6px; padding:16px 20px; margin-top:8px;'>
            <p style='color:#8892a4; font-size:11px; letter-spacing:1.5px;
                      text-transform:uppercase; margin-bottom:6px;'>Market Interpretation</p>
            <p style='color:#c8d6e5; font-size:14px; line-height:1.7; margin:0;'>{text}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
