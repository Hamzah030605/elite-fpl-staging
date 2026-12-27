#!/usr/bin/env python3
"""Track the GW17 Wildcard across its ORIGINAL evaluation horizon (GW17-GW21), one gameweek at a time, never from GW17 alone.

Counterfactual pair (both held STATIC from the GW17 deadline, no transfers, no chips, official scoring incl. automatic substitutions, XI/captain/bench chosen only from the forecasts archived BEFORE the GW17 deadline):
  A = the squad actually fielded after the Wildcard (picks of GW17), B = the squad owned before it (picks of GW16).
Pre-registered expectation (control forecasts, computed on 26 Dec before the deadline): A - B = +0.76 (GW17), +2.70 (GW17-19), +5.45 (GW17-21). The standard deviation of each week's difference is built from the
model's own per-player variances of the players that differ (x 1.07, the factor measured on this league). A gameweek counts only when the API shows it finished AND data_checked.
    python scripts/v10/wildcard_tracking.py --official <dir with picks_event_16/17.json> --out <dir>
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import requests

LED = Path.home() / "elite-fpl-ledger"
EXPECT = {17: 0.76, 18: None, 19: None, 20: None, 21: None}  # per-week pre-registered values are only stated cumulatively below
CUM = {1: 0.76, 3: 2.70, 5: 5.45}
API = "https://fantasy.premierleague.com/api"


def get(path):
    return requests.get(f"{API}/{path}/", headers={"User-Agent": "Mozilla/5.0"}, timeout=40).json()


def best_xi_plan(ids, fc, pos):
    from elitefpl.decision.evalx import best_xi

    v, xi, form, cap, vice = best_xi(ids, pd.Series(fc), pos)
    bench = [i for i in ids if i not in xi]
    gk = [i for i in bench if pos[i] == 1]
    rest = sorted([i for i in bench if pos[i] != 1], key=lambda i: -fc.get(i, 0.0))
    return {"lineup": [int(i) for i in xi], "bench": [int(i) for i in gk + rest], "captain": int(cap), "vice_captain": int(vice), "chip": None, "triple_captain": False, "hits": 0, "transfers_in": []}


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--official", type=Path, required=True); ap.add_argument("--out", type=Path, required=True); a = ap.parse_args()
    from elitefpl.forward.shadow import _score_plan

    a.out.mkdir(parents=True, exist_ok=True)
    boot = get("bootstrap-static")
    pos = {e["id"]: e["element_type"] for e in boot["elements"]}
    name = {e["id"]: e["web_name"] for e in boot["elements"]}
    A = [q["element"] for q in json.loads((a.official / "picks_event_17.json").read_text())["picks"]]
    B = [q["element"] for q in json.loads((a.official / "picks_event_16.json").read_text())["picks"]]
    arch = sorted((LED / "candidates" / "GW17").glob("*"))[-1]
    F = pd.read_parquet(arch / "forecasts.parquet")
    proj = pd.read_parquet(sorted((LED / "shadow" / "GW17").glob("*/staging/projections.parquet"))[-1]).set_index("player_id")
    rows = []
    for g in range(17, 22):
        ev = next(e for e in boot["events"] if e["id"] == g)
        fg = F[F.t == g].set_index("player_id").control_ensemble
        fcA = {i: float(fg.get(i, 0.0)) for i in A}; fcB = {i: float(fg.get(i, 0.0)) for i in B}
        row = {"gw": g, "finished": bool(ev["finished"]), "data_checked": bool(ev["data_checked"]), "expected_A_minus_B": None}
        pa, pb = best_xi_plan(A, fcA, pos), best_xi_plan(B, fcB, pos)
        wa = {i: (1 if i in pa["lineup"] else 0) + (1 if i == pa["captain"] else 0) for i in A}; wb = {i: (1 if i in pb["lineup"] else 0) + (1 if i == pb["captain"] else 0) for i in B}
        exp = sum(wa[i] * fcA[i] for i in A) - sum(wb[i] * fcB[i] for i in B)
        var = sum((wa.get(i, 0) - wb.get(i, 0)) ** 2 * float(proj[f"{g}_SD"].get(i, 2.0)) ** 2 for i in set(A) | set(B) if wa.get(i, 0) != wb.get(i, 0))
        row.update(expected_A_minus_B=round(exp, 2), sd=round(math.sqrt(var) * 1.07, 2))
        if ev["finished"] and ev["data_checked"]:
            live = {e["id"]: e["stats"] for e in get(f"event/{g}/live")["elements"]}
            sa, sb = _score_plan(pa, live, pos), _score_plan(pb, live, pos)
            row.update(A_points=sa["net"], B_points=sb["net"], realised_A_minus_B=sa["net"] - sb["net"], z=round((sa["net"] - sb["net"] - exp) / row["sd"], 2) if row["sd"] else None)
        rows.append(row)
    D = pd.DataFrame(rows)
    for c in ("A_points", "B_points", "realised_A_minus_B", "z"):
        if c not in D:
            D[c] = np.nan
    done = D.dropna(subset=["realised_A_minus_B"])
    lines = [f"WILDCARD TRACKING (A = Wildcard squad held, B = original squad held; static; forecasts archived {arch.name} UTC before the GW17 deadline)", D.to_string(index=False)]
    if len(done):
        cum_real, cum_exp = done.realised_A_minus_B.sum(), done.expected_A_minus_B.sum()
        sd = math.sqrt((done.sd ** 2).sum())
        lines.append(f"\nCumulative over the {len(done)} final gameweek(s): realised A-B {cum_real:+.1f}; expected (per-week archived forecasts) {cum_exp:+.2f}; sd {sd:.1f}; z = {(cum_real - cum_exp) / sd:+.2f}. Pre-registered cumulative expectations: {CUM}.")
        lines.append("A verdict is NOT given before GW21 is final: one week cannot separate a +0.8 expectation from noise of about 7 points a week.")
    else:
        lines.append("\nNo gameweek is final yet (data_checked): nothing to report. The expected values above are the pre-registered comparison.")
    (a.out / "wildcard_tracking.txt").write_text("\n".join(lines)); D.to_csv(a.out / "wildcard_tracking.csv", index=False)
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
