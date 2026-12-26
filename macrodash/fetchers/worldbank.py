"""World Bank annual indicators for India - long-run context."""
from __future__ import annotations

import pandas as pd

from .common import get

INDICATORS = {
    "wb_gdp_growth": "NY.GDP.MKTP.KD.ZG",
    "wb_cpi_inflation": "FP.CPI.TOTL.ZG",
    "wb_current_account_gdp": "BN.CAB.XOKA.GD.ZS",
    "wb_gfcf_gdp": "NE.GDI.FTOT.ZS",
    "wb_private_credit_gdp": "FS.AST.PRVT.GD.ZS",
    "wb_fdi_gdp": "BX.KLT.DINV.WD.GD.ZS",
    "wb_gdp_per_capita_usd": "NY.GDP.PCAP.CD",
}


def fetch() -> dict[str, pd.Series]:
    out, errors = {}, []
    for sid, code in INDICATORS.items():
        try:
            js = get(f"https://api.worldbank.org/v2/country/IND/indicator/{code}",
                     {"format": "json", "per_page": 100}).json()
            rows = js[1] if len(js) > 1 and js[1] else []
            s = pd.Series({pd.Timestamp(year=int(r["date"]), month=12, day=31): r["value"]
                           for r in rows if r["value"] is not None}, dtype=float).sort_index()
            out[sid] = s
        except Exception as e:
            errors.append(f"{code}: {e}")
    if errors:
        out["__errors__"] = errors  # type: ignore[assignment]
    return out
