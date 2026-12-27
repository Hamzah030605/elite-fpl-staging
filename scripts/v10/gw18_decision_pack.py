#!/usr/bin/env python3
"""GW18 decision pack: one command, no Claude needed. Waits for --at (optional), refreshes official data by running the engine on the live ledger exactly as the dashboard button does, then runs the Bench Boost
study on that run and writes an immutable, hashed pack: mechanical recommendation, the engine's own challengers, the strategy table (BB18 / BB19 / transfers / hits) with suspension and injury exposure,
the shadow minutes comparison, the checks, GW17 data-check status and every limitation it can detect. It never submits anything to FPL and never touches production.

    PYTHONPATH=src python scripts/v10/gw18_decision_pack.py --label provisional --at 2026-12-29T07:30:00+00:00
    PYTHONPATH=src python scripts/v10/gw18_decision_pack.py --label final --at 2026-12-29T13:30:00+00:00 --n 20000

The pack holds mechanical and challenger material only; the final human-judgement section is written separately and recorded beside it, never merged into it."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

HOME = Path.home()
LEDGER = HOME / "elite-fpl-ledger"
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


def notify(title: str, msg: str) -> None:
    subprocess.run(["osascript", "-e", f'display notification "{msg[:180]}" with title "{title}"'], capture_output=True, check=False)  # noqa: S603, S607


def official_bootstrap() -> dict:
    """Fresh official bootstrap through the project's own client (certificate handling included); the cache is bypassed with force."""
    import tempfile

    from elitefpl.data.fpl_client import FPLClient
    with tempfile.TemporaryDirectory() as d:
        return FPLClient(cache_dir=Path(d)).bootstrap(force=True)


def extract(text: str, header: str) -> list[str]:
    """The header line and the contiguous non-blank lines after it (every table in the study is printed without blank lines)."""
    ls = text.splitlines()
    for i, ln in enumerate(ls):
        if ln.startswith(header):
            j = i + 1
            while j < len(ls) and ls[j].strip():
                j += 1
            return ls[i:j]
    return []


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def wait_until(at: datetime) -> None:
    while datetime.now(UTC) < at:
        time.sleep(min(30.0, max(1.0, (at - datetime.now(UTC)).total_seconds())))


def on_ac() -> bool:
    return "AC Power" in subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, check=False).stdout  # noqa: S603, S607


