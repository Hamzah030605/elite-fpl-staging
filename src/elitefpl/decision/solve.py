"""Solver jobs for the decision pipeline: one engine, one fixed chip schedule, optional forced first-week transfers (read-only; frozen inputs).

The settings are those of the validated GW14 chip study (scripts/v7/h2_chip_first_action.py via optimise.chips.solve_fixed_schedule): undiscounted regular objective, the
production solver options and pool policy, HiGHS gap 0.5% / 120 s for screening and 0.05% / 600 s for refinement.
"""

from __future__ import annotations

import copy
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from elitefpl.decision import engines as E
from elitefpl.decision.evalx import EngineSet
from elitefpl.optimise.chips import CHIP_KEYS, available_chip_windows, pool_for_horizon
from elitefpl.optimise.solver_adapter import run_solver

_G: dict = {}


def init(bundle_path: str, engines_dir: str) -> None:
    b = E.load_bundle(Path(bundle_path))
    frame, players = E.load(Path(engines_dir))
    _G.update(bundle=b, es=EngineSet(frame, players), cache={})


def proj_for_engine(eng: str):
    """A Projection whose {t}_Pts are one engine's forecasts (control, d4, struct and ridge are the pipeline's own objects; the rest are rebuilt from the engine matrix)."""
    if eng in _G["cache"]:
        return _G["cache"][eng]
    b, es = _G["bundle"], _G["es"]
    if eng in ("control", "d4", "struct", "ridge"):
        p = b[eng]
    else:
        p = copy.deepcopy(b["control"])
        for t in p.gws:
            if t in es.weeks:
                v = es.vec(eng, t)
                p.players[f"{t}_Pts"] = v.reindex(p.players.index).fillna(0.0).to_numpy()
    _G["cache"][eng] = p
    return p


def serialise(r, names: dict[int, str]) -> dict:
    d = r.diagnostics
    return {"objective": float(r.objective), "total_xp": float(r.total_xp), "optimality": r.optimality, "dual_bound": d.get("dual_bound"), "bound_gap_points": d.get("bound_gap_points"),
            "status": d.get("status"), "solve_seconds": float(r.solve_seconds),
            "weeks": [{"gw": p.gw, "chip": p.chip, "hits": int(p.hits), "free_transfers": int(p.free_transfers), "itb_after": float(p.itb_after), "xp_lineup": float(p.xp_lineup),
                       "captain": int(p.captain), "vice": int(p.vice_captain), "in": [int(x) for x in p.transfers_in], "out": [int(x) for x in p.transfers_out],
                       "in_names": [names.get(int(x)) for x in p.transfers_in], "out_names": [names.get(int(x)) for x in p.transfers_out],
                       "xi_ids": [int(x) for x in p.lineup], "bench_ids": [int(x) for x in p.bench]} for p in r.plans]}


def run_job(job: dict) -> dict:
    """job: id, engine, forced {chip: gw}, horizon, secs, gap, and optionally num_transfers, booked [{gw, transfer_in, transfer_out}], only_booked, locked, banned, locked_next, banned_next,
    weekly_hit_limit."""
    t0 = time.time()
    b = _G["bundle"]
    state, boot = b["state"], b["bootstrap"]
    names = {e["id"]: e["web_name"] for e in boot["elements"]}
    try:
        proj = proj_for_engine(job["engine"])
        h = int(job.get("horizon", 5))
        gws = proj.gws[:h]
        win = available_chip_windows(state)
        forced = job.get("forced", {})
        ov = {"objective": "regular", "secs": int(job.get("secs", 120)), "gap": float(job.get("gap", 0.005)), **(pool_for_horizon(h)),
              "chip_limits": {c: (1 if c in forced else 0) for c in CHIP_KEYS},
              "forced_chip_gws": {c: ([forced[c]] if c in forced else []) for c in CHIP_KEYS},
              "allowed_chip_gws": {c: [g for g in gws if win[c][0] <= g <= win[c][1]] for c in forced},
              "booked_transfers": [{"gw": gws[0], **x} if "gw" not in x else x for x in job.get("booked", [])]}
        if job.get("only_booked"):
            ov["only_booked_transfers"] = True
        if job.get("num_transfers") is not None:
            ov["num_transfers"] = int(job["num_transfers"])
        for src, dst in (("locked", "locked"), ("banned", "banned"), ("locked_next", "locked_next_gw"), ("banned_next", "banned_next_gw")):
            if job.get(src):
                ov[dst] = [int(x) for x in job[src]]
        if job.get("weekly_hit_limit") is not None:
            ov["weekly_hit_limit"] = int(job["weekly_hit_limit"])
        r = run_solver(proj, state, boot, horizon=h, label=job["id"], overrides=ov)
        return {"id": job["id"], "job": {k: v for k, v in job.items() if k != "id"}, **serialise(r, names), "wall": round(time.time() - t0, 1)}
    except Exception as err:  # noqa: BLE001 - reported, never fatal
        return {"id": job["id"], "job": {k: v for k, v in job.items() if k != "id"}, "error": f"{type(err).__name__}: {str(err)[:300]}", "wall": round(time.time() - t0, 1)}


def run_jobs(jobs: list[dict], bundle_path: Path, engines_dir: Path, workers: int = 3, log=None) -> list[dict]:
    """Solve every job (in order of the list), ``workers`` at a time; each result is returned even when its solve failed."""
    out: list[dict] = []
    with ProcessPoolExecutor(max_workers=workers, initializer=init, initargs=(str(bundle_path), str(engines_dir))) as ex:
        for i, r in enumerate(ex.map(run_job, jobs), 1):
            out.append(r)
            if log:
                log(f"{i}/{len(jobs)} {r['id']}: " + (f"obj {r['objective']:.2f} gap {r.get('bound_gap_points')} {r['wall']}s" if "objective" in r else r["error"]))
    return out
