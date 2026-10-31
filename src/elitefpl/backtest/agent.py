"""Season agent: an independent manager that plays a whole FPL season with the real decision pipeline.

Rules of the experiment (no look-ahead):
* GW1 squad is chosen before the season with £100m using only pre-season information
  (prices, fixtures, last season's player and team data).
* Before every deadline k the agent sees only matches with event < k, the GW-k price list and its own
  squad/bank/free transfers. It projects points (structural model + form model trained on *earlier
  seasons only*), solves transfers / XI / captain / bench with the MILP, and decides chips with fixed rules.
* The week is then scored with the real FPL points: auto-subs, vice-captain fallback, Bench Boost,
  Triple Captain, -4 per extra transfer, selling-price rule, free-transfer banking (cap 5, chip weeks
  preserve the bank). Free Hit squads revert the following week.
Known handicap: historical injury news is not archived, so the agent cannot see pre-deadline injury flags.
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.backtest.history import SeasonData, label, prev_season
from elitefpl.backtest.policy import realised_points
from elitefpl.data.myteam import Pick, SquadState, selling_price
from elitefpl.features.team_strength import match_table
from elitefpl.models.learned import RIDGE_FEATURES, apply_ensemble, fit_form_model
from elitefpl.models.xp import project
from elitefpl.optimise.solver_adapter import SolverError, run_solver

log = logging.getLogger(__name__)
OUT_DIR = config.PROCESSED_DIR / "agent"
CHIP_WINDOWS = {"wc": [(2, 19), (20, 38)], "fh": [(2, 19), (20, 38)], "bb": [(1, 19), (20, 38)], "tc": [(1, 19), (20, 38)]}
# Staggered "last chance" weeks so chips never expire unused (only one chip can be played per gameweek).
LAST_CHANCE_OFFSET = {"wc": 3, "tc": 2, "bb": 1, "fh": 0}


@dataclass
class AgentConfig:
    horizon: int = 5
    hit_limit: int = 1
    use_chips: bool = True
    wc_gain: float = 12.0  # decayed objective points over the horizon (bar includes option value of waiting)
    fh_gain: float = 12.0  # expected points in that single gameweek; only in blank/double gameweeks
    chip_spike: float = 1.15  # BB/TC fire only on a 15% spike over the typical remaining week (or last chance)
    afcon_topup_gw: int | None = None  # 2025/26 rule: free transfers topped up to 5 before this GW
    secs: int = 40


@dataclass
class AgentState:
    squad: list[int] = field(default_factory=list)
    purchase: dict[int, int] = field(default_factory=dict)
    bank: int = 1000
    ft: int = 0
    chips_used: dict[str, list[int]] = field(default_factory=lambda: {c: [] for c in CHIP_WINDOWS})


def prior_matches(season: str, teams_now: pd.DataFrame) -> pd.DataFrame | None:
    """Previous season's team-level match table mapped onto this season's team ids, placed before GW1.
    Promoted clubs inherit the rows of the relegated clubs (the standard 'promoted ~ relegated' prior)."""
    ps = prev_season(season)
    try:
        prev = SeasonData(ps)
        snap = prev.snapshot(39)
    except FileNotFoundError:
        return None
    m = match_table(snap.player_gw, snap.fixtures)
    old_names = prev.teams.set_index("id")["name"].to_dict()
    new_ids = teams_now.set_index("name")["id"].to_dict()
    mapping = {tid: new_ids[n] for tid, n in old_names.items() if n in new_ids}
    relegated = [t for t in old_names if t not in mapping]
    promoted = [t for t in teams_now["id"] if t not in mapping.values()]
    pts = m.assign(p=np.select([m.goals_for > m.goals_against, m.goals_for == m.goals_against], [3, 1], 0)).groupby("team")["p"].sum()
    relegated = sorted(relegated, key=lambda t: -pts.get(t, 0))
    for old, new in zip(relegated, sorted(promoted), strict=False):
        mapping[old] = new
    m = m[m["team"].isin(mapping) & m["opp"].isin(mapping)].copy()
    m["team"] = m["team"].map(mapping)
    m["opp"] = m["opp"].map(mapping)
    m["event"] = m["event"] - 39  # GW38 -> -1 ... GW1 -> -38
    return m


def form_model_for(season: str) -> dict | None:
    """Form (ridge) model trained only on backtest rows from seasons strictly before ``season``."""
    bt = config.PROCESSED_DIR / "backtest" / "forecasts_all.parquet"
    if not bt.exists():
        return None
    rows = pd.read_parquet(bt)
    rows = rows[rows["season"] < season]
    return fit_form_model(rows, features=RIDGE_FEATURES) if len(rows) > 5000 else None


def _state_obj(st: AgentState, el: pd.DataFrame, next_event: int) -> SquadState:
    picks = [Pick(element=p, element_type=int(el.at[p, "element_type"]), purchase_price=st.purchase[p],
                  selling_price=selling_price(st.purchase[p], int(el.at[p, "now_cost"])), now_cost=int(el.at[p, "now_cost"]),
                  position=i + 1, multiplier=1, is_captain=False, is_vice_captain=False) for i, p in enumerate(st.squad)]
    return SquadState(entry_id=0, team_name="agent", manager_name="", next_event=next_event, based_on_event=next_event - 1,
                      picks=picks, bank=st.bank, bank_replayed=st.bank, squad_value_sell=0, free_transfers=st.ft,
                      free_transfers_derived=True, overall_points=0, overall_rank=None, event_points=0, event_rank=None,
                      chips=[], history=[])


def _solve(proj, state, boot, h, label, overrides, secs):
    """Solve with one retry at a longer time limit; return None if still no feasible solution."""
    for limit in (secs, secs * 3):
        try:
            return run_solver(proj, state, boot, horizon=h, label=label, overrides={**overrides, "secs": limit})
        except SolverError:
            log.warning("solve %s found no solution in %ss", label, limit)
    return None


def _chip_value(pts_g: pd.Series, squad: list[int], chip: str) -> float:
    """Projected value of BB (the four weakest squad players ~ the bench) or TC (best player) in one GW."""
    v = pts_g.reindex(squad).fillna(0)
    return float(v.nsmallest(4).sum() if chip == "bb" else v.max())


def _chip_open(chip: str, k: int, used: dict[str, list[int]]) -> tuple[bool, int]:
    """(available now, last-chance week). From the last-chance week on, an unused chip is forced."""
    for lo, hi in CHIP_WINDOWS[chip]:
        if lo <= k <= hi:
            return (not any(lo <= g <= hi for g in used[chip])), hi - LAST_CHANCE_OFFSET[chip]
    return False, 0


def run_season(season: str, cfg: AgentConfig | None = None, last_gw: int = 38) -> pd.DataFrame:
    cfg = cfg or AgentConfig()
    sd = SeasonData(season)
    act = sd.actual_points()
    meta = form_model_for(season)
    prior = None
    st = AgentState()
    rows = []
    t0 = time.time()
    for k in range(1, last_gw + 1):
        snap = sd.snapshot(k)
        if prior is None:
            prior = prior_matches(season, snap.teams)
        snap.prior_matches = prior
        el = snap.players.set_index("id")
        gws = [g for g in range(k, min(k + max(cfg.horizon, 8), 39))]
        proj = project(snap, gws=gws, as_of_event=k)
        if meta is not None:
            proj = apply_ensemble(proj, snap, meta=meta)
        boot = snap.bootstrap
        base_over = {"secs": cfg.secs, "gap": 0.005, "weekly_hit_limit": cfg.hit_limit}
        chip = None
        if not st.squad:  # GW1: build the squad from scratch, unlimited free changes
            empty = SquadState(entry_id=0, team_name="agent", manager_name="", next_event=k, based_on_event=0, picks=[],
                               bank=1000, bank_replayed=1000, squad_value_sell=1000, free_transfers=0,
                               free_transfers_derived=True, overall_points=0, overall_rank=None, event_points=0,
                               event_rank=None, chips=[], history=[])
            plan = run_solver(proj, empty, boot, horizon=min(cfg.horizon, len(gws)), label=f"gw{k}",
                              overrides={**base_over, "preseason": True, "weekly_hit_limit": None})
            hits_cost, ft_next = 0, 1
        else:
            if cfg.afcon_topup_gw == k:
                st.ft = 5
            state = _state_obj(st, el, k)
            h = min(cfg.horizon, len(gws))
            plan = _solve(proj, state, boot, h, f"gw{k}", base_over, cfg.secs)
            if plan is None:  # keep the team: no transfers this week
                plan = _solve(proj, state, boot, h, f"gw{k}-roll", {**base_over, "num_transfers": 0}, cfg.secs)
            if cfg.use_chips:
                options = []
                wc_ok, wc_end = _chip_open("wc", k, st.chips_used)
                if wc_ok:
                    wc = _solve(proj, state, boot, h, f"wc{k}", {**base_over, "use_wc": [k]}, cfg.secs)
                    gain = (wc.objective - plan.objective) if wc else -np.inf
                    if wc and (gain >= cfg.wc_gain or k >= wc_end):
                        options.append(("wc", gain, wc))
                fh_ok, fh_end = _chip_open("fh", k, st.chips_used)
                if fh_ok:
                    base1 = _solve(proj, state, boot, 1, f"b{k}", base_over, cfg.secs)
                    fh = _solve(proj, state, boot, 1, f"fh{k}", {**base_over, "use_fh": [k]}, cfg.secs)
                    gain = (fh.first.xp_lineup - base1.first.xp_lineup) if (fh and base1) else -np.inf
                    n_fix = int((snap.fixtures["event"] == k).sum())
                    if fh and ((gain >= cfg.fh_gain and n_fix != 10) or k >= fh_end):
                        options.append(("fh", gain, fh))
                if options:
                    chip, _, plan = max(options, key=lambda o: o[1])
            gp = plan.first
            n_tr = len(gp.transfers_in)
            hits_cost = 0 if chip in ("wc", "fh") else 4 * max(n_tr - st.ft, 0)
            ft_next = st.ft if chip in ("wc", "fh") else min(max(st.ft - n_tr, 0) + 1, 5)
        gp = plan.first
        # Bench Boost / Triple Captain: fire when this week is (near) the best remaining week in the window,
        # judged on today's projections for the post-transfer squad - or on the window's last week.
        bb = tc = False
        if cfg.use_chips and chip is None:
            squad_now = gp.lineup + gp.bench
            pts = {g: proj.players[f"{g}_Pts"] for g in gws}
            for c in ("bb", "tc"):
                ok, end = _chip_open(c, k, st.chips_used)
                if not ok:
                    continue
                window = [g for g in gws if g <= end]
                this = (pts[k].reindex(gp.bench).fillna(0).sum() if c == "bb" else pts[k].get(gp.captain, 0.0))
                future = [_chip_value(pts[g], squad_now, c) for g in window if g > k]
                typical = float(np.median(future)) if future else 0.0
                if (future and this >= cfg.chip_spike * typical) or k >= end:
                    if c == "bb":
                        bb = True
                    else:
                        tc = True
            if bb and tc:  # one chip per week: keep the one with the larger expected gain
                tc_gain = pts[k].get(gp.captain, 0.0)
                bb_gain = pts[k].reindex(gp.bench).fillna(0).sum()
                bb, tc = (bb_gain >= tc_gain), (tc_gain > bb_gain)
            chip = "bb" if bb else "tc" if tc else None
        a = act[act["event"] == k].set_index("player_id")
        week_pts = a["points"].to_dict()
        week_min = a["minutes"].to_dict()
        et = el["element_type"].to_dict()
        gross = realised_points(gp.lineup, gp.bench, gp.captain, gp.vice_captain, et, week_pts, week_min,
                                bench_boost=(chip == "bb"), captain_multiplier=3 if chip == "tc" else 2)
        net = gross - hits_cost
        if chip:
            st.chips_used[chip].append(k)
        names = el["web_name"].to_dict()
        rows.append({"season": season, "gw": k, "points": net, "gross": gross, "hits": hits_cost,
                     "transfers": len(gp.transfers_in) if st.squad else 0, "chip": chip or "",
                     "captain": names.get(gp.captain), "captain_pts": week_pts.get(gp.captain, 0.0),
                     "in": ", ".join(names.get(i, str(i)) for i in gp.transfers_in) if st.squad else "(initial squad)",
                     "out": ", ".join(names.get(i, str(i)) for i in gp.transfers_out), "xp_plan": gp.xp_lineup,
                     "squad_value": None})
        # advance state (a Free Hit squad reverts; everything else carries over)
        if chip != "fh":
            new_squad = gp.lineup + gp.bench
            if not st.squad:
                st.purchase = {p: int(el.at[p, "now_cost"]) for p in new_squad}
                st.bank = 1000 - sum(st.purchase.values())
            else:
                for p in gp.transfers_out:
                    st.bank += selling_price(st.purchase.pop(p), int(el.at[p, "now_cost"]))
                for p in gp.transfers_in:
                    st.purchase[p] = int(el.at[p, "now_cost"])
                    st.bank -= int(el.at[p, "now_cost"])
            st.squad = new_squad
        st.ft = ft_next
        log.info("%s GW%d %s pts=%s chip=%s (%.0fs)", season, k, label(season), net, chip, time.time() - t0)
    return pd.DataFrame(rows)


def main(seasons=("2025-26",), use_chips: bool = True) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for s in seasons:
        cfg = AgentConfig(use_chips=use_chips, afcon_topup_gw=16 if s == "2025-26" else None)
        last = int(SeasonData(s).gw["event"].max())
        res = run_season(s, cfg, last_gw=last)
        tag = "chips" if use_chips else "nochips"
        res.to_parquet(OUT_DIR / f"agent_{s}_{tag}.parquet")
        print(json.dumps({"season": s, "chips": use_chips, "gameweeks": len(res), "total": float(res["points"].sum())}))
    return 0
