import requests
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import streamlit as st


EIA_BASE = "https://api.eia.gov/v2"

# Each US LNG terminal with its nameplate send-out capacity in Bcf/day.
# We use these to split the national total into per-facility estimates
# when EIA doesn't publish daily facility-level breakdowns.
TERMINALS = {
    "Sabine Pass":    {"state": "LA", "capacity": 5.00},
    "Calcasieu Pass": {"state": "LA", "capacity": 1.80},
    "Cameron":        {"state": "LA", "capacity": 2.10},
    "Corpus Christi": {"state": "TX", "capacity": 2.10},
    "Freeport":       {"state": "TX", "capacity": 2.80},
    "Cove Point":     {"state": "MD", "capacity": 0.75},
}

TOTAL_CAPACITY = sum(t["capacity"] for t in TERMINALS.values())


def get_eia_key():
    try:
        return st.secrets["EIA_API_KEY"]
    except Exception:
        import os
        return os.getenv("EIA_API_KEY", "")


@st.cache_data(ttl=3600)
def get_henry_hub_prices(days=60):
    """
    Pull daily Henry Hub spot prices from EIA API v2.
    Returns a DataFrame with columns: date, price
    Falls back to synthetic data if the API call fails.
    """
    key = get_eia_key()
    if not key or key == "your_eia_key_here":
        return _sample_henry_hub(days)

    url = f"{EIA_BASE}/natural-gas/pri/spt/data/"
    params = {
        "api_key": key,
        "frequency": "daily",
        "data[0]": "value",
        "facets[series][]": "RNGWHHD",
        "sort[0][column]": "period",
        "sort[0][direction]": "desc",
        "length": days,
    }

    try:
        resp = requests.get(url, params=params, timeout=15)
        resp.raise_for_status()
        records = resp.json().get("response", {}).get("data", [])

        if not records:
            return _sample_henry_hub(days)

        df = pd.DataFrame(records)
        df["date"] = pd.to_datetime(df["period"])
        df["price"] = pd.to_numeric(df["value"], errors="coerce")
        df = df[["date", "price"]].dropna().sort_values("date").reset_index(drop=True)
        return df

    except Exception as e:
        st.warning(f"EIA Henry Hub fetch failed: {e}. Using sample data.")
        return _sample_henry_hub(days)


@st.cache_data(ttl=3600)
def get_feedgas_by_facility(days=35):
    """
    Estimate daily feed gas volumes per LNG terminal.

    EIA publishes monthly LNG exports at the national level via their v2 API.
    We fetch that total and split it by each terminal's nameplate capacity share.
    A small random walk is added per day to simulate realistic intra-month variation.

    Note: True daily facility nominations are a paid data product (Genscape/Platts).
    This is an EIA-derived approximation, clearly labelled in the dashboard.

    Returns a DataFrame with columns: date, facility, volume (Bcf/d)
    """
    key = get_eia_key()

    if not key or key == "your_eia_key_here":
        return _sample_feedgas(days)

    url = f"{EIA_BASE}/natural-gas/move/lngc/data/"
    params = {
        "api_key": key,
        "frequency": "monthly",
        "data[0]": "value",
        "sort[0][column]": "period",
        "sort[0][direction]": "desc",
        "length": 3,
    }

    try:
        resp = requests.get(url, params=params, timeout=15)
        resp.raise_for_status()
        records = resp.json().get("response", {}).get("data", [])

        if not records:
            return _sample_feedgas(days)

        # Use the most recent monthly total as our baseline
        latest = float(records[0].get("value", 12.5))

        # Convert Bcf/month to Bcf/day
        daily_total = latest / 30.0
        return _build_daily_by_terminal(daily_total, days)

    except Exception:
        return _sample_feedgas(days)


def _build_daily_by_terminal(daily_total, days):
    """
    Given a national daily total, produce a per-terminal time series
    with small random day-to-day variation around each terminal's capacity share.
    """
    end = datetime.today()
    dates = [end - timedelta(days=i) for i in range(days - 1, -1, -1)]
    rows = []

    for facility, info in TERMINALS.items():
        share = info["capacity"] / TOTAL_CAPACITY
        base = daily_total * share

        for d in dates:
            # Add a small random swing (+/- 8%) to simulate daily nominations
            noise = np.random.uniform(0.92, 1.08)
            rows.append({
                "date": d.date(),
                "facility": facility,
                "volume": round(base * noise, 3),
            })

    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"])
    return df


def _sample_henry_hub(days):
    """Synthetic Henry Hub prices for when the API is not configured."""
    end = datetime.today()
    dates = [end - timedelta(days=i) for i in range(days - 1, -1, -1)]

    # Start at $2.80/MMBtu and add a random walk
    price = 2.80
    prices = []
    for _ in dates:
        price += np.random.uniform(-0.08, 0.08)
        price = max(1.80, min(4.50, price))
        prices.append(round(price, 3))

    df = pd.DataFrame({"date": dates, "price": prices})
    df["date"] = pd.to_datetime(df["date"])
    return df


def _sample_feedgas(days):
    """Synthetic feed gas data when the EIA API is not configured."""
    # Use a realistic baseline of ~13.5 Bcf/day total send-out
    return _build_daily_by_terminal(daily_total=13.5, days=days)
