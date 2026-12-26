import common
import pandas as pd
import streamlit as st

from macrodash import analytics, charts

cat, data, A = common.load()
st.title("🏭 Sector deep-dive")
if not data:
    common.no_data_message()
    st.stop()

sectors = cat["sectors"]
ids = list(sectors)
default = st.query_params.get("sector", ids[0])
sid = st.selectbox("Sector", ids, index=ids.index(default) if default in ids else 0,
                   format_func=lambda k: sectors[k]["name"])
st.query_params["sector"] = sid
sec = sectors[sid]
items = common.ordered([a for a in A.values() if sid in (a.ind.get("sectors") or [])])
scored = [a for a in items if a.score is not None]
macro_score = (sum(a.score for a in scored) / len(scored)) if scored else None

st.markdown(f"## {sec['name']}")
st.markdown(sec["summary"])

# ------------------------------------------------------------------ market snapshot
bench = data.get("mkt_nifty50")
idx = data.get(sec["index"])
m = analytics.market_stats(idx, bench)
c = st.columns(6)
c[0].metric("Macro backdrop", analytics.score_label(macro_score),
            help="Average of this sector's KPI signals (🟢 = +1, 🟡 = 0, 🔴 = -1). Supportive ≥ +0.5, Mixed 0 to +0.5, Headwinds < 0.")
if m:
    name = sec["index"].replace("mkt_", "").replace("_", " ").title()
    c[1].metric(f"Index ({name})", f"{m['last']:,.0f}")
    for col, k in zip(c[2:5], ["1M", "3M", "1Y"]):
        col.metric(f"{k} return", "–" if m.get(k) is None else f"{m[k]:+.1f}%")
    rel = m.get("rel_1Y")
    c[5].metric("vs Nifty 50 (1Y)", "–" if rel is None else f"{rel:+.1f} pp",
                help="Sector index 1-year return minus Nifty 50 1-year return.")
    st.caption(f"Index {'above' if m['above_200dma'] else 'below'} its 200-day average · "
               f"{m['drawdown']:.1f}% from its 52-week high · prices as of {m['date']:%d %b %Y}"
               + (" · Capital goods uses an equal-weight basket of 8 large stocks (L&T, ABB, BHEL, Cummins, HAL, BEL, Thermax, CG Power)."
                  if sec["index"] == "mkt_capgoods_basket" else ""))

left, right = st.columns(2)
with left, st.container(border=True):
    st.markdown("**Key drivers**")
    for d in sec.get("drivers", []):
        st.markdown(f"- {d}")
with right, st.container(border=True):
    st.markdown("**What to watch (investor playbook)**")
    for d in sec.get("watch", []):
        st.markdown(f"- {d}")

# ------------------------------------------------------------------ price & relative strength
if idx is not None and bench is not None and len(idx):
    l2, r2 = st.columns(2)
    with l2, st.container(border=True):
        st.markdown("##### Sector index")
        ind = {"name": sec["name"], "unit": "index", "freq": "D", "kind": "price"}
        st.plotly_chart(charts.indicator_chart(idx, ind, height=280, years=5), width="stretch",
                        key="sec_px", config={"displayModeBar": False})
    with r2, st.container(border=True):
        st.markdown("##### Relative strength vs Nifty 50 (5 years)")
        rs = analytics.relative_strength(idx, bench, years=5)
        st.plotly_chart(charts.relative_chart(rs, sec["name"]), width="stretch",
                        key="sec_rs", config={"displayModeBar": False})
        st.caption("A rising line means the sector is outperforming the market. Compare with the macro KPIs below: "
                   "a sector whose fundamentals improve while the line is still falling may be early in a turn; "
                   "a soaring line with deteriorating KPIs suggests the market is ahead of fundamentals.")

# ------------------------------------------------------------------ KPI scorecard
st.markdown("### KPI scorecard")
tbl = common.summary_table(items)
if not tbl.empty:
    st.dataframe(tbl, hide_index=True, width="stretch")

# ------------------------------------------------------------------ top companies
@st.cache_data(show_spinner=False)
def _companies(stamp, sector):
    from macrodash import companies as C
    cfg = C.load_config()
    if sector not in cfg["sectors"]:
        return None
    cos = C.build(sector, cfg, C.load_company_data(), C.load_manual())
    kind = cfg["sectors"][sector].get("type", "general")
    keep = (["Company", "Overall", "Interest income growth (latest quarter)", "Profit growth (latest quarter)",
             "Gross NPA (bad loans)", "Return on equity (ROE)", "Alerts"] if kind == "bank" else
            ["Company", "Overall", "Sales growth (latest quarter)", "Profit growth (latest quarter)",
             "Operating margin (latest quarter)", "Return on equity (ROE)", "Debt to equity", "Alerts"])
    tbl = C.peer_table(cos, cfg, kind)
    return tbl[[k for k in keep if k in tbl]] if any(c.kpis for c in cos) else None


from macrodash.paths import COMPANY_MANUAL_FILE, DB_PATH  # noqa: E402
stamp = tuple(p.stat().st_mtime if p.exists() else 0 for p in (DB_PATH, COMPANY_MANUAL_FILE))
ctbl = _companies(stamp, sid)
with st.container(border=True):
    st.markdown("##### Top 10 companies at a glance")
    if ctbl is None:
        st.caption("No company data yet: click **🏢 Refresh company data** in the sidebar.")
    else:
        st.dataframe(ctbl, hide_index=True, width="stretch")
        st.caption("Open **🏢 Companies** in the menu for charts, risk alerts and all KPIs of these companies.")

if sid == "banking":
    cr, dp = A["bank_credit_yoy"].series, A["bank_deposit_yoy"].series
    if len(cr) and len(dp):
        with st.container(border=True):
            st.markdown("##### Credit vs deposit growth")
            st.plotly_chart(charts.compare_chart({"Credit": cr, "Deposits": dp}, "%"), width="stretch",
                            key="cmp_bank", config={"displayModeBar": False})

common.grid([a for a in items if a.latest is not None], key=f"sec_{sid}")
common.awaiting(items)
