#!/usr/bin/env python3
"""Stage 7 (M2, U2, Y2): acquire timestamped historical FPL bootstrap snapshots from the public ``randdalf/fplcache`` repository (Unlicense; four snapshots a day from 2021).

Why: the archive's own historical ``xP`` is post-hoc (Stage 6), but each cached bootstrap file is a third-party scheduled capture of FPL's own ``ep_next``, availability flags and
news with the capture time in its path (cache/{year}/{month}/{day}/{HHMM}.json.xz, taken as UTC and checked against the newest ``news_added`` in the file). For every gameweek of a
season the latest snapshot at least 48, 24, 12, 6, 2 and 0.5 hours before the deadline (and the last one before it) is kept, reduced to the columns listed below.
Politeness: one request at a time with a pause, resumable (existing files skipped), a single blobless depth-1 clone only to list file names. The files are untrusted data: parsed as JSON only.

    .venv/bin/python scripts/v7/fplcache_fetch.py [--seasons 2023-24,2024-25,2025-26] [--limit N] [--pause 0.3]
Output: data/raw/fplcache/<season>/GW<k>_<offset>h.parquet and data/raw/fplcache/index.csv  (data/raw is not tracked by git)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import lzma
import subprocess
import time

import pandas as pd
import requests

from elitefpl import config

REPO = "https://github.com/randdalf/fplcache.git"
RAW = "https://raw.githubusercontent.com/randdalf/fplcache/main/"
ROOT = config.RAW_DIR / "fplcache"
UA = {"User-Agent": "elite-fpl-readonly-research"}
OFFSETS = [48, 24, 12, 6, 2, 0.5, 0]
KEEP = ["id", "web_name", "element_type", "team", "status", "chance_of_playing_this_round", "chance_of_playing_next_round", "news", "news_added", "ep_this", "ep_next", "now_cost",
        "selected_by_percent", "transfers_in_event", "transfers_out_event", "form", "minutes", "total_points", "event_points"]


def listing() -> list[tuple[dt.datetime, str]]:
    git = ROOT / "list.git"
    if not git.exists():
        ROOT.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "--bare", "--depth", "1", "--filter=blob:none", REPO, str(git)], check=True, capture_output=True)
    out = subprocess.run(["git", f"--git-dir={git}", "ls-tree", "-r", "--name-only", "HEAD", "cache"], check=True, capture_output=True, text=True).stdout.split()
    res = []
    for p in out:
        parts = p.split("/")
        if len(parts) == 5 and parts[4].endswith(".json.xz"):
            y, m, d, hm = int(parts[1]), int(parts[2]), int(parts[3]), parts[4][:4]
            res.append((dt.datetime(y, m, d, int(hm[:2]), int(hm[2:]), tzinfo=dt.UTC), p))
    return sorted(res)


def fetch(path: str) -> dict:
    r = requests.get(RAW + path, headers=UA, timeout=60)
    r.raise_for_status()
    return json.loads(lzma.decompress(r.content))


def season_window(season: str) -> tuple[dt.datetime, dt.datetime]:
    a = int(season[:4])
    return dt.datetime(a, 7, 15, tzinfo=dt.UTC), dt.datetime(a + 1, 7, 15, tzinfo=dt.UTC)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seasons", default="2023-24,2024-25,2025-26")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--pause", type=float, default=0.3)
    a = ap.parse_args()
    files = listing()
    print(len(files), "snapshots listed;", files[0][0], "to", files[-1][0], flush=True)
    idx_path = ROOT / "index.csv"
    rows = [] if not idx_path.exists() else pd.read_csv(idx_path).to_dict("records")
    done = {(r["season"], r["event"], r["offset_h"]) for r in rows}
    n_fetched = 0
    for season in a.seasons.split(","):
        lo, hi = season_window(season)
        sfiles = [(t, p) for t, p in files if lo <= t < hi]
        if not sfiles:
            continue
        mid = min(sfiles, key=lambda z: abs((z[0] - dt.datetime(int(season[:4]) + 1, 2, 15, tzinfo=dt.UTC)).total_seconds()))
        events = {e["id"]: pd.Timestamp(e["deadline_time"]).to_pydatetime() for e in fetch(mid[1])["events"]}
        (ROOT / season).mkdir(parents=True, exist_ok=True)
        for k, deadline in sorted(events.items()):
            for off in OFFSETS:
                if (season, k, off) in done:
                    continue
                cand = [(t, p) for t, p in sfiles if t <= deadline - dt.timedelta(hours=off)]
                if not cand:
                    continue
                t, p = cand[-1]
                if (t, p) and any(r["season"] == season and r["event"] == k and r["snapshot_path"] == p for r in rows):  # same file already stored for another offset
                    src = next(r for r in rows if r["season"] == season and r["event"] == k and r["snapshot_path"] == p)
                    rows.append({**src, "offset_h": off})
                    continue
                if a.limit and n_fetched >= a.limit:
                    break
                try:
                    b = fetch(p)
                except Exception as err:  # noqa: BLE001 - logged, resumable
                    print("FAILED", p, type(err).__name__, err, flush=True)
                    continue
                df = pd.DataFrame(b["elements"])[KEEP]
                df["snapshot_time"] = t.isoformat()
                df["deadline_time"] = deadline.isoformat()
                df["hours_before_deadline"] = (deadline - t).total_seconds() / 3600
                f = ROOT / season / f"GW{k}_{off:g}h.parquet"
                df.to_parquet(f, index=False)
                na = pd.to_datetime(df["news_added"], utc=True, errors="coerce").max()
                rows.append({"season": season, "event": k, "offset_h": off, "snapshot_path": p, "snapshot_time": t.isoformat(), "deadline": deadline.isoformat(),
                             "hours_before_deadline": round((deadline - t).total_seconds() / 3600, 2), "max_news_added_minus_snapshot_h": None if pd.isna(na) else round((na - t).total_seconds() / 3600, 2), "file": str(f.relative_to(ROOT))})
                n_fetched += 1
                time.sleep(a.pause)
            pd.DataFrame(rows).to_csv(idx_path, index=False)
    pd.DataFrame(rows).to_csv(idx_path, index=False)
    print("fetched", n_fetched, "files; index rows", len(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
