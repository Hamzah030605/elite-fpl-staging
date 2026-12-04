"""Stage 5, Experiment G: a stochastic *information world* in which decision policies can be compared on identical forecasts.

Why a model world. Real seasons are far too short to separate decision policies that differ by a fraction of a point per gameweek (Stage 1: minimum detectable effect 3-4 points per
gameweek for a season path). A simulated world with a known data-generating process has no such limit, so the effect of the *policy* can be isolated from forecast error: every policy sees
the same forecasts, the same information at each deadline and the same random outcomes (common random numbers). What it cannot do is say whether the forecasts are right; it measures how
much the decision rule leaves on the table *under the forecast model's own beliefs*.

World. Per player and gameweek:
  * announced absence A_{p,t} (injury / suspension flagged before the deadline): a two-state Markov chain, P(fit -> out) = h, P(out -> out) = rho, started in its stationary law;
  * surprise absence S_{p,t} (rotation, late knock): independent, probability ``surprise``, *not* observable before the deadline;
  * points | fit ~ the calibrated empirical distribution of Experiment E with mean m_{p,t} = forecast / (1 - P(absent)); points | absent = 0 and minutes = 0.
Information. At the deadline of week t a policy observes A_{.,s} for s <= t only. Its forecast for week u >= t is m_{p,u} * P(fit_u | A_t) * (1 - surprise), with P(fit_u | A_t) propagated through the chain
(non-anticipativity: nothing about week t+1 or later enters the policy's inputs). Forecast means are otherwise static over the horizon (a stated limitation).
Reward. Exact FPL scoring of the effective XI after automatic substitutions and vice-captain inheritance (``backtest.policy.realised_points``) minus 4 per hit, plus a *common* terminal term (the
policy's expected points of its final squad over the following two weeks) so that end-of-horizon behaviour is not rewarded.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace

import numpy as np
import pandas as pd

from elitefpl.backtest.policy import realised_points
from elitefpl.data.myteam import Pick, SquadState, selling_price
from elitefpl.experiments import mc_calibration as MC
from elitefpl.optimise.solver_adapter import SolverError, best_xi_for_squad, run_solver


@dataclass(frozen=True)
class WorldParams:
    h: float = 0.0118  # P(fit -> announced out) per gameweek
    rho: float = 0.5  # P(announced out stays out)
    surprise: float = 0.023  # P(unannounced absence) per gameweek

    @property
    def stationary(self) -> float:
        return self.h / (self.h + 1.0 - self.rho)

    @property
    def p_out(self) -> float:
        return 1.0 - (1.0 - self.stationary) * (1.0 - self.surprise)


class World:
    """One scenario: the random draws are fixed by ``seed`` and are independent of every decision (common random numbers)."""

    def __init__(self, fc: pd.DataFrame, k: int, T: int, params: WorldParams, seed: int, marginals: MC.Marginals):
        """``fc``: forecast rows of one origin k with columns player_id, t, ensemble, c_xmins, element_type."""
        self.k, self.T, self.params = k, T, params
        ids = np.array(sorted(fc["player_id"].unique()))
        self.ids = ids
        self.index = {int(p): i for i, p in enumerate(ids)}
        et = fc.drop_duplicates("player_id").set_index("player_id")["element_type"].reindex(ids).astype(int).to_numpy()
        self.et = et
        ens = fc.pivot_table(index="player_id", columns="t", values="ensemble").reindex(ids).fillna(0.0)
        xm = fc.pivot_table(index="player_id", columns="t", values="c_xmins").reindex(ids).fillna(0.0)
        q = 1.0 - params.p_out
        self.mu_fit = {int(t): np.clip(ens[t].to_numpy() / q, 0.0, None) for t in ens.columns}
        self.xm_fit = {int(t): xm[t].to_numpy() / q for t in xm.columns}
        self.gws = sorted(self.mu_fit)
        rng = np.random.default_rng(seed)
        P = len(ids)
        self.ann = np.zeros((T, P), dtype=bool)
        self.ann[0] = rng.random(P) < params.stationary
        for i in range(1, T):
            stay, enter = rng.random(P) < params.rho, rng.random(P) < params.h
            self.ann[i] = np.where(self.ann[i - 1], stay, enter)
        self.surp = rng.random((T, P)) < params.surprise
        self.u = rng.random((T, P))
        self.u_rev = rng.random((T, P))  # Stage 5 (G2): drawn last, so earlier scenarios are unchanged; an announced absence is known *early* when u_rev < q
        self._marg = marginals
        self._pmf: dict[int, np.ndarray] = {}

    # ------------------------------------------------------------------ what a policy may know
    def p_fit(self, i: int, u: int) -> np.ndarray:
        """P(fit in gameweek k+u | announced states up to gameweek k+i); u >= i. Uses only ann[i]."""
        p = (~self.ann[i]).astype(float)
        for _ in range(u - i):
            p = p * (1.0 - self.params.h) + (1.0 - p) * (1.0 - self.params.rho)
        return p * (1.0 - self.params.surprise)

    def projection(self, i: int, H: int, prices: pd.Series) -> SimpleNamespace:
        """The policy's forecast at the deadline of week index i for the next H gameweeks (conditional on what has been announced so far)."""
        w = pd.DataFrame(index=pd.Index(self.ids, name="player_id"))
        w["price"] = prices.reindex(w.index)
        w["element_type"] = self.et
        gws = []
        for u in range(i, i + H):
            g = self.k + u
            if g not in self.mu_fit:
                break
            pf = self.p_fit(i, u)
            w[f"{g}_Pts"] = self.mu_fit[g] * pf
            w[f"{g}_xMins"] = self.xm_fit[g] * pf
            gws.append(g)
        return SimpleNamespace(players=w, detail=pd.DataFrame(columns=["fixture", "event", "team", "opp", "is_home"]), gws=gws)

    def projection_early(self, i: int, H: int, prices: pd.Series, q: float) -> SimpleNamespace:
        """The forecast an *early* decision (before the deadline) can use: each announced absence of week i is already public with probability q (drawn by ``u_rev``); the others are unknown and
        the player is treated as fit with the base-rate belief. Weeks after i inherit the same partial knowledge through the chain."""
        w = pd.DataFrame(index=pd.Index(self.ids, name="player_id"))
        w["price"] = prices.reindex(w.index)
        w["element_type"] = self.et
        known_out = self.ann[i] & (self.u_rev[i] < q)
        stat_unrevealed = self.params.stationary * (1 - q) / max(1 - self.params.stationary * q, 1e-9)  # P(announced out | not yet public)
        gws = []
        for u in range(i, i + H):
            g = self.k + u
            if g not in self.mu_fit:
                break
            p = np.where(known_out, 0.0, 1.0 - stat_unrevealed)
            for _ in range(u - i):
                p = p * (1.0 - self.params.h) + (1.0 - p) * (1.0 - self.params.rho)
            pf = p * (1.0 - self.params.surprise)
            w[f"{g}_Pts"] = self.mu_fit[g] * pf
            w[f"{g}_xMins"] = self.xm_fit[g] * pf
            gws.append(g)
        return SimpleNamespace(players=w, detail=pd.DataFrame(columns=["fixture", "event", "team", "opp", "is_home"]), gws=gws)

    # ------------------------------------------------------------------ what happens
    def outcome(self, i: int) -> tuple[dict[int, float], dict[int, float]]:
        g = self.k + i
        fit = ~self.ann[i] & ~self.surp[i]
        if g not in self._pmf:
            self._pmf[g] = self._marg.pmf_played(self.et, np.clip(self.mu_fit[g], 0.3, 20.0))
        pmf = np.nan_to_num(self._pmf[g], nan=0.0)
        pmf = pmf / np.clip(pmf.sum(axis=1, keepdims=True), 1e-12, None)
        idx = np.minimum((np.cumsum(pmf, axis=1) < self.u[i][:, None]).sum(axis=1), len(MC.SUPPORT) - 1)
        pts = np.where(fit, MC.SUPPORT[idx], 0).astype(float)
        mins = np.where(fit, 80.0, 0.0)
        return dict(zip(self.ids.tolist(), pts.tolist(), strict=True)), dict(zip(self.ids.tolist(), mins.tolist(), strict=True))


