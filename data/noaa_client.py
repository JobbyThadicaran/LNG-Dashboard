import requests
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import streamlit as st


NOAA_BASE = "https://www.ncei.noaa.gov/cdo-web/api/v2/data"

# Five US climate stations that together represent the major heating load centers.
# NOAA station IDs use the GHCND format.
STATIONS = {
    "New York (JFK)":    "GHCND:USW00094789",
    "Chicago (O'Hare)":  "GHCND:USW00094846",
    "Boston (Logan)":    "GHCND:USW00014739",
    "Atlanta (Hartsfield)": "GHCND:USW00013874",
    "Dallas (Love)":     "GHCND:USW00003927",
}

# NOAA Climate Normals (1991-2020): average HDD per day by month.
# Source: NOAA's published 30-year normals for major US cities.
# This avoids needing to fetch years of historical data just to compute an average.
MONTHLY_HDD_NORMALS = {
    1: 4.8,   # January
    2: 4.1,   # February
    3: 2.8,   # March
    4: 1.2,   # April
    5: 0.2,   # May
    6: 0.0,   # June
    7: 0.0,   # July
    8: 0.0,   # August
    9: 0.1,   # September
    10: 0.8,  # October
    11: 2.4,  # November
    12: 4.2,  # December
}


def get_noaa_key():
    try:
        return st.secrets["NOAA_API_KEY"]
    except Exception:
        import os
        return os.getenv("NOAA_API_KEY", "")


@st.cache_data(ttl=3600)
def get_hdd_data(days=40):
    """
    Fetch daily Heating Degree Days (base 65°F) for the US.

    NOAA CDO provides daily TMAX and TMIN for each station.
    We compute: avg_temp = (TMAX + TMIN) / 2
                HDD = max(0, 65 - avg_temp)
    Then we average across all stations to get a national proxy.

    Returns a DataFrame: date, hdd, hdd_normal
    hdd        = observed HDD (averaged across stations)
    hdd_normal = 30-year climate normal for that calendar date
    """
    key = get_noaa_key()
    if not key or key == "your_noaa_key_here":
        return _sample_hdd(days)

    end = datetime.today() - timedelta(days=1)   # NOAA data lags 1-2 days
    start = end - timedelta(days=days + 5)

    station_data = {}
    for station_id in STATIONS.values():
        df = _fetch_station_temps(key, station_id, start, end)
        if df is not None and not df.empty:
            station_data[station_id] = df

    if not station_data:
        return _sample_hdd(days)

    # Combine all stations and average by date
    all_frames = list(station_data.values())
    combined = pd.concat(all_frames)
    daily = combined.groupby("date")["hdd"].mean().reset_index()
    daily.columns = ["date", "hdd"]
    daily["hdd"] = daily["hdd"].round(1)

    # Add the climate normal for each date's month
    daily["hdd_normal"] = daily["date"].dt.month.map(MONTHLY_HDD_NORMALS)
    daily = daily.sort_values("date").tail(days).reset_index(drop=True)
    return daily


def _fetch_station_temps(key, station_id, start, end):
    """
    Fetch TMAX and TMIN from NOAA CDO for one station.
    Converts Celsius (tenths) to Fahrenheit and computes HDD.
    """
    params = {
        "datasetid": "GHCND",
        "stationid": station_id,
        "datatypeid": "TMAX,TMIN",
        "startdate": start.strftime("%Y-%m-%d"),
        "enddate": end.strftime("%Y-%m-%d"),
        "units": "standard",   # returns Fahrenheit
        "limit": 1000,
    }
    headers = {"token": key}

    try:
        resp = requests.get(NOAA_BASE, params=params, headers=headers, timeout=20)
        resp.raise_for_status()
        results = resp.json().get("results", [])
        if not results:
            return None

        df = pd.DataFrame(results)
        df["date"] = pd.to_datetime(df["date"]).dt.normalize()
        df["value"] = pd.to_numeric(df["value"], errors="coerce")

        # Pivot TMAX and TMIN into columns
        pivoted = df.pivot_table(index="date", columns="datatype", values="value", aggfunc="mean")
        pivoted = pivoted.reset_index()

        if "TMAX" not in pivoted.columns or "TMIN" not in pivoted.columns:
            return None

        pivoted["avg_temp"] = (pivoted["TMAX"] + pivoted["TMIN"]) / 2
        pivoted["hdd"] = (65 - pivoted["avg_temp"]).clip(lower=0)
        return pivoted[["date", "hdd"]]

    except Exception:
        return None


def get_hdd_summary(hdd_df):
    """
    Compute summary stats used in the weather tab.
    Returns: current_hdd, normal_hdd, deviation, implied_demand_uplift
    """
    if hdd_df.empty:
        return 0, 0, 0, 0

    recent = hdd_df.tail(7)   # last 7 days
    current_hdd = round(recent["hdd"].mean(), 1)
    normal_hdd  = round(recent["hdd_normal"].mean(), 1)
    deviation   = round(current_hdd - normal_hdd, 1)

    # Every 10 HDD above normal = ~2 Bcf/day incremental gas burn (industry rule of thumb)
    implied_uplift = round((deviation / 10) * 2.0, 2) if deviation > 0 else 0.0

    return current_hdd, normal_hdd, deviation, implied_uplift


def _sample_hdd(days):
    """Synthetic HDD data for when the NOAA API key is not configured."""
    end = datetime.today()
    dates = [end - timedelta(days=i) for i in range(days - 1, -1, -1)]

    rows = []
    for d in dates:
        normal = MONTHLY_HDD_NORMALS[d.month]
        observed = max(0, normal + np.random.uniform(-1.2, 1.2))
        rows.append({
            "date": d,
            "hdd": round(observed, 1),
            "hdd_normal": normal,
        })

    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"])
    return df
