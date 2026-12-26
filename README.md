# India Macro & Sector Dashboard

A local, offline dashboard that tracks India's economy and the KPIs of 10 major sectors from an
investor's point of view. Every number comes with a plain-English explanation and a transparent
🟢/🟡/🔴 signal.

Everything runs on this computer. Data is downloaded from public sources into a local database file
(`data/dashboard.db`) and shown in your browser at `http://localhost:8501`. Nothing is uploaded anywhere.

## Quick start

1. Double-click **`Start Dashboard.bat`**. Your browser opens the dashboard.
2. Click **🔄 Refresh macro data** in the sidebar whenever you want fresh numbers (takes about 4 minutes;
   MoSPI is the slowest source). Or double-click **`Refresh Data.bat`** without opening the dashboard.
3. Click **🏢 Refresh company data** for the Companies page (reads 100 company pages one at a
   time, about 4-5 minutes). From the command line: `python -m macrodash.refresh --companies`.
4. Optional: type in values for indicators that have no free API (bank credit, GST, PMI, auto sales,
   and others) on the **Data & refresh** page.

First time on a new computer: `pip install -r requirements.txt`

## Pages

| Page | What it answers |
|---|---|
| **Macro cockpit** | Where is the cycle? Growth, inflation, rates, bond yields 5/10/20/30Y, rupee, oil, Nifty & Sensex, 🚨 panic monitor |
| **Sector deep-dive** | One sector at a time: drivers, playbook, index vs Nifty, KPI scorecard and charts |
| **Companies** | Top 10 companies per sector: KPIs and KRIs (risk indicators), 🚨 alerts, peer comparison, charts, industry KPIs you type in |
| **Sector heatmap** | All sectors side by side: macro backdrop vs stock performance, and the mismatches |
| **Indicator explorer** | Any single indicator: full history, insight, explanation, data download |
| **Data & refresh** | Source status, manual data entry, database inventory |
| **How to read this** | How signals work, macro investing principles, data notes |

## Data sources

| Source | Data | Method |
|---|---|---|
| MoSPI eSankhyiki API | GDP & components, GVA by sector, CPI, IIP (with industry detail), WPI | automatic |
| Yahoo Finance | Nifty 50/500, Sensex and sector indices, India VIX, USD/INR, Brent, gold, US 10Y, DXY | automatic |
| FBIL | Government bond yields 3M to 30Y (5/10/20/30Y on the dashboard) | automatic |
| screener.in (public company pages) | Quarterly results, P&L, balance sheet, cash flow, shareholding for 100 companies | automatic, "Refresh company data" button |
| Company investor presentations | CASA, CRAR, NIM, order book, volumes... | manual, Companies page |
| FRED | India 10Y yield before 2018, exports/imports, forex reserves, REER, Fed funds | automatic |
| RBI website | Live repo/CRR/SLR/SDF/MSF/91-day T-bill; repo history in `data/seed/policy_rates.csv` | automatic |
| World Bank | Annual long-run context | automatic |
| `data/manual/manual_data.csv` | Bank credit & deposits, GNPA, GST, PMI, auto sales, UPI, power demand, housing, core sector | you enter |

## Customising

- **`config/catalog.yaml`**: every indicator's explanation, signal thresholds, sector mapping and chart
  reference lines. Edit the text or thresholds to match your own views; the dashboard picks up changes
  on reload. Panic levels (🚨) are under `panic:` for each indicator.
- **`config/companies.yaml`**: the companies per sector (use the code from the company's screener.in web
  address) and every company KPI/KRI with its thresholds, panic level and explanation.
- **`macrodash/fetchers/yahoo.py`**: add tickers, or edit the capital-goods stock basket.
- **`macrodash/fetchers/*.py`**: one file per data source; add new sources by following the same pattern
  and registering them in `macrodash/fetchers/__init__.py`.

## Project layout

```
app/                  Streamlit UI (main.py + views/ for each page)
config/catalog.yaml   indicator & sector definitions, explanations, thresholds
data/                 dashboard.db (created on refresh), seed/ and manual/ CSVs
macrodash/            data layer: fetchers, database, analytics (signals & insights), charts
```

## Known limitations

- Monthly WPI from the MoSPI API currently stops at April 2026 (shown with a "⚠ dated" flag).
- CPI sub-groups other than food are only available up to December 2025 (old base year), so they are not shown.
- Yahoo has no price history for the BSE Capital Goods index, so an equal-weight basket of 8 stocks stands in.
- The RBI live rates (CRR, T-bill) build their history from your first refresh onward.
- Sources can change formats; a failed source is reported on the Data page and the rest still load.

*Educational tool, not investment advice.*
