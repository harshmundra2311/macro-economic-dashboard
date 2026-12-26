"""Local SQLite storage. One long table of observations: (series_id, date, value)."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime

import pandas as pd

from .paths import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS observations (
    series_id TEXT NOT NULL,
    date      TEXT NOT NULL,
    value     REAL,
    PRIMARY KEY (series_id, date)
);
CREATE TABLE IF NOT EXISTS fetch_log (
    source     TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    status     TEXT NOT NULL,
    series     INTEGER,
    rows       INTEGER,
    message    TEXT
);
"""


@contextmanager
def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    try:
        con.executescript(SCHEMA)
        yield con
        con.commit()
    finally:
        con.close()


def _rows(series_id: str, s: pd.Series):
    s = s.dropna()
    return [(series_id, pd.Timestamp(d).strftime("%Y-%m-%d"), float(v)) for d, v in s.items()]


def replace_series(series_id: str, s: pd.Series) -> int:
    """Replace all stored history for a series."""
    rows = _rows(series_id, s)
    if not rows:
        return 0
    with connect() as con:
        con.execute("DELETE FROM observations WHERE series_id = ?", (series_id,))
        con.executemany("INSERT INTO observations VALUES (?,?,?)", rows)
    return len(rows)


def upsert_series(series_id: str, s: pd.Series) -> int:
    """Insert or overwrite individual dates, keeping other history (used for snapshots)."""
    rows = _rows(series_id, s)
    with connect() as con:
        con.executemany("INSERT OR REPLACE INTO observations VALUES (?,?,?)", rows)
    return len(rows)


def load_series(series_id: str) -> pd.Series:
    with connect() as con:
        df = pd.read_sql_query(
            "SELECT date, value FROM observations WHERE series_id = ? ORDER BY date",
            con, params=(series_id,),
        )
    if df.empty:
        return pd.Series(dtype=float, name=series_id)
    return pd.Series(df["value"].values, index=pd.to_datetime(df["date"]), name=series_id)


def load_all() -> dict[str, pd.Series]:
    with connect() as con:
        df = pd.read_sql_query("SELECT series_id, date, value FROM observations ORDER BY date", con)
    df["date"] = pd.to_datetime(df["date"])
    return {sid: pd.Series(g["value"].values, index=g["date"], name=sid)
            for sid, g in df.groupby("series_id")}


def series_summary() -> pd.DataFrame:
    with connect() as con:
        return pd.read_sql_query(
            "SELECT series_id, COUNT(*) AS points, MIN(date) AS first_date, MAX(date) AS last_date "
            "FROM observations GROUP BY series_id ORDER BY series_id", con)


def log_fetch(source: str, status: str, series: int, rows: int, message: str = "") -> None:
    with connect() as con:
        con.execute("INSERT INTO fetch_log VALUES (?,?,?,?,?,?)",
                    (source, datetime.now().isoformat(timespec="seconds"), status, series, rows, message[:2000]))


def last_fetches() -> pd.DataFrame:
    with connect() as con:
        return pd.read_sql_query(
            "SELECT f.* FROM fetch_log f JOIN (SELECT source, MAX(fetched_at) m FROM fetch_log GROUP BY source) x "
            "ON f.source = x.source AND f.fetched_at = x.m ORDER BY f.source", con)