def make_state(k: int, picks: list[Pick], bank: int, ft: int) -> SquadState:
    return SquadState(entry_id=0, team_name="sim", manager_name="", next_event=k, based_on_event=k - 1, picks=picks, bank=bank, bank_replayed=bank, squad_value_sell=0,
                      free_transfers=ft, free_transfers_derived=True, overall_points=0, overall_rank=None, event_points=0, event_rank=None, chips=[], history=[])


def run_path(world: World, state0: SquadState, el: pd.DataFrame, bootstrap: dict, overrides: dict, H: int = 4, secs: int = 20, gap: float = 0.005, early_q: float | None = None) -> dict:
    """Play ``world.T`` gameweeks with the policy defined by solver ``overrides``; every decision uses only information available at its deadline."""
    et = el["element_type"].to_dict()
    now = el["now_cost"].astype(int).to_dict()
    prices = el["price"]
    state = state0
    purchase = {p.element: p.purchase_price for p in state0.picks}
    rows = []
    for i in range(world.T):
        proj = world.projection(i, H, prices)
        if not proj.gws:
            break
        ov = {"secs": secs, "gap": gap, "weekly_hit_limit": 1, **overrides}
        if early_q is not None:  # transfers are committed early on partial information; the lineup is set at the deadline with everything known
            pe = world.projection_early(i, H, prices, early_q)
            try:
                early = run_solver(pe, state, bootstrap, horizon=len(pe.gws), label=f"w{i}e", overrides=ov).first
            except SolverError:
                early = None
            booked = [{"gw": pe.gws[0], "transfer_out": o, "transfer_in": n} for o, n in zip(early.transfers_out, early.transfers_in, strict=False)] if early else []
            ov = {**ov, "only_booked_transfers": True, "booked_transfers": booked}
        try:
            plan = run_solver(proj, state, bootstrap, horizon=len(proj.gws), label=f"w{i}", overrides=ov)
        except SolverError:
            plan = run_solver(proj, state, bootstrap, horizon=len(proj.gws), label=f"w{i}f", overrides={**ov, "secs": secs * 3, "num_transfers": 0})
        gp = plan.first
        squad = gp.lineup + gp.bench
        for p in gp.transfers_out:
            purchase.pop(p, None)
        for p in gp.transfers_in:
            purchase[p] = now[p]
        pts, mins = world.outcome(i)
        gross = realised_points(gp.lineup, gp.bench, gp.captain, gp.vice_captain, et, pts, mins)
        used = len(gp.transfers_in)
        picks = [Pick(element=p, element_type=int(et[p]), purchase_price=purchase[p], selling_price=selling_price(purchase[p], now[p]), now_cost=now[p], position=0, multiplier=1,
                      is_captain=p == gp.captain, is_vice_captain=p == gp.vice_captain) for p in squad]
        ft_next = min(max(state.free_transfers - used, 0) + 1, 5)
        rows.append({"week": i, "gross": gross, "hits": gp.hits, "net": gross - 4 * gp.hits, "transfers": used, "ft_after": ft_next, "solve_s": plan.solve_seconds})
        state = make_state(world.k + i + 1, picks, int(round(gp.itb_after * 10)), ft_next)
    # common terminal term: expected points of the final squad over the next two gameweeks, as believed at the last deadline
    last = len(rows) - 1
    term = 0.0
    if last >= 0:
        proj_t = world.projection(last, H=world.T + 2 - last, prices=prices)  # reaches weeks T and T+1
        squad_ids = [p.element for p in state.picks]
        for g in (world.k + world.T, world.k + world.T + 1):
            if g in proj_t.gws:
                term += best_xi_for_squad(proj_t, squad_ids, g)[4]
    total_net = float(sum(r["net"] for r in rows))
    return {"net": total_net, "terminal": term, "value": total_net + term, "hits": int(sum(r["hits"] for r in rows)), "transfers": int(sum(r["transfers"] for r in rows)),
            "ft_end": int(state.free_transfers), "solve_s": float(sum(r["solve_s"] for r in rows)), "weeks": rows}
