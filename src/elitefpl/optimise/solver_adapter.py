"""Bridge between elite-fpl projections / squad state and the vendored open-fpl-solver MILP."""

from __future__ import annotations

import contextlib
import copy
import io
import logging
import time
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from elitefpl.data.myteam import SquadState
from elitefpl.models.xp import Projection
from elitefpl.optimise.vendor.open_fpl_solver.solver import solve_multi_period_fpl

log = logging.getLogger(__name__)

# Upstream defaults (data/comprehensive_settings.json) with elite-fpl choices noted.
DEFAULT_OPTIONS: dict = {
    "horizon": 8,
    "objective": "decay",
    "decay_base": 0.9,
    "ft_value": 1.5,
    "ft_value_list": {"2": 2, "3": 1.6, "4": 1.3, "5": 1.1},
    "bench_weights": {"0": 0.03, "1": 0.21, "2": 0.06, "3": 0.002},
    "vcap_weight": 0.1,
    "ft_use_penalty": 0.2,
    "itb_value": 0.08,
    "itb_loss_per_transfer": 0,
    "no_transfer_last_gws": 2,
    "weekly_hit_limit": 1,  # upstream default 0; we allow one -4 per GW and let the objective decide
    "hit_cost": 4,
    "secs": 240,
    "gap": 0.0,
    "chip_limits": {"bb": 0, "wc": 0, "fh": 0, "tc": 0},
    "use_wc": [], "use_bb": [], "use_fh": [], "use_tc": [],
    "allowed_chip_gws": {"bb": [], "wc": [], "fh": [], "tc": []},
    "forced_chip_gws": {"bb": [], "wc": [], "fh": [], "tc": []},
    "no_chip_gws": [],
    "booked_transfers": [],
    "banned": [], "locked": [],
    "max_defenders_per_team": 3,
    "num_iterations": 1,
    "iteration_criteria": "this_gw_transfer_in_out",
    "iteration_difference": 1,
    "report_decay_base": [0.85, 1.0],
    "verbose": False,
}


class SolverError(RuntimeError):
    """The MILP returned no feasible solution (e.g. time limit reached before an incumbent was found)."""


def optimality_label(diag: dict | None, tol: float = 1e-6) -> str:
    """What the solver can actually claim about a plan.

    ``optimal``       HiGHS proved optimality (relative gap <= tol): the objective cannot be improved.
    ``within_gap``    HiGHS stopped at its requested gap: within ``mip_gap`` (a fraction) of the best possible objective.
    ``time_limited``  the time limit was reached: the plan is the best incumbent found; only ``bound_gap_points`` is guaranteed.
    ``unknown``       no diagnostics were recorded (older runs, or another solver backend).
    A plan is never described as globally optimal unless the label is ``optimal``."""
    if not diag or "status" not in diag or str(diag.get("status", "")).startswith("unavailable"):
        return "unknown"
    gap = diag.get("mip_gap", float("nan"))
    known = gap == gap and gap < 1e9
    if known and gap <= tol:
        return "optimal"
    if known and gap <= float(diag.get("requested_gap", 0.0)) + 1e-9:
        return "within_gap"  # the requested gap was reached (even if the clock ran out in the same instant)
    if diag.get("time_limit_hit"):
        return "time_limited"
    return "within_gap" if str(diag.get("status", "")).lower() == "optimal" else "unknown"


@dataclass
class GWPlan:
    gw: int
    chip: str | None
    transfers_in: list[int]
    transfers_out: list[int]
    lineup: list[int]
    bench: list[int]  # ordered: [GK, 1st, 2nd, 3rd]
    captain: int
    vice_captain: int
    triple_captain: bool
    free_transfers: int
    hits: int
    itb_after: float
    xp_lineup: float  # includes captain multiplier


@dataclass
class PlanResult:
    horizon: int
    gws: list[int]
    plans: list[GWPlan]
    objective: float
    total_xp: float
    picks: pd.DataFrame
    options: dict
    solve_seconds: float
    label: str = ""
    notes: list[str] = field(default_factory=list)
    diagnostics: dict = field(default_factory=dict)  # Stage 4 (S4.3): HiGHS status, dual bound and gap of this solve

    @property
    def optimality(self) -> str:
        return optimality_label(self.diagnostics)

    @property
    def first(self) -> GWPlan:
        return self.plans[0]


