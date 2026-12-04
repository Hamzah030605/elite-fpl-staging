"""Per-gameweek Free Hit evaluation.

The joint multi-period Free Hit MILP carries a second full squad matrix (one binary per player per gameweek), so
the 11-GW solve repeatedly fails to find any incumbent within its time limit. A Free Hit week is by construction
independent of every other week (the squad reverts afterwards), so its value is exactly a *single-period* problem:

    gain(g) = best 15-man squad affordable for the current squad's sell value, scored for GW g only
              - the best XI of the current squad in GW g

Each solve is one period, so it finishes in seconds. This ignores any transfers the manager would make before GW g
(the comparison is "Free Hit now-squad vs keep now-squad"), which is the right yardstick for deciding *which week*.
"""

from __future__ import annotations

import copy
import itertools
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass

from elitefpl.data.myteam import SquadState
from elitefpl.models.xp import Projection
from elitefpl.optimise.solver_adapter import SolverError, best_xi_for_squad, run_solver


@dataclass
class FreeHitWeek:
    gw: int
    fh_xp: float  # best Free Hit squad, XI + captain doubling
    keep_xp: float  # best XI of the current squad, XI + captain doubling
    gain: float
    chip: str | None
    solve_seconds: float


def single_gw_projection(proj: Projection, gw: int) -> Projection:
    p = copy.copy(proj)
    p.gws = [gw]
    return p


def free_hit_scan(proj: Projection, state: SquadState, bootstrap: dict, gws: list[int] | None = None,
                  secs: int = 60, gap: float = 0.0) -> tuple[list[FreeHitWeek], list[str]]:
    """Return (weeks, failures). A week whose solve fails is reported, never raised."""
    weeks: list[FreeHitWeek] = []
    failures: list[str] = []
    for g in (gws or list(proj.gws)):
        try:
            res = run_solver(single_gw_projection(proj, g), state, bootstrap, horizon=1, label=f"fh{g}",
                             overrides={"secs": secs, "gap": gap, "objective": "regular", **REBUILD_POOL,
                                        "chip_limits": {"bb": 0, "wc": 0, "fh": 1, "tc": 0},
                                        "forced_chip_gws": {"bb": [], "wc": [], "fh": [g], "tc": []}})
        except SolverError as err:
            failures.append(f"fh{g}: {err}")
            continue
        gp = res.first
        fh_xp = gp.xp_lineup
        _, _, _, _, keep_xp = best_xi_for_squad(proj, state.element_ids, g)
        weeks.append(FreeHitWeek(gw=g, fh_xp=fh_xp, keep_xp=keep_xp, gain=fh_xp - keep_xp, chip=gp.chip,
                                 solve_seconds=res.solve_seconds))
    return weeks, failures


# --------------------------------------------------------------------------- coordinated chip schedules
#
# A joint solve that leaves chip *timing* free never converged (it ran for 47 minutes against a 280 s limit and
# returned nothing). Pinning every chip to one gameweek turns the same MILP into a 2-5 second problem, so the
# search is done outside the solver: value each chip by week, then solve every all-chips combination built from
# each chip's best weeks (every solve respects "one chip per GW" and "all four used inside their window").

CHIP_KEYS = ("wc", "fh", "tc", "bb")
_CHIP_NAMES = {"wc": "wildcard", "fh": "freehit", "tc": "3xc", "bb": "bboost"}


def available_chip_windows(state: SquadState) -> dict[str, tuple[int, int]]:
    """{chip: (first_gw, last_gw)} for the chip of each kind that can be played now."""
    out = {}
    for c, nm in _CHIP_NAMES.items():
        for st in state.chips:
            if st.name == nm and st.available_now:
                out[c] = (st.start_event, st.stop_event)
    return out


# Player-pool policy. Pruning (the production default) was validated as lossless for ordinary weekly transfers on today's
# squad at horizons 1/3/5/8, but it cost up to 0.77 objective points (0.5%) when the whole squad is rebuilt from scratch.
# Wildcard and Free Hit problems are rebuilds, so they use the unrestricted pool.
REBUILD_POOL = {"ev_per_price_cutoff": 0, "keep_top_ev_percent": 100, "xmin_lb": -1}
# Stage 3 (S3.8) measured the limit of that rule: a seven-week rebuild over all 675 players solves in 14 s and gains 0.15% over the pruned pool, but an
# eleven-week one found no feasible plan in 600 s on a quiet machine, while the pruned pool solved it in 137 s and every larger pool did worse inside the limit
# (top-60: 318 s, top-80: hit the limit). Unrestricted pools are therefore used only up to this horizon.
UNRESTRICTED_MAX_HORIZON = 8


def pool_for_horizon(horizon: int) -> dict:
    return REBUILD_POOL if horizon <= UNRESTRICTED_MAX_HORIZON else {}


def solve_fixed_schedule(proj: Projection, state: SquadState, bootstrap: dict, forced: dict[str, int], horizon: int,
                         booked: list[dict] | None = None, secs: int = 120, gap: float = 0.005, pool: dict | None = None):
    gws = proj.gws[:horizon]
    windows = available_chip_windows(state)
    ov = {"objective": "regular", "secs": secs, "gap": gap, **(pool_for_horizon(horizon) if pool is None else pool),
          "chip_limits": {c: (1 if c in forced else 0) for c in CHIP_KEYS},
          "forced_chip_gws": {c: ([forced[c]] if c in forced else []) for c in CHIP_KEYS},
          "allowed_chip_gws": {c: [g for g in gws if windows[c][0] <= g <= windows[c][1]] for c in forced},
          "booked_transfers": booked or []}
    return run_solver(proj, state, bootstrap, horizon=horizon, label="sched " + _key(forced), overrides=ov)


