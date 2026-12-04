#!/usr/bin/env python3
"""Stage 8, historical snapshot audit, listing level (no model fitting). Uses the file-name listing of the third-party snapshot repository (collection time from the path) and one
snapshot per season to read that season's 38 deadlines (the deadlines are FPL's, taken from the event list inside the snapshot).

Reports per season: number of snapshots, per-day cadence, gaps over 6.5 and 12 hours, duplicate paths, monotonicity, and for every gameweek the hours between the last snapshot
before the deadline and the deadline (resolution actually available). The cadence is the resolution limit; nothing finer is inferred.
Output docs/v8/stage8/audit_listing.json
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location("fc", Path(__file__).resolve().parents[1] / "v7" / "fplcache_fetch.py")
FC = importlib.util.module_from_spec(spec)
spec.loader.exec_module(FC)
SEASONS = ["2021-22", "2022-23", "2023-24", "2024-25", "2025-26", "2026-27"]


def main() -> int:
    files = FC.listing()
    t = pd.Series([f[0] for f in files])
    res: dict = {"snapshots_total": len(files), "first": str(t.min()), "last": str(t.max()), "duplicate_paths": int(pd.Series([f[1] for f in files]).duplicated().sum()),
                 "monotone_by_path": bool(t.is_monotonic_increasing), "seasons": {}}
    for season in SEASONS:
        lo, hi = FC.season_window(season)
        sf = [(a, p) for a, p in files if lo <= a < hi]
        if not sf:
            res["seasons"][season] = {"snapshots": 0}
            continue
        ts = pd.Series([a for a, _ in sf])
        gaps = ts.diff().dt.total_seconds().div(3600).dropna()
        per_day = ts.dt.floor("D").value_counts()
        out = {"snapshots": len(sf), "first": str(ts.min()), "last": str(ts.max()), "median_gap_h": float(gaps.median()), "gaps_over_6_5h": int((gaps > 6.5).sum()), "gaps_over_12h": int((gaps > 12).sum()),
               "max_gap_h": float(gaps.max()), "days_with_4": int((per_day == 4).sum()), "days_with_fewer_than_4": int((per_day < 4).sum()), "days_with_more_than_4": int((per_day > 4).sum()), "days": int(len(per_day))}
        mid = min(sf, key=lambda z: abs((z[0] - dt.datetime(int(season[:4]) + 1, 2, 15, tzinfo=dt.UTC)).total_seconds()))
        events = FC.fetch(mid[1])["events"]
        dl = {e["id"]: pd.Timestamp(e["deadline_time"]).to_pydatetime() for e in events}
        lag = []
        for _k, d in sorted(dl.items()):
            if d > ts.max():  # deadlines not yet reached cannot be aligned
                continue
            prev = [a for a, _ in sf if a <= d]
            if prev:
                lag.append((d - max(prev)).total_seconds() / 3600)
        lag = np.array(lag)
        out["deadline_alignment"] = {"gameweeks": int(len(dl)), "deadlines_passed": int(sum(d <= ts.max() for d in dl.values())), "with_a_snapshot_before": int(len(lag)), "hours_last_snapshot_before_deadline": {"median": float(np.median(lag)), "p95": float(np.quantile(lag, 0.95)), "max": float(lag.max())},
                                     "share_within_7h": float((lag <= 7).mean())}
        out["deadlines_taken_from_snapshot"] = mid[1]
        res["seasons"][season] = out
        print(season, {k: v for k, v in out.items() if k not in ("deadlines_taken_from_snapshot",)}, flush=True)
    Path("docs/v8/stage8").mkdir(parents=True, exist_ok=True)
    Path("docs/v8/stage8/audit_listing.json").write_text(json.dumps(res, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
