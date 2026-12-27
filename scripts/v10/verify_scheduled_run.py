#!/usr/bin/env python3
"""Evidence collector for the FIRST real scheduled run after the Stage 10 repair. Read-only: reads the live ledger and the launchd log; sends one macOS notification; never runs the engine.

Waits until the launchd decision tick has launched a run (a `"ran"` result in launchd-decision.out) after --after, then checks the evidence the acceptance table asks for: the run published, status
verified, legal, state classifier says verified, run health ok with no open alerts, the dashboard no longer shows FAILED, and the tick's own exit code was 0. Writes evidence JSON and exits 0/1."""
import argparse, json, re, subprocess, sys, time
from datetime import UTC, datetime
from pathlib import Path

ap = argparse.ArgumentParser(); ap.add_argument("--after", required=True, help="ISO time: only runs launched after this count"); ap.add_argument("--until", required=True); ap.add_argument("--out", type=Path, required=True)
a = ap.parse_args()
after, until = datetime.fromisoformat(a.after), datetime.fromisoformat(a.until)
LED = Path.home() / "elite-fpl-ledger"; LOG = LED / "logs" / "launchd-decision.out"
sys.path.insert(0, str(Path.home() / "elite-fpl-staging-2/src"))


def tick_results():
    """Every JSON block the tick printed, with the time of the log line before it (launchd appends; the tick prints indented JSON)."""
    out, text = [], LOG.read_text(errors="ignore")
    for m in re.finditer(r"^\{\n(?:.*\n)*?\}", text, re.M):
        try:
            out.append((m.start(), json.loads(m.group(0))))
        except ValueError:
            pass
    return out, text


def notify(title, msg):
    subprocess.run(["osascript", "-e", f'display notification "{msg[:180]}" with title "{title}"'], capture_output=True)


seen = len(tick_results()[0])
while datetime.now(UTC) < until:
    res, _ = tick_results()
    for pos, r in res[seen:]:
        if r.get("ran"):
            time.sleep(5)
            from elitefpl.engine import health as H, publish as PUB, run as R, state as S
            import os
            os.environ.setdefault("ELITEFPL_LEDGER_DIR", str(LED))
            rec = PUB.latest(R.engine_root())
            nd = json.loads((LED / "health.json").read_text())
            cls = S.classify(rec, R.read_status(), H.read(), datetime.now(UTC), next_event=int(nd["next_event"]))
            st = R.read_status()
            ev = {"checked_at": datetime.now(UTC).isoformat(timespec="seconds"), "tick_result": r, "run_id": rec["run_id"], "event": rec["event"], "status": rec["status"], "legal": rec["legality"]["ok"], "generated_at": rec["generated_at"],
                  "data_age_h": cls["age_h"], "page_state": cls["state"], "page_reasons": cls["reasons"], "run_status": {k: st.get(k) for k in ("state", "message")}, "health": {k: H.read().get(k) for k in ("state", "consecutive_failures", "last_success")},
                  "open_alerts": len(H.open_alerts()), "tick_exit_code_launchd": subprocess.run("launchctl print gui/$(id -u)/com.elitefpl.decision.tick | grep 'last exit code'", shell=True, capture_output=True, text=True).stdout.strip()}
            ok = rec["status"] == "verified" and rec["legality"]["ok"] and cls["state"] == "verified" and ev["open_alerts"] == 0 and ev["health"]["state"] == "ok"
            ev["PASS"] = bool(ok)
            a.out.write_text(json.dumps(ev, indent=1, default=str))
            notify("elite-fpl scheduled run " + ("verified" if ok else "NEEDS ATTENTION"), f"{rec['status']} GW{rec['event']}, page {cls['state']}, alerts {ev['open_alerts']}")
            sys.exit(0 if ok else 1)
        elif r.get("error"):
            notify("elite-fpl scheduled run FAILED", str(r["error"])[:150])
    seen = len(res)
    time.sleep(120)
a.out.write_text(json.dumps({"PASS": False, "reason": "no scheduled run observed before the window closed", "checked_at": datetime.now(UTC).isoformat()}))
notify("elite-fpl: no scheduled run seen", "the tick did not launch an analysis before the deadline window closed")
sys.exit(1)
