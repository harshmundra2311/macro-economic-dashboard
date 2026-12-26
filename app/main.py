"""India Macro & Sector Dashboard. Start with:  streamlit run app/main.py"""
from __future__ import annotations

import common  # noqa: F401  (sets up import path)
import streamlit as st

from macrodash import db
from macrodash.fetchers import COMPANY_SOURCES
from macrodash.refresh import refresh_all

st.set_page_config(page_title="India Macro & Sector Dashboard", page_icon="📊", layout="wide")

pages = [
    st.Page("views/macro.py", title="Macro cockpit", icon="🏛️", default=True),
    st.Page("views/sectors.py", title="Sector deep-dive", icon="🏭"),
    st.Page("views/companies.py", title="Companies", icon="🏢"),
    st.Page("views/heatmap.py", title="Sector heatmap", icon="🗺️"),
    st.Page("views/explorer.py", title="Indicator explorer", icon="🔎"),
    st.Page("views/data.py", title="Data & refresh", icon="🗄️"),
    st.Page("views/guide.py", title="How to read this", icon="📘"),
]
nav = st.navigation(pages)


def run_refresh(sources=None):
    with st.status("Refreshing data…", expanded=True) as status:
        bar = st.progress(0.0)
        msg = st.empty()

        def progress(m, p):
            msg.write(m)
            bar.progress(min(max(p, 0.0), 1.0))

        results = refresh_all(progress, sources)
        for r in results:
            icon = {"ok": "✅", "partial": "⚠️", "failed": "❌"}[r["status"]]
            st.write(f"{icon} {r['source']}: {r['series']} series" + (f" · {r['message'][:200]}" if r["message"] else ""))
        status.update(label="Refresh complete", state="complete")
    st.cache_data.clear()
    st.rerun()


with st.sidebar:
    st.markdown("### 📊 India Macro & Sectors")
    if st.button("🔄 Refresh macro data", width="stretch", type="primary",
                 help="Economy, markets, bond yields, RBI rates (2-4 minutes)"):
        run_refresh()
    if st.button("🏢 Refresh company data", width="stretch",
                 help="Results of the 100 companies on the Companies page, read one page at a time (4-5 minutes)"):
        run_refresh(COMPANY_SOURCES)
    try:
        lf = db.last_fetches()
        if not lf.empty:
            st.caption(f"Last refresh: {lf['fetched_at'].max().replace('T', ' ')}")
    except Exception:
        pass
    st.caption("Everything runs and is stored locally on this computer.")
    st.caption("Educational tool, not investment advice.")

nav.run()
