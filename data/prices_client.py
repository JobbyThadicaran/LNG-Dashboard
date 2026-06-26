import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import streamlit as st


# yfinance ticker symbols for the three price benchmarks we track
HH_TICKER  = "NG=F"       # Henry Hub natural gas front-month futures (NYMEX)
TTF_TICKER = "TTF=F"      # Dutch TTF natural gas front-month futures (ICE)
FX_TICKER  = "EURUSD=X"   # EUR/USD exchange rate — needed to convert TTF to $/MMBtu

# Energy unit conversion: 1 MWh = 3.41214 MMBtu
# TTF is quoted in EUR/MWh so: TTF in $/MMBtu = (EUR/MWh / 3.41214) * EUR_USD_rate
MWH_TO_MMBTU = 3.41214

# Asia (JKM) historically trades at a premium to TTF due to geography and
# the cost of routing an extra LNG cargo to East Asia vs NW Europe.
# Platts JKM is a paid product — we estimate it as TTF_USD + this premium.
# The premium varies but ~$1.50–2.50/MMBtu is a reasonable long-run average.
JKM_ASIA_PREMIUM = 2.00   # $/MMBtu above TTF


@st.cache_data(ttl=1800)
def get_all_prices(days=40):
    """
    Fetch Henry Hub and TTF prices via yfinance, then estimate JKM.
    Returns a single DataFrame with columns: date, hh, ttf_usd, jkm_est
    All prices in $/MMBtu for direct comparison.
    """
    end = datetime.today()
    start = end - timedelta(days=days + 10)   # extra buffer for weekends/holidays

    hh_df  = _fetch_ticker(HH_TICKER, start, end, "hh")
    ttf_df = _fetch_ticker(TTF_TICKER, start, end, "ttf_eur_mwh")
    fx_df  = _fetch_ticker(FX_TICKER, start, end, "eurusd")

    # Merge all three on date — use outer join so we keep all trading days
    df = hh_df.merge(ttf_df, on="date", how="outer")
    df = df.merge(fx_df, on="date", how="outer")

    # Forward-fill gaps (weekends, holidays) so the chart has no broken lines
    df = df.sort_values("date").ffill().dropna()

    # Convert TTF from EUR/MWh to $/MMBtu
    df["ttf_usd"] = (df["ttf_eur_mwh"] / MWH_TO_MMBTU) * df["eurusd"]

    # JKM estimate: TTF in $/MMBtu plus the Asia premium
    df["jkm_est"] = df["ttf_usd"] + JKM_ASIA_PREMIUM

    df = df[["date", "hh", "ttf_usd", "jkm_est"]].tail(days).reset_index(drop=True)
    return df


def _fetch_ticker(ticker, start, end, col_name):
    """
    Download a single yfinance ticker and return a clean two-column DataFrame.
    Falls back to synthetic data if the download fails.
    """
    try:
        raw = yf.download(ticker, start=start, end=end, progress=False, auto_adjust=True)

        if raw.empty:
            return _sample_price_series(col_name, int((end - start).days))

        df = raw[["Close"]].reset_index()
        df.columns = ["date", col_name]
        df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None)
        df[col_name] = pd.to_numeric(df[col_name], errors="coerce")
        return df.dropna()

    except Exception:
        return _sample_price_series(col_name, int((end - start).days))


def get_current_spread():
    """
    Return the most recent JKM-HH spread (net of freight).
    Used by the traffic light signal in Tab 1.
    """
    df = get_all_prices(days=5)
    if df.empty:
        return None, None, None

    latest = df.iloc[-1]
    freight = 1.80   # $/MMBtu fixed freight assumption
    spread = round(latest["jkm_est"] - latest["hh"] - freight, 2)
    return spread, round(latest["hh"], 2), round(latest["jkm_est"], 2)


def _sample_price_series(col_name, days):
    """Generate a plausible synthetic price series for demo purposes."""
    end = datetime.today()
    dates = [end - timedelta(days=i) for i in range(days - 1, -1, -1)]

    # Seed values that look realistic for each ticker
    seeds = {"hh": 2.85, "ttf_eur_mwh": 35.0, "eurusd": 1.08, "ttf_usd": 11.0}
    start_price = seeds.get(col_name, 3.0)

    price = start_price
    prices = []
    for _ in dates:
        price += np.random.uniform(-0.03, 0.03) * start_price
        price = max(start_price * 0.5, price)
        prices.append(round(price, 4))

    df = pd.DataFrame({"date": pd.to_datetime(dates), col_name: prices})
    return df
