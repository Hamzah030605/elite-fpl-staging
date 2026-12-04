#!/usr/bin/env python3
"""Stage 6, Experiments M and N: timestamped capture of external forecasts (read-only, isolated, never raises).

Every run writes, under ``$ELITEFPL_LEDGER_DIR/external`` (default ~/elite-fpl-ledger/external):
  * ``fpl_ep/<UTC stamp>.parquet``  FPL's own per-player expected points (``ep_this``, ``ep_next``) and availability fields from the public
    bootstrap-static endpoint (the same public resource the site uses; one GET per run);
  * ``odds_fixtures/<UTC stamp>.csv``  the raw football-data.co.uk upcoming-fixtures file (bookmaker pre-match odds), stored only when its
    content hash changed since the last capture;
  * ``index.csv``  one row per capture with SHA-256 and byte counts.
It uses no credentials, shares no lock with the ledger jobs, and exits 0 on every failure (the failure is logged to ``capture.log``).
Archived files are immutable: a file is never rewritten.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import sys
from pathlib import Path

import requests

ROOT = Path(os.environ.get("ELITEFPL_LEDGER_DIR", Path.home() / "elite-fpl-ledger")) / "external"
UA = {"User-Agent": "elite-fpl-readonly-research"}
FPL = "https://fantasy.premierleague.com/api/bootstrap-static/"
ODDS = "https://www.football-data.co.uk/fixtures.csv"
KEEP = ["id", "web_name", "team", "element_type", "status", "chance_of_playing_this_round", "chance_of_playing_next_round", "ep_this", "ep_next",
        "now_cost", "selected_by_percent", "form", "minutes", "news", "news_added"]


def get(url: str, timeout: int = 30) -> tuple[bytes, dict]:
    r = requests.get(url, headers=UA, timeout=timeout)  # certifi bundle, as the rest of the project
    r.raise_for_status()
    # Last-Modified is the source's own publication time of the file (where the server sends it); Date is the server clock at the request
    return r.content, {k: r.headers.get(k, "") for k in ("Last-Modified", "Date", "ETag")}


def log(msg: str) -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    with open(ROOT / "capture.log", "a") as f:
        f.write(dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ ") + msg + "\n")


def check(stamp: str, kind: str, status: str, sha: str = "", changed: bool | None = None, hdr: dict | None = None) -> None:
    """One row per fetch attempt (ok or failed), so that a missing capture and a failed capture are both visible."""
    p = ROOT / "checks.csv"
    new = not p.exists()
    h = hdr or {}
    with open(p, "a") as f:
        if new:
            f.write("stamp,kind,status,sha256,changed,last_modified,server_date\n")
        f.write(",".join(str(x).replace(",", ";") for x in (stamp, kind, status, sha, "" if changed is None else int(changed), h.get("Last-Modified", ""), h.get("Date", ""))) + "\n")


def index(row: dict) -> None:
    p = ROOT / "index.csv"
    new = not p.exists()
    with open(p, "a") as f:
        if new:
            f.write("stamp,kind,sha256,bytes,detail\n")
        f.write(",".join(str(row[k]) for k in ("stamp", "kind", "sha256", "bytes", "detail")) + "\n")


def main() -> int:
    stamp = dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ")
    try:
        import pandas as pd
        raw, hdr = get(FPL)
        d = json.loads(raw)
        df = pd.DataFrame(d["elements"])[KEEP]
        ev = [e for e in d["events"] if e.get("is_next")]
        df["captured_at"] = stamp
        df["next_event"] = ev[0]["id"] if ev else None
        df["next_deadline"] = ev[0]["deadline_time"] if ev else None
        out = ROOT / "fpl_ep"
        out.mkdir(parents=True, exist_ok=True)
        path = out / f"{stamp}.parquet"
        tmp = path.with_suffix(".tmp")
        df.to_parquet(tmp, index=False)
        tmp.replace(path)
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        epsha = hashlib.sha256(df[["id", "ep_this", "ep_next", "status", "chance_of_playing_next_round", "news"]].astype(str).to_csv(index=False).encode()).hexdigest()
        prev = sorted(out.glob("*.parquet"))[:-1]
        changed = True
        if prev:
            pdf = pd.read_parquet(prev[-1])
            changed = hashlib.sha256(pdf[["id", "ep_this", "ep_next", "status", "chance_of_playing_next_round", "news"]].astype(str).to_csv(index=False).encode()).hexdigest() != epsha
        index({"stamp": stamp, "kind": "fpl_ep", "sha256": sha, "bytes": path.stat().st_size,
               "detail": f"n={len(df)};next_event={df['next_event'].iloc[0]};last_modified={hdr['Last-Modified']};server_date={hdr['Date']};content_changed={int(changed)}"})
        check(stamp, "fpl_ep", "ok", epsha, changed, hdr)
    except Exception as e:  # noqa: BLE001
        log(f"fpl_ep FAILED: {type(e).__name__}: {e}")
        check(stamp, "fpl_ep", "failed")
    try:
        raw, hdr = get(ODDS)
        h = hashlib.sha256(raw).hexdigest()
        out = ROOT / "odds_fixtures"
        out.mkdir(parents=True, exist_ok=True)
        last = sorted(out.glob("*.csv"))
        if not last or hashlib.sha256(last[-1].read_bytes()).hexdigest() != h:
            path = out / f"{stamp}.csv"
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(raw)
            tmp.replace(path)
            nrows = raw.count(b"\n")
            index({"stamp": stamp, "kind": "odds_fixtures", "sha256": h, "bytes": len(raw), "detail": f"rows={nrows};last_modified={hdr['Last-Modified']};server_date={hdr['Date']}"})
        check(stamp, "odds", "ok", h, not last or hashlib.sha256(last[-1].read_bytes()).hexdigest() != h, hdr)
    except Exception as e:  # noqa: BLE001
        log(f"odds FAILED: {type(e).__name__}: {e}")
        check(stamp, "odds", "failed")
    try:  # health summary for the monitor; never fatal
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "v7"))
        import archive_monitor

        (ROOT / "health.json").write_text(json.dumps(archive_monitor.evaluate(ROOT), indent=1))
    except Exception as e:  # noqa: BLE001
        log(f"health FAILED: {type(e).__name__}: {e}")
    return 0


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        try:
            log(f"fatal: {type(e).__name__}: {e}")
        except Exception:  # noqa: BLE001, S110
            pass
    sys.exit(0)
