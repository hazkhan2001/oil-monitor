"""
scoreboard.py: does the radar agree with outside numbers?

Once a week per chokepoint, compare the direction of change. Radar counts ships
present at pass time and PortWatch counts transits per day, so levels are not
comparable; only "up or down on the week before" is. The Reference tab holds
outside calls typed in by hand (week_of, location, direction up/down, source).
"""

from __future__ import annotations

import pandas as pd

import config

REFERENCE_COLUMNS = ["week_of", "location", "direction", "source", "note"]


def _week(dates: pd.Series) -> pd.Series:
    d = pd.to_datetime(dates, errors="coerce")
    return (d - pd.to_timedelta(d.dt.dayofweek, unit="D")).dt.strftime("%Y-%m-%d")


def _direction(now, before) -> str:
    if pd.isna(now) or pd.isna(before):
        return ""
    return "up" if now > before else "down" if now < before else "flat"


def build(sar: pd.DataFrame, portwatch: pd.DataFrame, reference: pd.DataFrame) -> pd.DataFrame:
    out = []
    if sar.empty or "detector" not in sar:
        return pd.DataFrame()
    sar = sar[pd.to_numeric(sar["detector"], errors="coerce") == config.DETECTOR_VERSION]
    for aoi in config.AOIS:
        s = sar[sar["aoi"] == aoi.key]
        if aoi.kind == "tankfarm" or s.empty:
            continue
        radar = pd.to_numeric(s["n_vessels"], errors="coerce").groupby(_week(s["scene_time"])).agg(["mean", "count"])
        transit = pd.Series(dtype=float)
        if aoi.portwatch and not portwatch.empty:
            p = portwatch[portwatch["portname"] == aoi.portwatch]
            g = pd.to_numeric(p["n_total"], errors="coerce").groupby(_week(p["date"]))
            transit = g.mean()[g.count() == 7]          # whole weeks only
        for week, row in radar.iterrows():
            prev = (pd.Timestamp(week) - pd.Timedelta(days=7)).strftime("%Y-%m-%d")
            radar_dir = _direction(row["mean"], radar["mean"].get(prev))
            pw_dir = _direction(transit.get(week), transit.get(prev))
            calls = reference
            if not reference.empty:
                calls = reference[(_week(reference["week_of"]) == week)
                                  & (reference["location"].str.strip().str.lower().isin([aoi.key, aoi.name.lower()]))]
            call = "" if calls.empty else str(calls.iloc[-1]["direction"]).strip().lower()
            out.append({
                "week_of": week, "location": aoi.name, "radar_passes": int(row["count"]),
                "radar_avg_vessels": round(float(row["mean"]), 1), "radar_dir": radar_dir,
                "portwatch_dir": pw_dir, "agrees_portwatch": _agree(radar_dir, pw_dir),
                "outside_call": call, "outside_source": "" if calls.empty else calls.iloc[-1]["source"],
                "agrees_outside": _agree(radar_dir, call),
            })
    return pd.DataFrame(out)


def _agree(a: str, b: str) -> str:
    return "" if not a or not b else "yes" if a == b else "no"
