import common
import streamlit as st

from macrodash import charts
from macrodash.fetchers import fbil

st.title("🏛️ Macro cockpit: India")
cat, data, A = common.load()
if not data:
    common.no_data_message()
    st.stop()


def a(iid):
    return A[iid]


# ------------------------------------------------------------------ regime summary
def regime_summary() -> list[str]:
    out = []
    g, iip, cpi = a("gdp_real_yoy"), a("iip_general"), a("cpi_headline")
    repo, y10, inr, brent, nifty = a("policy_repo_rate"), a("gsec_10y"), a("fx_usdinr"), a("cmd_brent"), a("mkt_nifty50")
    if g.latest is not None:
        lvl = "strong" if g.latest >= 7 else "normal" if g.latest >= 6 else "soft" if g.latest >= 5 else "weak"
        word = {"rising": "accelerating", "falling": "slowing", "flat": "stable"}
        out.append(f"**Growth** is {lvl}: real GDP {g.value_str()} in {g.period_str()}"
                   + (f", factory output {word[iip.direction]} (latest {iip.value_str()}, {iip.period_str()})." if iip.latest is not None else "."))
    if cpi.latest is not None:
        band = ("above RBI's 6% upper limit" if cpi.latest > 6 else "below the 2% floor" if cpi.latest < 2
                else "above the 4% target" if cpi.latest > 4.5 else "close to / below the 4% target")
        out.append(f"**Inflation** is {cpi.value_str()} ({cpi.period_str()}), {band}, and {'stable' if cpi.direction == 'flat' else cpi.direction}.")
    if repo.latest is not None:
        txt = f"**Policy rate** is {repo.value_str()}. {repo.trend_text}"
        if cpi.latest is not None:
            real = repo.latest - cpi.latest
            stance = "tight (slows the economy)" if real > 1.5 else "neutral" if real > 0.5 else "loose (supports growth)"
            txt += f" Real rate (repo minus inflation) is {real:+.2f} pp, which is {stance}."
        out.append(txt)
    if y10.latest is not None:
        out.append(f"**10Y bond yield** {y10.value_str()} ({y10.period_str()}), {'stable' if y10.direction == 'flat' else y10.direction}.")
    ext = []
    if inr.latest is not None:
        r = inr.returns.get("1Y")
        ext.append(f"USD/INR at {inr.value_str()}" + (f" ({'rupee down' if r > 0 else 'rupee up'} {abs(r):.1f}% in a year)" if r is not None else ""))
    if brent.latest is not None:
        ext.append(f"Brent at {brent.value_str()}/bbl")
    if ext:
        out.append("**External:** " + "; ".join(ext) + ".")
    if nifty.latest is not None:
        r1, r12 = nifty.returns.get("3M"), nifty.returns.get("1Y")
        out.append(f"**Market:** Nifty 50 at {nifty.value_str()}, "
                   f"{r1:+.1f}% over 3M and {r12:+.1f}% over 1Y; {nifty.trend_text.split(';')[-1].strip()}")
    return out


with st.container(border=True):
    st.markdown("#### Where are we in the cycle?")
    for line in regime_summary():
        st.markdown(f"- {line}")
    scored = [x for x in A.values() if x.score is not None and x.ind.get("section")]
    pos = sum(x.signal == "positive" for x in scored)
    neg = sum(x.signal == "negative" for x in scored)
    neu = len(scored) - pos - neg
    st.caption(f"Signal breadth across {len(scored)} macro indicators: 🟢 {pos} positive · 🟡 {neu} neutral · 🔴 {neg} negative. "
               "See *How to read this* for how signals are computed.")

# ------------------------------------------------------------------ panic monitor
breached = [x for x in A.values() if x.panic_active]
near = [x for x in A.values() if x.panic_near and not x.panic_active]
with st.container(border=True):
    st.markdown("#### 🚨 Panic monitor")
    st.caption(f"Checks {sum(1 for x in A.values() if x.ind.get('panic'))} indicators against levels where real "
               "economic trouble tends to start (for example inflation above 7.5% or the rupee falling over 8% in a year).")
    if not breached and not near:
        st.success("✅ Nothing is at a panic level right now.")
    for x in breached:
        for txt in x.panic_active:
            st.error(f"🚨 **{x.ind['name']}** is {x.value_str()} ({x.period_str()}). {txt}".replace("$", "\\$"))
    for x in near:
        st.warning(f"⚠️ **{x.ind['name']}** ({x.value_str()}) is close to a panic level: {'; '.join(x.panic_near)}.".replace("$", "\\$"))

