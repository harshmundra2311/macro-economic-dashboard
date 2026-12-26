import streamlit as st

st.title("📘 How to read this dashboard")

st.markdown("""
### The pages
1. **Macro cockpit**: Is the economy speeding up or slowing down? Are inflation and interest rates helping or hurting shares?
2. **Sector deep-dive**: For each sector, the economic numbers that drive its profits, plus how its shares are doing compared with the Nifty 50.
3. **Companies**: The 10 biggest companies in each sector, checked on the numbers that matter for that industry (for example bad loans for banks, margins for FMCG).
4. **Sector heatmap**: All sectors side by side. Look for **mismatches**: a sector whose economy is improving but whose shares are lagging, or the other way round.

### What the colours mean
| Sign | Meaning |
|---|---|
| 🟢 | Good for the economy and for shares |
| 🟡 | Neutral or mixed |
| 🔴 | Bad / a warning |
| 🚨 | **Panic level**: the number has crossed a line where serious economic trouble tends to start |
| ⚠️ | Close to a panic level |
| ⚪ | Just for context (no "good" or "bad" direction) or no data |

### How a signal is decided (simple rules, nothing hidden)
Every indicator has a direction that is good (for example, GDP growth going up is good, inflation going up is bad). Two checks:

- **Direction:** Is it moving the good way? Compares the last 3 months with the 3 before (last 2 quarters for quarterly data). For share prices: the 3-month change and whether the price is above its 200-day average.
- **Level:** Is it in a good or bad zone? For example, inflation above 6% is bad and below 4.5% is good.

Each check gives +1 (good), 0 or -1 (bad). A total of +1 or more is 🟢; -1 or less is 🔴; anything else is 🟡.
If a **panic level** is crossed, the signal is always 🔴 and a 🚨 note explains what could go wrong.

**"Compared with the past"** tells you where today's number sits against the last 10 years. "Higher than 90% of the last 10 years" means it is unusually high.

### Panic levels: why they exist
Most of the time numbers move inside a normal range. Panic levels mark the edges where history shows real damage tends to start, for example:
- **Inflation above 7.5%**: RBI is forced to raise rates hard, loans get costly, and shares usually fall.
- **Rupee down more than 8% in a year**: imports (oil) get expensive, foreign investors pull money out.
- **Nifty or Sensex down more than 20% from its peak**: a bear market; companies delay investment.
- **Brent crude above $100**: India imports most of its oil, so inflation and the trade deficit jump.
- **10-year bond yield above 8%**: borrowing becomes expensive for everyone, and share valuations get squeezed.

Each indicator's card lists its own panic levels under *About this indicator*. You can change them in `config/catalog.yaml`.

### Investing with macro: a few simple ideas
- **Markets move before the data.** Shares usually turn 6-9 months before GDP does. Use macro to judge if a rally is *backed by the economy*, not to time it to the day.
- **Speeding up matters more than the level.** Growth going from 5% to 7% excites markets more than growth staying at 8%.
- **Interest rates move valuations; growth moves profits.** Falling inflation and rate cuts let shares trade at higher P/E; faster growth lifts profits.
- **The same news hits sectors differently.** A weaker rupee helps IT and pharma (they earn in dollars) but hurts oil companies. Costly crude helps ONGC but hurts paint and airline companies.
- **Rough cycle guide** (what has often happened, not a rule):

| Phase | Growth | Inflation | Sectors that often do well |
|---|---|---|---|
| Recovery | rising from low | low / falling | Banks, autos, real estate, retail |
| Boom | strong | rising | Capital goods, metals, cement |
| Slowdown | falling | high | FMCG, pharma, IT, power (safe sectors) |
| Downturn | weak | falling | Safe sectors, then banks and autos once RBI cuts rates |

### Company numbers in one line each
- **Sales / profit growth**: Is the business growing? (vs the same quarter last year)
- **Operating margin**: How much of each ₹100 of sales is left after running costs. Falling margins are an early warning.
- **ROE / ROCE**: Profit made per ₹100 invested. Above 15% is good.
- **Debt to equity, interest cover**: Is the company borrowing too much? These are risk indicators (KRIs).
- **Cash conversion**: Is the profit turning into real cash?
- **Banks: Gross / Net NPA**: Loans that are not being repaid. The most important bank risk number.
- **CASA, CRAR, NIM** (banks), **order book** (capital goods), **volume growth** (FMCG, autos): Industry numbers you type in from company presentations on the Companies page.

### Data notes
- **Release delays**: GDP comes about 2 months after the quarter ends, factory output (IIP) about 6 weeks after the month, inflation about 2 weeks after. Every card shows which month or quarter it refers to.
- **Base-year changes**: In 2026 the government updated GDP and IIP to base year 2022-23 and CPI to base year 2024. The dashboard joins old and new growth rates into one history.
- **⚠ dated**: The source has not published anything new for a while.
- **Bond yields** for 3 months to 30 years come from FBIL (the official benchmark). Older 10-year history (before 2018) comes from FRED.
- **Company data** comes from public company pages on screener.in. Banks use standalone figures, other companies consolidated.
- **Capital goods index**: An equal-weight basket of 8 large capital goods shares (Yahoo has no history for the BSE index).

---
*Educational tool, not investment advice. Data comes from public sources; check important numbers at the source before acting on them.*
""")
