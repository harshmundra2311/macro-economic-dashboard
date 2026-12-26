import common
import pandas as pd
import streamlit as st

from macrodash import charts
from macrodash import companies as C
from macrodash.paths import COMPANIES_FILE, COMPANY_MANUAL_FILE, DB_PATH


@st.cache_data(show_spinner="Loading company data…")
def _load(stamp):
    return C.load_config(), C.load_company_data()


def _mtime(p):
    return p.stat().st_mtime if p.exists() else 0


cfg, data = _load((_mtime(DB_PATH), _mtime(COMPANIES_FILE)))
manual_df = C.load_manual()
cat, _, _ = common.load()

st.title("🏢 Companies: KPIs & risk alerts")
st.markdown(
    "The 10 largest listed companies in each sector, checked on the numbers that matter for that industry.  \n"
    "**KPI** = *Key Performance Indicator*, how well the business is doing.  "
    "**KRI** = *Key Risk Indicator*, an early warning that something could go wrong.  \n"
    "🟢 strong · 🟡 okay · 🔴 weak · 🚨 panic level (serious risk) · ⚪ no data")

sectors = cfg["sectors"]
ids = list(sectors)
default = st.query_params.get("sector", ids[0])
sid = st.selectbox("Sector", ids, index=ids.index(default) if default in ids else 0,
                   format_func=lambda k: cat["sectors"].get(k, {}).get("name", k))
st.query_params["sector"] = sid
kind = sectors[sid].get("type", "general")
specs = cfg["auto_kpis"][kind]
mspecs = cfg.get("manual_kpis", {}).get(sid, [])
input_specs = [s for s in mspecs if not s.get("calc")]      # numbers you type
calc_specs = [s for s in mspecs if s.get("calc")]           # worked out from them


def _tag(s):
    return " (calculated)" if s.get("calc") else " (you enter)"

if not data:
    st.info("No company data yet. Click **🏢 Refresh company data** in the sidebar "
            "(reads about 100 company pages, takes 4-5 minutes).")
    st.stop()

cos = C.build(sid, cfg, data, manual_df)
have = [c for c in cos if c.kpis]
if not have:
    st.warning("No data for this sector's companies yet. Run **🏢 Refresh company data**.")
    st.stop()

# ------------------------------------------------------------------ headline
lastq = max((c.last_quarter for c in have if c.last_quarter is not None), default=None)
med = C.sector_medians(have, [s["id"] for s in specs])
spec_by_id = {s["id"]: s for s in specs}
head_ids = (["rev_growth_q", "profit_growth_q", "gnpa", "roe"] if kind == "bank"
            else ["rev_growth_q", "profit_growth_q", "opm_q", "roe"])
cols = st.columns(5)
for col, i in zip(cols, head_ids):
    s = spec_by_id[i]
    icon, _ = C.judge(med.get(i), s)
    col.metric(f"Median: {s['name']}", C.fmt(med.get(i), s["unit"]), help=s["what"])
    col.caption(f"{icon} typical company in this sector".strip())
n_panic = sum(1 for c in have for a in c.alerts if a[0] == "🚨")
n_red = sum(1 for c in have for a in c.alerts if a[0] == "🔴")
cols[4].metric("Risk alerts", f"🚨 {n_panic} · 🔴 {n_red}",
               help="🚨 = a panic level is breached. 🔴 = a risk indicator (KRI) is in the weak zone.")
if lastq is not None:
    cols[4].caption(f"Latest results: {charts._fy_label(lastq, True)}")

# ------------------------------------------------------------------ alerts
alerts = [(c, a) for c in have for a in c.alerts]
if alerts:
    alerts.sort(key=lambda x: x[1][0] != "🚨")
    with st.container(border=True):
        st.markdown("#### 🚨 Risk monitor")
        st.caption("Companies where a risk number has crossed a warning or panic level. "
                   "These are prompts to dig deeper, not sell signals.")
        for c, (icon, name, val, text) in alerts[:12]:
            st.markdown(common.md(f"{icon} **{c.name}**, {name}: **{val}**. {text}"))
        if len(alerts) > 12:
            st.caption(f"…and {len(alerts) - 12} more (see the company detail tab).")
