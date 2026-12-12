#!/usr/bin/env python3
"""Profile one fixed-schedule solve on an archived frozen bundle: data preparation, model build and HiGHS time, by thread setting and player pool. Read-only.

    PYTHONPATH=src .venv/bin/python scripts/v10/profile_solver.py --bundle <bundle.pkl> [--threads 0 1] [--engine control]
"""
from __future__ import annotations

import argparse
import json
import resource
import time

import highspy

from elitefpl.decision import engines as E
from elitefpl.optimise import chips as C
from elitefpl.optimise import solver_adapter as SA


def timed_solve(proj, state, boot, forced, horizon, extra):
    spent = {"highs": 0.0, "data": 0.0}
    orig_run, orig_data = highspy.Highs.run, SA.build_solver_data

    def run(self, *a, **k):
        t = time.time()
        out = orig_run(self, *a, **k)
        spent["highs"] += time.time() - t
        return out

    def data(*a, **k):
        t = time.time()
        out = orig_data(*a, **k)
        spent["data"] += time.time() - t
        spent["players"] = len(out["merged_data"])
        return out

    highspy.Highs.run, SA.build_solver_data = run, data
    try:
        gws = proj.gws[:horizon]
        win = C.available_chip_windows(state)
        ov = {"objective": "regular", "secs": 120, "gap": 0.0005, **C.pool_for_horizon(horizon), "chip_limits": {c: (1 if c in forced else 0) for c in C.CHIP_KEYS},
              "forced_chip_gws": {c: ([forced[c]] if c in forced else []) for c in C.CHIP_KEYS}, "allowed_chip_gws": {c: [g for g in gws if win[c][0] <= g <= win[c][1]] for c in forced}, **extra}
        t0 = time.time()
        r = SA.run_solver(proj, state, boot, horizon=horizon, label="profile", overrides=ov)
        total = time.time() - t0
    finally:
        highspy.Highs.run, SA.build_solver_data = orig_run, orig_data
    return {"total_s": round(total, 2), "highs_s": round(spent["highs"], 2), "data_s": round(spent["data"], 2), "build_and_extract_s": round(total - spent["highs"] - spent["data"], 2),
            "players": spent.get("players"), "objective": round(float(r.objective), 4), "gap": round(float(r.diagnostics.get("bound_gap_points") or 0), 4)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", required=True)
    ap.add_argument("--horizon", type=int, default=5)
    ap.add_argument("--threads", type=int, nargs="*", default=[0, 1])
    a = ap.parse_args()
    b = E.load_bundle(__import__("pathlib").Path(a.bundle))
    proj, state, boot = b["control"], b["state"], b["bootstrap"]
    g = proj.gws[0]
    schedules = {"tc_now": {"tc": g, "wc": g + 1, "bb": g + 3}, "wc_now": {"wc": g, "tc": g + 2, "bb": g + 1}, "no_chip_now": {"wc": g + 1, "tc": g + 2, "bb": g + 3}}
    out = []
    for name, sched in schedules.items():
        for th in a.threads:
            res = timed_solve(proj, state, boot, sched, a.horizon, {"threads": th} if th else {})
            res.update({"schedule": name, "threads": th or "default(all cores)"})
            out.append(res)
            print(json.dumps(res), flush=True)
    print("peak RSS MB:", round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6))


if __name__ == "__main__":
    main()
