"""Experiment H (live part): chip interactions and the opportunity cost of playing each chip now, from the coordinated chip-schedule search of the current state (all four first-half chips, GW14-19).

Interaction of a schedule S = joint gain(S) - sum of the single-chip gains at S's weeks (negative: the chips compete for the same squad value).
Opportunity cost of playing chip c now (week w0) = best single-chip gain over the remaining weeks - gain now (positive: waiting is worth that much, before any information value).
Everything is in objective points (undiscounted); the solver bound gap of the search is reported next to it: differences below it are ties.

    .venv/bin/python scripts/v5/h_live.py
"""
import json
from pathlib import Path

from elitefpl import config

s = json.loads((config.PROCESSED_DIR / "latest" / "summary.json").read_text())
cs = s["chip_schedule"]
g = {(k[:2], int(k[2:])): v for k, v in cs["single_chip_gain"].items()}
w0 = s["next_event"]["id"]
weeks = sorted({w for _, w in g})
out = {"gw": w0, "weeks": weeks, "base_objective": cs["base_objective"], "solver_summary": cs["solver_summary"], "single_chip_gain": {c: {w: round(g[(c, w)], 2) for w in weeks if (c, w) in g} for c in ("wc", "fh", "tc", "bb")}}
oc = {}
for c in ("wc", "fh", "tc", "bb"):
    now = g.get((c, w0), float("nan"))
    later = {w: g[(c, w)] for w in weeks if w > w0 and (c, w) in g}
    best_w = max(later, key=later.get)
    oc[c] = {"gain_now": round(now, 2), "best_later_week": best_w, "best_later_gain": round(later[best_w], 2), "opportunity_cost_of_playing_now": round(later[best_w] - now, 2),
             "spread_of_gain_across_weeks": round(max(g[(c, w)] for w in weeks if (c, w) in g) - min(g[(c, w)] for w in weeks if (c, w) in g), 2)}
out["opportunity_cost"] = oc
inter = []
for x in cs["schedules"]:
    wk = x["weeks_by_chip"]
    singles = sum(g[(c, w)] for c, w in wk.items())
    inter.append({"schedule": wk, "joint_gain": round(x["gain"], 2), "sum_of_single_gains": round(singles, 2), "interaction": round(x["gain"] - singles, 2), "optimality": x.get("optimality")})
out["interactions"] = inter
best = cs["schedules"][0]["gain"]
out["near_ties_with_best"] = [x["weeks_by_chip"] for x in cs["schedules"] if best - x["gain"] <= max(cs["solver_summary"].get("max_bound_gap_points") or 0, 0.5)]
out["tie_tolerance"] = max(cs["solver_summary"].get("max_bound_gap_points") or 0, 0.5)
Path(config.PROJECT_ROOT, "docs", "v5", "stage5", "h_live.json").write_text(json.dumps(out, indent=2, default=str))
print("single-chip gains:", json.dumps(out["single_chip_gain"]))
print(f"opportunity cost of playing NOW (GW{w0}):")
for c, v in oc.items():
    print(f"  {c.upper()}: now {v['gain_now']:5.2f} | best later GW{v['best_later_week']} {v['best_later_gain']:5.2f} | cost of playing now {v['opportunity_cost_of_playing_now']:+.2f} | spread across weeks {v['spread_of_gain_across_weeks']:.2f}")
print("interactions (joint - sum of singles):", [(list(x["schedule"].items()), x["joint_gain"], x["interaction"]) for x in inter[:5]])
print(f"schedules within the tie tolerance ({out['tie_tolerance']:.2f}) of the best: {len(out['near_ties_with_best'])} of {len(cs['schedules'])}")
