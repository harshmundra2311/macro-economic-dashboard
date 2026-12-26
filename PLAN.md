# Macro + Sector KPI Dashboard — Design Plan (v0, draft)

> Goal: one offline dashboard that tells an investor, at a glance, **where India's economy is in the cycle**
> and **which sectors are heating up or cooling down**, with a plain-English explanation of what every number means.

Everything runs on your computer: Python scripts download public data → save it in a local database file →
a local web app (opens in your browser at `localhost`) shows charts and insights. No cloud hosting, no accounts.

---

## 1. How the dashboard is organised (3 layers)

| Layer | Question it answers | Example content |
|---|---|---|
| **1. Macro cockpit** | "Is the overall economy accelerating or slowing? Are rates/inflation helping or hurting stocks?" | GDP, CPI, repo rate, 10Y bond yield, INR, PMI, GST, credit growth |
| **2. Sector pages** | "Which sectors have improving fundamentals right now?" | Capital goods, banking, FMCG, retail/consumption, auto, cement/infra, real estate, IT, energy, metals, pharma |
| **3. Insights layer** | "So what? What does this mean for my portfolio?" | Auto-generated text per indicator, a traffic-light signal, a "sector heatmap", and an economic-cycle gauge |

Every indicator card will show:
- **Latest value** + change vs last period and vs same period last year (YoY)
- **Trend chart** (5–10 years) with long-term average and percentile band
- **Signal**: 🟢 improving / 🟡 neutral / 🔴 deteriorating (rule-based, transparent)
- **"What this means"**: the definition, why it matters for investors, which sectors/stocks it affects, and a rule of thumb for reading it

---

## 2. Macro cockpit — core indicators

| Indicator | Freq | Free source | Investor reading |
|---|---|---|---|
| Real GDP growth | Quarterly | MoSPI (eSankhyiki API) | Broad earnings backdrop. Rising GDP growth → cyclicals outperform defensives |
| GVA by sector | Quarterly | MoSPI | Shows *which part* of the economy drives growth (manufacturing vs services vs farm) |
| CPI inflation (headline + food + core) | Monthly | MoSPI | Above RBI's 4% target → rate hikes are possible, bad for valuations and rate-sensitive stocks. Falling core CPI → room for rate cuts |
| WPI inflation | Monthly | Office of Economic Adviser | Input-cost pressure. A big gap where WPI is low and CPI is high → company margins widen |
| IIP (Index of Industrial Production) | Monthly | MoSPI | Factory output; use-based split covers capital goods, consumer durables and non-durables |
| Eight core industries | Monthly | Office of Economic Adviser | Early read on cement, steel, power, coal, refinery output |
| Repo rate & RBI stance | Event | RBI | Cutting cycle → good for banks/NBFCs, real estate, autos. Hiking → defensive tilt |
| 10Y G-Sec yield, yield curve | Daily | RBI / market | Higher yields lower fair P/E. Curve inversion is a slowdown warning |
| System liquidity (LAF) | Daily | RBI | Surplus liquidity → lower lending rates and supportive markets |
| Bank credit & deposit growth | Fortnightly | RBI | Credit growth above deposit growth → margins tighten, banks need deposits |
| USD/INR, forex reserves | Daily/Weekly | RBI / FBIL | Weak INR helps IT/pharma exporters and hurts oil-importing sectors |
| Trade balance, current account | Monthly/Qtr | Commerce Ministry / RBI | A wide CAD means INR pressure |
| GST collections, e-way bills | Monthly | GST Council / PIB press releases | Real-time read on economic activity and formalisation |
| PMI (manufacturing / services) | Monthly | HSBC/S&P press releases (headline number only) | >50 = expansion. Leading indicator of earnings momentum |
| Fiscal deficit & govt capex | Monthly | CGA (Controller General of Accounts) | Govt capex is the key driver for capital goods/infra stocks |
| FPI / DII flows | Daily | NSDL / NSE | Who is buying Indian equities; drives short-term market direction |
| Brent crude | Daily | Public market data | India imports ~85% of its oil; high crude hurts the CAD, INR, OMCs, paints and airlines |