else:
    st.success("✅ No risk alerts in this sector right now.")

# ------------------------------------------------------------------ peer table
st.markdown("#### Peer table")
st.caption("Sorted by market value. Hover a column title to see what it means. "
           "\"Latest quarter\" growth compares with the same quarter a year ago.")
tbl = C.peer_table(cos, cfg, kind)
help_by_name = {s["name"]: f"{s['type']}: {s['what']}" for s in specs}
colcfg = {"Mkt cap (₹ cr)": st.column_config.NumberColumn(format="localized", help="Market value of all shares, ₹ crore"),
          "Alerts": st.column_config.NumberColumn(help="Number of 🚨/🔴 risk alerts")}
for name, h in help_by_name.items():
    colcfg[name] = st.column_config.TextColumn(help=h)
st.dataframe(tbl, hide_index=True, width="stretch", column_config=colcfg)

tab_peer, tab_co, tab_manual, tab_help = st.tabs(
    ["📊 Compare peers", "🔍 Company detail", "✍️ Industry KPIs (enter yourself)", "📘 What the numbers mean"])

# ------------------------------------------------------------------ compare peers
with tab_peer:
    mlabel = {m["name"] + ("" if m.get("calc") else " (you enter)"): m for m in mspecs}
    names = [s["name"] for s in specs] + list(mlabel)
    pick = st.selectbox("Compare companies on", names, key="peer_kpi")
    if pick in mlabel:
        s = mlabel[pick]
        vals = [c.manual.get(s["id"], (None,))[0] for c in cos]
        median = None
    else:
        s = next(x for x in specs if x["name"] == pick)
        vals = [c.kpis.get(s["id"]) for c in cos]
        median = med.get(s["id"])
    if all(v is None for v in vals):
        st.info("No values for this KPI yet." + (f" {s['needs']} in the ✍️ tab." if s.get("needs") else
                                                 " Enter them in the ✍️ tab." if pick in mlabel else ""))
    else:
        st.plotly_chart(charts.peer_bars([c.name for c in cos], vals, s["name"], s["unit"], median=median),
                        width="stretch", config={"displayModeBar": False}, key="peer_chart")
    st.markdown(f"**What it is.** {s['what']}  \n**Why it matters.** {s['why']}")
    th = []
    if "good_above" in s: th.append(f"🟢 above {s['good_above']}")
    if "good_below" in s: th.append(f"🟢 below {s['good_below']}")
    if "bad_below" in s: th.append(f"🔴 below {s['bad_below']}")
    if "bad_above" in s: th.append(f"🔴 above {s['bad_above']}")
    if "panic_above" in s: th.append(f"🚨 above {s['panic_above']}")
    if "panic_below" in s: th.append(f"🚨 below {s['panic_below']}")
    if th:
        st.caption("Levels used: " + " · ".join(th) + f" ({s['unit']})")
    if s.get("panic_text"):
        st.caption(f"🚨 If it crosses the panic level: {s['panic_text']}")

