#!/usr/bin/env python3
"""Stage 7: monitoring of the external information archive (missing captures, stale content, failed ingestion). Read-only.

``evaluate(root)`` returns a health dict and is also called at the end of every capture (health.json). Run by hand:
    .venv/bin/python scripts/v7/archive_monitor.py [ledger/external dir]     (exit code 1 if there are warnings)
A capture agent that has stopped entirely cannot report itself: the age of the last successful capture is therefore computed here, from the clock, whenever this
runs (it runs at the end of each capture, and by hand or from the dashboard's data-quality view).
"""
from __future__ import annotations

import csv
import datetime as dt
import os
import sys
from pathlib import Path

EXPECTED_MIN = 30  # capture interval (minutes)
GRACE_MIN = 15
STALE_CONTENT_H = 24
ODDS_FILE_STALE_H = 72


def _t(s: str) -> dt.datetime:
    return dt.datetime.strptime(s, "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.UTC)


def _rows(p: Path) -> list[dict]:
    return list(csv.DictReader(open(p))) if p.exists() else []


def evaluate(root: Path | str, now: dt.datetime | None = None) -> dict:
    root = Path(root)
    now = now or dt.datetime.now(dt.UTC)
    checks = _rows(root / "checks.csv")
    out: dict = {"evaluated_at": now.strftime("%Y%m%dT%H%M%SZ"), "warnings": [], "last_ok": {}, "consecutive_failures": {}}
    limit = dt.timedelta(minutes=EXPECTED_MIN + GRACE_MIN)
    for kind in ("fpl_ep", "odds"):
        rows = [r for r in checks if r["kind"] == kind]
        oks = [r for r in rows if r["status"] == "ok"]
        out["last_ok"][kind] = oks[-1]["stamp"] if oks else None
        if not oks:
            out["warnings"].append(f"{kind}: no successful capture recorded")
            continue
        age = now - _t(oks[-1]["stamp"])
        if age > limit:
            out["warnings"].append(f"{kind}: MISSING capture, last success {int(age.total_seconds() // 60)} min ago (expected every {EXPECTED_MIN})")
        n = 0
        for r in reversed(rows):
            if r["status"] == "ok":
                break
            n += 1
        out["consecutive_failures"][kind] = n
        if n:
            out["warnings"].append(f"{kind}: {n} consecutive failed fetches")
        recent = [r for r in oks if now - _t(r["stamp"]) <= dt.timedelta(hours=STALE_CONTENT_H)]
        if kind == "fpl_ep" and len(recent) >= 20 and all(r["changed"] == "0" for r in recent[1:]):
            out["warnings"].append(f"fpl_ep: content unchanged for {STALE_CONTENT_H} h (stale feed?)")
        gaps = []
        two_days = [r for r in oks if now - _t(r["stamp"]) <= dt.timedelta(hours=48)]
        for a, b in zip(two_days, two_days[1:], strict=False):
            d = _t(b["stamp"]) - _t(a["stamp"])
            if d > limit:
                gaps.append({"from": a["stamp"], "to": b["stamp"], "minutes": int(d.total_seconds() // 60)})
        out.setdefault("gaps_last_48h", {})[kind] = gaps
    odds_files = sorted((root / "odds_fixtures").glob("*.csv")) if (root / "odds_fixtures").exists() else []
    if odds_files:
        age = now - _t(odds_files[-1].stem)
        if age > dt.timedelta(hours=ODDS_FILE_STALE_H):
            out["warnings"].append(f"odds_fixtures: newest stored file is {int(age.total_seconds() // 3600)} h old (the source may have stopped updating)")
    out["ok"] = not out["warnings"]
    return out


if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(os.environ.get("ELITEFPL_LEDGER_DIR", Path.home() / "elite-fpl-ledger")) / "external"
    res = evaluate(root)
    for w in res["warnings"]:
        print("WARNING", w)
    print("ok" if res["ok"] else "NOT OK", res["last_ok"])
    sys.exit(0 if res["ok"] else 1)
