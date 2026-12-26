from __future__ import annotations

import time

import pandas as pd
import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"], start=1)}

_session = requests.Session()
_session.headers.update({"User-Agent": UA})


def get(url: str, params: dict | None = None, timeout: int = 60, retries: int = 3,
        headers: dict | None = None) -> requests.Response:
    last = None
    for attempt in range(retries):
        try:
            r = _session.get(url, params=params, timeout=timeout, headers=headers)
            if r.status_code == 200:
                return r
            last = RuntimeError(f"HTTP {r.status_code} for {r.url}")
        except requests.RequestException as e:  # network hiccup: retry
            last = e
        time.sleep(1.5 * (attempt + 1))
    raise last


def month_end(year: int, month: int) -> pd.Timestamp:
    return pd.Timestamp(year=int(year), month=int(month), day=1) + pd.offsets.MonthEnd(0)


def month_from_name(name: str) -> int:
    return MONTHS[str(name).strip().lower()]


def fy_quarter_end(fy: str, quarter: str) -> pd.Timestamp:
    """Indian fiscal year '2025-26', 'Q1' (Apr-Jun 2025) -> 2025-06-30."""
    start = int(str(fy)[:4])
    q = int(str(quarter).strip().upper().lstrip("Q"))
    month = {1: 6, 2: 9, 3: 12, 4: 3}[q]
    year = start if q < 4 else start + 1
    return month_end(year, month)


def to_float(x) -> float | None:
    try:
        if x is None:
            return None
        s = str(x).replace(",", "").strip()
        if s in ("", "-", "NA", "None", "null"):
            return None
        return float(s)
    except ValueError:
        return None


def splice(preferred: pd.Series, fallback: pd.Series) -> pd.Series:
    """Combine two versions of a series (e.g. new and old base year): preferred wins where present."""
    preferred = preferred.dropna()
    fallback = fallback.dropna()
    parts = [x for x in (fallback[~fallback.index.isin(preferred.index)], preferred) if len(x)]
    if not parts:
        return pd.Series(dtype=float)
    out = pd.concat(parts).sort_index()
    return out[~out.index.duplicated(keep="last")]
