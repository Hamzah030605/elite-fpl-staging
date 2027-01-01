#!/usr/bin/env python3
"""GW19 refresh: runs the complete staging pipeline on fresh official data, solves every Bench Boost strategy (free optimum, neither, Palmer only, Joao Pedro only, both; Fernandes and Pedro variants; 0-3 free transfers and
the 4-transfer hit separately; and the GW19-only objective), evaluates them with the corrected tools of the 29 Dec audit, and writes an immutable, hashed, read-only pack. No Claude or session is needed: it is meant to be started by launchd.

    PYTHONPATH=src python scripts/v11/gw19_refresh.py --label final        [--no-engine]
"""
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

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
HOME = Path.home()
LEDGER = HOME / "elite-fpl-ledger"
PY = sys.executable
PREV = HOME / "elite-fpl-evidence/gw19/_previous.json"


def notify(t: str, m: str) -> None:
    subprocess.run(["osascript", "-e", f'display notification "{m[:180]}" with title "{t}"'], capture_output=True, check=False)  # noqa: S603, S607


def sh(args: list[str], env_extra: dict | None = None) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONWARNINGS": "ignore", **(env_extra or {})}
    for k in ("ELITEFPL_LEDGER_DIR", "ELITEFPL_SHADOW_WORK"):
        env.pop(k, None)
    return subprocess.run(args, cwd=str(ROOT), env=env, capture_output=True, text=True, check=False)  # noqa: S603


def md(df: pd.DataFrame) -> str:
    return "```\n" + df.to_string(index=False, max_colwidth=70) + "\n```"


def _publish(*args: str) -> None:
    """Commit and push the latest decision to GitHub (repo Hamzah030605/elite-fpl-staging, branch staging-2); never raises."""
    try:
        r = sh([PY, "scripts/v11/gw19_publish.py", *args])
        print("publish:", (r.stdout + r.stderr).strip()[-300:], flush=True)
    except Exception as e:  # noqa: BLE001
        print("publish failed:", e, flush=True)