def run_engine() -> dict:
    env = {**os.environ, "PYTHONWARNINGS": "ignore", "PYTHONPATH": str(ROOT / "src")}
    for k in ("ELITEFPL_LEDGER_DIR", "ELITEFPL_SHADOW_WORK"):
        env.pop(k, None)  # the live ledger is the default; nothing is redirected
    t0 = time.time()
    for attempt in (1, 2, 3):
        p = subprocess.run([sys.executable, "-m", "elitefpl.engine", "run", "--quiet"], cwd=str(ROOT), env=env, capture_output=True, text=True, check=False)  # noqa: S603
        if p.returncode == 0 or "already running" not in (p.stderr + p.stdout):
            break
        # the scheduler (or the dashboard button) is analysing right now: wait for it, then make our own fresh run
        deadline = time.time() + 900
        while time.time() < deadline:
            try:
                if json.loads((LEDGER / "engine" / "status.json").read_text()).get("state") != "running":
                    break
            except (OSError, ValueError):
                break
            time.sleep(20)
    return {"exit": p.returncode, "attempts": attempt, "seconds": round(time.time() - t0, 1), "stderr_tail": p.stderr[-600:], "stdout_tail": p.stdout[-600:]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True, choices=["provisional", "final", "check"])
    ap.add_argument("--at", help="ISO UTC time to wait for")
    ap.add_argument("--n", type=int, default=20000)
    ap.add_argument("--no-engine", action="store_true", help="use the latest published run instead of making a new one")
    ap.add_argument("--out-root", type=Path, default=HOME / "elite-fpl-evidence" / "gw18")
    a = ap.parse_args()
    if a.at:
        wait_until(datetime.fromisoformat(a.at))
    started = datetime.now(UTC)
    out = a.out_root / f"{a.label}_{started:%Y%m%dT%H%M%SZ}"
    out.mkdir(parents=True, exist_ok=True)
    notes: list[str] = []
    ac = on_ac()
    if not ac:
        notes.append("ON BATTERY: the engine uses 3 workers and the run may be slower; connect power.")
    try:
        boot = official_bootstrap()
        ev = {e["id"]: e for e in boot["events"]}
        gw17 = {k: ev[17].get(k) for k in ("finished", "data_checked")}
        gw18 = ev[18]
        hours_left = (datetime.fromisoformat(gw18["deadline_time"].replace("Z", "+00:00")) - started).total_seconds() / 3600
    except Exception as e:  # noqa: BLE001
        gw17, hours_left = {"error": str(e)}, None
        notes.append(f"official check failed: {e}")
    eng = {"skipped": True}
    if not a.no_engine:
        eng = run_engine()
        if eng["exit"] != 0:
            notes.append(f"ENGINE RUN FAILED (exit {eng['exit']}): {eng['stderr_tail']}")
    os.environ["ELITEFPL_LEDGER_DIR"] = str(LEDGER)
    from elitefpl.engine import health as H
    from elitefpl.engine import publish as PUB
    from elitefpl.engine import run as R
    from elitefpl.engine import state as S
    rec = PUB.latest(R.engine_root())
    if rec is None:
        notes.append("NO RECOMMENDATION EXISTS")
        (out / "PACK.md").write_text("# GW18 pack: NO RECOMMENDATION\n\n" + "\n".join(notes))
        notify("elite-fpl GW18 pack", "NO recommendation - see pack")
        return 1
    nd = json.loads((LEDGER / "health.json").read_text())
    cls = S.classify(rec, R.read_status(), H.read(), datetime.now(UTC), next_event=int(nd["next_event"]))
    run_dir = Path(rec["run_dir"])
    for f in ("recommendation.json", "report.md", "solves.json"):
        if (run_dir / f).exists():
            (out / f).write_bytes((run_dir / f).read_bytes())
    study = {"skipped": True}
    if rec["event"] == 18 and (run_dir / "solves.json").exists():
        t0 = time.time()
        p = subprocess.run([sys.executable, str(ROOT / "scripts/v10/gw18_bb_study.py"), "--run", str(run_dir), "--out", str(out / "study"), "--n", str(a.n)],  # noqa: S603
                           cwd=str(ROOT), env={**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONWARNINGS": "ignore"}, capture_output=True, text=True, check=False)
        study = {"exit": p.returncode, "seconds": round(time.time() - t0, 1), "stderr_tail": p.stderr[-400:]}
        if p.returncode != 0:
            notes.append(f"Bench Boost study FAILED: {p.stderr[-300:]}")
    lines = [f"# GW18 decision pack: {a.label.upper()} ({started:%Y-%m-%d %H:%M} UTC)", "",
             "**Mechanical and challenger material only. Nothing was submitted to FPL. The final human judgement is recorded separately and is not part of this file.**", "",
             f"- Hours to the GW18 deadline: {hours_left:.1f}" if hours_left is not None else "- Deadline check unavailable",
             f"- GW17 official status: {gw17}", f"- Power: {'mains' if ac else 'BATTERY'}", f"- Engine run now: {eng}",
             f"- Page state: **{cls['state']}** {cls['reasons']}", f"- Recommendation run {rec['run_id']} for GW{rec['event']}: status **{rec['status']}**, legal {rec['legality']['ok']}, data fetched {rec['data_fetched_at'][:16]} UTC, confidence {rec['confidence']}, close call {rec['close_call']}",
             f"- Bank £{rec['bank_now']}m, free transfers {rec['free_transfers_now']} (derived: CONFIRM on the FPL transfers page), chips {rec['chips_available']}", ""]
    lines += ["## Mechanical recommendation", "", f"**{rec['mechanical_label']}** ({rec['chip_plan']}). Expected GW points {rec['expected_gw_points']}; cumulative {rec['cumulative']}.",
              f"Captain {next((p['name'] for p in rec['team']['xi'] if p['id'] == rec['team']['captain']), '?')}, vice {next((p['name'] for p in rec['team']['xi'] if p['id'] == rec['team']['vice']), '?')}. Bench {[p['name'] for p in rec['team']['bench']]}.", "",
              f"Counterargument: {rec['counterargument']}", "", "Checks:"]
    lines += [f"- [{c['status']}] {c['check']}: {c['text']}" for c in rec.get("checks", [])]
    alt = rec.get("alternative") or {}
    lines += ["", f"Runner-up: {alt.get('label')} (pure margin {alt.get('margin_pure')}, cumulative {alt.get('cumulative')})", ""]
    lines += ["## Challenger (curse-adjusted policy v2, shadow)", "", f"{rec.get('challenger', {}).get('label')}: {rec.get('challenger', {}).get('summary')}", ""]
    for k, title in (("statistical_resolution", "Statistical resolution"), ("xi_verification", "Independent XI verification"), ("suspension_tree", "Suspension response"), ("strategy_reviews", "Equal review of leading strategies"), ("shadow_minutes", "Shadow minutes challenger")):
        v = (rec.get("extras") or {}).get(k, rec.get(k))
        lines += [f"## {title}", "", "```", json.dumps(v, indent=1, default=str)[:3500] if v is not None else "(not present in this record)", "```", ""]
    st = out / "study" / "gw18_bb_study.txt"
    if st.exists():
        txt = st.read_text()
        head = ["## Bench Boost GW18 vs GW19: decision summary (extracted from the full study below, same numbers)", ""]
        for h in ("DETERMINISTIC COMPARISON", "RESPONSE-TREE SUMMARY", "PAIRED MONTE CARLO", "PAIRED DIFFERENCES", "WAITING, three ways"):
            blk = extract(txt, h)
            if blk:
                head += ["```", *blk, "```", ""]
            else:
                notes.append(f"study section missing: {h}")
        lines[lines.index("## Mechanical recommendation"):lines.index("## Mechanical recommendation")] = head
        lines += ["## Bench Boost GW18 vs GW19: full study output (nothing truncated)", "", "```", txt, "```", ""]
    lines += ["## Limitations detected by the pack", ""] + ([f"- {n}" for n in notes] or ["- none beyond the standing list in docs/v10/STAGE10_REMEDIATION_RESULTS.md"])
    (out / "PACK.md").write_text("\n".join(lines))
    manifest = {p.name if p.parent == out else f"{p.parent.name}/{p.name}": sha(p) for p in sorted(out.rglob("*")) if p.is_file() and p.name != "MANIFEST.json"}
    (out / "MANIFEST.json").write_text(json.dumps({"created": started.isoformat(timespec="seconds"), "label": a.label, "files": manifest}, indent=1))
    for p in out.rglob("*"):
        if p.is_file():
            p.chmod(0o444)
    notify(f"elite-fpl GW18 {a.label} pack", f"{rec['status']} / page {cls['state']}: {rec['mechanical_label']}")
    print(out)
    return 0 if (rec["status"] == "verified" and cls["state"] == "verified" and not [n for n in notes if "FAILED" in n]) else 1


if __name__ == "__main__":
    sys.exit(main())
