import streamlit as st
from datetime import datetime

from tabs import arb_monitor, supply_signal, eu_storage, weather_demand

# This must be the very first Streamlit call in the app.
st.set_page_config(
    page_title="LNG Market Intelligence",
    page_icon="🛢️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Custom CSS for the dark trading terminal look.
# We override Streamlit's defaults here because config.toml handles
# colour tokens but not layout details like card styles and tab spacing.
st.markdown("""
<style>
    /* Remove default top padding */
    .block-container { padding-top: 1.5rem; }

    /* Commentary card */
    .commentary-card {
        background: linear-gradient(135deg, #1a1f2e 0%, #16213e 100%);
        border: 1px solid #2d3561;
        border-left: 4px solid #4fa3f7;
        border-radius: 8px;
        padding: 20px 24px;
        margin-bottom: 20px;
    }
    .commentary-label {
        color: #4fa3f7;
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 2px;
        text-transform: uppercase;
        margin-bottom: 8px;
    }
    .commentary-body {
        color: #c8d6e5;
        font-size: 14px;
        line-height: 1.75;
    }

    /* Tab bar */
    .stTabs [data-baseweb="tab-list"] {
        background: #1a1f2e;
        padding: 4px;
        border-radius: 8px;
        gap: 4px;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 6px;
        color: #8892a4;
        font-size: 13px;
        font-weight: 500;
        padding: 8px 18px;
    }
    .stTabs [aria-selected="true"] {
        background: #2d3561;
        color: #ffffff;
    }

    /* Text area used for commentary input */
    .stTextArea textarea {
        background: #1a1f2e;
        color: #c8d6e5;
        border: 1px solid #2d3561;
        font-size: 13px;
        line-height: 1.6;
    }

    /* Hide Streamlit footer */
    footer { visibility: hidden; }
    #MainMenu { visibility: hidden; }
</style>
""", unsafe_allow_html=True)


def show_header():
    """Dashboard title + last-refreshed timestamp side by side."""
    col_title, col_time = st.columns([3, 1])

    with col_title:
        st.markdown("## 🛢️ LNG Market Intelligence")
        st.markdown(
            "<p style='color:#4a5568; font-size:13px; margin-top:-10px;'>"
            "Arbitrage · US Supply · European Storage · Weather & Demand"
            "</p>",
            unsafe_allow_html=True,
        )

    with col_time:
        now = datetime.utcnow().strftime("%d %b %Y  %H:%M UTC")
        st.markdown(
            f"<div style='text-align:right; color:#4a5568; font-size:11px; padding-top:14px;'>"
            f"Last refreshed<br><strong style='color:#c8d6e5;'>{now}</strong></div>",
            unsafe_allow_html=True,
        )

    st.markdown("---")


def show_commentary():
    """
    Weekly commentary box.
    Text is saved in st.session_state so it persists for the session.
    You can type up to ~200 words and it will display in a styled card.
    """
    if "commentary_text" not in st.session_state:
        st.session_state["commentary_text"] = ""
    if "commentary_editing" not in st.session_state:
        st.session_state["commentary_editing"] = False

    st.markdown("#### Weekly Market Commentary")

    if st.session_state["commentary_editing"]:
        # Show the text area
        new_text = st.text_area(
            "Write your market view (approx. 200 words):",
            value=st.session_state["commentary_text"],
            height=130,
            max_chars=1400,
            label_visibility="collapsed",
        )
        col_save, col_cancel, _ = st.columns([1, 1, 5])
        with col_save:
            if st.button("Save", type="primary"):
                st.session_state["commentary_text"] = new_text
                st.session_state["commentary_editing"] = False
                st.rerun()
        with col_cancel:
            if st.button("Cancel"):
                st.session_state["commentary_editing"] = False
                st.rerun()

    else:
        # Show the styled card
        body = st.session_state["commentary_text"]
        if not body:
            body = "<span style='color:#4a5568; font-style:italic;'>No commentary yet. Click Edit to add your weekly market view.</span>"

        st.markdown(
            f"""
            <div class='commentary-card'>
                <div class='commentary-label'>📋 Analyst Commentary</div>
                <div class='commentary-body'>{body}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if st.button("✏️  Edit Commentary"):
            st.session_state["commentary_editing"] = True
            st.rerun()

    st.markdown("")


def main():
    show_header()
    show_commentary()

    tab1, tab2, tab3, tab4 = st.tabs([
        "📊  Arbitrage Monitor",
        "⛽  US Supply Signal",
        "🇪🇺  European Storage",
        "🌡️  Weather & Demand",
    ])

    with tab1:
        arb_monitor.render()

    with tab2:
        supply_signal.render()

    with tab3:
        eu_storage.render()

    with tab4:
        weather_demand.render()


if __name__ == "__main__":
    main()
