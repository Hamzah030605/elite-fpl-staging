#!/usr/bin/env python3
"""Stage 7, Experiment Y (descriptive part): when does availability information first appear relative to a deadline?

    .venv/bin/python scripts/v7/y_arrival.py 2026-12-01T18:30:00Z 13        # deadline (UTC) and event number

From the hourly news ledger (collection times) and FPL's own ``news_added`` (publication time). A player is *flagged* at a snapshot if status != 'a', or the chance of
playing is below 100, or there is news text. For each player flagged at the last snapshot before the deadline: the first snapshot at which the flag appeared (collection
time) and the hours before the deadline, binned 48/24/12/6/2/0.5 h; the same for the manager's squad and for the 50 most-owned players. Also: the lag between publication
(news_added) and collection, and the number of status/chance changes of already-flagged players per window. Windows longer than the archive are reported as not observable.
"""
from __future__ import annotations

import glob
import json
import os
import sys

import pandas as pd

LEDGER = os.path.expanduser(os.environ.get("ELITEFPL_LEDGER_DIR", "~/elite-fpl-ledger"))
EDGES = [0.5, 2, 6, 12, 24, 48]  # hours before the deadline


def load() -> pd.DataFrame:
    fs = sorted(glob.glob(f"{LEDGER}/news/*.parquet"))
    d = pd.concat([pd.read_parquet(f).assign(snap=pd.Timestamp(os.path.basename(f)[:-8], tz="UTC") if False else pd.to_datetime(os.path.basename(f)[:-8], format="%Y%m%dT%H%M%SZ", utc=True)) for f in fs])
    d["flag"] = (d["status"] != "a") | (d["chance_of_playing_next_round"].fillna(100) < 100) | (d["news"].fillna("") != "")
    d["lvl"] = d["chance_of_playing_next_round"].fillna(100)
    return d


def bin_label(h: float) -> str:
    lo = 0.0
    for e in EDGES:
        if h <= e:
            return f"{lo:g}-{e:g}h"
        lo = e
    return f">{EDGES[-1]}h"


def main() -> int:
    deadline = pd.Timestamp(sys.argv[1]).tz_convert("UTC") if pd.Timestamp(sys.argv[1]).tzinfo else pd.Timestamp(sys.argv[1], tz="UTC")
    event = sys.argv[2] if len(sys.argv) > 2 else "?"
    d = load()
    pre = d[d["snap"] <= deadline]
    first_snap, last_snap = pre["snap"].min(), pre["snap"].max()
    res: dict = {"event": event, "deadline": str(deadline), "first_snapshot": str(first_snap), "last_snapshot_before_deadline": str(last_snap),
                 "hours_observable_before_deadline": float((deadline - first_snap).total_seconds() / 3600), "snapshots": int(pre["snap"].nunique())}
    last = pre[pre["snap"] == last_snap].set_index("id")
    flagged = last.index[last["flag"]]
    res["flagged_at_last_snapshot"] = int(len(flagged))
    sq = sorted(glob.glob(f"{LEDGER}/squad/*.json"))
    squad: list[int] = []
    for f in sq:
        if pd.to_datetime(os.path.basename(f)[:-5], format="%Y%m%dT%H%M%SZ", utc=True) <= deadline:
            squad = [p["element"] for p in json.load(open(f))["picks"]]
    top = last.sort_values("selected_by_percent", key=lambda s: s.astype(float), ascending=False).index[:50]
    subsets = {"all_flagged": set(flagged), "squad_flagged": set(flagged) & set(squad), "top50_owned_flagged": set(flagged) & set(top)}
    # first snapshot of the current uninterrupted flag spell (collection time)
    fl = pre.pivot_table(index="snap", columns="id", values="flag", aggfunc="first")
    first_time = {}
    for pid in flagged:
        s = fl[pid].astype(bool)
        i = len(s) - 1
        while i >= 0 and s.iloc[i]:
            i -= 1
        first_time[pid] = s.index[i + 1] if i + 1 < len(s) else s.index[-1]
    hrs = {pid: (deadline - t).total_seconds() / 3600 for pid, t in first_time.items()}
    res["first_flag_hours_before_deadline"] = {}
    for name, ids in subsets.items():
        vals = [hrs[p] for p in ids]
        bins = pd.Series([bin_label(h) for h in vals]).value_counts().to_dict() if vals else {}
        res["first_flag_hours_before_deadline"][name] = {"n": len(vals), "bins": bins, "flag_already_present_at_archive_start": int(sum(first_time[p] == first_snap for p in ids))}
    # publication versus collection
    na = pd.to_datetime(last.loc[flagged, "news_added"], utc=True, errors="coerce")
    cap = pd.Series({p: first_time[p] for p in flagged})
    lag = (cap - na).dt.total_seconds() / 3600
    lag = lag.dropna()
    res["publication_vs_collection_hours"] = {"n": int(len(lag)), "median": float(lag.median()) if len(lag) else None, "p90": float(lag.quantile(0.9)) if len(lag) else None,
                                              "share_published_before_first_capture": float((lag > 0).mean()) if len(lag) else None,
                                              "note": "news_added is FPL's own timestamp of the news item; a positive lag means the item existed before our first capture of the flag (collection lag or an old flag first seen at archive start)"}
    # changes of the chance-of-playing level among already-flagged players, per window before the deadline
    ch = []
    p2 = pre.sort_values(["id", "snap"])
    p2["prev_lvl"] = p2.groupby("id")["lvl"].shift()
    p2["prev_flag"] = p2.groupby("id")["flag"].shift()
    ev = p2[(p2["prev_flag"] == True) & (p2["lvl"] != p2["prev_lvl"])]  # noqa: E712
    for _, r in ev.iterrows():
        ch.append(bin_label((deadline - r["snap"]).total_seconds() / 3600))
    res["level_changes_of_flagged_players_by_window"] = pd.Series(ch).value_counts().to_dict() if ch else {}
    res["not_observable"] = [f"{e}h" for e in EDGES if e > res["hours_observable_before_deadline"]]
    out = f"docs/v7/stage7/y_arrival_gw{event}.json"
    os.makedirs("docs/v7/stage7", exist_ok=True)
    open(out, "w").write(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
