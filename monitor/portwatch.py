"""
portwatch.py: Phase 1. Daily chokepoint transit counts from IMF PortWatch.

This is your Phase 1 script turned into a module (a file of functions that
other files import). The teaching notes from that version still apply; the
main changes:
  * names come from config.py instead of a list here
  * the live service sends dates as "2026-10-18" text, so we parse text
  * it returns a DataFrame instead of saving a CSV; the caller decides where
    data goes (the sheet). Keeping "get data" separate from "store data"
    makes each piece testable on its own.

PortWatch refreshes weekly (Tuesdays), so most days this re-downloads the
same rows; the sheet upsert makes that harmless.
"""

from __future__ import annotations

import time

import numpy as np
import pandas as pd
import requests

BASE_URL = (
    "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/"
    "Daily_Chokepoints_Data/FeatureServer/0/query"
)
PAGE_SIZE = 1000
KEEP_COLUMNS = ["date", "portname", "n_total", "n_tanker", "n_container",
                "n_dry_bulk", "n_general_cargo", "n_roro", "capacity_tanker", "capacity"]


# PortWatch sometimes turns a request away for a moment: a 429 "too many
# requests" (its message says to retry after 60 sec) or a stray 400. Both
# clear up on their own, so we wait and ask again a few times before giving
# up. `sleep` is a parameter so the tests can skip the real waiting.
RETRY_WAITS = (60, 60, 120)   # seconds to wait before attempt 2, 3 and 4


def _get_page(session, params: dict, portname: str, sleep=time.sleep) -> dict:
    """One page of results, retrying when PortWatch briefly refuses."""
    for attempt, wait in enumerate((*RETRY_WAITS, None), start=1):
        resp = session.get(BASE_URL, params=params, timeout=60)
        if resp.status_code < 500 and resp.status_code not in (400, 429):
            resp.raise_for_status()
        payload = resp.json() if resp.ok else {"error": {"code": resp.status_code}}
        error = payload.get("error")
        if not error:
            return payload
        code = error.get("code") if isinstance(error, dict) else None
        if code not in (400, 429) and not (isinstance(code, int) and code >= 500):
            break                     # a real mistake in the query: don't retry
        if wait is None:
            break                     # out of attempts
        print(f"PortWatch said {code} for {portname} (attempt {attempt}); retrying in {wait}s")
        sleep(wait)
    raise RuntimeError(f"PortWatch error for {portname}: {error}")


def fetch_chokepoint(portname: str, first_year: int, session=requests) -> list[dict]:
    """Download every daily row for one chokepoint, page by page."""
    rows, offset = [], 0
    while True:
        params = {
            "where": f"portname = '{portname}' AND year >= {first_year}",
            "outFields": ",".join(KEEP_COLUMNS),
            "orderByFields": "date ASC",
            "resultOffset": offset,
            "resultRecordCount": PAGE_SIZE,
            "returnGeometry": "false",
            "f": "json",
        }
        payload = _get_page(session, params, portname)
        features = payload.get("features", [])
        rows.extend(f["attributes"] for f in features)
        if not payload.get("exceededTransferLimit", False) or not features:
            break
        offset += len(features)
        time.sleep(0.5)
    return rows


def to_dataframe(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    if pd.api.types.is_numeric_dtype(df["date"]):
        df["date"] = pd.to_datetime(df["date"], unit="ms")   # epoch milliseconds
    else:
        df["date"] = pd.to_datetime(df["date"])              # "2026-10-18"
    return df.sort_values(["portname", "date"]).reset_index(drop=True)


def add_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Tanker share, 7/30-day averages per chokepoint, and 7d-vs-30d deviation."""
    df = df.copy()
    df["tanker_share"] = (df["n_tanker"] / df["n_total"]).where(df["n_total"] > 0)
    by_port = df.groupby("portname")
    for col in ["n_total", "n_tanker"]:
        df[f"{col}_avg7"] = by_port[col].transform(lambda s: s.rolling(7, min_periods=7).mean())
        df[f"{col}_avg30"] = by_port[col].transform(lambda s: s.rolling(30, min_periods=30).mean())
        df[f"{col}_avg7_vs_avg30_pct"] = (df[f"{col}_avg7"] / df[f"{col}_avg30"] - 1) * 100
        # A 1-year baseline catches regime changes that a 30-day window has
        # already absorbed (e.g. Hormuz since March 2026: the 30-day average
        # is itself near zero, so "vs 30d" looks calm while traffic is ~95%
        # below normal).
        df[f"{col}_avg365"] = by_port[col].transform(lambda s: s.rolling(365, min_periods=180).mean())
        df[f"{col}_avg7_vs_avg365_pct"] = (df[f"{col}_avg7"] / df[f"{col}_avg365"] - 1) * 100
    return df


def find_gaps(df: pd.DataFrame) -> list[str]:
    """Rolling windows assume one row per day; report chokepoints with holes."""
    problems = []
    for name, g in df.groupby("portname"):
        expected = pd.date_range(g["date"].min(), g["date"].max(), freq="D")
        missing = expected.difference(g["date"])
        if len(missing):
            problems.append(f"{name}: {len(missing)} missing day(s), first {missing[0].date()}")
    return problems


SECOND_PASS_WAIT = 300   # seconds to leave the service alone before going back


def fetch_all(portnames: list[str], first_year: int, sleep=time.sleep) -> tuple[list, dict]:
    """Every chokepoint that will download, and the errors for those that will not.

    One refusal must not throw away the others. Two refusals in a row mean the
    service is busy, so stop asking, wait, and go back once for what is missing.
    """
    got, failed, in_a_row = [], {}, 0
    for name in portnames:
        if in_a_row >= 2:
            failed[name] = "not tried: service busy"
            continue
        try:
            got.append(fetch_chokepoint(name, first_year))
            in_a_row = 0
        except (RuntimeError, requests.RequestException) as exc:
            failed[name] = str(exc)
            in_a_row += 1
    if failed:
        sleep(SECOND_PASS_WAIT)
        for name in list(failed):
            try:
                got.append(fetch_chokepoint(name, first_year))
                del failed[name]
            except (RuntimeError, requests.RequestException) as exc:
                failed[name] = str(exc)
                break
    return got, failed


def pull(portnames: list[str], first_year: int) -> tuple[pd.DataFrame, list[str]]:
    """Fetch, clean and enrich all chokepoints. Returns (table, warnings)."""
    got, failed = fetch_all(portnames, first_year)
    if failed and not any(got):
        raise RuntimeError(f"PortWatch refused every chokepoint: {next(iter(failed.values()))}")
    frames = [to_dataframe(rows) for rows in got]
    frames = [f for f in frames if not f.empty]
    if not frames:
        return pd.DataFrame(), ["PortWatch returned no rows"]
    data = pd.concat(frames, ignore_index=True)
    warnings = find_gaps(data) + [f"{n}: not downloaded today ({e[:120]})" for n, e in failed.items()]
    out = add_metrics(data)
    for col in out.columns:
        if out[col].dtype.kind == "f":
            out[col] = out[col].replace([np.inf, -np.inf], np.nan).round(3)
    return out, warnings