# ------------------------------------------------------------------ company detail
with tab_co:
    by_sym = {c.symbol: c for c in cos}
    co = by_sym[st.selectbox("Company", list(by_sym), format_func=lambda s: by_sym[s].name, key="co_pick")]
    d = data.get(co.symbol, {})
    if not d:
        st.warning(f"No data downloaded for {co.name} (screener.in code `{co.symbol}`). "
                   f"Check the code in config/companies.yaml and refresh company data.")
    else:
        g = C._get
        m = st.columns(5)
        m[0].metric("Share price", "—" if co.price is None else f"₹{co.price:,.0f}")
        m[1].metric("Market value", "—" if co.market_cap is None else f"₹{co.market_cap:,.0f} cr")
        m[2].metric("Overall", C.score_word(co.score))
        val_id = "pb" if kind == "bank" else "pe"
        m[3].metric(spec_by_id[val_id]["name"], C.fmt(co.kpis.get(val_id), "x"),
                    help=spec_by_id[val_id]["what"])
        m[4].metric("Risk alerts", f"🚨 {sum(a[0] == '🚨' for a in co.alerts)} · 🔴 {sum(a[0] == '🔴' for a in co.alerts)}")
        st.caption(f"Source: [screener.in/company/{co.symbol}](https://www.screener.in/company/{co.symbol}/) · "
                   f"latest quarter {charts._fy_label(co.last_quarter, True) if co.last_quarter is not None else '—'} · "
                   + ("consolidated figures (including subsidiaries)" if co.consolidated else
                      "standalone figures (the company itself" + (", where banks report bad loans)" if kind == "bank" else ")")))

        if co.note:
            st.info(f"ℹ️ {co.note}")
        for icon, name, val, text in co.alerts:
            (st.error if icon == "🚨" else st.warning)(common.md(f"{icon} **{name}: {val}**. {text}"))

        sales_name = "Revenue" if kind == "bank" else "Sales"
        sales_q = g(d, "quarters|Sales", "quarters|Revenue")
        profit_q = g(d, "quarters|Net Profit")
        r1 = st.columns(2)
        with r1[0]:
            st.plotly_chart(charts.company_bars(sales_q, f"{sales_name} per quarter (₹ cr)"),
                            width="stretch", config={"displayModeBar": False}, key="c_sales")
        with r1[1]:
            st.plotly_chart(charts.company_bars(profit_q, "Net profit per quarter (₹ cr)"),
                            width="stretch", config={"displayModeBar": False}, key="c_profit")
        r2 = st.columns(2)
        with r2[0]:
            if kind == "bank":
                st.plotly_chart(charts.company_line(
                    {"Gross NPA": g(d, "quarters|Gross NPA %"), "Net NPA": g(d, "quarters|Net NPA %")},
                    "Bad loans (% of loans)", panic=spec_by_id["gnpa"].get("panic_above")),
                    width="stretch", config={"displayModeBar": False}, key="c_risk")
            else:
                st.plotly_chart(charts.company_line({"Operating margin": g(d, "quarters|OPM %")},
                                                    "Operating margin per quarter (%)"),
                                width="stretch", config={"displayModeBar": False}, key="c_risk")
        with r2[1]:
            growth = C.quarterly_growth(sales_q)
            st.plotly_chart(charts.company_bars(growth, f"{sales_name} growth vs same quarter last year (%)", unit="%"),
                            width="stretch", config={"displayModeBar": False}, key="c_growth")
        r3 = st.columns(2)
        with r3[0]:
            st.plotly_chart(charts.company_bars(g(d, "profit-loss|Sales", "profit-loss|Revenue"),
                                                f"Yearly {sales_name.lower()} (₹ cr), last 5 years",
                                                quarterly=False, n=5),
                            width="stretch", config={"displayModeBar": False}, key="c_annual")
        with r3[1]:
            sh = {k: g(d, f"shareholding|{k}") for k in ("Promoters", "FIIs", "DIIs")}
            sh = {("Foreign investors" if k == "FIIs" else "Indian funds" if k == "DIIs" else k): v
                  for k, v in sh.items() if len(v)}
            st.plotly_chart(charts.company_line(sh, "Who owns the shares (%)"),
                            width="stretch", config={"displayModeBar": False}, key="c_share")

        mdf_co = manual_df[manual_df["symbol"] == co.symbol]
        hist = {}
        for s in mspecs:
            h = co.calc_hist.get(s["id"]) if s.get("calc") else C._mseries(mdf_co, s["id"])
            if h is not None and len(h) >= 2:
                hist[s["id"]] = (s, h)
        if hist:
            st.markdown("##### Industry KPIs over time")
            items = list(hist.values())
            for i in range(0, len(items), 2):
                cc = st.columns(2)
                for col, (s, h) in zip(cc, items[i:i + 2]):
                    with col:
                        u = s["unit"] if s["unit"] in ("%", "x", "pp") else ""
                        st.plotly_chart(charts.company_line({s["name"]: h}, s["name"] if s["unit"] in s["name"].lower() else f"{s['name']} ({s['unit']})", unit=u,
                                                            panic=s.get("panic_above", s.get("panic_below"))),
                                        width="stretch", config={"displayModeBar": False}, key=f"ind_{s['id']}")

        st.markdown("##### All KPIs & KRIs for this company")
        rows = []
        for s in specs:
            v = co.kpis.get(s["id"])
            icon, word = C.judge(v, s)
            rows.append({"Type": s["type"], "Measure": s["name"], "Value": C.fmt(v, s["unit"]),
                         "Sector median": C.fmt(med.get(s["id"]), s["unit"]),
                         "Signal": f"{icon} {word}".strip(), "What it means": s["what"]})
        for s in mspecs:
            v = co.manual.get(s["id"])
            icon, word = C.judge(v[0] if v else None, s)
            rows.append({"Type": s["type"] + _tag(s), "Measure": s["name"],
                         "Value": C.fmt(v[0], s["unit"]) if v else ("— (" + s.get("needs", "enter in ✍️ tab") + ")"),
                         "Sector median": "", "Signal": f"{icon} {word}".strip(), "What it means": s["what"]})
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