---

## 3. Sector pages — KPIs and why each matters

### Capital goods / infrastructure
| KPI | Source | Meaning |
|---|---|---|
| IIP – capital goods | MoSPI | Actual machinery production. Sustained >8% = capex cycle on |
| Govt capex (Centre) YTD vs budget | CGA | Order flow for L&T, BHEL, defence, railways |
| Core sector: cement, steel | OEA | Construction activity proxy |
| Capacity utilisation (OBICUS) | RBI (quarterly) | >75% → companies must build new capacity → private capex revival |
| Imports of capital goods | Commerce Min. | Private investment demand |

### Banking & financials
| KPI | Source | Meaning |
|---|---|---|
| Non-food credit growth (YoY) | RBI | Loan-book growth = revenue growth for banks |
| Sectoral credit (retail, MSME, industry, services) | RBI | Where lending risk/opportunity is building. Unsecured retail spikes are a warning sign |
| Credit–deposit ratio | RBI | >78–80% squeezes margins (NIM) |
| Gross NPA ratio | RBI Financial Stability Report (half-yearly) | Asset quality. Falling NPAs → re-rating |
| UPI volumes/value | NPCI | Digital payments growth (fintech, banks) |

### FMCG / consumption
| KPI | Source | Meaning |
|---|---|---|
| IIP – consumer non-durables | MoSPI | FMCG volume proxy |
| Rural wage growth | Labour Bureau | Rural demand ≈ 35–40% of FMCG sales |
| Food inflation & monsoon rainfall vs normal | MoSPI / IMD | Good monsoon → rural income → FMCG and tractors |
| Tractor & 2-wheeler sales | SIAM / company releases | Best high-frequency rural demand gauges |
| Input costs (palm oil, crude derivatives) | Market data | Gross-margin driver for FMCG |

### Retail / discretionary
| KPI | Source | Meaning |
|---|---|---|
| Passenger vehicle & 2W retail sales | FADA (monthly) | Discretionary spending strength |
| IIP – consumer durables | MoSPI | Appliances, electronics demand |
| Credit card spends & personal loans | RBI | Consumption funded by credit (watch for leverage) |
| Air passenger traffic | DGCA | Travel and urban affluence |
| Fuel consumption (petrol/diesel) | PPAC | Mobility and goods movement |

### Auto
PV / 2W / CV / tractor wholesale (SIAM) vs retail (FADA). Watching **inventory build-up** (wholesale growing faster than retail) is a warning signal.

### Cement, real estate, metals, power, IT, pharma, energy
- **Real estate:** housing sales/launches (Anarock/PropEquity press releases), home-loan growth (RBI), cement output
- **Metals:** steel output (core sector), global steel/aluminium prices, China data
- **Power:** peak demand and power generation (Grid-India / CEA); a proxy for industrial activity
- **IT:** USD/INR, US ISM/tech spending, deal wins (company data), Nasscom
- **Pharma:** USD/INR, US FDA actions, domestic pharma market growth (IPM, press)
- **Oil & gas:** Brent, gross refining margins, PPAC consumption

Each sector page also shows the **sector's NSE index** (Nifty Bank, Nifty FMCG, Nifty Auto, etc.) next to its KPIs, so you can see whether stock prices are ahead of or behind the fundamentals.

---

## 4. The insights engine

1. **Per-indicator signal**: compare the latest value with its 3/6/12-month trend and its 10-year percentile. Rules are written out, e.g. *"CPI core falling 3 months in a row and below 4% → 🟢 for rate-sensitives"*.
2. **Auto-generated explanation** (template-based, works offline), for example:
   > *CPI inflation is 3.4% (Nov), down from 5.5% a year ago and below RBI's 4% target. Historically, sustained sub-4% inflation has preceded rate cuts. That is usually positive for banks, NBFCs, real estate and autos (cheaper loans).*
