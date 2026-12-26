"""Turns raw series into what the dashboard shows: display series, signals and plain-English insights."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
import yaml

from .paths import CATALOG_FILE

SIGNAL_META = {
    "positive": {"icon": "🟢", "label": "Positive", "score": 1},
    "neutral": {"icon": "🟡", "label": "Neutral", "score": 0},
    "negative": {"icon": "🔴", "label": "Negative", "score": -1},
    "info": {"icon": "⚪", "label": "Context", "score": None},
    "nodata": {"icon": "⚫", "label": "No data", "score": None},
}
STALE_DAYS = {"D": 10, "M": 100, "Q": 200, "A": 800}


# ------------------------------------------------------------------ catalog
def load_catalog() -> dict:
    with open(CATALOG_FILE, encoding="utf-8") as f:
        cat = yaml.safe_load(f)
    cat["by_id"] = {i["id"]: i for i in cat["indicators"]}
    return cat


# ------------------------------------------------------------------ formatting
def fmt_value(v: float | None, unit: str, signed: bool = False) -> str:
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "–"
    sign = "+" if signed and v > 0 else ""
    if unit == "%":
        return f"{sign}{v:.1f}%" if abs(v) >= 10 else f"{sign}{v:.2f}%"
    if unit == "pp":
        return f"{v:+.2f} pp"
    if unit == "% of GDP":
        return f"{sign}{v:.1f}% of GDP"
    if unit == "$ bn":
        return f"{sign}${v:,.1f} bn" if v >= 0 else f"-${abs(v):,.1f} bn"
    if unit == "₹ per $":
        return f"₹{v:.2f}"
    if unit == "$/bbl":
        return f"${v:.1f}"
    if unit == "$/oz":
        return f"${v:,.0f}"
    if unit == "index":
        return f"{sign}{v:,.1f}" if abs(v) < 100 else f"{sign}{v:,.0f}"
    return f"{sign}{v:,.2f} {unit}"


def fmt_change(delta: float | None, unit: str, kind: str) -> str:
    """Change between two readings: percentage points for rates, % for prices/levels."""
    if delta is None or np.isnan(delta):
        return "–"
    if kind in ("growth", "rate") or unit in ("%", "pp", "% of GDP"):
        return f"{delta:+.2f} pp"
    if unit == "$ bn":
        return f"{delta:+.1f} $ bn"
    return f"{delta:+.1f}%"


def period_label(d: pd.Timestamp, freq: str) -> str:
    d = pd.Timestamp(d)
    if freq == "M":
        return d.strftime("%b %Y")
    if freq == "Q":
        fy_end = d.year + 1 if d.month >= 4 else d.year
        q = {6: 1, 9: 2, 12: 3, 3: 4}.get(d.month, 0)
        start = (d - pd.offsets.QuarterBegin(startingMonth=1)).strftime("%b")
        return f"Q{q} FY{str(fy_end)[2:]} ({start}–{d.strftime('%b %Y')})"
    if freq == "A":
        return str(d.year)
    return d.strftime("%d %b %Y")


# ------------------------------------------------------------------ series
def add_derived(raw: dict[str, pd.Series]) -> dict[str, pd.Series]:
    out = dict(raw)
    # 10-year yield: FBIL (daily, from 2018) resampled to month-end, OECD/FRED monthly before that
    fb, fr = raw.get("gsec_10y"), raw.get("in_10y_yield")
    parts = []
    if fb is not None and len(fb):
        fbm = fb.resample("ME").last().dropna()
        parts.append(fbm)
        if fr is not None and len(fr):
            parts.insert(0, fr[fr.index < fbm.index[0]])
    elif fr is not None:
        parts.append(fr)
    if parts:
        out["gsec_10y_long"] = pd.concat(parts).sort_index()
    if fb is not None and raw.get("gsec_1y") is not None:
        out["gsec_10y_minus_1y"] = (fb - raw["gsec_1y"]).dropna()
    y, r = out.get("gsec_10y_long"), raw.get("policy_repo_rate")
    if y is not None and r is not None and len(y) and len(r):
        repo_at = r.sort_index().reindex(r.index.union(y.index)).ffill().reindex(y.index)
        out["term_spread"] = (y - repo_at).dropna()
    return out


def display_series(ind: dict, data: dict[str, pd.Series]) -> pd.Series:
    s = data.get(ind["series"])
    if s is None or s.dropna().empty:
        return pd.Series(dtype=float)
    s = s.dropna().sort_index()
    s = s[~s.index.duplicated(keep="last")]
    if ind.get("transform") == "yoy":
        freq = ind.get("freq", "M")
        rule, periods = {"M": ("ME", 12), "Q": ("QE-DEC", 4), "A": ("YE", 1)}[freq]
        s = s.resample(rule).last()
        s = (s / s.shift(periods) - 1) * 100
    if ind.get("step") and len(s):
        today = pd.Timestamp.today().normalize()
        if s.index[-1] < today:
            s = pd.concat([s, pd.Series([s.iloc[-1]], index=[today])])
    return s.dropna()


# ------------------------------------------------------------------ analysis
@dataclass
class Analysis:
    ind: dict
    series: pd.Series
    signal: str = "nodata"
    latest: float | None = None
    latest_date: pd.Timestamp | None = None
    prev: float | None = None
    prev_date: pd.Timestamp | None = None
    year_ago: float | None = None
    year_ago_date: pd.Timestamp | None = None
    direction: str = "flat"             # rising | falling | flat
    trend_text: str = ""
    percentile: float | None = None
    extreme_text: str = ""
    stale: bool = False
    returns: dict = field(default_factory=dict)   # for prices: {"1M": .., "3M": .., "1Y": ..}
    notes: list = field(default_factory=list)
    insight: str = ""
    headline: str = ""
    panic_metric: float | None = None     # the number compared with panic levels
    panic_active: list = field(default_factory=list)   # texts of breached panic levels
    panic_near: list = field(default_factory=list)     # levels we are close to
    panic_levels: list = field(default_factory=list)   # (description, text) for every level

    @property
    def icon(self) -> str:
        return SIGNAL_META[self.signal]["icon"]

    @property
    def signal_label(self) -> str:
        return SIGNAL_META[self.signal]["label"]

    @property
    def score(self):
        return SIGNAL_META[self.signal]["score"]

    def value_str(self) -> str:
        return fmt_value(self.latest, self.ind.get("unit", ""))

    def period_str(self) -> str:
        return period_label(self.latest_date, self.ind.get("freq", "M")) if self.latest_date is not None else ""


def _asof(s: pd.Series, d: pd.Timestamp):
    sub = s[s.index <= d]
    return (sub.iloc[-1], sub.index[-1]) if len(sub) else (None, None)


def _pct_return(s: pd.Series, days: int) -> float | None:
    v0, _ = _asof(s, s.index[-1] - pd.Timedelta(days=days))
    return None if v0 in (None, 0) else (s.iloc[-1] / v0 - 1) * 100


def analyze(ind: dict, data: dict[str, pd.Series]) -> Analysis:
    s = display_series(ind, data)
    a = Analysis(ind=ind, series=s)
    if s.empty:
        a.signal = "nodata"
        a.insight = ("No data yet. " + (f"Add it in data/manual/manual_data.csv. {ind.get('how_to', '')}"
                                        if ind.get("manual") else "Run a data refresh."))
        return a

    kind, freq, unit = ind.get("kind"), ind.get("freq", "M"), ind.get("unit", "")
    good = ind.get("good", "neutral")
    a.latest, a.latest_date = float(s.iloc[-1]), s.index[-1]
    a.stale = (pd.Timestamp.today() - a.latest_date).days > STALE_DAYS.get(freq, 100) and not ind.get("step")

    # previous reading and a year ago
    if len(s) > 1:
        a.prev, a.prev_date = float(s.iloc[-2]), s.index[-2]
    a.year_ago, a.year_ago_date = _asof(s, a.latest_date - pd.Timedelta(days=360))
    if a.year_ago_date is not None and (a.latest_date - a.year_ago_date).days > 400:
        a.year_ago = None

    # history: percentile over the last 10 years
    hist = s[s.index >= a.latest_date - pd.DateOffset(years=10)]
    if len(hist) >= 8 and kind != "snapshot":
        a.percentile = float((hist < a.latest).mean() * 100)
        if a.percentile >= 85 or a.percentile <= 15:
            high = a.percentile >= 85
            earlier = s[s.index < a.latest_date]
            beyond = earlier[earlier >= a.latest] if high else earlier[earlier <= a.latest]
            word = "highest" if high else "lowest"
            min_gap = {"D": 90, "M": 180, "Q": 270, "A": 700}.get(freq, 180)
            if len(beyond) and (a.latest_date - beyond.index[-1]).days >= min_gap:
                a.extreme_text = f"the {word} since {period_label(beyond.index[-1], freq)}"
            elif len(beyond):
                pass  # the record was set very recently; not worth a remark
            else:
                a.extreme_text = f"the {word} in the available history (since {period_label(s.index[0], freq)})"

    # trend & direction
    dir_score = 0
    if kind == "price":
        for k, days in {"1M": 30, "3M": 91, "1Y": 365}.items():
            if unit == "%":   # a yield: change in percentage points, not %
                v0, _ = _asof(s, a.latest_date - pd.Timedelta(days=days))
                a.returns[k] = None if v0 is None else a.latest - v0
            else:
                a.returns[k] = _pct_return(s, days)
        ma200 = s[s.index > a.latest_date - pd.Timedelta(days=290)].mean()
        r3 = a.returns.get("3M") or 0
        above = a.latest > ma200
        if above and r3 > 0:
            a.direction, dir_score = "rising", 1
        elif not above and r3 < 0:
            a.direction, dir_score = "falling", -1
        ch = "pp" if unit == "%" else "%"
        a.trend_text = (f"{'Up' if r3 >= 0 else 'Down'} {abs(r3):.1f}{' ' if ch == 'pp' else ''}{ch} over 3 months; "
                        f"{'above' if above else 'below'} its 200-day average ({fmt_value(ma200, unit)}).")
    elif ind.get("step"):
        v0, _ = _asof(s, a.latest_date - pd.Timedelta(days=365))
        if v0 is not None:
            d = a.latest - v0
            a.direction, dir_score = ("rising", 1) if d > 0.001 else ("falling", -1) if d < -0.001 else ("flat", 0)
            a.trend_text = (f"{'Raised' if d > 0 else 'Cut' if d < 0 else 'Unchanged'}"
                            f"{f' by {abs(d) * 100:.0f} bps' if d else ''} over the past 12 months.")
        changes = s[s.diff().fillna(0) != 0]
        if len(changes) > 1:
            a.trend_text += f" Last change: {changes.index[-1].strftime('%d %b %Y')}."
    elif kind == "snapshot":
        a.trend_text = "Snapshot (history accumulates with each refresh)."
    else:
        n = {"M": 3, "Q": 2, "A": 1, "D": 20}.get(freq, 3)
        if len(s) >= 2 * n:
            recent, before = s.iloc[-n:].mean(), s.iloc[-2 * n:-n].mean()
            diff = recent - before
            rolling_diffs = (s.rolling(n).mean() - s.rolling(n).mean().shift(n)).dropna()
            tol = max(0.05, 0.25 * float(rolling_diffs.tail(120).std() or 0))
            if diff > tol:
                a.direction, dir_score = "rising", 1
            elif diff < -tol:
                a.direction, dir_score = "falling", -1
            span = {"M": "3-month", "Q": "2-quarter", "A": "1-year", "D": "20-day"}[freq]
            prior = {"M": "prior 3 months", "Q": "prior 2 quarters", "A": "year before", "D": "prior 20 days"}[freq]
            word = {"rising": "Rising", "falling": "Falling", "flat": "Stable"}[a.direction]
            a.trend_text = (f"{word}: {span} average {fmt_value(recent, unit)} "
                            f"vs {fmt_value(before, unit)} in the {prior}.")

    # signal
    if good == "neutral":
        a.signal = "info"
    else:
        sign = 1 if good == "up" else -1
        score = dir_score * sign
        v = a.latest
        if good == "up":
            if ind.get("good_above") is not None and v >= ind["good_above"]:
                score += 1
            if ind.get("bad_below") is not None and v <= ind["bad_below"]:
                score -= 1
        else:
            if ind.get("good_below") is not None and v <= ind["good_below"]:
                score += 1
            if ind.get("bad_above") is not None and v >= ind["bad_above"]:
                score -= 1
        a.signal = "positive" if score >= 1 else "negative" if score <= -1 else "neutral"

    # panic thresholds
    _panic(a)
    if a.panic_active and a.signal != "info":
        a.signal = "negative"

    # conditional notes
    for n in ind.get("notes") or []:
        if ("above" in n and a.latest > n["above"]) or ("below" in n and a.latest < n["below"]):
            a.notes.append(n["text"])

    a.headline = _headline(a)
    a.insight = _insight(a)
    return a


def panic_description(ind: dict, level: dict) -> str:
    on, unit = ind.get("panic_on", "value"), ind.get("unit", "")
    if on == "drawdown":
        return f"Falls more than {level['above']:.0f}% from its 1-year high"
    if on == "change_1y":
        if "above" in level:
            return f"Rises more than {level['above']:.0f}% in a year"
        return f"Falls more than {abs(level['below']):.0f}% in a year"
    if "above" in level:
        return f"Above {fmt_value(level['above'], unit)}"
    return f"Below {fmt_value(level['below'], unit)}"


def _panic(a: Analysis) -> None:
    ind, s = a.ind, a.series
    levels = ind.get("panic") or []
    if not levels or s.empty:
        return
    on = ind.get("panic_on", "value")
    if on == "drawdown":
        high = s[s.index > a.latest_date - pd.Timedelta(days=365)].max()
        m = (1 - a.latest / high) * 100 if high else None
    elif on == "change_1y":
        v0, _ = _asof(s, a.latest_date - pd.Timedelta(days=365))
        m = (a.latest / v0 - 1) * 100 if v0 else None
    else:
        m = a.latest
    a.panic_metric = m
    for lv in levels:
        desc = panic_description(ind, lv)
        a.panic_levels.append((desc, lv["text"]))
        if m is None:
            continue
        thr = lv.get("above", lv.get("below"))
        tol = max(abs(thr) * 0.1, 0.25 if on == "value" else 2)
        if ("above" in lv and m > thr) or ("below" in lv and m < thr):
            a.panic_active.append(f"{desc}: {lv['text']}")
        elif ("above" in lv and m > thr - tol) or ("below" in lv and m < thr + tol):
            a.panic_near.append(desc)


def _headline(a: Analysis) -> str:
    ind, unit, kind = a.ind, a.ind.get("unit", ""), a.ind.get("kind")
    parts = [f"**{ind['name']}**: {a.value_str()} ({a.period_str()})"]
    if a.direction != "flat" and kind != "snapshot":
        parts.append(a.direction)
    if a.extreme_text:
        parts.append(a.extreme_text)
    return ", ".join(parts) + "."


def _insight(a: Analysis) -> str:
    ind = a.ind
    unit, kind, freq = ind.get("unit", ""), ind.get("kind"), ind.get("freq", "M")
    lines = []
    s = f"**Latest:** {a.value_str()} for {a.period_str()}"
    comps = []
    if a.prev is not None and kind not in ("snapshot",) and not ind.get("step") and freq != "D":
        comps.append(f"{fmt_value(a.prev, unit)} in {period_label(a.prev_date, freq)}")
    if a.year_ago is not None and freq not in ("A",) and kind != "snapshot":
        comps.append(f"{fmt_value(a.year_ago, unit)} a year earlier")
    if comps:
        s += " (vs " + "; ".join(comps) + ")"
    lines.append(s + ".")
    for p in a.panic_active:
        lines.insert(0, f"🚨 **Panic zone.** {p}")
    if a.panic_near and not a.panic_active:
        lines.append(f"⚠️ **Close to a panic level** ({'; '.join(a.panic_near)}).")
    if a.stale:
        lines.append(f"⚠ This is the latest data the source provides, but it is more than "
                     f"{STALE_DAYS.get(freq)} days old. Treat it as dated.")
    if a.trend_text:
        lines.append(f"**Direction:** {a.trend_text}")
    if a.percentile is not None:
        h = f"**Compared with the past:** higher than {a.percentile:.0f}% of readings in the last 10 years"
        if a.extreme_text:
            h += f": {a.extreme_text}"
        lines.append(h + ".")
    for n in a.notes:
        lines.append(f"**Note:** {n}")
    meaning = ind.get("rising") if a.direction == "rising" else ind.get("falling") if a.direction == "falling" else None
    if meaning:
        lines.append(f"**What it means:** {meaning}")
    elif ind.get("rule"):
        lines.append(f"**Rule of thumb:** {ind['rule']}")
    return "\n\n".join(lines)


# ------------------------------------------------------------------ sectors
def analyze_all(cat: dict, data: dict[str, pd.Series]) -> dict[str, Analysis]:
    return {iid: analyze(ind, data) for iid, ind in cat["by_id"].items()}


def market_stats(s: pd.Series | None, bench: pd.Series | None = None) -> dict:
    if s is None or s.dropna().empty:
        return {}
    s = s.dropna()
    out = {"last": float(s.iloc[-1]), "date": s.index[-1]}
    for k, d in {"1M": 30, "3M": 91, "6M": 182, "1Y": 365, "3Y": 1095}.items():
        out[k] = _pct_return(s, d)
    ma200 = s[s.index > s.index[-1] - pd.Timedelta(days=290)].mean()
    out["above_200dma"] = bool(s.iloc[-1] > ma200)
    out["drawdown"] = float((s.iloc[-1] / s[s.index > s.index[-1] - pd.Timedelta(days=365)].max() - 1) * 100)
    if bench is not None and not bench.dropna().empty:
        for k in ("3M", "1Y"):
            b = _pct_return(bench.dropna(), {"3M": 91, "1Y": 365}[k])
            out[f"rel_{k}"] = None if out[k] is None or b is None else out[k] - b
    return out


def relative_strength(s: pd.Series, bench: pd.Series, years: int = 5) -> pd.Series:
    df = pd.concat([s, bench], axis=1, join="inner").dropna()
    df = df[df.index >= df.index[-1] - pd.DateOffset(years=years)] if len(df) else df
    if df.empty:
        return pd.Series(dtype=float)
    ratio = df.iloc[:, 0] / df.iloc[:, 1]
    return ratio / ratio.iloc[0] * 100


def sector_scorecard(cat: dict, analyses: dict[str, Analysis], data: dict[str, pd.Series]) -> pd.DataFrame:
    rows = []
    bench = data.get("mkt_nifty50")
    for sid, sec in cat["sectors"].items():
        inds = [a for a in analyses.values() if sid in (a.ind.get("sectors") or [])]
        scored = [a for a in inds if a.score is not None]
        pos = sum(a.signal == "positive" for a in scored)
        neu = sum(a.signal == "neutral" for a in scored)
        neg = sum(a.signal == "negative" for a in scored)
        macro_score = (pos - neg) / len(scored) if scored else None
        m = market_stats(data.get(sec["index"]), bench)
        rows.append({
            "sector_id": sid, "Sector": sec["name"], "short": sec.get("short", sec["name"]),
            "Macro score": macro_score, "🟢": pos, "🟡": neu, "🔴": neg,
            "KPIs with data": f"{len(scored)}/{len(inds)}",
            "Index 3M %": m.get("3M"), "Index 1Y %": m.get("1Y"),
            "vs Nifty 1Y (pp)": m.get("rel_1Y"),
            "Above 200-DMA": m.get("above_200dma"),
        })
    return pd.DataFrame(rows).sort_values("Macro score", ascending=False, na_position="last")


def score_label(x: float | None) -> str:
    if x is None or np.isnan(x):
        return "⚫ No data"
    if x >= 0.5:
        return "🟢 Supportive"
    if x < 0:
        return "🔴 Headwinds"
    return "🟡 Mixed"