def _run() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--no-engine", action="store_true")
    ap.add_argument("--lean", action="store_true", help="skip the heavy challenge solve groups (the 16:00 check refresh is always lean: its job is to re-verify the decision on fresh data before the deadline)")
    ap.add_argument("--n", type=int, default=20000)
    ap.add_argument("--root", type=Path, default=HOME / "elite-fpl-evidence/gw19")
    a = ap.parse_args()
    _publish("--stage", "started", "--note", f"{a.label} refresh started {datetime.now(UTC):%H:%M} UTC; the last verified recommendation is shown below until the refresh completes")
    t0 = time.time()
    started = datetime.now(UTC)
    out = a.root / f"{a.label}_{started:%Y%m%dT%H%M%SZ}"
    out.mkdir(parents=True, exist_ok=True)
    notes: list[str] = []
    bat = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, check=False).stdout  # noqa: S603, S607
    if "AC Power" not in bat:
        notes.append("ON BATTERY: " + bat.splitlines()[1].strip() if len(bat.splitlines()) > 1 else "ON BATTERY")
    eng = {"skipped": True}
    if not a.no_engine:
        p = sh([PY, "-m", "elitefpl.engine", "run", "--quiet"])
        eng = {"exit": p.returncode, "tail": (p.stderr + p.stdout)[-300:]}
        if p.returncode != 0:
            notes.append(f"ENGINE RUN FAILED: {eng['tail']}")
    runs = sorted((LEDGER / "engine").glob("GW*/*/recommendation.json"), key=lambda f: f.stat().st_mtime)
    run_dir = runs[-1].parent
    rec = json.loads((run_dir / "recommendation.json").read_text())
    (out / "recommendation.json").write_bytes((run_dir / "recommendation.json").read_bytes())
    sol = sh([PY, "scripts/v11/gw19_bb_solve.py", str(run_dir), str(out / "solves.json"), "3"])
    sol1 = sh([PY, "scripts/v11/gw19_bb_solve.py", str(run_dir), str(out / "solves_h1.json"), "3", "h1"])
    if sol.returncode or sol1.returncode:
        notes.append(f"SOLVE FAILED: {(sol.stderr + sol1.stderr)[-300:]}")
    ch_log = []
    lean = a.lean or a.label == "check"
    if lean:
        notes.append("LEAN REFRESH: the challenge solve groups (reinvest, retain, scale, engines, wc, ft, tight) were skipped to finish before the deadline; their results are in the 11:00 pack")
    for grp in () if lean else ("reinvest", "retain", "scale", "engines", "wc", "ft", "tight"):
        pr = sh([PY, "scripts/v11/gw19_challenge_solve.py", str(run_dir), str(out / f"ch_{grp}.json"), grp, "3"])
        ch_log.append((grp, pr.returncode))
        if pr.returncode:
            notes.append(f"CHALLENGE SOLVE FAILED ({grp}): {pr.stderr[-200:]}")
    if lean:
        (out / "challenge_report.txt").write_text("Lean refresh: challenge groups skipped; see the 11:00 pack for the reinvestment, retain, break-even scale, engine, Wildcard and free-transfer analyses.\n")
    else:
        rp = sh([PY, "scripts/v11/gw19_challenge_report.py", str(run_dir), str(out), "reinvest", "retain", "scale", "engines", "wc", "ft", "tight"])
        (out / "challenge_report.txt").write_text(rp.stdout + rp.stderr[-500:])
    ev = sh([PY, "scripts/v11/gw19_bb_eval.py", str(run_dir), str(out / "solves.json"), str(out), str(a.n)])
    if ev.returncode:
        notes.append(f"EVAL FAILED: {ev.stderr[-400:]}")
    (out / "eval_stdout.txt").write_text(ev.stdout)
    st = pd.read_csv(out / "gw19_strategies.csv") if (out / "gw19_strategies.csv").exists() else pd.DataFrame()
    sim = pd.read_csv(out / "gw19_corrected_simulation.csv") if (out / "gw19_corrected_simulation.csv").exists() else pd.DataFrame()
    squad = pd.read_csv(out / "gw19_squad_table.csv") if (out / "gw19_squad_table.csv").exists() else pd.DataFrame()
    h1 = pd.DataFrame([{"id": r["id"], "xP_GW19_only": round(r["pure"], 2), "in": [x for x in r["weeks"][0]["in"]], "optimal": r.get("optimality")} for r in json.loads((out / "solves_h1.json").read_text()) if "weeks" in r]) if (out / "solves_h1.json").exists() else pd.DataFrame()
    L = [f"# GW19 Bench Boost refresh: {a.label.upper()} ({started:%Y-%m-%d %H:%M} UTC)", "", "Mechanical, corrected-analysis and challenger material only. Nothing was submitted to FPL.", "",
         f"- Engine run {rec['run_id']} for GW{rec['event']}: status **{rec['status']}**, legal {rec['legality']['ok']}, data fetched {rec['data_fetched_at'][:16]} UTC, confidence {rec['confidence']}",
         f"- Mechanical: **{rec['mechanical_label']}** ({rec['chip_plan']}); bank £{rec['bank_now']}m; free transfers {rec['free_transfers_now']} (derived: confirm on the transfers page); chips {rec['chips_available']}; deadline {rec['deadline']}",
         f"- Flags on squad: {[(p['name'], p['status'], p['news'][:40]) for p in rec['squad_now'] if p['status'] != 'a' or p['news']] or 'none'}", f"- Engine run now: {eng}", f"- Notes: {notes or 'none'}", ""]
    if len(st):
        no_hit = st[st.hits == 0]
        top = no_hit.iloc[0]
        L += ["## DECISION LINE", "", f"Highest forecast value through GW22 among the zero-hit strategies: **{top['id']}** (xP GW19 {top['xP_GW19']}, GW19-22 {top['cum_GW22']}); transfers: in {top['in']} / out {top['out']}; bank £{top['bank_after']}m; free transfers at GW20 {top['FT_GW20']}; captain {top['captain']}, vice {top['vice']}.", ""]
        best_pg = st.sort_values("cum_GW22", ascending=False).groupby(["group", "variant"], as_index=False).head(1).head(14)
        L += ["## Best plan per player strategy (N neither, P Palmer only, J Pedro only, B both, F free optimum; k transfers; hits separately)", "", md(best_pg[["id", "hits", "xP_GW19", "cum_GW22", "cum_GW24", "cum_GW27", "net_BB_contribution", "bank_after", "FT_GW20", "captain", "vice", "in", "out"]]), ""]
        L += ["## All strategies", "", md(st[["id", "hits", "xP_GW19", "cum_GW22", "cum_GW24", "cum_GW27", "net_BB_contribution", "bank_after", "FT_GW20", "P_all15_appear", "in", "out"]]), ""]
    if len(h1):
        L += ["## GW19-only objective (the right target if the Wildcard is played at GW20)", "", md(h1.sort_values("xP_GW19_only", ascending=False)), ""]
    if len(sim):
        L += ["## Corrected paired simulation (autosubs and vice cover, calibrated bookings, affordability-first response)", "", md(sim), ""]
    if len(squad):
        L += ["## The fifteen: availability, suspensions, minutes, prices, fixtures", "", md(squad), ""]
    ct = out / "gw19_contingencies.csv"
    if ct.exists():
        c = pd.read_csv(ct)
        L += ["## If a player is ruled out before the deadline (best response with the free transfers left)", "", md(c[c.plan == st.iloc[0]['id']] if len(st) else c.head(15)), ""]
    # change since the previous refresh
    if PREV.exists():
        pv = json.loads(PREV.read_text())
        ch = []
        now = {p["name"]: (p["status"], p["news"]) for p in rec["squad_now"]}
        for nme, v in now.items():
            if pv.get("squad", {}).get(nme) != list(v):
                ch.append(f"{nme}: {pv.get('squad', {}).get(nme)} -> {v}")
        top_now = st[st.hits == 0].iloc[0]["id"] if len(st) else None
        L += ["## Changes since the previous refresh", "", f"- previous top strategy {pv.get('top')} -> now {top_now}" + ("  **CHANGED**" if pv.get("top") != top_now else ""), f"- squad flag/news changes: {ch or 'none'}", ""]
    PREV.parent.mkdir(parents=True, exist_ok=True)
    PREV.write_text(json.dumps({"top": (st[st.hits == 0].iloc[0]["id"] if len(st) else None), "squad": {p["name"]: [p["status"], p["news"]] for p in rec["squad_now"]}, "at": started.isoformat()}))
    if (out / "challenge_report.txt").exists():
        L += ["## Challenge analyses (reinvestment, retaining Fernandes+Haaland+Palmer, break-even forecast scales, other forecast engines, Wildcard timing, free-transfer value, tight-gap re-solves)", "", "```", (out / "challenge_report.txt").read_text()[:30000], "```", ""]
    L += [f"Total pack time {time.time() - t0:.0f} s."]
    (out / "PACK.md").write_text("\n".join(L))
    man = {str(p.relative_to(out)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.rglob("*")) if p.is_file() and p.name != "MANIFEST.json"}
    (out / "MANIFEST.json").write_text(json.dumps({"created": started.isoformat(), "label": a.label, "files": man}, indent=1))
    for p in out.rglob("*"):
        if p.is_file():
            p.chmod(0o444)
    notify(f"elite-fpl GW19 {a.label} refresh", f"{rec['status']}: {rec['mechanical_label']}; top {(st[st.hits == 0].iloc[0]['id'] if len(st) else '?')}")
    print(out)
    failed = [n for n in notes if "FAILED" in n]
    if failed:
        _publish("--failure", "; ".join(failed)[:400], "--stage", a.label)
    else:
        _publish("--pack", str(out), "--stage", a.label)
    return 0 if not failed else 1


def main() -> int:
    try:
        return _run()
    except Exception as e:  # noqa: BLE001 - publish the failure and the last verified recommendation instead of going silent
        import traceback
        _publish("--failure", f"{type(e).__name__}: {str(e)[:200]} ({traceback.format_exc()[-300:].strip()})", "--stage", "failed")
        raise


if __name__ == "__main__":
    sys.exit(main())
