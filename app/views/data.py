import common
import pandas as pd
import streamlit as st

from macrodash import db
from macrodash.fetchers import manual
from macrodash.paths import MANUAL_FILE

cat, data, A = common.load()
st.title("🗄️ Data & refresh")
st.caption("Add your own numbers at the top; data sources and the database are listed further down.")

# ------------------------------------------------------------------ manual data entry
def _read_manual() -> pd.DataFrame:
    if MANUAL_FILE.exists():
        df = pd.read_csv(MANUAL_FILE, comment="#", dtype={"series_id": str, "note": str})
    else:
        df = pd.DataFrame(columns=["series_id", "date", "value", "note"])
    df["date"] = pd.to_datetime(df["date"], errors="coerce") + pd.offsets.MonthEnd(0)
    df["note"] = df["note"].fillna("").astype(str)
    return df.dropna(subset=["series_id", "date"])


def _save_manual(df: pd.DataFrame) -> None:
    out = df.dropna(subset=["series_id", "date", "value"]).copy()
    out["date"] = pd.to_datetime(out["date"]).dt.strftime("%Y-%m-%d")
    out = out.sort_values(["series_id", "date"])
    MANUAL_FILE.parent.mkdir(parents=True, exist_ok=True)
    out[["series_id", "date", "value", "note"]].to_csv(MANUAL_FILE, index=False)
    saved = manual.fetch()
    with db.connect() as con:      # drop series whose last entry was deleted
        con.execute("DELETE FROM observations WHERE series_id IN (%s)" %
                    ",".join("?" * len(manual_ids)), manual_ids)
    n = sum(db.replace_series(sid, s) for sid, s in saved.items())
    db.log_fetch("Manual data (CSV)", "ok", len(saved), n, "saved from the entry form")
    st.cache_data.clear()


def _fmt_num(v: float) -> str:
    return f"{v:,.0f}" if abs(v) >= 1000 else f"{v:g}"


st.markdown("### ✍️ Add numbers by hand")
st.markdown("Some numbers (GST, PMI, auto sales, UPI, bank loans...) have no free automatic feed. "
            "Add them here in **3 steps**. They are saved only on this computer, in `data/manual/manual_data.csv`.")

with st.expander("📝 Example: how to add GST for November 2026", expanded=False):
    st.markdown("""
1. On **1 December** the government announces that GST collected in November was **₹1,95,000 crore**
   (the same release says November last year was **₹1,82,000 crore**).
2. Below, in **What are you adding?**, choose **GST collection growth**.
3. In **Which month?**, choose **Nov 2026**.
4. In **The number**, type **195000** (no commas, no ₹).
5. In **Same month last year**, type **182000**.
6. Click **➕ Add**. The dashboard shows growth of **+7.1%** right away.

Growth always needs the same month a year earlier. Once last year's month is saved, you don't need to type it
again: next month just fill the first number (and last year's box only if that month is still missing).
""")

manual_inds = [i for i in cat["indicators"] if i.get("manual")]
manual_ids = [i["series"] for i in manual_inds]
mdf = _read_manual()
counts = mdf["series_id"].value_counts().to_dict()

if "manual_msg" in st.session_state:
    st.success(st.session_state.pop("manual_msg"))
if "manual_warn" in st.session_state:
    st.warning(st.session_state.pop("manual_warn"))

