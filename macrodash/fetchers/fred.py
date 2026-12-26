"""FRED (St. Louis Fed) CSV downloads - no API key needed."""
from __future__ import annotations

import io

import pandas as pd

from .common import get

SERIES = {
    "in_10y_yield": "INDIRLTLT01STM",        # India 10Y govt bond yield, monthly avg (%)
    "exports_usd": "XTEXVA01INM667S",        # merchandise exports, USD, monthly
    "imports_usd": "XTIMVA01INM667S",        # merchandise imports, USD, monthly
    "forex_reserves_ex_gold": "TRESEGINM052N",  # total reserves excluding gold, USD mn
    "reer_india": "CCRETT01INM661N",         # real effective exchange rate index
    "us_fed_funds": "FEDFUNDS",
}


def _csv(fred_id: str) -> pd.Series:
    # FRED stalls requests that claim to be a browser; a plain client name is answered instantly
    r = get("https://fred.stlouisfed.org/graph/fredgraph.csv", {"id": fred_id}, timeout=30,
            headers={"User-Agent": "macro-dashboard/0.1"})
    df = pd.read_csv(io.StringIO(r.text))
    df.columns = ["date", "value"]
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    s = pd.Series(df["value"].values, index=pd.to_datetime(df["date"])).dropna()
    return s


def fetch() -> dict[str, pd.Series]:
    out, errors = {}, []
    for sid, fid in SERIES.items():
        try:
            s = _csv(fid)
            if sid in ("exports_usd", "imports_usd", "in_10y_yield", "reer_india", "us_fed_funds",
                       "forex_reserves_ex_gold"):
                s.index = s.index + pd.offsets.MonthEnd(0)   # monthly data dated at month end
            out[sid] = s
        except Exception as e:
            errors.append(f"{fid}: {e}")
    if "exports_usd" in out and "imports_usd" in out:
        bal = (out["exports_usd"] - out["imports_usd"]).dropna() / 1e9
        out["trade_balance_usd_bn"] = bal
        out["exports_usd_bn"] = out.pop("exports_usd") / 1e9
        out["imports_usd_bn"] = out.pop("imports_usd") / 1e9
    if "forex_reserves_ex_gold" in out:
        out["forex_reserves_ex_gold"] = out["forex_reserves_ex_gold"] / 1000  # -> USD bn
    if errors:
        out["__errors__"] = errors  # type: ignore[assignment]
    return out
