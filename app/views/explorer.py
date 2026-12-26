import common
import streamlit as st

from macrodash import charts

cat, data, A = common.load()
st.title("🔎 Indicator explorer")
if not data:
    common.no_data_message()
    st.stop()

groups = {**{k: v for k, v in cat["sections"].items()}, "longrun": "Long-run context"}
sector_names = {k: v["name"] for k, v in cat["sectors"].items()}


def label(iid):
    a = A[iid]
    tag = groups.get(a.ind.get("section")) or ", ".join(sector_names.get(s, s) for s in a.ind.get("sectors", [])[:2])
    return f"{a.icon} {a.ind['name']}  ·  {tag}"


ids = [i for i in A if A[i].latest is not None] + [i for i in A if A[i].latest is None]
c1, c2 = st.columns([3, 1])
iid = c1.selectbox("Indicator", ids, format_func=label)
years = c2.select_slider("History", options=[1, 3, 5, 10, 15, 20], value=10, format_func=lambda y: f"{y}Y")
a = A[iid]
ind = a.ind

st.markdown(f"## {ind['name']}")
if a.latest is None:
    st.markdown(a.insight)
    common.about(ind)
    st.stop()

m = st.columns(4)
m[0].metric("Latest", a.value_str(), help=a.period_str())
m[1].metric("Period", a.period_str())
m[2].metric("Signal", f"{a.icon} {a.signal_label}")
m[3].metric("10Y percentile", "–" if a.percentile is None else f"{a.percentile:.0f}th")

st.plotly_chart(charts.indicator_chart(a.series, ind, height=420, years=years), width="stretch",
                config={"displayModeBar": True, "displaylogo": False})
l, r = st.columns([3, 2])
with l:
    st.markdown("#### Insight")
    st.markdown(a.insight)
with r:
    st.markdown("#### About")
    common.about(ind)

with st.expander("Data table"):
    df = a.series.rename(ind["name"]).to_frame()
    df.index.name = "date"
    st.dataframe(df.sort_index(ascending=False), width="stretch")
    st.download_button("Download CSV", df.to_csv().encode("utf-8"), file_name=f"{iid}.csv", mime="text/csv")