3. **Sector heatmap**: rows = sectors, columns = KPIs, colour = signal, so the strongest and weakest sectors stand out at a glance.
4. **Economic cycle clock**: combine growth (GDP, IIP, PMI) and inflation direction into one of four phases (Recovery / Expansion / Slowdown / Stagflation). Each phase links to the sectors that have historically done well in it.
5. *(Optional later)* LLM-written commentary, only if you want it. Offline by default.

> Disclaimer built into the app: educational tool, not investment advice.

---

## 5. The data problem (honest assessment)

| Type | Examples | How we get it |
|---|---|---|
| **Easy, free and automatable** | RBI DBIE series, MoSPI API (CPI, IIP, GDP), FRED India series, NSE index prices, USD/INR, Brent | Python scripts, scheduled or one-click refresh |
| **Free but in PDFs or press releases** | GST, SIAM/FADA auto sales, core sector, PMI headline, CGA accounts, NPCI | Scrapers/PDF parsers. They break when the publisher changes format, so there is a manual CSV fallback |
| **Paid only** | CMIE (project capex, detailed data), CEIC, NielsenIQ FMCG volumes, full PMI history | Skip, or use free proxies |

**Approach:** start with the "easy" bucket (about 60% of the value), then add scrapers one by one.
Every series lives in one local table with the columns `series_id, date, value, source, fetched_at`, so a series
can come from an API, a scraper or a hand-typed CSV and the dashboard doesn't care which.

---

## 6. Proposed tech stack (all local)

```
Macroeconomic Dashboard/
├── data/            # local DuckDB/SQLite database + raw downloads
├── fetchers/        # one Python script per source (rbi.py, mospi.py, nse.py, ...)
├── catalog/         # indicators.yaml: every KPI's definition, source, sector, "what it means" text, signal rules
├── insights/        # signal rules + text generator
├── app/             # the dashboard UI
└── refresh.py       # one command: update all data
```

- **Python** for data fetching and processing (already installed: Python 3.13, pandas, requests, streamlit)
- **UI option A: Streamlit + Plotly.** Fastest to build, already installed, runs at `localhost:8501`.
- **UI option B: a static HTML/JS dashboard** generated from the data, opened directly as a file. Looks more polished, needs more build time.
- Refresh: run `python refresh.py` manually or with Windows Task Scheduler.

---

## 7. Build phases

1. **Phase 1 — Foundation:** indicator catalog, database, 3–4 reliable fetchers (MoSPI, RBI, market prices), macro cockpit page with explanations.
2. **Phase 2 — Sectors:** banking, capital goods, FMCG, auto, retail pages; PDF/press-release parsers; manual-CSV fallback.
3. **Phase 3 — Insights:** signals, sector heatmap, cycle clock, auto-commentary.
4. **Phase 4 — Polish:** remaining sectors, alerts ("credit growth fell below 12%"), export to PDF.

---

## Decisions (26 Dec 2026)
India only · Streamlit app · all sectors · manual "Refresh" button · medium-depth insights
(signals + history + heatmap) · intermediate-level explanations.

## Status
- **Phase 1: done.** Database, 6 automatic sources, 69-indicator catalog, macro cockpit, 10 sector pages,
  heatmap, explorer, manual-data editor, guide. See README.md.
- **Round 2 (26 Dec 2026): done.** Sensex; 40 panic levels with plain-English "what goes wrong" notes and a
  Panic monitor; FBIL bond yields 3M-30Y (5/10/20/30Y cards, yield curve); simpler wording everywhere;
  Companies page: top 10 per sector from screener.in (auto KPIs/KRIs, 🚨 alerts, peer charts, company
  detail) plus manual industry KPIs (CASA, CRAR, order book...) saved in data/manual/company_kpis.csv.
- **Phase 2: next.** Automate some manual series (NPCI UPI, GST press releases, core sector, SIAM),
  core CPI, sector earnings and valuation data (P/E vs history).
- **Later:** cycle-phase model, backtests of signals vs sector returns, alerts, PDF export.