# ------------------------------------------------------------------ manual KPIs
def _num(v: float) -> str:
    return f"{v:,.0f}" if abs(v) >= 1000 else f"{v:g}"


with tab_manual:
    if "co_manual_msg" in st.session_state:
        st.success(st.session_state.pop("co_manual_msg"))
    if not mspecs:
        st.info("No industry KPIs are set up for this sector (add some under manual_kpis in config/companies.yaml).")
    else:
        ex_co, ex_k = cos[0].name, input_specs[0]
        st.markdown(
            "Some industry numbers are not in any free data feed, but every company prints them in its "
            "**quarterly investor presentation**. Copy them in here. They are saved only on this computer.")
        with st.expander(f"📝 Example: adding {ex_co}'s {ex_k['name']}", expanded=False):
            st.markdown(common.md(f"""
1. Search Google for **"{ex_co} investor presentation"**, or open the company website → *Investors* →
   *Quarterly results*, and open the latest presentation (PDF).
2. Find the number. {ex_k.get('example', '')}.
3. Below, choose **{ex_co}** and the quarter the presentation is for (e.g. *Q2 FY27 (Jul-Sep 2026)*).
4. Type the number in the **{ex_k['name']}** box. Leave boxes empty for numbers you don't have.
5. Click **💾 Save**. The number appears in the peer table, the comparison chart and the company's KPI list,
   with a 🟢/🟡/🔴 signal.
"""))
        with st.container(border=True):
            names = {c.symbol: c.name for c in cos}
            qopts = common.period_options("Q", 12)
            c1, c2 = st.columns(2)
            sym = c1.selectbox("1️⃣ Company", list(names), format_func=lambda s: names[s], key=f"mk_co_{sid}")
            qlabel = c2.selectbox("2️⃣ Quarter (from the presentation)", list(qopts), key=f"mk_q_{sid}")
            qdate = qopts[qlabel]
            have = manual_df[(manual_df["symbol"] == sym) & (manual_df["date"] == qdate)]
            st.markdown(f"3️⃣ **Fill in the numbers you have** for {names[sym]}, {qlabel}. Leave the rest empty.")
            with st.form(f"mk_form_{sid}_{sym}_{qdate:%Y%m%d}", border=False):
                vals = {}
                cols = st.columns(min(3, len(input_specs)))
                for j, s in enumerate(input_specs):
                    prev = have[have["kpi"] == s["id"]]
                    with cols[j % len(cols)]:
                        vals[s["id"]] = st.number_input(
                            f"{s['name']} ({s['unit']})", value=float(prev["value"].iloc[-1]) if len(prev) else None,
                            step=None, format="%f", placeholder="empty", help=s["what"])
                        if s.get("example"):
                            st.caption(common.md("💡 " + s["example"]))
                note = st.text_input("Source / note (optional)", placeholder="e.g. Q2 FY27 investor presentation, page 6")
                ok = st.form_submit_button("💾 Save", type="primary")
            if ok:
                filled = {k: v for k, v in vals.items() if v is not None}
                cleared = [k for k, v in vals.items() if v is None and k in set(have["kpi"])]
                keep = manual_df[~((manual_df["symbol"] == sym) & (manual_df["date"] == qdate))]
                rows = [{"symbol": sym, "kpi": k, "date": qdate, "value": float(v), "note": note} for k, v in filled.items()]
                new = pd.DataFrame(rows, columns=C.MANUAL_COLUMNS)
                parts = [x for x in (keep, new) if len(x)]
                C.save_manual(pd.concat(parts, ignore_index=True) if parts else new)
                msg = f"✅ Saved {len(filled)} number{'s' if len(filled) != 1 else ''} for {names[sym]}, {qlabel}."
                if cleared:
                    msg += f" Removed {len(cleared)} that you emptied."
                st.session_state["co_manual_msg"] = msg
                st.rerun()
            if calc_specs:
                st.info("🧮 **Calculated for you** (no need to type): "
                        + "; ".join(f"**{s['name'].replace(' (calculated)', '')}**: {s['needs'].lower()}" for s in calc_specs) + ".")
            st.caption("To fix a number, choose the same company and quarter again: the boxes show what you saved, "
                       "so change it and click Save. Empty a box to delete that number.")

        mine = manual_df[manual_df["symbol"].isin(names)].sort_values(["date", "symbol"], ascending=[False, True])
        if len(mine):
            st.markdown("**Everything you've added for this sector**")
            kname = {s["id"]: f"{s['name']} ({s['unit']})" for s in input_specs}
            st.dataframe(pd.DataFrame({
                "Company": mine["symbol"].map(names).values,
                "Quarter": [common.period_name(d, "Q") for d in mine["date"]],
                "KPI": mine["kpi"].map(lambda k: kname.get(k, k)).values,
                "Value": [_num(v) for v in mine["value"]],
                "Note": mine["note"].fillna("").values}), hide_index=True, width="stretch")

# ------------------------------------------------------------------ help
with tab_help:
    st.markdown("Automatic measures (from each company's public results on screener.in):")
    for s in specs:
        with st.expander(f"{s['type']}: {s['name']}"):
            st.markdown(f"**What it is.** {s['what']}  \n**Why it matters.** {s['why']}")
            if s.get("panic_text"):
                lvl = s.get("panic_above", s.get("panic_below"))
                side = "above" if "panic_above" in s else "below"
                st.markdown(f"🚨 **Panic level: {side} {lvl}{s['unit'] if s['unit'] == '%' else ' ' + s['unit']}.** {s['panic_text']}")
    if mspecs:
        st.markdown("Industry measures (you enter them, or they are calculated from what you enter):")
        for s in mspecs:
            with st.expander(f"{s['type']}: {s['name']}" + ("" if s.get("calc") else " (you enter)")):
                st.markdown(f"**What it is.** {s['what']}  \n**Why it matters.** {s['why']}")
                if s.get("panic_text"):
                    st.markdown(f"🚨 **Panic level.** {s['panic_text']}")
    st.caption("Want different companies? Edit config/companies.yaml (use the code from the company's screener.in web address).")