def _key(forced: dict[str, int]) -> str:
    return " ".join(f"{c.upper()}{forced[c]}" for c in CHIP_KEYS if c in forced) or "no chips"


def _sched_job(args):
    proj, state, bootstrap, forced, horizon, booked, secs = args
    try:
        r = solve_fixed_schedule(proj, state, bootstrap, forced, horizon, booked, secs)
    except Exception as err:  # noqa: BLE001 - reported, never fatal
        return forced, None, f"{type(err).__name__}: {err}"
    return forced, {"objective": r.objective, "total_xp": r.total_xp, "optimality": r.optimality, "solver": r.diagnostics,
                    "weeks": [{"gw": p.gw, "chip": p.chip, "n_in": len(p.transfers_in), "hits": p.hits,
                               "captain": p.captain, "in": p.transfers_in, "out": p.transfers_out} for p in r.plans]}, None


def chip_schedule_search(proj: Projection, state: SquadState, bootstrap: dict, horizon: int | None = None,
                         top_k: int = 3, extra_wc_weeks: tuple[int, ...] = (), booked: list[dict] | None = None,
                         workers: int = 4, secs: int = 120, top_n: int = 10) -> dict:
    """Value every available chip by week, then solve all-chips-used schedules built from each chip's best weeks."""
    windows = available_chip_windows(state)
    chips = [c for c in CHIP_KEYS if c in windows]
    if not chips:
        return {"chips": [], "note": "no first-half chips available"}
    last = max(w[1] for w in windows.values())
    horizon = horizon or len([g for g in proj.gws if g <= last])
    weeks = [g for g in proj.gws[:horizon]]
    jobs_args = lambda fs: [(proj, state, bootstrap, f, horizon, booked, secs) for f in fs]  # noqa: E731
    failures: list[str] = []
    with ProcessPoolExecutor(max_workers=workers) as ex:
        base = list(ex.map(_sched_job, jobs_args([{}])))[0]
        if base[1] is None:
            return {"chips": chips, "failures": [base[2]], "note": "baseline solve failed"}
        base_obj = base[1]["objective"]
        diags = [(base[1]["optimality"], base[1]["solver"])]
        singles = [{c: w} for c in chips for w in weeks if windows[c][0] <= w <= windows[c][1]]
        gain: dict[tuple[str, int], float] = {}
        for f, r, err in ex.map(_sched_job, jobs_args(singles)):
            (c, w), = f.items()
            gain[(c, w)] = r["objective"] - base_obj if r else float("nan")
            if r:
                diags.append((r["optimality"], r["solver"]))
            if err:
                failures.append(f"{_key(f)}: {err}")
        k = top_k
        while True:  # widen each chip's candidate weeks until a one-chip-per-week assignment exists
            cand = {}
            for c in chips:
                ws = sorted((w for (cc, w) in gain if cc == c and gain[(cc, w)] == gain[(cc, w)]), key=lambda w: -gain[(c, w)])
                extra = {w for w in extra_wc_weeks if w in weeks and windows["wc"][0] <= w <= windows["wc"][1]} if c == "wc" else set()
                cand[c] = sorted(set(ws[:k]) | extra)  # only weeks that exist in the horizon and chip window
            combos = [dict(zip(chips, ws, strict=True)) for ws in itertools.product(*[cand[c] for c in chips])
                      if len(set(ws)) == len(chips)]
            if combos or k >= len(weeks):
                break
            k += 1
        solved = []
        for f, r, err in ex.map(_sched_job, jobs_args(combos)):
            if r:
                diags.append((r["optimality"], r["solver"]))
                solved.append({"weeks_by_chip": f, "objective": r["objective"], "total_xp": r["total_xp"], "optimality": r["optimality"],
                               "gain": r["objective"] - base_obj, "weeks": r["weeks"]})
            else:
                failures.append(f"{_key(f)}: {err}")
    solved.sort(key=lambda s: -s["objective"])
    best_by_wc = {}
    for s in solved:
        w = s["weeks_by_chip"].get("wc")
        best_by_wc.setdefault(w, s)
    return {"chips": chips, "horizon": horizon, "base_objective": base_obj,
            "single_chip_gain": {f"{c}{w}": v for (c, w), v in gain.items()},
            "schedules": solved[:top_n], "best_by_wildcard_week": {str(k): v for k, v in best_by_wc.items()},
            "n_solved": len(solved), "n_failed": len(failures), "failures": failures[:5], "solver_summary": solver_summary(diags)}


def solver_summary(diags: list[tuple[str, dict]]) -> dict:
    """Counts of what the solver could prove across a batch of solves, and the largest remaining bound gap (objective points)."""
    labels = [d[0] for d in diags]
    gaps = [d[1].get("bound_gap_points") for d in diags if d[1] and d[1].get("bound_gap_points") is not None]
    finite = [g for g in gaps if g == g and g < 1e9]
    return {"n": len(diags), **{k: labels.count(k) for k in ("optimal", "within_gap", "time_limited", "unknown")},
            "max_bound_gap_points": max(finite) if finite else None, "gap_requested": None}
