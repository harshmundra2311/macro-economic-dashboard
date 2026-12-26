"""Shared helpers for all pages: cached data loading and reusable UI blocks."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from macrodash import analytics, charts, db  # noqa: E402
from macrodash.paths import CATALOG_FILE, DB_PATH  # noqa: E402


def _stamp() -> tuple:
    """Changes whenever the database or catalog changes -> invalidates caches."""
    return (DB_PATH.stat().st_mtime if DB_PATH.exists() else 0, CATALOG_FILE.stat().st_mtime)


@st.cache_data(show_spinner="Loading data…")
def _load(stamp: tuple):
    cat = analytics.load_catalog()
    data = analytics.add_derived(db.load_all()) if DB_PATH.exists() else {}
    analyses = analytics.analyze_all(cat, data)
    return cat, data, analyses


def load():
    return _load(_stamp())


def has_data() -> bool:
    _, data, _ = load()
    return bool(data)


def no_data_message():
    st.info("No data yet. Click **🔄 Refresh macro data** in the sidebar (takes a few minutes the first time).")


# ------------------------------------------------------------------ UI blocks
def md(text: str) -> str:
    """Escape $ so Streamlit doesn't treat dollar amounts as maths."""
    return (text or "").replace("\\$", "$").replace("$", "\\$")

def signal_chip(a: analytics.Analysis) -> str:
    txt = f"{a.icon} {a.signal_label}"
    if a.stale:
        txt += " · ⚠ dated"
    return txt


def tile(a: analytics.Analysis):
    ind = a.ind
    unit = ind.get("unit", "")
    if a.latest is None:
        st.metric(ind["name"], "–", help=ind.get("what"))
        st.caption(signal_chip(a))
        return
    if ind.get("kind") == "price":
        r = a.returns.get("1M")
        delta = None if r is None else (f"{r:+.2f} pp (1M)" if unit == "%" else f"{r:+.1f}% (1M)")
    elif ind.get("step"):
        v0, _ = analytics._asof(a.series, a.latest_date - pd.Timedelta(days=365))
        delta = None if v0 is None else f"{(a.latest - v0) * 100:+.0f} bps (1Y)"
    else:
        delta = None if a.prev is None else analytics.fmt_change(a.latest - a.prev, unit, ind.get("kind"))
    good = ind.get("good", "neutral")
    color = "normal" if good == "up" else "inverse" if good == "down" else "off"
    st.metric(ind["name"], a.value_str(), delta=delta, delta_color=color,
              help=f"{ind.get('what', '')}  \nPeriod: {a.period_str()}")
    st.caption(f"{signal_chip(a)} · {a.period_str()}")
    if a.panic_active:
        st.markdown(":red[**🚨 Panic zone**]", help=" ".join(a.panic_active))
    elif a.panic_near:
        st.caption("⚠️ Close to a panic level")


def about(ind: dict):
    st.markdown(md(f"**What it is.** {ind.get('what', '')}"))
    st.markdown(md(f"**Why investors care.** {ind.get('why', '')}"))
    if ind.get("rising"):
        st.markdown(md(f"**When it rises.** {ind['rising']}"))
    if ind.get("falling"):
        st.markdown(md(f"**When it falls.** {ind['falling']}"))
    if ind.get("rule"):
        st.markdown(md(f"**Rule of thumb.** {ind['rule']}"))
    if ind.get("panic"):
        st.markdown("**🚨 Panic levels** (where real economic trouble tends to start):")
        for lv in ind["panic"]:
            from macrodash.analytics import panic_description
            st.markdown(md(f"- **{panic_description(ind, lv)}**: {lv['text']}"))
    src = ind.get("source", "")
    if ind.get("source_url"):
        src = f"[{src}]({ind['source_url']})"
    st.caption(f"Source: {src}" + (f" · Manual entry: {ind['how_to']}" if ind.get("manual") else ""))


def indicator_card(a: analytics.Analysis, key: str, height: int = 260, years: int = 10):
    ind = a.ind
    with st.container(border=True):
        st.markdown(f"##### {ind['name']}")
        if a.latest is None:
            st.caption(signal_chip(a))
            s = manual_status(ind) if ind.get("manual") else None
            st.markdown(md(s) if s else md(a.insight))
            with st.expander("About this indicator"):
                about(ind)
            return
        st.markdown(f"**{a.value_str()}** · {a.period_str()} · {signal_chip(a)}")
        st.plotly_chart(charts.indicator_chart(a.series, ind, height=height, years=years),
                        width="stretch", key=f"chart_{key}", config={"displayModeBar": False})
        st.markdown(md(a.insight))
        with st.expander("About this indicator"):
            about(ind)


