"""Company-level KPIs and KRIs, calculated from the downloaded screener.in tables
(config/companies.yaml says which ones apply to which sector) plus the manual KPIs you type in."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import pandas as pd
import yaml

from . import db
from .paths import COMPANIES_FILE, COMPANY_MANUAL_FILE

MANUAL_COLUMNS = ["symbol", "kpi", "date", "value", "note"]


def load_config() -> dict:
    with open(COMPANIES_FILE, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_company_data() -> dict[str, dict[str, pd.Series]]:
    """{symbol: {"quarters|Sales": series, ...}} from the local database."""
    with db.connect() as con:
        df = pd.read_sql_query(
            "SELECT series_id, date, value FROM observations WHERE series_id LIKE 'co|%' ORDER BY date", con)
    out: dict[str, dict[str, pd.Series]] = {}
    if df.empty:
        return out
    df["date"] = pd.to_datetime(df["date"])
    for sid, g in df.groupby("series_id", sort=False):
        _, sym, key = sid.split("|", 2)
        out.setdefault(sym, {})[key] = pd.Series(g["value"].values, index=g["date"].values, name=key)
    return out


def load_manual() -> pd.DataFrame:
    try:
        df = pd.read_csv(COMPANY_MANUAL_FILE, dtype={"symbol": str, "kpi": str, "note": str})
    except (FileNotFoundError, pd.errors.EmptyDataError):
        df = pd.DataFrame(columns=MANUAL_COLUMNS)
    for c in MANUAL_COLUMNS:
        if c not in df:
            df[c] = None
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return df[MANUAL_COLUMNS]


def save_manual(df: pd.DataFrame) -> None:
    COMPANY_MANUAL_FILE.parent.mkdir(parents=True, exist_ok=True)
    df = df.copy()
    df = df[df["value"].notna() & df["symbol"].notna() & df["kpi"].notna()]
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df[MANUAL_COLUMNS].to_csv(COMPANY_MANUAL_FILE, index=False)


# ---------------------------------------------------------------- helpers on raw tables

def _get(d: dict, *names: str) -> pd.Series:
    for n in names:
        s = d.get(n)
        if s is not None and len(s.dropna()):
            return s.dropna().sort_index()
    return pd.Series(dtype=float)


def _last(s: pd.Series) -> float | None:
    return float(s.iloc[-1]) if len(s) else None


def _yoy_q(s: pd.Series) -> float | None:
    """Latest quarter vs the same quarter a year earlier, in %."""
    if len(s) < 5:
        return None
    now, then = s.iloc[-1], s.iloc[-5]
    if then is None or then <= 0 or (s.index[-1] - s.index[-5]).days > 400:
        return None
    return (now / then - 1) * 100


def _diff_q(s: pd.Series, n: int = 4) -> float | None:
    if len(s) <= n:
        return None
    return float(s.iloc[-1] - s.iloc[-1 - n])


def _yoy_series(s: pd.Series, lag: int) -> pd.Series:
    prev = s.shift(lag)
    out = (s / prev - 1) * 100
    return out[(prev > 0)].dropna()


def quarterly_growth(s: pd.Series) -> pd.Series:
    return _yoy_series(s.dropna().sort_index(), 4)


def _cagr(s: pd.Series, years: int = 5) -> float | None:
    if len(s) <= years:
        return None
    a, b = s.iloc[-1 - years], s.iloc[-1]
    if a <= 0 or b <= 0:
        return None
    return ((b / a) ** (1 / years) - 1) * 100


# ---------------------------------------------------------------- KPI calculations

def compute_kpis(d: dict, kind: str) -> dict[str, float | None]:
    k: dict[str, float | None] = {}
    sales_q = _get(d, "quarters|Sales", "quarters|Revenue")
    profit_q = _get(d, "quarters|Net Profit")
    k["rev_growth_q"] = _yoy_q(sales_q)
    k["profit_growth_q"] = _yoy_q(profit_q)
    k["roe"] = _last(_get(d, "top|ROE"))
    prom = _get(d, "shareholding|Promoters")
    k["promoter_change"] = _diff_q(prom, 4)
    price, book = _last(_get(d, "top|Current Price")), _last(_get(d, "top|Book Value"))
    equity = _get(d, "balance-sheet|Equity Capital").add(_get(d, "balance-sheet|Reserves"), fill_value=0)

    if kind == "bank":
        gnpa = _get(d, "quarters|Gross NPA %")
        k["gnpa"] = _last(gnpa)
        k["nnpa"] = _last(_get(d, "quarters|Net NPA %"))
        k["gnpa_change"] = _diff_q(gnpa, 4)
        assets = _get(d, "balance-sheet|Total Assets")
        np_y = _get(d, "profit-loss|Net Profit")
        if len(assets) >= 2 and len(np_y):
            avg = (assets.iloc[-1] + assets.iloc[-2]) / 2
            k["roa"] = float(np_y.iloc[-1] / avg * 100) if avg else None
        else:
            k["roa"] = None
        dep = _get(d, "balance-sheet|Deposits")
        k["deposit_growth"] = float((dep.iloc[-1] / dep.iloc[-2] - 1) * 100) if len(dep) >= 2 and dep.iloc[-2] > 0 else None
        k["pb"] = price / book if price and book else None
    else:
        opm = _get(d, "quarters|OPM %")
        k["opm_q"] = _last(opm)
        k["opm_change"] = _diff_q(opm, 4)
        k["roce"] = _last(_get(d, "top|ROCE"))
        borrow = _get(d, "balance-sheet|Borrowings", "balance-sheet|Borrowing")
        if len(borrow) and len(equity) and equity.iloc[-1] > 0:
            k["debt_equity"] = float(borrow.iloc[-1] / equity.iloc[-1])
        else:
            k["debt_equity"] = None
        pbt, intr = _get(d, "profit-loss|Profit before tax"), _get(d, "profit-loss|Interest")
        if len(pbt) and len(intr) and intr.iloc[-1] > 0:
            k["interest_cover"] = float((pbt.iloc[-1] + intr.iloc[-1]) / intr.iloc[-1])
        else:
            k["interest_cover"] = None   # no interest bill = no risk
        cfo, npy = _get(d, "cash-flow|Cash from Operating Activity"), _get(d, "profit-loss|Net Profit")
        if len(cfo) and len(npy) and npy.iloc[-1] > 0:
            # 3-year sums smooth out one-off working-capital swings
            n = min(3, len(cfo), len(npy))
            k["cash_conversion"] = float(cfo.iloc[-n:].sum() / npy.iloc[-n:].sum())
        else:
            k["cash_conversion"] = None
        k["pe"] = _last(_get(d, "top|Stock P/E"))
        k["rev_cagr_5y"] = _cagr(_get(d, "profit-loss|Sales", "profit-loss|Revenue"), 5)
    return k


def _clean(v):
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return None
    return v


def judge(value, spec: dict) -> tuple[str, str]:
    """Returns (icon, word) for a KPI value under its thresholds."""
    if value is None:
        return "⚪", "no data"
    if "panic_above" in spec and value > spec["panic_above"]:
        return "🚨", "panic"
    if "panic_below" in spec and value < spec["panic_below"]:
        return "🚨", "panic"
    if "bad_above" in spec and value > spec["bad_above"]:
        return "🔴", "weak"
    if "bad_below" in spec and value < spec["bad_below"]:
        return "🔴", "weak"
    if "good_above" in spec and value >= spec["good_above"]:
        return "🟢", "strong"
    if "good_below" in spec and value <= spec["good_below"]:
        return "🟢", "strong"
    if not any(x in spec for x in ("good_above", "good_below", "bad_above", "bad_below")):
        return "", "compare with peers"
    return "🟡", "ok"


def fmt(value, unit: str) -> str:
    if value is None:
        return "—"
    if unit == "x":
        return f"{value:.1f}x"
    if unit == "pp":
        return f"{value:+.1f} pp"
    if unit == "%":
        return f"{value:.1f}%"
    if unit in ("₹ cr", "₹"):
        return f"₹{value:,.0f}"
    if unit == "₹ lakh":
        return f"₹{value:,.1f} lakh"
    if unit in ("employees", "stores", "count", "MW"):
        return f"{value:,.0f} {unit}"
    return f"{value:,.1f} {unit}".strip()


@dataclass
class Company:
    symbol: str
    name: str
    sector: str
    kind: str
    market_cap: float | None
    price: float | None
    consolidated: bool | None
    last_quarter: pd.Timestamp | None
    kpis: dict = field(default_factory=dict)        # id -> value
    manual: dict = field(default_factory=dict)      # id -> (value, date, note)
    alerts: list = field(default_factory=list)      # (icon, kpi name, value text, explanation)
    score: float = 0.0
    note: str = ""
    calc_hist: dict = field(default_factory=dict)   # calculated KPI id -> quarterly series


# ---------------------------------------------------------------- calculated industry KPIs
def _mseries(m: pd.DataFrame, kpi: str) -> pd.Series:
    r = m[m["kpi"] == kpi].dropna(subset=["date", "value"]).sort_values("date")
    s = pd.Series(r["value"].astype(float).values, index=pd.to_datetime(r["date"]).values)
    return s[~s.index.duplicated(keep="last")]


def calc_series(calc: str, m: pd.DataFrame, sales_q: pd.Series, fx: pd.Series) -> pd.Series:
    """Quarterly history of a calculated KPI, from hand-entered numbers + downloaded results."""
    sales_q = sales_q.dropna()
    if calc in ("rev_per_employee", "rpe_growth"):
        hc = _mseries(m, "headcount")
        common = hc.index.intersection(sales_q.index)
        rpe = (sales_q[common] * 4 / hc[common] * 100).where(hc[common] > 0).dropna()   # ₹ cr -> ₹ lakh
        if calc == "rev_per_employee":
            return rpe
        out = {}
        for d, v in rpe.items():
            prev_d = (d - pd.DateOffset(years=1)) + pd.offsets.MonthEnd(0)
            if prev_d in rpe.index and rpe[prev_d] > 0:
                out[d] = (v / rpe[prev_d] - 1) * 100
        return pd.Series(out, dtype=float).sort_index()
    if calc == "book_to_bill":
        tcv = _mseries(m, "tcv")
        out = {}
        for d, v in tcv.items():
            if d not in sales_q.index or sales_q[d] <= 0:
                continue
            win = fx[(fx.index > d - pd.DateOffset(months=3)) & (fx.index <= d)] if fx is not None else []
            rate = float(win.mean()) if len(win) else (float(fx[fx.index <= d].iloc[-1]) if fx is not None and len(fx[fx.index <= d]) else None)
            if rate:
                out[d] = v * rate * 100 / sales_q[d]     # $ bn -> ₹ crore = rate x 100
        return pd.Series(out, dtype=float).sort_index()
    return pd.Series(dtype=float)


def build(sector: str, cfg: dict, data: dict, manual_df: pd.DataFrame) -> list[Company]:
    sec = cfg["sectors"][sector]
    kind = sec.get("type", "general")
    specs = cfg["auto_kpis"][kind]
    mspecs = cfg.get("manual_kpis", {}).get(sector, [])
    fx = db.load_series("fx_usdinr") if any(s.get("calc") for s in mspecs) else None
    out = []
    for c in sec["companies"]:
        sym = c["symbol"]
        d = data.get(sym, {})
        kp = {k: _clean(v) for k, v in compute_kpis(d, kind).items()} if d else {}
        for k in c.get("skip", []) or []:
            if k in kp:
                kp[k] = None
        q = _get(d, "quarters|Sales", "quarters|Revenue")
        cons = _get(d, "meta|consolidated")
        co = Company(sym, c["name"], sector, kind,
                     _last(_get(d, "top|Market Cap")), _last(_get(d, "top|Current Price")),
                     bool(cons.iloc[-1]) if len(cons) else None,
                     q.index[-1] if len(q) else None, kp, note=c.get("note", ""))
        m = manual_df[manual_df["symbol"] == sym]
        for ms in mspecs:
            if ms.get("calc"):
                hist = calc_series(ms["calc"], m, q, fx)
                co.calc_hist[ms["id"]] = hist
                if len(hist):
                    co.manual[ms["id"]] = (float(hist.iloc[-1]), hist.index[-1], "calculated")
                continue
            rows = m[m["kpi"] == ms["id"]].sort_values("date")
            if len(rows):
                r = rows.iloc[-1]
                co.manual[ms["id"]] = (float(r["value"]), r["date"], r["note"] if isinstance(r["note"], str) else "")
        points = []
        for spec in specs + mspecs:
            val = kp.get(spec["id"]) if spec in specs else co.manual.get(spec["id"], (None,))[0]
            icon, word = judge(val, spec)
            if icon == "🚨":
                co.alerts.append((icon, spec["name"], fmt(val, spec["unit"]), spec.get("panic_text", "")))
            elif icon == "🔴" and spec.get("type") == "KRI":
                co.alerts.append((icon, spec["name"], fmt(val, spec["unit"]), spec.get("why", "")))
            points.append({"🟢": 1, "🟡": 0, "🔴": -1, "🚨": -2}.get(icon))
        pts = [p for p in points if p is not None]
        co.score = sum(pts) / len(pts) if pts else 0.0
        out.append(co)
    out.sort(key=lambda x: -(x.market_cap or 0))
    return out


def score_word(score: float) -> str:
    if score >= 0.4:
        return "🟢 Strong"
    if score < -0.1:
        return "🔴 Weak"
    return "🟡 Mixed"


def peer_table(companies: list[Company], cfg: dict, kind: str) -> pd.DataFrame:
    specs = cfg["auto_kpis"][kind]
    rows = []
    for co in companies:
        r = {"Company": co.name, "Overall": score_word(co.score) if co.kpis else "⚪ no data",
             "Mkt cap (₹ cr)": co.market_cap}
        for s in specs:
            v = co.kpis.get(s["id"])
            icon, _ = judge(v, s)
            r[s["name"]] = f"{icon} {fmt(v, s['unit'])}".strip()
        r["Alerts"] = len(co.alerts)
        rows.append(r)
    return pd.DataFrame(rows)


def sector_medians(companies: list[Company], ids: list[str]) -> dict[str, float | None]:
    out = {}
    for i in ids:
        vals = [c.kpis.get(i) for c in companies if c.kpis.get(i) is not None]
        out[i] = float(pd.Series(vals).median()) if vals else None
    return out