def _player_pool(proj: Projection, squad: SquadState, gws: list[int], options: dict) -> pd.DataFrame:
    w = proj.players.copy()
    pts = [f"{g}_Pts" for g in gws]
    mins = [f"{g}_xMins" for g in gws]
    w["total_ev"] = w[pts].sum(axis=1)
    w["total_min"] = w[mins].sum(axis=1)
    keep = set(squad.element_ids) | set(options.get("locked", [])) | {
        bt.get("transfer_in") for bt in options.get("booked_transfers", []) if bt.get("transfer_in")}
    k_top = options.get("topk_per_position")
    if k_top and "element_type" in w.columns:  # Stage 3 (S3.8) shortcut: the best k per position by expected points and by expected points per price, plus the current squad
        sel = set(keep)
        evpp_all = w["total_ev"] / w["price"]
        for _, g in w.groupby("element_type"):
            sel |= set(g.nlargest(k_top, "total_ev").index) | set(evpp_all[g.index].nlargest(k_top).index)
        return w[w.index.isin(sel) & ~(w.index.isin(set(options.get("pool_exclude", [])) - keep))].copy()
    xmin_lb = options.get("xmin_lb", 40 * len(gws))
    top_cut = w["total_ev"].quantile(1 - options.get("keep_top_ev_percent", 5) / 100)
    mask = (w["total_min"] >= xmin_lb) | w.index.isin(keep) | (w["total_ev"] >= top_cut)
    pool = w[mask].copy()
    evpp = pool["total_ev"] / pool["price"]
    cutoff = evpp.quantile(options.get("ev_per_price_cutoff", 30) / 100)
    pool = pool[(evpp > cutoff) | pool.index.isin(keep) | (pool["total_ev"] >= top_cut)]
    drop = set(options.get("pool_exclude", [])) - keep  # Stage 10: dominance pruning chosen by the caller; owned, locked and booked players are never dropped
    return pool[~pool.index.isin(drop)]


def build_solver_data(proj: Projection, squad: SquadState, bootstrap: dict, gws: list[int], options: dict) -> dict:
    pool = _player_pool(proj, squad, gws, options)
    teams = pd.DataFrame(bootstrap["teams"])
    type_data = pd.DataFrame(bootstrap["element_types"]).set_index("id")
    elements = pd.DataFrame(bootstrap["elements"]).set_index("id")
    team_name = teams.set_index("id")["name"].to_dict()
    md = pd.DataFrame(index=pool.index)
    md["element_type"] = elements.loc[pool.index, "element_type"].astype(int)
    md["Pos"] = md["element_type"].map({1: "G", 2: "D", 3: "M", 4: "F"})
    md["name"] = elements.loc[pool.index, "team"].map(team_name)
    md["web_name"] = elements.loc[pool.index, "web_name"]
    md["now_cost"] = elements.loc[pool.index, "now_cost"].astype(int)
    md["ID"] = md.index
    for g in gws:
        md[f"{g}_Pts"] = pool[f"{g}_Pts"].astype(float).round(4)
        md[f"{g}_xMins"] = pool[f"{g}_xMins"].astype(float).round(1)
    md["total_ev"] = md[[f"{g}_Pts" for g in gws]].sum(axis=1)
    md = md.sort_values("total_ev", ascending=False)
    md.index.name = "id_x"

    buy_price = (md["now_cost"] / 10).to_dict()
    sell_price = {p.element: p.selling_price / 10 for p in squad.picks}
    price_modified = [p.element for p in squad.picks if abs(buy_price[p.element] - sell_price[p.element]) > 1e-9]
    team_of = elements["team"].to_dict()
    counts: dict[int, int] = {}
    for p in squad.picks:
        counts[team_of[p.element]] = counts.get(team_of[p.element], 0) + 1
    home_rows = proj.detail[proj.detail["is_home"] == 1].drop_duplicates("fixture")
    fixtures = [{"gw": int(f.event), "home": team_name[f.team], "away": team_name[f.opp]} for f in home_rows.itertuples()]
    return {
        "merged_data": md,
        "team_data": teams,
        "my_data": {"picks": [{"element": p.element, "selling_price": p.selling_price} for p in squad.picks],
                    "chips": [], "transfers": {"bank": squad.bank, "limit": squad.free_transfers, "made": 0}},
        "type_data": type_data,
        "next_gw": gws[0],
        "initial_squad": squad.element_ids,
        "sell_price": sell_price,
        "buy_price": buy_price,
        "price_modified_players": price_modified,
        "itb": squad.bank / 10,
        "ft": squad.free_transfers,
        "ft_base": squad.free_transfers,
        "fixtures": fixtures,
        "max_players_from_team": max(counts.values(), default=0),
    }