def grid(analyses: list[analytics.Analysis], key: str, cols: int = 2):
    for i in range(0, len(analyses), cols):
        row = st.columns(cols)
        for c, a in zip(row, analyses[i:i + cols]):
            with c:
                indicator_card(a, key=f"{key}_{a.ind['id']}")


def manual_status(ind: dict) -> str | None:
    """For a hand-entered indicator that has numbers but nothing to show yet, explain what is missing."""
    _, data, _ = load()
    raw = data.get(ind["series"])
    if raw is None or raw.dropna().empty:
        return None
    raw = raw.dropna().sort_index()
    freq = ind.get("freq", "M")
    last_d, last_v = raw.index[-1], raw.iloc[-1]
    txt = (f"You added {len(raw)} number{'s' if len(raw) != 1 else ''} "
           f"(latest: {period_name(last_d, freq)} = {last_v:,.0f}).")
    if ind.get("transform") == "yoy":
        need = (last_d - pd.DateOffset(months=12)) + pd.offsets.MonthEnd(0)
        txt += (f" To show growth, the dashboard also needs **{period_name(need, freq)}**. "
                "Add it on the **Data & refresh** page (use the *Same month last year* box).")
    return txt


def awaiting(analyses: list[analytics.Analysis]):
    missing = [a for a in analyses if a.latest is None]
    if not missing:
        return
    partial = [(a, manual_status(a.ind)) for a in missing]
    partial = [(a, s) for a, s in partial if s]
    for a, s in partial:
        st.warning(md(f"⏳ **{a.ind['name']}**: {s}"))
    rest = [a for a in missing if a not in [p[0] for p in partial]]
    if not rest:
        return
    with st.expander(f"⚫ {len(rest)} indicator(s) waiting for you to add numbers"):
        st.caption("These have no free automatic source. Add numbers on the **Data & refresh** page "
                   "and they will appear here with signals and insights.")
        for a in rest:
            st.markdown(md(f"- **{a.ind['name']}**: {a.ind.get('how_to', '')}"))


def summary_table(analyses: list[analytics.Analysis]) -> pd.DataFrame:
    rows = []
    for a in analyses:
        if a.latest is None:
            continue
        rows.append({"Indicator": a.ind["name"], "Latest": a.value_str(), "Period": a.period_str(),
                     "Trend": {"rising": "▲ rising", "falling": "▼ falling", "flat": "▶ stable"}[a.direction]
                     if a.ind.get("kind") != "snapshot" else "–",
                     "Signal": signal_chip(a)})
    return pd.DataFrame(rows)


def ordered(analyses: list[analytics.Analysis]) -> list[analytics.Analysis]:
    """Indicators with data first, then by catalog order."""
    return sorted(analyses, key=lambda a: a.latest is None)


# ------------------------------------------------------------------ simple data-entry helpers
def period_options(freq: str, n: int | None = None) -> dict[str, pd.Timestamp]:
    """Recent months ('Nov 2026') or quarters ('Q2 FY27 (Jul-Sep 2026)'), newest first, -> period-end date.
    The first option is the latest period that has already ended."""
    today = pd.Timestamp.today().normalize()
    out: dict[str, pd.Timestamp] = {}
    if freq == "Q":
        end = (today - pd.offsets.QuarterEnd(1)) if today != today + pd.offsets.QuarterEnd(0) else today
        for i in range(n or 16):
            d = (end - pd.offsets.QuarterEnd(i)) if i else end
            d = d.normalize()
            fy = d.year + (1 if d.month > 3 else 0)
            q = {6: 1, 9: 2, 12: 3, 3: 4}[d.month]
            start = d - pd.offsets.MonthBegin(3)
            out[f"Q{q} FY{fy % 100:02d} ({start:%b}-{d:%b %Y})"] = d
    else:
        end = (today.replace(day=1) - pd.Timedelta(days=1)).normalize()
        for i in range(n or 36):
            d = (end - pd.offsets.MonthEnd(i)) if i else end
            out[f"{d:%b %Y}"] = d.normalize()
    return out


def period_name(d, freq: str) -> str:
    d = pd.Timestamp(d)
    if freq == "Q":
        fy = d.year + (1 if d.month > 3 else 0)
        q = {6: 1, 9: 2, 12: 3, 3: 4}.get(d.month)
        return f"Q{q} FY{fy % 100:02d}" if q else f"{d:%b %Y}"
    return f"{d:%b %Y}"