# ------------------------------------------------------------------ tiles
tiles = [A[i] for i in cat["home_tiles"] if i in A]
for i in range(0, len(tiles), 5):
    cols = st.columns(5)
    for c, t in zip(cols, tiles[i:i + 5]):
        with c, st.container(border=True):
            common.tile(t)

st.divider()

# ------------------------------------------------------------------ sections
sections = dict(cat["sections"])
sections["longrun"] = "Long-run context"
tabs = st.tabs(list(sections.values()))
for tab, (sec_id, sec_name) in zip(tabs, sections.items()):
    with tab:
        items = common.ordered([x for x in A.values() if x.ind.get("section") == sec_id])
        if sec_id == "inflation":
            cpi, wpi = A["cpi_headline"].series, A["wpi_headline"].series
            if len(cpi) and len(wpi):
                with st.container(border=True):
                    st.markdown("##### Retail (CPI) vs wholesale (WPI) inflation")
                    st.plotly_chart(charts.compare_chart({"CPI": cpi, "WPI": wpi}, "%", ref_lines=[0, 4]),
                                    width="stretch", key="cmp_infl", config={"displayModeBar": False})
                    gap = cpi.iloc[-1] - wpi.iloc[-1]
                    st.markdown(
                        f"CPI minus WPI is **{gap:+.2f} pp** (latest readings: CPI {common.analytics.period_label(cpi.index[-1], 'M')}, "
                        f"WPI {common.analytics.period_label(wpi.index[-1], 'M')}). Positive means shop prices are rising faster than "
                        "factory costs, which usually helps the profits of consumer companies; negative squeezes them.")
        if sec_id == "rates":
            curves = fbil.latest_curves(data)
            if curves:
                with st.container(border=True):
                    st.markdown("##### Yield curve: interest rate the government pays, by loan length")
                    st.plotly_chart(charts.yield_curve_chart(curves), width="stretch", key="yc",
                                    config={"displayModeBar": False})
                    st.caption("Normally longer loans pay more (the line slopes up). A flat or downward-sloping curve means "
                               "markets expect slower growth or rate cuts ahead. Source: FBIL par yields.")
            tenors = {"5 years": A["gsec_5y"].series, "10 years": A["gsec_10y"].series, "30 years": A["gsec_30y"].series}
            if all(len(s) for s in tenors.values()):
                with st.container(border=True):
                    st.markdown("##### Government bond yields: 5, 10 and 30 years")
                    st.plotly_chart(charts.compare_chart(tenors, "%", years=8), width="stretch", key="cmp_tenor",
                                    config={"displayModeBar": False})
                    y = {k: A[k].latest for k in ("gsec_5y", "gsec_10y", "gsec_20y", "gsec_30y")}
                    if all(v is not None for v in y.values()):
                        st.markdown(f"Latest: **5Y {y['gsec_5y']:.2f}%** · **10Y {y['gsec_10y']:.2f}%** · "
                                    f"**20Y {y['gsec_20y']:.2f}%** · **30Y {y['gsec_30y']:.2f}%**. "
                                    "The 20-year yield has its own card below (kept off this chart to keep it readable).")
            repo, y10 = A["policy_repo_rate"].series, A["gsec_10y"].series
            if len(repo) and len(y10):
                with st.container(border=True):
                    st.markdown("##### Repo rate vs 10-year bond yield")
                    st.plotly_chart(charts.compare_chart({"Repo rate": repo, "10Y G-Sec": y10}, "%",
                                                         step={"Repo rate"}),
                                    width="stretch", key="cmp_rates", config={"displayModeBar": False})
                    st.caption("Bond yields usually move before RBI does: they fall before RBI cuts rates and rise before it raises them.")
        common.grid([x for x in items if x.latest is not None], key=f"macro_{sec_id}")
        common.awaiting(items)