with st.container(border=True):
    by_sid = {i["series"]: i for i in manual_inds}
    pick = by_sid[st.selectbox(
        "1️⃣ What are you adding?", list(by_sid), key="man_pick",
        format_func=lambda s: f"{by_sid[s]['name']}  ·  " + (f"{counts[s]} entries" if counts.get(s) else "empty"))]
    sid, freq = pick["series"], pick.get("freq", "M")
    unit = pick.get("entry_unit", pick.get("unit", ""))
    mine = mdf[mdf["series_id"] == sid].sort_values("date")

    st.markdown(common.md(
        f"**Where to find it:** {pick.get('how_to', '')}"
        + (f" [Open source]({pick['source_url']})" if pick.get("source_url") else "")
        + f"  \n**Type the number in:** {unit}"
        + (f"  \n💡 **Example:** {pick['example']}" if pick.get("example") else "")))
    if pick.get("transform") == "yoy":
        st.caption("Growth is calculated for you. It shows once the same "
                   + ("quarter" if freq == "Q" else "month") + " last year has been added too.")
    if len(mine):
        last = mine.iloc[-1]
        st.caption(f"Latest you added: {common.period_name(last['date'], freq)} = {_fmt_num(last['value'])}")

    opts = common.period_options(freq)
    yoy = pick.get("transform") == "yoy"
    lag = pd.DateOffset(months=12)
    with st.form("man_form", clear_on_submit=True, border=False):
        cols = st.columns([1.1, 1, 1, 1.3] if yoy else [1.2, 1, 1.5])
        when = cols[0].selectbox("2️⃣ Which " + ("quarter?" if freq == "Q" else "month?"), list(opts))
        val = cols[1].number_input(f"3️⃣ The number ({unit})", value=None, step=None, format="%f",
                                   placeholder="type here")
        prev_val = None
        if yoy:
            prev_val = cols[2].number_input(
                "Same " + ("quarter" if freq == "Q" else "month") + " last year", value=None, step=None,
                format="%f", placeholder="needed for growth",
                help="Growth = this number vs the same period a year earlier. Press releases usually print "
                     "both. Leave empty if you already added it before.")
        note = cols[-1].text_input("Source / note (optional)", placeholder="e.g. PIB press release 1 Dec")
        ok = st.form_submit_button("➕ Add", type="primary")
    if ok:
        if val is None:
            st.error("Please type the number in step 3.")
        else:
            d = opts[when]
            add = [(d, float(val))]
            if prev_val is not None:
                add.append(((d - lag) + pd.offsets.MonthEnd(0), float(prev_val)))
            replaced = []
            for dd, vv in add:
                old = mdf[(mdf["series_id"] == sid) & (mdf["date"] == dd)]
                if len(old):
                    replaced.append(f"{common.period_name(dd, freq)} (was {_fmt_num(old['value'].iloc[0])})")
                mdf = mdf.drop(old.index)
                row = pd.DataFrame([{"series_id": sid, "date": dd, "value": vv, "note": note}])
                mdf = row if mdf.empty else pd.concat([mdf, row], ignore_index=True)
            _save_manual(mdf)
            msg = f"✅ Saved {pick['name']}, {when}: {_fmt_num(float(val))}"
            if prev_val is not None:
                msg += f" and {common.period_name(add[1][0], freq)}: {_fmt_num(float(prev_val))}"
            msg += "."
            if replaced:
                msg += " Replaced " + ", ".join(replaced) + "."
            if yoy:
                base = mdf[(mdf["series_id"] == sid) & (mdf["date"] == (d - lag) + pd.offsets.MonthEnd(0))]
                if len(base) and base["value"].iloc[0]:
                    g = (float(val) / float(base["value"].iloc[0]) - 1) * 100
                    msg += f" Growth vs a year earlier: **{g:+.1f}%**. It now shows on the Macro and Sector pages."
                else:
                    st.session_state["manual_warn"] = (
                        f"⚠️ Growth can't be worked out yet: {common.period_name((d - lag) + pd.offsets.MonthEnd(0), freq)} "
                        "is missing. Add that number too (use the 'Same month last year' box).")
            st.session_state["manual_msg"] = msg
            st.rerun()
    if len(mine):
        st.markdown(f"**Your entries for {pick['name']}** (newest first)")
        show = mine.sort_values("date", ascending=False)
        st.dataframe(pd.DataFrame({
            ("Quarter" if freq == "Q" else "Month"): [common.period_name(d, freq) for d in show["date"]],
            f"Value ({unit})": [_fmt_num(v) for v in show["value"]],
            "Note": show["note"].values}), hide_index=True, width="stretch", height=min(320, 38 + 35 * len(show)))
        labels = {f"{common.period_name(r.date, freq)} = {_fmt_num(r.value)}": i for i, r in show.iterrows()}
        dc1, dc2 = st.columns([3, 1])
        gone = dc1.multiselect("Made a mistake? Pick entries to delete", list(labels), key="man_del",
                               placeholder="choose entries")
        if dc2.button("🗑️ Delete", disabled=not gone, width="stretch"):
            _save_manual(mdf.drop([labels[g] for g in gone]))
            st.session_state["manual_msg"] = f"🗑️ Deleted {len(gone)} entr{'y' if len(gone) == 1 else 'ies'}."
            st.rerun()
        st.caption("To change a number, just add it again for the same month: the new value replaces the old one.")

