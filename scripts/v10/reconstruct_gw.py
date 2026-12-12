#!/usr/bin/env python3
"""Rebuild the information as it stood before an earlier gameweek's deadline (2026-27), as a frozen cache the engine can replay.

Sources (all public, read-only): the last fplcache API snapshot before the deadline (prices, status, news at the time), today's player histories cut to rounds before that gameweek, today's
fixtures with later results removed, and the manager's public transfers, picks and chip history cut at that deadline. Approximations (stated in _reconstruction.json): player histories are
final (bonus included) rather than as first published, and the models were trained on data later than the replayed week, so these replays validate ENGINE BEHAVIOUR, not forecast accuracy.

    PYTHONPATH=src .venv/bin/python scripts/v10/reconstruct_gw.py --gw 6 9 12 14 --source <latest freeze dir> --out <dir>
"""
from __future__ import annotations

import argparse
import json
import lzma
import time
from datetime import datetime, timedelta
from pathlib import Path

import requests

from elitefpl import config

RAW = "https://raw.githubusercontent.com/randdalf/fplcache/main/"
UA = {"User-Agent": "elite-fpl-readonly-research"}


def get(url: str) -> bytes:
    r = requests.get(url, headers=UA, timeout=60)
    r.raise_for_status()
    return r.content


def listing(git_dir: Path) -> list[tuple[datetime, str]]:
    import subprocess

    out = subprocess.run(["git", f"--git-dir={git_dir}", "ls-tree", "-r", "--name-only", "FETCH_HEAD", "cache"], check=True, capture_output=True, text=True).stdout.split()  # noqa: S603, S607
    res = []
    for p in out:
        parts = p.split("/")
        if len(parts) == 5 and parts[4].endswith(".json.xz"):
            y, m, d, hm = int(parts[1]), int(parts[2]), int(parts[3]), parts[4][:4]
            res.append((datetime.fromisoformat(f"{y:04d}-{m:02d}-{d:02d}T{hm[:2]}:{hm[2:]}:00+00:00"), p))
    return sorted(res)


def write(out: Path, name: str, data, url: str = "") -> None:
    (out / f"{name}.json").write_text(json.dumps({"url": url, "fetched_at": time.time(), "data": data}))


def api(path: str) -> object:
    return json.loads(get(f"{config.FPL_BASE_URL}/{path}/"))


def reconstruct(k: int, source: Path, out_root: Path, snaps: list, entry: dict) -> Path:
    boot_now = json.loads((source / "bootstrap-static.json").read_text())["data"]
    deadline = datetime.fromisoformat(next(e for e in boot_now["events"] if e["id"] == k)["deadline_time"].replace("Z", "+00:00"))
    before = [(t, p) for t, p in snaps if t <= deadline - timedelta(hours=1)]
    t, path = before[-1]
    boot = json.loads(lzma.decompress(get(RAW + path)))
    flagged = next((e["id"] for e in boot["events"] if e.get("is_next")), None)
    if flagged != k:
        raise RuntimeError(f"GW{k}: the snapshot at {t} marks GW{flagged} as next")
    out = out_root / f"GW{k}"
    out.mkdir(parents=True, exist_ok=True)
    write(out, "bootstrap-static", boot)
    fixtures = json.loads((source / "fixtures.json").read_text())["data"]
    for f in fixtures:
        if f.get("event") is not None and f["event"] >= k:
            f.update(finished=False, finished_provisional=False, started=False, team_h_score=None, team_a_score=None, stats=[], minutes=0)
    write(out, "fixtures", fixtures)
    for e in boot["elements"]:
        i = e["id"]
        p = source / f"element-summary_{i}.json"
        d = json.loads(p.read_text())["data"] if p.exists() else {"history": [], "fixtures": [], "history_past": []}
        d["history"] = [h for h in d.get("history", []) if h["round"] < k]
        d["fixtures"] = [x for x in d.get("fixtures", []) if x.get("event") is None or x["event"] >= k]
        write(out, f"element-summary_{i}", d)
    eid = config.MANAGER_ID
    history = json.loads(json.dumps(entry["history"]))
    history["current"] = [c for c in history["current"] if c["event"] < k]
    history["chips"] = [c for c in history["chips"] if c["event"] < k]
    transfers = [x for x in entry["transfers"] if x["event"] < k]
    summary = json.loads(json.dumps(entry["entry"]))
    summary["current_event"] = k - 1
    write(out, f"entry_{eid}", summary)
    write(out, f"entry_{eid}_history", history)
    write(out, f"entry_{eid}_transfers", transfers)
    fh = {c["event"] for c in history["chips"] if c["name"] == "freehit"}
    for g in range(1, k):
        if g == 1 or g >= k - 3 or g in fh or (g + 1) in fh:
            write(out, f"entry_{eid}_event_{g}_picks", entry["picks"][str(g)])
    (out / "_reconstruction.json").write_text(json.dumps({"gameweek": k, "snapshot": path, "snapshot_time": t.isoformat(), "deadline": deadline.isoformat(),
                                                        "approximations": ["player histories are final rather than as first published", "models trained on later data: behaviour tests only"]}))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gw", type=int, nargs="+", required=True)
    ap.add_argument("--source", type=Path, required=True, help="latest frozen cache (all player histories)")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--git", type=Path, default=Path(config.RAW_DIR) / "fplcache" / "list.git")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    cache = a.out / "_entry.json"
    if cache.exists():
        entry = json.loads(cache.read_text())
    else:
        eid = config.MANAGER_ID
        hist = api(f"entry/{eid}/history")
        entry = {"entry": api(f"entry/{eid}"), "history": hist, "transfers": api(f"entry/{eid}/transfers"),
                 "picks": {str(c["event"]): api(f"entry/{eid}/event/{c['event']}/picks") for c in hist["current"]}}
        cache.write_text(json.dumps(entry))
    snaps = listing(a.git)
    for k in a.gw:
        print(reconstruct(k, a.source, a.out, snaps, entry), flush=True)


if __name__ == "__main__":
    main()