def run_solver(proj: Projection, squad: SquadState, bootstrap: dict, horizon: int, label: str = "",
               overrides: dict | None = None) -> PlanResult:
    gws = [g for g in proj.gws[:horizon]]
    options = copy.deepcopy(DEFAULT_OPTIONS)
    options.update(copy.deepcopy(overrides or {}))
    options["horizon"] = len(gws)
    if len(gws) <= options.get("no_transfer_last_gws", 0):
        options["no_transfer_last_gws"] = 0
    data = build_solver_data(proj, squad, bootstrap, gws, options)
    t0 = time.time()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        solutions = solve_multi_period_fpl(data, options)
    secs = time.time() - t0
    if not solutions or solutions[0]["picks"] is None or len(solutions[0]["picks"]) == 0:
        raise SolverError(f"{label or 'solve'}: no feasible solution within {options.get('secs')}s")
    sol = solutions[0]
    picks = sol["picks"]
    plans = []
    for g in gws:
        wk = picks[picks["week"] == g]
        sq = wk[wk["squad"] == 1]
        lineup = sq[sq["lineup"] == 1]["id"].astype(int).tolist()
        bench = sq[sq["bench"] >= 0].sort_values("bench")["id"].astype(int).tolist()
        cap = int(wk[wk["captain"] == 1]["id"].iloc[0])
        vc = int(wk[wk["vicecaptain"] == 1]["id"].iloc[0])
        st = sol["statistics"][g]
        plans.append(GWPlan(
            gw=g, chip=st.get("chip"),
            transfers_in=wk[wk["transfer_in"] == 1]["id"].astype(int).tolist(),
            transfers_out=wk[wk["transfer_out"] == 1]["id"].astype(int).tolist(),
            lineup=lineup, bench=bench, captain=cap, vice_captain=vc,
            triple_captain=bool((wk["chip"] == "TC").any()),
            free_transfers=int(round(st["ft"])), hits=int(round(st.get("pt", 0))),
            itb_after=float(st["itb"]), xp_lineup=float(st["xP"]),
        ))
    res = PlanResult(horizon=len(gws), gws=gws, plans=plans, objective=float(sol["score"]),
                     total_xp=float(sol["total_xp"]), picks=picks, options=options, solve_seconds=secs, label=label,
                     diagnostics=dict(sol.get("solver") or {}))
    d = res.diagnostics
    log.info("solve %s (h=%d) %.1fs obj=%.2f [%s%s]", label, len(gws), secs, res.objective, res.optimality,
             f", gap {100 * d['mip_gap']:.2f}%, bound +{d['bound_gap_points']:.2f}" if d.get("mip_gap") == d.get("mip_gap") and "mip_gap" in d and d["mip_gap"] < 1e9 else "")
    return res


def squad_after(plan: PlanResult, gw_index: int = 0) -> list[int]:
    p = plan.plans[gw_index]
    return p.lineup + p.bench


def expected_points_of_lineup(proj: Projection, lineup: list[int], captain: int, gw: int, multiplier: int = 2) -> float:
    pts = proj.players[f"{gw}_Pts"]
    return float(sum(pts.get(i, 0.0) for i in lineup) + (multiplier - 1) * pts.get(captain, 0.0))


def best_xi_for_squad(proj: Projection, squad_ids: list[int], gw: int) -> tuple[list[int], list[int], int, int, float]:
    """Exact best legal XI for a fixed 15 (enumerating the 8 formations is trivial)."""
    w = proj.players.loc[squad_ids]
    pts = w[f"{gw}_Pts"].astype(float)
    by_pos = {et: pts[w["element_type"] == et].sort_values(ascending=False) for et in (1, 2, 3, 4)}
    best = None
    for d in range(3, 6):
        for m in range(2, 6):
            f = 10 - d - m
            if not 1 <= f <= 3:
                continue
            if len(by_pos[2]) < d or len(by_pos[3]) < m or len(by_pos[4]) < f:
                continue
            xi = [by_pos[1].index[0]] + list(by_pos[2].index[:d]) + list(by_pos[3].index[:m]) + list(by_pos[4].index[:f])
            val = pts[xi].sum()
            if best is None or val > best[0]:
                best = (val, xi)
    _, xi = best
    order = pts[xi].sort_values(ascending=False)
    cap, vc = int(order.index[0]), int(order.index[1])
    bench_out = [i for i in squad_ids if i not in xi]
    gk_bench = [i for i in bench_out if w.at[i, "element_type"] == 1]
    rest = sorted([i for i in bench_out if w.at[i, "element_type"] != 1], key=lambda i: -pts[i])
    total = float(pts[xi].sum() + pts[cap])
    return [int(i) for i in xi], [int(i) for i in gk_bench + rest], cap, vc, total


def np_round(x, n=2):
    return float(np.round(x, n))
