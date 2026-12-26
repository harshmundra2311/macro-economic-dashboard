"""Download every source and store it in the local database.

Run from the project folder:   python -m macrodash.refresh
"""
from __future__ import annotations

import sys
import traceback
from typing import Callable

import pandas as pd

from . import db
from .fetchers import COMPANY_SOURCES, SOURCES


def _store(sid: str, s: pd.Series, mode: str) -> int:
    if mode == "snapshot":
        mode = "upsert" if "|top|" in sid or "|meta|" in sid else "replace"
    return (db.upsert_series if mode == "upsert" else db.replace_series)(sid, s)


def refresh_all(progress: Callable[[str, float], None] | None = None, sources: dict | None = None) -> list[dict]:
    sources = SOURCES if sources is None else sources
    results = []
    names = list(sources)
    for i, name in enumerate(names):
        module, mode = sources[name]
        if progress:
            progress(f"Downloading: {name}", i / len(names))
        try:
            if mode == "snapshot":     # long-running source reports its own progress
                data = module.fetch(progress=progress)
            else:
                data = module.fetch()
            errors = data.pop("__errors__", []) if isinstance(data, dict) else []
            rows = 0
            for sid, s in data.items():
                if not isinstance(s, pd.Series) or s.dropna().empty:
                    continue
                rows += _store(sid, s, mode)
            status = "ok" if not errors else "partial"
            msg = "; ".join(errors)
            db.log_fetch(name, status, len(data), rows, msg)
            results.append({"source": name, "status": status, "series": len(data), "rows": rows, "message": msg})
        except Exception as e:
            msg = f"{type(e).__name__}: {e}"
            db.log_fetch(name, "failed", 0, 0, msg + "\n" + traceback.format_exc(limit=3))
            results.append({"source": name, "status": "failed", "series": 0, "rows": 0, "message": msg})
    if progress:
        progress("Done", 1.0)
    return results


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    companies = "--companies" in sys.argv
    only_companies = "--companies-only" in sys.argv
    sources = {} if only_companies else dict(SOURCES)
    if companies or only_companies:
        sources.update(COMPANY_SOURCES)
    print("Refreshing data (macro: 2-4 minutes; company data adds about 4 minutes)...\n")
    res = refresh_all(lambda m, p: print(f"[{p:4.0%}] {m}"), sources)
    print()
    for r in res:
        flag = {"ok": "OK     ", "partial": "PARTIAL", "failed": "FAILED "}[r["status"]]
        print(f"{flag} {r['source']:<34} {r['series']:>3} series {r['rows']:>7} rows  {r['message'][:150]}")
    return 0 if all(r["status"] != "failed" for r in res) else 1


if __name__ == "__main__":
    raise SystemExit(main())
