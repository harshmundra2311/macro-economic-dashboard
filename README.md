# India Macro & Sector Dashboard

A dashboard that shows how India's economy is doing, and what that means for shares, in plain English.

- **Economy:** GDP, inflation, interest rates, bond yields (5, 10, 20, 30 years), rupee, crude oil, Nifty and Sensex
- **10 sectors:** banking, capital goods, FMCG, retail, auto, cement & real estate, IT, pharma, metals, energy
- **100 companies:** the top 10 in each sector, with their key numbers and risk alerts
- Every number has a 🟢 good / 🟡 okay / 🔴 bad signal and a short "what this means" note
- 🚨 **Panic alerts** when a number crosses a level where real trouble tends to start

It runs on your own computer and opens in your web browser. Your data stays on your computer.

---

## 1. One-time setup

You need **Python 3.10 or newer**.

1. **Install Python.** Download it from [python.org/downloads](https://www.python.org/downloads/).
   On Windows, tick **"Add Python to PATH"** on the first screen of the installer.
2. **Download this project.** On GitHub, click the green **Code** button → **Download ZIP**, then unzip it.
   Or, if you use git:
   ```
   git clone https://github.com/harshmundra2311/macro-economic-dashboard.git
   ```
3. **Install the required packages.** Open a terminal (on Windows: Command Prompt) inside the project folder
   and run:
   ```
   pip install -r requirements.txt
   ```

## 2. Start the dashboard

- **Windows:** double-click **`Start Dashboard.bat`**.
- **Mac / Linux:** in the project folder, run `python -m streamlit run app/main.py`.

Your browser opens at **http://localhost:8501**. Keep the black terminal window open while you use the
dashboard; close it to stop.

## 3. Download the data (first time, then whenever you want fresh numbers)

The first time, the dashboard is empty. In the left sidebar:

| Button | What it downloads | Time |
|---|---|---|
| **🔄 Refresh macro data** | Economy, markets, bond yields, RBI rates | 3-4 minutes |
| **🏢 Refresh company data** | Results of the 100 companies | 4-5 minutes |

Refresh macro data about once a week, or after big releases (inflation around the 12th, GDP at the end of
each quarter). Refresh company data after the results season (Jan, Apr, Jul, Oct).

On Windows you can also double-click **`Refresh Data.bat`** to refresh without opening the dashboard.

## 4. The pages

| Page | Use it to |
|---|---|
| 🏛️ **Macro cockpit** | See the big picture: is the economy speeding up or slowing down? Check the 🚨 Panic monitor at the top. |
| 🏭 **Sector deep-dive** | Pick a sector: what drives it, how its shares are doing vs the Nifty, its top 10 companies |
| 🏢 **Companies** | Compare the 10 biggest companies in a sector, see risk alerts, open charts for one company |
| 🗺️ **Sector heatmap** | All sectors side by side. Look for sectors where the economy is improving but shares haven't moved yet. |
| 🔎 **Indicator explorer** | Look at any single number in detail, with its full history |
| 🗄️ **Data & refresh** | Add your own numbers, see where the data comes from |
| 📘 **How to read this** | What the colours mean and how signals are worked out |

**Colours:** 🟢 good · 🟡 okay / mixed · 🔴 bad · 🚨 panic level · ⚠️ close to a panic level · ⚪ no data

## 5. Adding numbers yourself

A few numbers have no free automatic source, so you type them in. It takes a minute each month.

### Example A: GST for November (on the 🗄️ Data & refresh page)

The government announces: *"GST collected in November was ₹1,95,000 crore"* (and last November was ₹1,82,000 crore).

1. **What are you adding?** → choose **GST collection growth**
2. **Which month?** → choose **Nov 2026**
3. **The number** → type **195000** (no commas, no ₹)
4. **Same month last year** → type **182000**
5. Click **➕ Add**. The dashboard shows **+7.1%** growth on the Macro and Sector pages.

Every item shows where to find the number and an example.

### Example B: a bank's CASA ratio (on the 🏢 Companies page → ✍️ Industry KPIs tab)

HDFC Bank's quarterly investor presentation says *"CASA ratio 38.5%"* and *"Capital adequacy 17.2%"*.

1. Choose the sector **Banking & Financials**, then **HDFC Bank** and the quarter, e.g. **Q2 FY27 (Jul-Sep 2026)**
2. Type **38.5** in the **CASA ratio** box and **17.2** in the **Capital adequacy (CRAR)** box.
   Leave the other boxes empty.
3. Click **💾 Save**. The numbers appear in the peer table and charts with a 🟢/🟡/🔴 signal.

Some numbers are calculated for you. For example, in IT, type the **headcount** and **deal wins (TCV)**, and
the dashboard works out **revenue per employee**, its growth (a check on AI productivity claims) and
**book-to-bill**.

**Made a mistake?** Enter the same month or quarter again with the right number: it replaces the old one.

Your numbers are saved in `data/manual/`.

## 6. Making it your own (optional)

Both files below can be opened with any text editor (Notepad is fine). Save, then reload the browser page.

- **`config/companies.yaml`** sets which companies are tracked. Each company has a `symbol`: the code in its
  screener.in address (for `screener.in/company/TCS/` the symbol is `TCS`). After changing the list, click
  **🏢 Refresh company data**.
- **`config/catalog.yaml`** holds every indicator's explanation, its good/bad levels and its 🚨 panic levels.

## 7. If something goes wrong

| Problem | Fix |
|---|---|
| `python` or `pip` is "not recognized" | Reinstall Python and tick **"Add Python to PATH"**, then open a new terminal. |
| The page says "No data yet" | Click **🔄 Refresh macro data** in the sidebar and wait for it to finish. |
| One source failed during refresh | The rest still load. Check the table on the **Data & refresh** page and try again later (websites sometimes change or are slow). |
| A card says "You added 1 number… also needs Nov 2025" | Growth needs the same month last year. Add it with the **Same month last year** box. |
| The browser didn't open | Go to **http://localhost:8501** yourself. |

## Where the data comes from

All free, public sources: **MoSPI** (GDP, inflation, factory output), **RBI** (policy rates), **FBIL**
(government bond yields), **Yahoo Finance** (Nifty, Sensex, sector indices, rupee, oil, gold), **FRED** and
the **World Bank** (trade, reserves, long-run data), and public company pages on **screener.in** (company
results).

<details>
<summary>Technical notes (for developers)</summary>

- Built with Python, Streamlit, pandas, Plotly and SQLite. Downloaded data is stored in `data/dashboard.db`
  (not in git; it is rebuilt by refreshing). Bond-yield files are cached in `data/raw/`.
- `app/` is the web interface (one file per page in `app/views/`). `macrodash/` is the data layer: one
  fetcher per source in `macrodash/fetchers/`, plus `analytics.py` (signals and insights), `companies.py`
  (company KPIs) and `charts.py`.
- Command line refresh: `python -m macrodash.refresh` (macro), add `--companies` to include company data,
  or `--companies-only`.
- New data sources follow the pattern in `macrodash/fetchers/` and are registered in
  `macrodash/fetchers/__init__.py`.
- Known gaps: monthly WPI from the MoSPI API stops at April 2026 (flagged "⚠ dated"); Yahoo has no history
  for the BSE Capital Goods index, so an equal-weight basket of 8 stocks stands in; RBI CRR and T-bill history
  builds up from your first refresh.
</details>

---

*Educational tool, not investment advice. Check important numbers at the source before acting on them.*
