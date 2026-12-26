from . import fbil, fred, manual, mospi, rbi, screener, worldbank, yahoo

# name -> (module, how to store: "replace" overwrites history, "upsert" keeps it)
SOURCES = {
    "MoSPI (GDP, CPI, IIP, WPI)": (mospi, "replace"),
    "Market prices (Yahoo Finance)": (yahoo, "replace"),
    "FRED (yields, trade, reserves)": (fred, "replace"),
    "FBIL bond yields (all tenors)": (fbil, "replace"),
    "RBI policy rates": (rbi, "upsert"),
    "World Bank (annual)": (worldbank, "replace"),
    "Manual data (CSV)": (manual, "replace"),
}

# Company financials are slower (about 100 pages, read one at a time), so they have their own button.
# "snapshot": headline ratios (price, P/E, ...) are kept as a growing history; tables are replaced.
COMPANY_SOURCES = {
    "Company financials (screener.in)": (screener, "snapshot"),
}
