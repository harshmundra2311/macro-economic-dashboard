"""RBI policy rates.

History comes from data/seed/policy_rates.csv (RBI MPC decisions). The live
values are read from the 'Current Rates' panel on rbi.org.in on every refresh and
stored as a dated snapshot, so the history keeps growing on its own.
"""
from __future__ import annotations

import html
import re

import pandas as pd

from ..paths import SEED_DIR
from .common import get

LABELS = {
    "policy_repo_rate": "Policy Repo Rate",
    "sdf_rate": "Standing Deposit Facility Rate",
    "msf_rate": "Marginal Standing Facility Rate",
    "crr": "CRR",
    "slr": "SLR",
    "tbill_91d": "91 day T-bills",
}


def _seed() -> dict[str, pd.Series]:
    f = SEED_DIR / "policy_rates.csv"
    if not f.exists():
        return {}
    df = pd.read_csv(f, comment="#")
    df["date"] = pd.to_datetime(df["date"])
    return {sid: pd.Series(g["value"].values, index=g["date"]) for sid, g in df.groupby("series_id")}


def _live() -> dict[str, float]:
    text = get("https://www.rbi.org.in/").text
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text)))
    out = {}
    for sid, label in LABELS.items():
        m = re.search(re.escape(label) + r"\s*:\s*([0-9]+(?:\.[0-9]+)?)\s*%", text)
        if m:
            out[sid] = float(m.group(1))
    return out


def fetch() -> dict[str, pd.Series]:
    """Returns seed history + today's live snapshot. Stored with upsert (history kept)."""
    out = _seed()
    today = pd.Timestamp.today().normalize()
    live = _live()
    if not live:
        raise RuntimeError("Could not read the 'Current Rates' panel on rbi.org.in (page layout may have changed)")
    for sid, v in live.items():
        snap = pd.Series([v], index=[today])
        out[sid] = pd.concat([out[sid], snap]) if sid in out else snap
    return out
