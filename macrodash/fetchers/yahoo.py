"""Market prices from Yahoo Finance's public chart endpoint (daily closes)."""
from __future__ import annotations

import time

import pandas as pd

from .common import get

TICKERS = {
    "mkt_nifty50": "^NSEI",
    "mkt_nifty500": "^CRSLDX",
    "mkt_sensex": "^BSESN",
    "mkt_nifty_bank": "^NSEBANK",
    "mkt_nifty_psu_bank": "^CNXPSUBANK",
    "mkt_nifty_fin_services": "NIFTY_FIN_SERVICE.NS",
    "mkt_nifty_fmcg": "^CNXFMCG",
    "mkt_nifty_consumption": "^CNXCONSUM",
    "mkt_nifty_auto": "^CNXAUTO",
    "mkt_nifty_it": "^CNXIT",
    "mkt_nifty_pharma": "^CNXPHARMA",
    "mkt_nifty_metal": "^CNXMETAL",
    "mkt_nifty_energy": "^CNXENERGY",
    "mkt_nifty_realty": "^CNXREALTY",
    "mkt_nifty_infra": "^CNXINFRA",
    "mkt_india_vix": "^INDIAVIX",
    "fx_usdinr": "INR=X",
    "cmd_brent": "BZ=F",
    "cmd_gold_usd": "GC=F",
    "us_10y_yield": "^TNX",
    "fx_dxy": "DX-Y.NYB",
}

# Yahoo has no history for an Indian capital-goods index, so we build an equal-weight basket
# of large capital-goods stocks (rebased to 100, rebalanced daily). Edit the list freely.
BASKETS = {
    "mkt_capgoods_basket": ["LT.NS", "ABB.NS", "BHEL.NS", "CUMMINSIND.NS", "HAL.NS", "BEL.NS",
                            "THERMAX.NS", "CGPOWER.NS"],
}

URL = "https://query1.finance.yahoo.com/v8/finance/chart/{t}"


def _history(ticker: str, years: int = 20) -> pd.Series:
    end = int(time.time())
    start = end - years * 365 * 86400
    js = get(URL.format(t=ticker), {"period1": start, "period2": end, "interval": "1d"}).json()
    res = js["chart"]["result"][0]
    ts = res.get("timestamp") or []
    adj = (res["indicators"].get("adjclose") or [{}])[0].get("adjclose")
    closes = adj or res["indicators"]["quote"][0].get("close") or []
    idx = pd.to_datetime(ts, unit="s").normalize()
    s = pd.Series(closes, index=idx, dtype=float).dropna()
    return s[~s.index.duplicated(keep="last")]


def _basket(members: list[str]) -> pd.Series:
    """Equal-weight index: average of members' daily returns, compounded, starting at 100."""
    px = pd.concat({m: _history(m) for m in members}, axis=1).sort_index()
    rets = px.pct_change(fill_method=None)
    avg = rets.mean(axis=1, skipna=True).fillna(0)
    avg = avg[px.notna().sum(axis=1) >= max(3, len(members) // 2)]   # need most members trading
    return (1 + avg).cumprod() * 100


def fetch() -> dict[str, pd.Series]:
    out, errors = {}, []
    for sid, t in TICKERS.items():
        try:
            out[sid] = _history(t)
        except Exception as e:
            errors.append(f"{t}: {e}")
        time.sleep(0.3)
    for sid, members in BASKETS.items():
        try:
            out[sid] = _basket(members)
        except Exception as e:
            errors.append(f"{sid}: {e}")
    if errors:
        out["__errors__"] = errors  # type: ignore[assignment]
    return out
