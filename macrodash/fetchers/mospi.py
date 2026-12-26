"""MoSPI (Ministry of Statistics) public API: https://api.mospi.gov.in

Base-year changes are handled by splicing growth rates: the newest base year is used
wherever it has data, older base years fill in history before that.
"""
from __future__ import annotations

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from .common import fy_quarter_end, get, month_end, month_from_name, splice, to_float

API = "https://api.mospi.gov.in/api"


def _fetch_all(path: str, params: dict, page_size: int = 100) -> list[dict]:
    """Fetch every page of an endpoint; pages after the first are downloaded in parallel."""
    def page(n: int) -> dict:
        return get(f"{API}/{path}", dict(params, limit=page_size, page=n, Format="JSON")).json()

    first = page(1)
    rows = list(first.get("data") or [])
    total_pages = int((first.get("meta_data") or {}).get("totalPages") or 1)
    if total_pages > 1:
        with ThreadPoolExecutor(max_workers=6) as pool:
            for js in pool.map(page, range(2, total_pages + 1)):
                rows.extend(js.get("data") or [])
    return rows


# ---------------------------------------------------------------- CPI
def _cpi() -> dict[str, pd.Series]:
    old = _fetch_all("cpi/getCPIIndex", {"base_year": "2012", "series": "Current",
                                         "state_code": 99, "sector_code": 3})
    old_map = {"General-Overall": "cpi_headline", "Food and Beverages-Overall": "cpi_food",
               "Fuel and Light-Overall": "cpi_fuel", "Housing-Overall": "cpi_housing",
               "Clothing and Footwear-Overall": "cpi_clothing",
               "Miscellaneous-Overall": "cpi_misc_services"}
    old_s: dict[str, dict] = defaultdict(dict)
    for r in old:
        sid = old_map.get(r.get("subgroup"))
        if sid and r.get("state") == "All India":
            v = to_float(r.get("inflation"))
            if v is not None:
                old_s[sid][month_end(r["year"], month_from_name(r["month"]))] = v

    new_s: dict[str, dict] = defaultdict(dict)
    for div_code, sid in [(0, "cpi_headline"), (1, "cpi_food")]:
        rows = _fetch_all("cpi/getCPIData", {"base_year": "2024", "series": "Current", "state_code": 1,
                                              "sector_code": 3, "division_code": div_code})
        for r in rows:
            if r.get("group") is None and r.get("state") == "All India":
                v = to_float(r.get("inflation"))
                if v is not None:
                    new_s[sid][month_end(r["year"], month_from_name(r["month"]))] = v

    out = {}
    for sid in set(old_s) | set(new_s):
        out[sid] = splice(pd.Series(new_s.get(sid, {}), dtype=float), pd.Series(old_s.get(sid, {}), dtype=float))
    return out


# ---------------------------------------------------------------- IIP
IIP_CATEGORIES = {  # keyword in category name -> series id (rows with empty sub_category)
    "general": "iip_general",
    "capital goods": "iip_capital_goods",
    "consumer durables": "iip_consumer_durables",
    "consumer non-durables": "iip_consumer_nondurables",
    "infrastructure": "iip_infra_construction",
    "primary goods": "iip_primary_goods",
    "intermediate goods": "iip_intermediate_goods",
    "manufacturing": "iip_manufacturing",
    "mining": "iip_mining",
    "electricity": "iip_electricity",
}
IIP_SUBCATEGORIES = {  # keyword in sub_category name -> series id
    "motor vehicles": "iip_motor_vehicles",
    "pharmaceutical": "iip_pharma",
    "basic metals": "iip_basic_metals",
    "electrical equipment": "iip_electrical_equipment",
    "machinery and equipment n.e.c": "iip_machinery",
    "food products": "iip_food_products",
    "beverages": "iip_beverages",
    "non-metallic mineral": "iip_nonmetallic_minerals",
    "coke and refined petroleum": "iip_refined_petroleum",
    "computer, electronic": "iip_electronics",
    "chemicals and chemical products": "iip_chemicals",
    "textiles": "iip_textiles",
    "wearing apparel": "iip_apparel",
    "other transport equipment": "iip_other_transport",
    "fabricated metal": "iip_fabricated_metals",
}


def _iip_match(category: str, sub: str) -> str | None:
    category, sub = (category or "").lower(), (sub or "").lower()
    if sub:
        for k, sid in IIP_SUBCATEGORIES.items():
            if k in sub:
                return sid
        return None
    for k, sid in IIP_CATEGORIES.items():
        if k in category:
            return sid
    return None


