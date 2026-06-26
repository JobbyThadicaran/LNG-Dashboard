import requests
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import streamlit as st


GIE_BASE = "https://agsi.gie.eu/api"

# Top 5 European gas storage countries we track.
# GIE uses ISO 2-letter country codes.
COUNTRIES = {
    "DE": "Germany",
    "IT": "Italy",
    "FR": "France",
    "NL": "Netherlands",
    "AT": "Austria",
}

# Known reference: EU aggregate storage hit ~26% fill in October 2021.
# We use this as a visual reference line in the chart to show how far we are
# from that stress scenario.
EU_2021_LOW_PCT = 26.0


def get_gie_key():
    try:
        return st.secrets["GIE_API_KEY"]
    except Exception:
        import os
        return os.getenv("GIE_API_KEY", "")


@st.cache_data(ttl=3600)
def get_storage_for_country(country_code, days=90):
    """
    Fetch gas storage fill percentage for a single country from GIE AGSI+.
    Returns a DataFrame: date, fill_pct, gas_twh, capacity_twh
    """
    key = get_gie_key()
    if not key or key == "your_gie_key_here":
        return _sample_storage(country_code, days)

    url = GIE_BASE
    params = {
        "country": country_code,
        "size": days,
        "page": 1,
    }
    headers = {"x-key": key}

    try:
        resp = requests.get(url, params=params, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json().get("data", [])

        if not data:
            return _sample_storage(country_code, days)

        rows = []
        for item in data:
            rows.append({
                "date": pd.to_datetime(item.get("gasDayStart", "")),
                "fill_pct": float(item.get("full", 0)),
                "gas_twh": float(item.get("gasInStorage", 0)),
                "capacity_twh": float(item.get("workingGasVolume", 0)),
                "country": COUNTRIES.get(country_code, country_code),
            })

        df = pd.DataFrame(rows).dropna(subset=["date"])
        df = df.sort_values("date").reset_index(drop=True)
        return df

    except Exception as e:
        st.warning(f"GIE API error ({country_code}): {e}. Using sample data.")
        return _sample_storage(country_code, days)


@st.cache_data(ttl=3600)
def get_all_countries_storage():
    """
    Pull storage data for all five tracked countries and combine into one DataFrame.
    Also computes the EU-5 aggregate fill percentage.
    """
    frames = []
    for code in COUNTRIES:
        df = get_storage_for_country(code, days=90)
        frames.append(df)

    combined = pd.concat(frames, ignore_index=True)
    return combined


@st.cache_data(ttl=3600)
def get_eu_aggregate(days=365):
    """
    Return the EU aggregate storage fill % over the past year.
    We weight each country by its working gas volume capacity.
    Used for the seasonal comparison chart.
    """
    all_data = get_all_countries_storage()

    # Group by date and compute a capacity-weighted average fill
    grouped = (
        all_data
        .groupby("date")
        .apply(lambda g: (g["fill_pct"] * g["gas_twh"]).sum() / g["gas_twh"].sum()
               if g["gas_twh"].sum() > 0 else g["fill_pct"].mean())
        .reset_index()
    )
    grouped.columns = ["date", "eu_fill_pct"]
    grouped = grouped.sort_values("date").tail(days)
    return grouped


def get_days_of_cover(current_twh, withdrawal_rate_twh_per_day=3.5):
    """
    Simple days of cover = gas in storage / average winter daily withdrawal.
    Default withdrawal rate is ~3.5 TWh/day (rough EU-wide winter average).
    """
    if withdrawal_rate_twh_per_day <= 0:
        return 0
    return round(current_twh / withdrawal_rate_twh_per_day, 1)


def _sample_storage(country_code, days):
    """Synthetic storage data for when GIE API is not configured."""
    end = datetime.today()
    dates = [end - timedelta(days=i) for i in range(days - 1, -1, -1)]

    # Start at a plausible fill level and drift
    fill = 70.0
    rows = []
    for d in dates:
        fill += np.random.uniform(-0.4, 0.3)
        fill = max(20.0, min(100.0, fill))
        rows.append({
            "date": d,
            "fill_pct": round(fill, 2),
            "gas_twh": round(fill * 0.8, 1),
            "capacity_twh": 80.0,
            "country": COUNTRIES.get(country_code, country_code),
        })

    return pd.DataFrame(rows)
