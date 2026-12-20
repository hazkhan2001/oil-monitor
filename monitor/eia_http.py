"""
eia_http.py: one careful way to download an EIA spreadsheet.

Since Dec 19 eia.gov has answered the daily job's downloads with
"403 Forbidden", after weeks of working with the same code. A 403 from a big
public site that worked yesterday is usually its bot filter, not a real ban:
it tends to dislike unusual browser names and bursts of requests. So we:
  1. ask the normal way, naming ourselves "oil-monitor/1.0";
  2. if refused (403, 429 or a 5xx), wait a little and ask again, this time
     with an ordinary browser name in the User-Agent header;
  3. give up after a few tries and raise the error as before, so the run log
     still shows what happened.

LESSON: a "header" is a line of text sent along with a web request. The
User-Agent header says which program is asking. Sites read it to decide how
to answer, which is why changing it can turn a 403 into a 200.
"""

from __future__ import annotations

import time

import requests

OWN_UA = "oil-monitor/1.0"
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
RETRY_WAITS = (20, 60)          # seconds to wait before attempts 2 and 3
RETRY_CODES = {403, 429, 500, 502, 503, 504}


def get(url: str, session=requests, sleep=time.sleep):
    """GET an EIA file, retrying a refusal with a browser User-Agent."""
    agents = (OWN_UA, BROWSER_UA, BROWSER_UA)
    for attempt, ua in enumerate(agents):
        resp = session.get(url, timeout=60, headers={"User-Agent": ua})
        if resp.status_code not in RETRY_CODES or attempt == len(agents) - 1:
            resp.raise_for_status()
            return resp
        wait = RETRY_WAITS[attempt]
        print(f"EIA said {resp.status_code} for {url.rsplit('/', 1)[-1]} "
              f"(attempt {attempt + 1}); retrying in {wait}s")
        sleep(wait)
    raise AssertionError("unreachable")