with st.expander("Advanced: edit all hand-entered numbers as a table"):
    st.caption("Same data as above. Columns: series code, date (any day in the month), value, note.")
    edited = st.data_editor(
        mdf.sort_values(["series_id", "date"]), num_rows="dynamic", width="stretch", hide_index=True,
        key="manual_editor",
        column_config={
            "series_id": st.column_config.SelectboxColumn("Series", options=manual_ids, required=True),
            "date": st.column_config.DateColumn("Month (any day)", format="YYYY-MM-DD", required=True),
            "value": st.column_config.NumberColumn("Value", required=True),
            "note": st.column_config.TextColumn("Note / source"),
        })
    if st.button("💾 Save table"):
        e = edited.copy()
        e["date"] = pd.to_datetime(e["date"]) + pd.offsets.MonthEnd(0)
        _save_manual(e)
        st.session_state["manual_msg"] = "✅ Table saved."
        st.rerun()

# ------------------------------------------------------------------ sources
st.markdown("### Sources")
st.markdown(
    "| Source | What | How |\n|---|---|---|\n"
    "| [MoSPI eSankhyiki API](https://esankhyiki.mospi.gov.in) | GDP & components, GVA by sector, CPI, IIP (incl. industry detail), WPI | Automatic |\n"
    "| [Yahoo Finance](https://finance.yahoo.com) | Nifty, Sensex & sector indices, India VIX, USD/INR, Brent, gold, US 10Y, DXY | Automatic |\n"
    "| [FBIL](https://www.fbil.org.in) | Government bond yields 3 months to 30 years (daily, since 2018) | Automatic |\n"
    "| [screener.in](https://www.screener.in) | Results, balance sheet, cash flow, shareholding of 100 companies | Automatic (own button) |\n"
    "| Company presentations | CASA, CRAR, order book, volumes and other industry KPIs | Typed in on the Companies page |\n"
    "| [FRED](https://fred.stlouisfed.org) | India 10Y yield before 2018, trade, forex reserves, REER, Fed funds | Automatic |\n"
    "| [RBI](https://www.rbi.org.in) | Repo, CRR, SLR, SDF/MSF, 91-day T-bill (live) + repo history (seed file) | Automatic |\n"
    "| [World Bank](https://data.worldbank.org/country/india) | Annual long-run context | Automatic |\n"
    "| You (form below) | Bank credit, GST, PMI, auto sales, UPI, power, housing, core sector, NPAs | Typed in (below) |")

try:
    lf = db.last_fetches()
    if not lf.empty:
        lf = lf.assign(status=lf["status"].map({"ok": "✅ ok", "partial": "⚠️ partial", "failed": "❌ failed"}))
        st.dataframe(lf.rename(columns={"fetched_at": "last fetched"}), hide_index=True, width="stretch")
except Exception:
    pass
st.caption("Use **🔄 Refresh macro data** in the sidebar, or double-click `Refresh Data.bat`. "
           "MoSPI is the slowest source (a few minutes).")

# ------------------------------------------------------------------ inventory
st.markdown("### Series in the local database")
summ = db.series_summary()
st.dataframe(summ, hide_index=True, width="stretch", height=360)
st.caption(f"Database file: data/dashboard.db · {len(summ)} series · {int(summ['points'].sum()) if len(summ) else 0:,} data points")
