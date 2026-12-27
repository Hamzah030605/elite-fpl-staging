#!/usr/bin/env python3
"""Press "Run Full Gameweek Analysis" on the real dashboard page against LIVE FPL data and check what it publishes. Scratch ledger and engine home only; read-only towards FPL.

    PYTHONPATH=src .venv/bin/python scripts/v10/live_button_run.py --home <scratch dir> [--presses 2]

The first press starts from an empty cache (cold), later presses reuse it (warm). Evidence goes to <home>/live.json.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGE = str(ROOT / "src/elitefpl/app/dashboard.py")
BUTTON = "Run Full Gameweek Analysis"


def read(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def page():
    from streamlit.testing.v1 import AppTest

    return AppTest.from_file(PAGE, default_timeout=120).run()


def button(at):
    return next(b for b in at.button if BUTTON in b.label)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", type=Path, required=True)
    ap.add_argument("--presses", type=int, default=2)
    ap.add_argument("--keep", action="store_true", help="press again on top of an earlier invocation's runs and cache instead of starting empty")
    a = ap.parse_args()
    home = a.home.resolve()
    if home == (Path.home() / "elite-fpl-ledger").resolve():
        raise SystemExit("refusing to use the live ledger")
    if not a.keep:
        shutil.rmtree(home, ignore_errors=True)
    home.mkdir(parents=True, exist_ok=True)
    os.environ.update(ELITEFPL_LEDGER_DIR=str(home / "ledger"), ELITEFPL_ENGINE_HOME=str(home / "engine"), PYTHONWARNINGS="ignore", PYTHONPATH=str(ROOT / "src"))
    status, latest = home / "ledger/engine/status.json", home / "ledger/engine/LATEST"
    results = read(home / "live.json").get("presses", []) if a.keep else []
    first = len(results) + 1
    for press in range(first, first + a.presses):
        at = page()
        wall, mono = time.time(), time.monotonic()
        before = read(status).get("run_id")
        button(at).click().run()
        seen_disabled = False
        while time.monotonic() - mono < 900:
            s = read(status)
            if s.get("run_id") != before and s.get("state") == "running" and not seen_disabled:
                seen_disabled = bool(button(page()).disabled)
            if s.get("run_id") != before and s.get("state") in ("done", "failed", "cancelled"):
                break
            time.sleep(1)
        s = read(status)
        row = {"press": press, "kind": "cold" if press == 1 else "warm", "state": s.get("state"), "message": s.get("message"), "click_to_published_s": round(time.time() - wall, 1),
               "slept_s": max(0.0, round((time.time() - wall) - (time.monotonic() - mono), 1)), "button_disabled_while_running": seen_disabled}
        if s.get("state") == "done":
            run = Path(latest.read_text().strip())
            rec = read(run / "recommendation.json")
            after = page()
            pubs = home / "ledger/engine/prospective" / f"GW{rec['event']}" / "publications.jsonl"
            row.update(
                run_dir=str(run), event=rec["event"], deadline=rec["deadline"], status=rec["status"], action=rec["mechanical_label"], confidence=rec["confidence"], close_call=rec["close_call"],
                captain=next(p["name"] for p in rec["team"]["xi"] if p["id"] == rec["team"]["captain"]), legal=rec["legality"]["ok"],
                data_age_at_publish_s=round((datetime.fromisoformat(rec["generated_at"].replace("Z", "+00:00")) - datetime.fromisoformat(rec["data_fetched_at"].replace("Z", "+00:00"))).total_seconds()),
                timings=rec["timings"], solver=rec["solver"], warnings=rec["warnings"], news_headlines=len((rec.get("news") or {}).get("headlines", [])), news_feeds_read=(rec.get("news") or {}).get("feeds_read"), news_feeds_failed=(rec.get("news") or {}).get("feeds_failed"),
                challenger_agrees=(rec.get("challenger") or {}).get("agrees"), publication_recorded=pubs.exists() and rec["run_id"] in pubs.read_text(),
                banners=[x.value[:140] for x in [*after.success, *after.warning, *after.error, *after.info]], tabs=[t.label for t in after.tabs], expanders=[e.label for e in after.expander], page_exceptions=[str(e.value)[:300] for e in after.exception])
        results.append(row)
        (home / "live.json").write_text(json.dumps({"ran_at": datetime.now(UTC).isoformat(), "presses": results}, indent=1, default=str))
        print(json.dumps({k: row.get(k) for k in ("press", "kind", "state", "click_to_published_s", "slept_s", "status", "action", "captain", "confidence", "legal", "publication_recorded",
                                                    "button_disabled_while_running", "banners", "page_exceptions", "message")}, default=str), flush=True)
    return 0 if all(r["state"] == "done" for r in results[first - 1:]) else 1


if __name__ == "__main__":
    sys.exit(main())
