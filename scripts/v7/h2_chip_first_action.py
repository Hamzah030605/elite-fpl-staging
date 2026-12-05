#!/usr/bin/env python3
"""Stage 7, H2: GW14 chip decision with tightened bounds. Pre-registered in docs/v4/EXPERIMENT_REGISTRY.md (Stage 7, H2). Read-only: nothing is executed.

For each first action A in {no chip, Wildcard, Free Hit, Triple Captain, Bench Boost} played in GW14, the best completion of the remaining chips through GW19 is searched
over *fixed* chip schedules (a strong formulation; a single MILP with free chip placement is useless: a 40 s smoke run left a 51-point bound gap).
  stage 0  single-chip gains by week (as the production search): 1 + 4 x 6 = 25 solves, gap 0.5%
  stage 1  completions of each A screened by the additive estimate (single-chip gains) and solved, gap 0.5%
  stage 2  every completion whose stage-1 upper bound (objective + bound gap) can still reach the best lower bound is re-solved tightly (gap 0.05%, longer limit)
Report per A: best feasible objective (lower bound), upper bound over the solved set, the screening margin (the unsolved completions are covered only by an
interaction allowance of 1.5 points, an assumption taken from the observed interactions of -1.2 to +0.9) and the squad trajectory. Separation of A from B is
claimed only if LB(A) exceeds UB(B).
Heavy: mains power only, nothing else running (the queue starts it after the AC check and never after 05:30 UTC).

    .venv/bin/python scripts/v7/h2_chip_first_action.py [--workers 3] [--top 25] [--refine-secs 600] [--refine-workers 2] [--horizon 6] [--dry]
"""
from __future__ import annotations

import argparse
import itertools
import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from elitefpl import config
from elitefpl.data.fpl_client import FPLClient
from elitefpl.data.ingest import fetch_snapshot
from elitefpl.data.myteam import load_squad_state
from elitefpl.models.learned import apply_ensemble
from elitefpl.models.xp import project
from elitefpl.optimise.chips import available_chip_windows, solve_fixed_schedule
from elitefpl.pipeline import live_market

OUT = Path(config.PROJECT_ROOT, "docs", "v7", "stage7")
CHIPS = ("wc", "fh", "tc", "bb")
OPTIONAL = ("wc", "fh")  # a chip whose best use has a negative gain may stay unused (first-half chips expire at the GW19 deadline)
INTERACTION_ALLOWANCE = 1.5
_G: dict = {}


def _js(o):
    try:
        return float(o)
    except (TypeError, ValueError):
        return str(o)


def init(proj, state, bootstrap, horizon):
    _G.update(proj=proj, state=state, bootstrap=bootstrap, horizon=horizon)


def solve(args):
    forced, secs, gap = args
    t0 = time.time()
    try:
        r = solve_fixed_schedule(_G["proj"], _G["state"], _G["bootstrap"], forced, _G["horizon"], secs=secs, gap=gap)
    except Exception as err:  # noqa: BLE001 - reported, never fatal
        return forced, {"error": f"{type(err).__name__}: {err}", "wall": round(time.time() - t0)}
    d = r.diagnostics
    el = {e["id"]: e["web_name"] for e in _G["bootstrap"]["elements"]}
    return forced, {"objective": float(r.objective), "dual_bound": d.get("dual_bound"), "bound_gap_points": d.get("bound_gap_points"), "optimality": r.optimality,
                    "solve_seconds": float(r.solve_seconds), "wall": round(time.time() - t0), "status": d.get("status"),
                    "weeks": [{"gw": p.gw, "chip": p.chip, "hits": p.hits, "captain": el.get(p.captain), "vice": el.get(getattr(p, "vice_captain", None)), "in": [el.get(x) for x in p.transfers_in],
                               "out": [el.get(x) for x in p.transfers_out], "xi": [el.get(x) for x in p.lineup], "bench": [el.get(x) for x in p.bench], "xp_lineup": getattr(p, "xp_lineup", None),
                               "free_transfers": getattr(p, "free_transfers", None), "itb_after": getattr(p, "itb_after", None), "xi_ids": [int(x) for x in p.lineup], "bench_ids": [int(x) for x in p.bench],
                               "captain_id": int(p.captain), "vice_id": int(p.vice_captain) if getattr(p, "vice_captain", None) is not None else None} for p in r.plans]}


def key(f: dict) -> str:
    return " ".join(f"{c.upper()}{f[c]}" for c in CHIPS if c in f) or "no chips"