def _iip() -> dict[str, pd.Series]:
    per_base: dict[str, dict[str, dict]] = {}
    for base in ["2011-12", "2022-23"]:
        acc: dict[str, dict] = defaultdict(dict)
        for typ in ["General", "Use-based category", "Sectoral"]:
            for r in _fetch_all("iip/getIIPMonthly", {"base_year": base, "type": typ}):
                sid = _iip_match(r.get("category"), r.get("sub_category"))
                v = to_float(r.get("growth_rate"))
                if sid and v is not None:
                    acc[sid][month_end(r["year"], month_from_name(r["month"]))] = v
        per_base[base] = acc
    out = {}
    for sid in set(per_base["2011-12"]) | set(per_base["2022-23"]):
        out[sid] = splice(pd.Series(per_base["2022-23"].get(sid, {}), dtype=float),
                          pd.Series(per_base["2011-12"].get(sid, {}), dtype=float))
    return out


# ---------------------------------------------------------------- National accounts (GDP)
NAS_INDICATORS = {5: "gdp", 10: "pfce", 9: "gfcf", 11: "gfce"}
GVA_INDUSTRIES = {
    "total gross value added": "gva_total",
    "agriculture": "gva_agriculture",
    "mining": "gva_mining",
    "manufacturing": "gva_manufacturing",
    "electricity": "gva_utilities",
    "construction": "gva_construction",
    "trade, hotels": "gva_trade_hotels_transport",
    "financial, real estate": "gva_financial_realestate",
    "public administration": "gva_public_admin",
}


def _yoy_q(levels: dict) -> pd.Series:
    s = pd.Series(levels, dtype=float).sort_index()
    s = s[~s.index.duplicated(keep="last")]
    s = s.asfreq("QE-DEC") if len(s) else s
    return (s / s.shift(4) - 1) * 100


def _nas() -> dict[str, pd.Series]:
    per_base: dict[str, dict[str, pd.Series]] = {}
    for base in ["2011-12", "2022-23"]:
        real: dict[str, dict] = defaultdict(dict)
        nominal: dict[str, dict] = defaultdict(dict)
        for code, sid in list(NAS_INDICATORS.items()) + [(1, None)]:
            rows = _fetch_all("nas/getNASData", {"base_year": base, "series": "Current",
                                                 "frequency_code": "Quarterly", "indicator_code": code})
            for r in rows:
                if r.get("institutional_sector") or r.get("subindustry"):
                    continue
                key = sid
                if code == 1:
                    ind = (r.get("industry") or "").lower()
                    key = next((v for k, v in GVA_INDUSTRIES.items() if k in ind), None)
                if not key:
                    continue
                d = fy_quarter_end(r["year"], r["quarter"])
                cp, kp = to_float(r.get("current_price")), to_float(r.get("constant_price"))
                if kp is not None:
                    real[key][d] = kp
                if cp is not None:
                    nominal[key][d] = cp
        res = {f"{k}_real_yoy": _yoy_q(v) for k, v in real.items()}
        if "gdp" in nominal:
            res["gdp_nominal_yoy"] = _yoy_q(nominal["gdp"])
            if "gfcf" in nominal:
                g, f = pd.Series(nominal["gdp"]), pd.Series(nominal["gfcf"])
                res["gfcf_to_gdp"] = (f / g * 100).dropna()
            if "pfce" in nominal:
                g, c = pd.Series(nominal["gdp"]), pd.Series(nominal["pfce"])
                res["pfce_to_gdp"] = (c / g * 100).dropna()
        per_base[base] = res
    out = {}
    for sid in set(per_base["2011-12"]) | set(per_base["2022-23"]):
        out[sid] = splice(per_base["2022-23"].get(sid, pd.Series(dtype=float)),
                          per_base["2011-12"].get(sid, pd.Series(dtype=float)))
    return out


# ---------------------------------------------------------------- WPI
# Only the headline: sub-groups return every item underneath them (100k+ records) and trip rate limits.
WPI_GROUPS = {"1000000000": "wpi_headline"}


def _wpi() -> dict[str, pd.Series]:
    out = {}
    for code, sid in WPI_GROUPS.items():
        rows = _fetch_all("wpi/getWpiRecords", {"major_group_code": code})
        lv = {}
        for r in rows:
            if r.get("group") is None:
                v = to_float(r.get("index_value"))
                if v is not None:
                    lv[month_end(r["year"], month_from_name(r["month"]))] = v
        s = pd.Series(lv, dtype=float).sort_index()
        if len(s):
            s = s.asfreq("ME")
            out[sid] = ((s / s.shift(12) - 1) * 100).round(2)
    return out


def fetch() -> dict[str, pd.Series]:
    out: dict[str, pd.Series] = {}
    errors = []
    for name, fn in [("CPI", _cpi), ("IIP", _iip), ("GDP", _nas), ("WPI", _wpi)]:
        try:
            out.update(fn())
        except Exception as e:  # one dataset failing shouldn't sink the others
            errors.append(f"{name}: {e}")
    if errors and not out:
        raise RuntimeError("; ".join(errors))
    if errors:
        out["__errors__"] = errors  # type: ignore[assignment]
    return out
