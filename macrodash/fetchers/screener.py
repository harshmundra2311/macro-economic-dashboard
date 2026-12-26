"""Company financials from public company pages on screener.in.

For every company in config/companies.yaml we read the public page (no login) and store
every row of its tables in the local database as series named
    co|SYMBOL|section|row label      e.g. co|HDFCBANK|quarters|Gross NPA %
plus the headline ratios (market cap, P/E, ROE, ...) as dated snapshots.

Polite by design: one page at a time with a pause in between. screener.in's robots.txt
allows /company/ pages.
"""
from __future__ import annotations

import io
import re
import time
from urllib.parse import quote

import pandas as pd
import yaml
from bs4 import BeautifulSoup

from ..paths import COMPANIES_FILE
from .common import get, month_end

BASE = "https://www.screener.in/company/{sym}/{view}"
SECTIONS = ["quarters", "profit-loss", "balance-sheet", "cash-flow", "ratios", "shareholding"]
PAUSE = 1.5   # seconds between page requests


def companies() -> list[dict]:
    cfg = yaml.safe_load(open(COMPANIES_FILE, encoding="utf-8"))
    out = []
    for sector, sec in cfg["sectors"].items():
        for c in sec["companies"]:
            out.append({**c, "sector": sector, "type": sec.get("type", "general")})
    return out


def _num(x) -> float | None:
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return None
    s = re.sub(r"[^0-9.\-]", "", str(x).replace(",", ""))
    if s in ("", "-", ".", "-."):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _period(col: str) -> pd.Timestamp | None:
    m = re.match(r"([A-Za-z]{3})\s+(\d{4})", str(col).strip())
    if not m:
        return None
    try:
        d = pd.to_datetime(f"1 {m.group(1)} {m.group(2)}", format="%d %b %Y")
    except ValueError:
        return None
    return month_end(d.year, d.month)


def _clean_label(x) -> str:
    s = str(x).replace("\xa0", " ").strip()
    s = re.sub(r"\s*\+$", "", s)
    return re.split(r"\s{2,}", s)[0].strip()     # drop tooltip text glued after double spaces


def parse_page(html: str) -> dict[str, pd.Series]:
    soup = BeautifulSoup(html, "lxml")
    out: dict[str, pd.Series] = {}
    today = pd.Timestamp.today().normalize()

    ul = soup.find("ul", id="top-ratios")
    if ul:
        for li in ul.find_all("li"):
            name_el = li.find(class_="name")
            nums = [_num(n.get_text()) for n in li.find_all(class_="number")]
            nums = [n for n in nums if n is not None]
            if not name_el or not nums:
                continue
            name = " ".join(name_el.get_text(" ", strip=True).split())
            if name.startswith("High / Low") and len(nums) >= 2:
                out["top|52w High"] = pd.Series([nums[0]], index=[today])
                out["top|52w Low"] = pd.Series([nums[1]], index=[today])
            else:
                out[f"top|{name}"] = pd.Series([nums[0]], index=[today])

    for sec in SECTIONS:
        s = soup.find("section", id=sec)
        table = s.find("table") if s else None
        if table is None:
            continue
        try:
            df = pd.read_html(io.StringIO(str(table)))[0]
        except ValueError:
            continue
        cols = {c: _period(c) for c in df.columns[1:]}
        for _, row in df.iterrows():
            label = _clean_label(row.iloc[0])
            if not label or label.lower().startswith("raw pdf"):
                continue
            vals = {d: _num(row[c]) for c, d in cols.items() if d is not None}
            ser = pd.Series({d: v for d, v in vals.items() if v is not None}, dtype=float)
            if len(ser):
                ser = ser[~ser.index.duplicated(keep="last")].sort_index()
                out[f"{sec}|{label}"] = ser
    return out


def fetch_company(sym: str, bank: bool = False) -> tuple[dict[str, pd.Series], str]:
    """Consolidated figures if the company publishes them, otherwise standalone.
    Banks: standalone first, because bad-loan (NPA) ratios are only published for the bank itself."""
    views = ("", "consolidated/") if bank else ("consolidated/", "")
    data: dict = {}
    for view in views:
        try:
            r = get(BASE.format(sym=quote(sym, safe=""), view=view), timeout=40, retries=2)
        except Exception:
            time.sleep(PAUSE)
            continue
        data = parse_page(r.text)
        if not any(k.startswith("top|") for k in data):      # partial page: try once more
            time.sleep(PAUSE * 2)
            try:
                data = parse_page(get(BASE.format(sym=quote(sym, safe=""), view=view), timeout=40, retries=2).text)
            except Exception:
                pass
        nq = max((len(v) for k, v in data.items() if k.startswith("quarters|")), default=0)
        if nq >= 4:
            if view and not any(k.startswith("top|") for k in data):
                # some consolidated pages leave the headline ratios blank: take them from standalone
                time.sleep(PAUSE)
                try:
                    alt = parse_page(get(BASE.format(sym=quote(sym, safe=""), view=""), timeout=40, retries=2).text)
                    data.update({k: v for k, v in alt.items() if k.startswith("top|")})
                except Exception:
                    pass
            return data, ("consolidated" if view else "standalone")
        time.sleep(PAUSE)
    return data, "standalone"


def fetch(progress=None) -> dict[str, pd.Series]:
    out: dict = {}
    errors = []
    cos = companies()
    for i, c in enumerate(cos):
        sym = c["symbol"]
        if progress:
            progress(f"Company data: {c['name']} ({i + 1}/{len(cos)})", i / len(cos))
        try:
            data, view = fetch_company(sym, bank=c["type"] == "bank")
            if not data:
                errors.append(f"{sym}: no data on page")
                continue
            for k, s in data.items():
                out[f"co|{sym}|{k}"] = s
            out[f"co|{sym}|meta|consolidated"] = pd.Series([1.0 if view == "consolidated" else 0.0],
                                                           index=[pd.Timestamp.today().normalize()])
        except Exception as e:
            errors.append(f"{sym}: {e}")
        time.sleep(PAUSE)
    if errors:
        out["__errors__"] = errors
    return out