def completions(first: str, windows: dict, weeks: list[int]) -> list[dict]:
    """Every feasible assignment of the remaining chips to distinct weeks after the first action (optional chips may stay unused)."""
    f0, later = weeks[0], weeks[1:]
    rest = [c for c in CHIPS if c in windows and c != first]
    opts = []
    for c in rest:
        ws = [w for w in later if windows[c][0] <= w <= windows[c][1]]
        opts.append([(c, w) for w in ws] + ([(c, None)] if c in OPTIONAL else []))
    out = []
    for combo in itertools.product(*opts):
        used = [w for _, w in combo if w is not None]
        if len(used) != len(set(used)):
            continue
        sched = {c: w for c, w in combo if w is not None}
        if first != "none":
            sched[first] = f0
        out.append(sched)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--horizon", type=int, default=6)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--secs", type=int, default=120)
    ap.add_argument("--gap", type=float, default=0.005)
    ap.add_argument("--refine-secs", type=int, default=600)
    ap.add_argument("--refine-gap", type=float, default=0.0005)
    ap.add_argument("--refine-workers", type=int, default=2)
    ap.add_argument("--dry", action="store_true", help="count the schedules only (no data, no solves)")
    ap.add_argument("--actions", default="none,wc,fh,tc,bb", help="first actions to evaluate (stage 0 is shared)")
    ap.add_argument("--w-struct", type=float, default=None, help="sensitivity: weight of the structural component in the ensemble (production 0.5); 1.0 = structural only, 0.0 = ridge only")
    ap.add_argument("--tag", default="", help="suffix for the output file")
    ap.add_argument("--frozen", action="store_true", help="read the public data from the cache of ELITEFPL_DATA_DIR (a seeded copy of a shadow-frozen cache) instead of fetching it")
    ap.add_argument("--engine", default="control", choices=["control", "d4"], help="forecast engine: the production ensemble, or the frozen D4 challenger's projection (existing challenger_projection)")
    ap.add_argument("--paired", action="store_true", help="paired Monte Carlo of the GW-first-gameweek points of the best 'none' and 'fh' plans (needs both)")
    a = ap.parse_args()
    weeks = list(range(14, 14 + a.horizon))
    if a.dry:
        w = {c: (2, 19) for c in CHIPS}
        for first in ("none", *CHIPS):
            print(first, len(completions(first, w, weeks)), "completions")
        return 0
    client = FPLClient()
    snap = fetch_snapshot(client, force=not a.frozen)
    state = load_squad_state(config.MANAGER_ID, client, snap.bootstrap, force=not a.frozen)
    market, _ = live_market(snap)
    import copy

    base_proj = project(snap, horizon=11, market=market)
    struct_proj = copy.deepcopy(base_proj)
    proj = apply_ensemble(base_proj, snap) if a.w_struct is None else apply_ensemble(base_proj, snap, w_struct=a.w_struct)
    if a.engine == "d4":  # the frozen challenger, exactly as the pipeline builds it (stacked on the structural forecast, control values kept where D4 has none)
        from elitefpl.experiments import challenger as CH

        proj, d4info, _ = CH.challenger_projection(struct_proj, proj, snap)
        print("D4 engine:", {k: d4info.get(k) for k in ("version", "trained_through_event", "players_with_forecast", "values_replaced")}, flush=True)
    windows = available_chip_windows(state)
    weeks = proj.gws[: a.horizon]
    t_all = time.time()
    res = {"stamp": time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()), "next_event": int(snap.next_event["id"]), "weeks": weeks, "free_transfers": state.free_transfers, "bank": state.bank,
           "chips_available": {c: list(v) for c, v in windows.items()}, "params": vars(a), "single": {}, "actions": {}}
    initargs = (proj, state, snap.bootstrap, len(weeks))
    with ProcessPoolExecutor(max_workers=a.workers, initializer=init, initargs=initargs) as ex:
        jobs0 = [({}, a.secs, a.gap)] + [({c: w}, a.secs, a.gap) for c in windows for w in weeks if windows[c][0] <= w <= windows[c][1]]
        r0 = {key(f): r for f, r in ex.map(solve, jobs0)}
        base = r0["no chips"]["objective"]
        gain = {k: (v["objective"] - base if "objective" in v else float("nan")) for k, v in r0.items() if k != "no chips"}
        res["single"] = {"base_objective": base, "gain": gain, "bound_gap_points_max": max((v.get("bound_gap_points") or 0) for v in r0.values())}
        print("stage 0 done", round(time.time() - t_all), "s; base", round(base, 2), flush=True)
        g = lambda c, w: gain.get(f"{c.upper()}{w}", 0.0)  # noqa: E731
        stage1 = []
        wanted = set(a.actions.split(","))
        for first in [x for x in ("none", *[c for c in CHIPS if c in windows]) if x in wanted]:
            comps = completions(first, windows, weeks)
            lead = g(first, weeks[0]) if first != "none" else 0.0
            scored = sorted(((lead + sum(g(c, w) for c, w in s.items() if c != first), s) for s in comps), key=lambda z: -z[0])
            keep = scored[: a.top]
            res["actions"][first] = {"completions_total": len(comps), "screened_top": len(keep), "additive_best": keep[0][0],
                                     "additive_margin_to_last_kept": keep[0][0] - keep[-1][0]}
            stage1 += [(first, s) for _, s in keep]
        out = list(ex.map(solve, [(s, a.secs, a.gap) for _, s in stage1]))
    r1 = {(first, key(s)): (s, r) for (first, s), (_, r) in zip(stage1, out, strict=True)}
    print("stage 1 done", round(time.time() - t_all), "s;", len(r1), "solves", flush=True)
    todo = []
    for first in res["actions"]:
        rows = [(v[1]["objective"], v[1].get("bound_gap_points") or 0.0, v[0]) for k, v in r1.items() if k[0] == first and "objective" in v[1]]
        if rows:
            lb = max(r[0] for r in rows)
            todo += [(first, s) for obj, gp, s in sorted(rows, key=lambda r: -(r[0] + r[1])) if obj + gp >= lb][:12]
    with ProcessPoolExecutor(max_workers=a.refine_workers, initializer=init, initargs=initargs) as ex:
        r2 = list(ex.map(solve, [(s, a.refine_secs, a.refine_gap) for _, s in todo]))
    refined = {(first, key(s)): r for (first, s), (_, r) in zip(todo, r2, strict=True)}
    print("stage 2 done", round(time.time() - t_all), "s;", len(refined), "refined", flush=True)
    for first in res["actions"]:
        sols = []
        for k, (s, r1r) in r1.items():
            if k[0] != first or "objective" not in r1r:
                continue
            r = refined.get(k) if refined.get(k, {}).get("objective") is not None else r1r
            sols.append({"schedule": s, "stage": 2 if r is not r1r else 1, **{x: r.get(x) for x in ("objective", "dual_bound", "bound_gap_points", "optimality", "wall", "weeks")}})
        sols.sort(key=lambda z: -z["objective"])
        ub = max(z["objective"] + (z["bound_gap_points"] or 0.0) for z in sols)
        res["actions"][first].update({"best_lower_bound": sols[0]["objective"], "upper_bound_of_solved_set": ub, "upper_bound_with_screening_allowance": ub + INTERACTION_ALLOWANCE,
                                      "best": sols[0], "top5": [{k: z[k] for k in ("schedule", "objective", "bound_gap_points", "stage")} for z in sols[:5]],
                                      "n_solved": len(sols), "n_refined": sum(1 for z in sols if z["stage"] == 2)})
    acts = list(res["actions"])
    res["separation_LB_minus_UB_solved_set"] = {f"{x} over {y}": res["actions"][x]["best_lower_bound"] - res["actions"][y]["upper_bound_of_solved_set"] for x in acts for y in acts if x != y}
    if a.paired and "none" in acts and "fh" in acts:
        try:
            import numpy as np

            from elitefpl.models.simulate import simulate_players

            wn, wf = res["actions"]["none"]["best"]["weeks"][0], res["actions"]["fh"]["best"]["weeks"][0]
            ids = sorted(set(wn["xi_ids"]) | set(wf["xi_ids"]))
            sims = simulate_players(proj, ids, weeks[0], snap.scoring, n=20000, seed=11)

            def total(w):  # static eleven with the captain doubled; automatic substitutions ignored (stated)
                return sims[w["xi_ids"]].sum(axis=1) + sims[w["captain_id"]]

            dfh = total(wf) - total(wn)
            res["paired_first_gameweek"] = {"n": int(len(dfh)), "mc_mean_fh_minus_none": float(dfh.mean()), "mc_sd_of_difference": float(dfh.std()), "p_fh_ahead": float((dfh > 0).mean()),
                                            "quantiles_5_50_95": [float(np.quantile(dfh, q)) for q in (0.05, 0.5, 0.95)], "mc_mean_fh": float(total(wf).mean()), "mc_mean_none": float(total(wn).mean()),
                                            "note": "structural-model Monte Carlo with shared team goals-against; static elevens, captain doubled, no automatic substitutions; its means are structural, the study's objective uses the ensemble"}
        except Exception as err:  # noqa: BLE001 - reported, never fatal
            res["paired_first_gameweek"] = {"error": f"{type(err).__name__}: {err}"}
    res["w_struct"] = a.w_struct
    res["engine"] = a.engine
    res["frozen"] = bool(a.frozen)
    res["wall_seconds"] = round(time.time() - t_all)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"h2_{res['stamp']}{('_' + a.tag) if a.tag else ''}.json"
    path.write_text(json.dumps(res, indent=1, default=_js))
    for first in acts:
        r = res["actions"][first]
        print(f"{first:5s} LB {r['best_lower_bound']:.2f}  UB(solved) {r['upper_bound_of_solved_set']:.2f}  best {r['best']['schedule']}")
    print("wrote", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
