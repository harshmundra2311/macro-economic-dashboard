"""Government bond yields for every tenor (3 months to 30 years) from FBIL.

FBIL (Financial Benchmarks India) publishes a daily Excel file with the G-Sec par yield
curve. We download month-end files for history (from 2018) plus every day of the last
~4 months, keep the files in data/raw/fbil/ (each file is downloaded only once) and
keep a small parsed table (data/raw/fbil/par_yields.csv) so later refreshes are fast.
"""
from __future__ import annotations

import io
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from ..paths import RAW_DIR
from .common import get

BASE = "https://www.fbil.org.in/wasdm/gsec"
HEADERS = {"Referer": "https://www.fbil.org.in/"}
CACHE = RAW_DIR / "fbil"
PARSED = CACHE / "par_yields.csv"
START_YEAR = 2018
RECENT_DAYS = 120

# tenor in years -> series id
TENORS = {0.25: "gsec_3m", 0.5: "gsec_6m", 1: "gsec_1y", 2: "gsec_2y", 3: "gsec_3y", 5: "gsec_5y",
          7: "gsec_7y", 10: "gsec_10y", 15: "gsec_15y", 20: "gsec_20y", 30: "gsec_30y"}


def _available_dates() -> list[pd.Timestamp]:
    today = pd.Timestamp.today().normalize()
    dates = []
    for year in range(START_YEAR, today.year + 1):
        js = get(f"{BASE}/fetchfiltered", {"fromDate": f"{year}-01-01", "toDate": f"{year}-12-31",
                                            "authenticated": "false"}, headers=HEADERS).json()
        dates += [pd.Timestamp(str(x["processRunDate"])[:10]) for x in js]
    return sorted(set(dates))


def _wanted(dates: list[pd.Timestamp]) -> list[pd.Timestamp]:
    s = pd.Series(dates, index=dates)
    month_ends = s.groupby([s.index.year, s.index.month]).max().tolist()
    cutoff = pd.Timestamp.today().normalize() - pd.Timedelta(days=RECENT_DAYS)
    return sorted(set(month_ends) | {d for d in dates if d >= cutoff})


def _download(d: pd.Timestamp) -> bytes | None:
    f = CACHE / f"gsec_{d:%Y%m%d}.bin"
    if f.exists() and f.stat().st_size > 1000:
        return f.read_bytes()
    r = get(f"{BASE}/downloadPublished", {"date": f"{d:%Y-%m-%d}"}, headers=HEADERS, timeout=90)
    if len(r.content) < 1000:
        return None
    f.write_bytes(r.content)
    return r.content


def _parse(raw: bytes) -> dict[float, float]:
    """Read the 'Par Yield' sheet: tenor (years) -> semi-annual YTM %. Handles .xlsx and old .xls."""
    rows: list[list] = []
    if raw[:2] == b"PK":                      # modern .xlsx
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        name = next((n for n in wb.sheetnames if "par" in n.lower()), None)
        if name:
            rows = [list(r) for r in wb[name].iter_rows(values_only=True)]
    else:                                      # legacy .xls
        import xlrd
        wb = xlrd.open_workbook(file_contents=raw)
        name = next((n for n in wb.sheet_names() if "par" in n.lower()), None)
        if name:
            sh = wb.sheet_by_name(name)
            rows = [sh.row_values(i) for i in range(sh.nrows)]
    out = {}
    for r in rows:
        if len(r) >= 2 and isinstance(r[0], (int, float)) and isinstance(r[1], (int, float)):
            out[float(r[0])] = float(r[1])
    # a few old files store yields as fractions (0.0767) instead of percent (7.67)
    if out and max(out.values()) < 1:
        out = {k: v * 100 for k, v in out.items()}
    return out


def fetch() -> dict[str, pd.Series]:
    CACHE.mkdir(parents=True, exist_ok=True)
    parsed = pd.read_csv(PARSED, parse_dates=["date"]) if PARSED.exists() else pd.DataFrame(columns=["date", "tenor", "yield"])
    have = set(pd.to_datetime(parsed["date"]).dt.normalize()) if len(parsed) else set()
    todo = [d for d in _wanted(_available_dates()) if d not in have]
    errors = []

    def work(d):
        try:
            raw = _download(d)
            return d, (_parse(raw) if raw else {})
        except Exception as e:  # one bad file shouldn't stop the rest
            errors.append(f"{d:%Y-%m-%d}: {e}")
            return d, {}

    new_rows = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for d, curve in pool.map(work, todo):
            new_rows += [{"date": d, "tenor": t, "yield": y} for t, y in curve.items()]
    if new_rows:
        new_df = pd.DataFrame(new_rows)
        parsed = new_df if parsed.empty else pd.concat([parsed, new_df], ignore_index=True)
        parsed.to_csv(PARSED, index=False)

    out: dict = {}
    parsed["date"] = pd.to_datetime(parsed["date"])
    parsed.loc[parsed["yield"] < 1, "yield"] *= 100     # fix fraction-style values already cached
    for tenor, sid in TENORS.items():
        sub = parsed[(parsed["tenor"] - tenor).abs() < 1e-6]
        if len(sub):
            out[sid] = pd.Series(sub["yield"].values, index=sub["date"]).sort_index()
    if errors:
        out["__errors__"] = errors[:10]
    return out


def latest_curves(data: dict[str, pd.Series], lookbacks=(0, 91, 365)) -> dict[str, pd.Series]:
    """Yield curves (tenor -> yield) today and N days ago, for the curve chart."""
    out = {}
    s10 = data.get("gsec_10y")
    if s10 is None or s10.empty:
        return out
    last = s10.index[-1]
    for days in lookbacks:
        target = last - pd.Timedelta(days=days)
        pts = {}
        for tenor, sid in TENORS.items():
            s = data.get(sid)
            if s is not None and len(s[s.index <= target]):
                pts[tenor] = float(s[s.index <= target].iloc[-1])
        if pts:
            ref = s10[s10.index <= target].index[-1]
            label = "Latest" if days == 0 else ("3 months ago" if days == 91 else "1 year ago")
            out[f"{label} ({ref:%d %b %Y})"] = pd.Series(pts).sort_index()
    return out
