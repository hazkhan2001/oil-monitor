"""
eia_api.py: EIA's official data API, used when EIA_API_KEY is set.

eia.gov has been refusing the daily job's spreadsheet downloads (403). The API
is the supported route for programs and needs a free key from eia.gov/opendata.
Errors never include the request URL, because it carries the key and the run
log is written to the sheet.
"""

from __future__ import annotations

import pandas as pd
import requests

BASE = "https://api.eia.gov/v2/"
PAGE = 5000


def series(route: str, series_id: str, frequency: str, key: str, session=requests) -> pd.DataFrame:
    """Full history of one series as date/value, oldest first."""
    rows: list[dict] = []
    while True:
        resp = session.get(BASE + route, timeout=60, params={
            "api_key": key, "frequency": frequency, "data[0]": "value",
            "facets[series][]": series_id, "sort[0][column]": "period",
            "sort[0][direction]": "asc", "offset": len(rows), "length": PAGE,
        })
        if resp.status_code != 200:
            raise RuntimeError(f"EIA API {resp.status_code} for {series_id}")
        page = resp.json()["response"]["data"]
        rows += page
        if len(page) < PAGE:
            break
    if not rows:
        raise RuntimeError(f"EIA API returned no rows for {series_id}")
    df = pd.DataFrame(rows)
    return pd.DataFrame({"date": pd.to_datetime(df["period"]),
                         "value": pd.to_numeric(df["value"], errors="coerce")})
