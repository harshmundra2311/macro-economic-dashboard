"""Hand-entered data from data/manual/manual_data.csv.

For indicators with no free machine-readable source (GST collections, PMI,
auto sales, bank credit growth, ...). Columns: series_id,date,value,note
Dates: any day in the month is fine; it is moved to month end.
"""
from __future__ import annotations

import pandas as pd

from ..paths import MANUAL_FILE


def fetch() -> dict[str, pd.Series]:
    if not MANUAL_FILE.exists():
        return {}
    df = pd.read_csv(MANUAL_FILE, comment="#", dtype={"series_id": str})
    df = df.dropna(subset=["series_id", "date", "value"])
    if df.empty:
        return {}
    df["date"] = pd.to_datetime(df["date"], dayfirst=False, errors="coerce") + pd.offsets.MonthEnd(0)
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna(subset=["date", "value"])
    return {sid.strip(): pd.Series(g["value"].values, index=g["date"]).sort_index()
            for sid, g in df.groupby("series_id")}
