import common
import plotly.graph_objects as go
import streamlit as st

from macrodash import analytics, charts

cat, data, A = common.load()
st.title("🗺️ Sector heatmap")
if not data:
    common.no_data_message()
    st.stop()

st.markdown("Each sector's **macro backdrop** (average of its KPI signals) next to how its **stocks** have done. "
            "The interesting cases are mismatches: improving fundamentals with lagging prices, or the reverse.")

df = analytics.sector_scorecard(cat, A, data)
df["Backdrop"] = df["Macro score"].apply(analytics.score_label)
df["Trend (200-DMA)"] = df["Above 200-DMA"].map({True: "▲ above", False: "▼ below"}).fillna("–")
show = df[["Sector", "Backdrop", "Macro score", "🟢", "🟡", "🔴", "KPIs with data",
           "Index 3M %", "Index 1Y %", "vs Nifty 1Y (pp)", "Trend (200-DMA)"]]


def tint(v):
    """Diverging background: blue = positive, red = negative, gray midpoint; text stays ink."""
    if v is None or v != v:
        return ""
    x = max(-1.0, min(1.0, v / 20))
    if x >= 0:
        return f"background-color: rgba(37,125,224,{0.08 + 0.32 * x:.2f})"
    return f"background-color: rgba(236,70,71,{0.08 + 0.32 * -x:.2f})"


def tint_score(v):
    return tint(v * 20) if v == v and v is not None else ""


sty = (show.style
       .format({"Macro score": "{:+.2f}", "Index 3M %": "{:+.1f}", "Index 1Y %": "{:+.1f}", "vs Nifty 1Y (pp)": "{:+.1f}"},
               na_rep="–")
       .map(tint, subset=["Index 3M %", "Index 1Y %", "vs Nifty 1Y (pp)"])
       .map(tint_score, subset=["Macro score"]))
st.dataframe(sty, hide_index=True, width="stretch", height=420)
st.caption("Macro score: +1 = every KPI positive, -1 = every KPI negative. Supportive ≥ +0.5, Mixed 0 to +0.5, Headwinds < 0. 'KPIs with data' shows coverage; "
           "add manual data to sharpen scores. Blue = positive, red = negative; the numbers carry the meaning.")

# ------------------------------------------------------------------ fundamentals vs prices map
plot = df.dropna(subset=["Macro score", "vs Nifty 1Y (pp)"])
if len(plot):
    st.markdown("### Fundamentals vs market performance")
    fig = go.Figure()
    plot = plot.sort_values("vs Nifty 1Y (pp)")
    positions = ["middle right", "middle left", "top center", "bottom center"]
    fig.add_scatter(x=plot["Macro score"], y=plot["vs Nifty 1Y (pp)"], mode="markers+text",
                    text=plot["short"], textposition=[positions[i % 4] for i in range(len(plot))],
                    textfont=dict(size=12, color=charts.INK), customdata=plot["Sector"],
                    marker=dict(size=12, color=charts.SERIES[0], line=dict(color="#fff", width=2)),
                    hovertemplate="%{customdata}<br>Macro score %{x:+.2f}<br>vs Nifty 1Y %{y:+.1f} pp<extra></extra>")
    fig.add_hline(y=0, line=dict(color=charts.AXIS, width=1))
    fig.add_vline(x=0, line=dict(color=charts.AXIS, width=1))
    for x, y, t in [(0.98, 0.98, "Strong macro, outperforming"), (0.02, 0.98, "Weak macro, outperforming (priced ahead?)"),
                    (0.02, 0.02, "Weak macro, underperforming"), (0.98, 0.02, "Strong macro, underperforming (opportunity?)")]:
        fig.add_annotation(x=x, y=y, xref="paper", yref="paper", text=t, showarrow=False,
                           xanchor="right" if x > 0.5 else "left", yanchor="top" if y > 0.5 else "bottom",
                           font=dict(size=11, color=charts.INK2))
    fig.update_layout(height=480, paper_bgcolor="#fff", plot_bgcolor="#fff", margin=dict(l=8, r=8, t=12, b=8),
                      font=dict(family=charts.FONT, color=charts.INK2), showlegend=False)
    fig.update_xaxes(title="Macro score (KPI signals)", range=[-1.1, 1.3], gridcolor=charts.GRID, zeroline=False)
    span = max(abs(plot["vs Nifty 1Y (pp)"]).max() * 1.25, 10)
    fig.update_yaxes(title="Sector return minus Nifty 50, 1Y (pp)", gridcolor=charts.GRID, zeroline=False,
                     range=[-span, span])
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

# ------------------------------------------------------------------ signal matrix
st.markdown("### KPI signals by sector")
for sid, sec in cat["sectors"].items():
    items = [a for a in A.values() if sid in (a.ind.get("sectors") or []) and a.latest is not None]
    chips = " · ".join(f"{a.icon} {a.ind['name']}" for a in items)
    with st.expander(f"{sec['name']}: {analytics.score_label(df.set_index('sector_id').loc[sid, 'Macro score'])}"):
        st.markdown(chips or "No KPI data yet.")
        if st.button("Open deep-dive", key=f"open_{sid}"):
            st.query_params["sector"] = sid
            st.switch_page("views/sectors.py")
