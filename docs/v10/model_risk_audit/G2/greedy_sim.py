#!/usr/bin/env python3
"""G2: transparent chronological season simulator (pure numpy/python, no MILP) for simple strategies and a greedy
approximation of the pipeline objective. Same information cutoff as the repo's backtests:
  decision at GW k uses forecasts with origin k (walk-forward archive), GW-k prices (vaastav `value`), and -- optionally --
  the official availability flags captured ~6 h before the deadline (data/raw/fplcache), nothing after.
Scoring: exact FPL auto-subs / vice-captain via elitefpl.backtest.policy.realised_points; -4 per transfer beyond free transfers;
FT accrual +1/week capped at 5; selling-price rule. Common initial squad per season (from milp_runs.py init), GW3 start.
Usage: greedy_sim.py run   -> writes greedy_<season>.parquet in scratch.
"""
from __future__ import annotations

import itertools
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
from elitefpl import config
from elitefpl.backtest.history import SeasonData
from elitefpl.backtest.policy import realised_points
from elitefpl.data.myteam import selling_price

SCR = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/G2")
CACHE = config.DATA_DIR / "raw" / "fplcache" if hasattr(config, "DATA_DIR") else Path.home() / "elite-fpl-staging-2/data/raw/fplcache"
SEASONS = ["2023-24", "2024-25", "2025-26"]
NP = 900
FTV = list(np.cumsum([0.0, 1.5, 2.0, 1.6, 1.3, 1.1]))  # state value of b banked FTs = sum of marginals (production heuristic)
FORMS = [(d, m, 10 - d - m) for d in (3, 4, 5) for m in (2, 3, 4, 5) if 1 <= 10 - d - m <= 3]


def load_fc():
    fc = pd.read_parquet(config.PROCESSED_DIR / "backtest" / "forecasts_all.parquet")
    fc["ctrl"] = fc["ensemble"].fillna(fc["structural"])
    fc["ridge"] = fc["ridge"].fillna(fc["structural"])
    fc["ensemble_mkt"] = fc["ensemble_mkt"].fillna(fc["structural_mkt"]).fillna(fc["ctrl"])
    return fc


class Ctx:
    """Everything a strategy may use at deadline k, as arrays over player id."""

    def __init__(self, season: str, fc: pd.DataFrame, models: list[str]):
        self.season = season
        sd = SeasonData(season)
        g = sd.gw
        self.et = np.zeros(NP, int)
        self.et[g.player_id.values] = g.element_type.values
        a = sd.actual_points()
        self.pts = {e: np.zeros(NP) for e in range(1, 39)}
        self.mins = {e: np.zeros(NP) for e in range(1, 39)}
        for e, d in a.groupby("event"):
            self.pts[e][d.player_id.values] = d.points.values
            self.mins[e][d.player_id.values] = d.minutes.values
        pr = g.groupby(["player_id", "event"]).agg(v=("value", "last"), team=("team_id", "last"), sel=("selected", "last")).reset_index()
        self.price, self.team, self.sel, self.has = {}, {}, {}, {}
        for e in range(1, 40):
            self.price[e] = np.zeros(NP, int); self.team[e] = np.zeros(NP, int); self.sel[e] = np.zeros(NP); self.has[e] = np.zeros(NP, bool)
        for e, d in pr.groupby("event"):
            self.price[e][d.player_id.values] = d.v.values
            self.team[e][d.player_id.values] = d.team.values.astype(int)
            self.sel[e][d.player_id.values] = d.sel.values
            self.has[e][d.player_id.values] = True
        # forward-fill price/team for players without a fixture row in GW e (blank GW): needed for selling price next week
        for e in range(2, 40):
            miss = ~self.has[e]
            self.price[e][miss] = self.price[e - 1][miss]; self.team[e][miss] = self.team[e - 1][miss]
        f = fc[fc.season == season]
        self.F = {m: {} for m in models}
        self.avail = {}
        self.xmins = {}
        self.flag_out = {}
        for k, d in f.groupby("k"):
            av = np.zeros(NP, bool); av[d[d.lead == 0].player_id.values] = True
            self.avail[k] = av
            xm = np.zeros(NP); d0 = d[d.lead == 0]; xm[d0.player_id.values] = d0.c_xmins.fillna(0).values
            self.xmins[k] = xm
            for m in models:
                arr = np.zeros((5, NP))
                for L, dl in d.groupby("lead"):
                    arr[int(L), dl.player_id.values] = np.clip(dl[m].fillna(0.0).values, 0, None)
                self.F[m][k] = arr
        idx = pd.read_csv(CACHE / "index.csv")
        idx = idx[idx.season == season]
        for k in range(3, 39):
            out = np.zeros(NP, bool)
            for off in (6.0, 12.0, 2.0):
                r = idx[(idx.event == k) & (idx.offset_h == off)]
                if len(r):
                    s = pd.read_parquet(CACHE / r.iloc[0].file)
                    cn = s.chance_of_playing_next_round
                    bad = s.status.isin(["i", "s", "u", "n"]) | (cn.notna() & (cn <= 25))
                    out[s[bad].id.values] = True
                    break
            self.flag_out[k] = out


def xi_value(sq, v, et):
    """Best legal-XI value of squad `sq` under value vector v, captain doubled (max value in XI = max over squad)."""
    byp = [[], [], [], [], []]
    for p in sq:
        byp[et[p]].append(v[p])
    for L in byp:
        L.sort(reverse=True)
    gk = byp[1][0]
    cs = [None] * 5
    for t in (2, 3, 4):
        cs[t] = [0.0] + list(itertools.accumulate(byp[t]))
    best = -1e9
    for d, m, f in FORMS:
        if len(byp[2]) < d or len(byp[3]) < m or len(byp[4]) < f:
            continue
        s = cs[2][d] + cs[3][m] + cs[4][f]
        best = max(best, s)
    mx = max(byp[1][0], byp[2][0] if byp[2] else 0, byp[3][0] if byp[3] else 0, byp[4][0] if byp[4] else 0)
    return gk + best + mx


def horizon_vec(F, k, H, decay):
    """(H,P) weighted forecast matrix (weights applied at value-level only through weights vector)."""
    return F[:H], np.array([decay ** i for i in range(H)])


def squad_value(sq, FH, w, et):
    return sum(w[i] * xi_value(sq, FH[i], et) for i in range(len(w)))


def pick_xi(sq, v, et):
    """Best-forecast legal XI, captain, vice, bench order (GK2 first, then outfield by forecast)."""
    best, bf = -1e9, None
    byp = {t: sorted([p for p in sq if et[p] == t], key=lambda p: -v[p]) for t in (1, 2, 3, 4)}
    for d, m, f in FORMS:
        if len(byp[2]) < d or len(byp[3]) < m or len(byp[4]) < f:
            continue
        s = sum(v[p] for p in byp[2][:d] + byp[3][:m] + byp[4][:f])
        if s > best:
            best, bf = s, (d, m, f)
    d, m, f = bf
    lineup = byp[1][:1] + byp[2][:d] + byp[3][:m] + byp[4][:f]
    rest = byp[1][1:] + sorted(byp[2][d:] + byp[3][m:] + byp[4][f:], key=lambda p: -v[p])
    return lineup, rest


class Policy:
    def __init__(self, name, model="ctrl", H=5, decay=0.9, transfers="greedy", captain="fc", ft_on=True, ft_pen=0.2,
                 curse=1.0, flags=True, thr=0.0, max_tr=3, topC=10, hit_limit=1, xi_model=None, itb=0.0):
        self.__dict__.update(locals()); del self.__dict__["self"]


def run_season(ctx: Ctx, pol: Policy, squad0: list[int], k0: int = 3) -> pd.DataFrame:
    et = ctx.et
    sq = list(squad0)
    purchase = {p: int(ctx.price[k0][p]) for p in sq}
    bank = 1000 - sum(purchase.values())
    ft = 1
    rows = []
    for k in range(k0, 39):
        F = ctx.F[pol.model][k]
        Fx = ctx.F[pol.xi_model][k] if pol.xi_model else F
        H = max(1, min(pol.H, 39 - k, 5))
        w = np.array([pol.decay ** i for i in range(H)])
        FH = F[:H].copy()
        FHx = Fx[:H].copy()
        if pol.flags:
            FH[0, ctx.flag_out[k]] = 0.0
            FHx[0, ctx.flag_out[k]] = 0.0
        wsum = w @ FH
        price = ctx.price[k]
        avail = ctx.avail[k] & ctx.has[k]
        now = {p: int(price[p]) for p in sq}
        sell = {p: selling_price(purchase[p], now[p]) for p in sq}
        n_tr, tr_in, tr_out = 0, [], []
        sq0 = list(sq)

        def team_ok(squad_after, cand):
            c = sum(1 for p in squad_after if ctx.team[k][p] == ctx.team[k][cand])
            return c < 3

        if pol.transfers == "none":
            pass
        elif pol.transfers in ("greedy", "lowT"):
            maxn = 1 if pol.transfers == "lowT" else min(pol.max_tr, ft + pol.hit_limit)
            cur = list(sq); cb = bank; V0 = squad_value(cur, FH, w, et)
            hold = {p: sell[p] for p in cur}
            ftn = lambda n: min(max(ft - n, 0) + 1, 5)  # noqa: E731
            fv = (lambda b: FTV[b]) if pol.ft_on else (lambda b: 0.0)
            obj0 = V0 + fv(ftn(0))
            best_obj, best_n, path = obj0, 0, []
            Vc = V0
            seq = []
            for n in range(1, maxn + 1):
                bestd = None
                for i in cur:
                    pos = et[i]
                    budget = cb + hold[i]
                    base = [p for p in cur if p != i]
                    cands = [j for j in np.where(avail & (et == pos) & (price <= budget))[0] if j not in cur and team_ok(base, j)]
                    if not cands:
                        continue
                    sc = wsum[cands]
                    for j in np.array(cands)[np.argsort(-sc)[: pol.topC]]:
                        trial = base + [int(j)]
                        val = squad_value(trial, FH, w, et)
                        if bestd is None or val > bestd[0]:
                            bestd = (val, i, int(j))
                if bestd is None:
                    break
                val, i, j = bestd
                gain = (val - Vc) * pol.curse
                cb = cb + hold[i] - int(price[j]); hold.pop(i); hold[j] = int(price[j])
                cur = [p for p in cur if p != i] + [j]; Vc = Vc + gain
                seq.append((i, j, cb, list(cur)))
                hits = max(n - ft, 0)
                obj = Vc - 4 * hits - (pol.ft_pen if pol.ft_on else 0.0) * n + fv(ftn(n)) + pol.itb * cb / 10
                if obj > best_obj + (pol.thr if pol.transfers == "lowT" else 0.0) + 1e-9:
                    best_obj, best_n = obj, n
            if best_n > 0:
                for (i, j, cb_, cur_) in seq[:best_n]:
                    tr_out.append(i); tr_in.append(j)
                sq = seq[best_n - 1][3]; bank_new = seq[best_n - 1][2]
                for i in tr_out:
                    purchase.pop(i, None)
                for j in tr_in:
                    purchase[j] = int(price[j])
                bank = bank_new
                n_tr = best_n
        elif pol.transfers == "forced":  # roll, replace only unavailable players (flagged out or expected minutes < 20)
            bad = [p for p in sq if ctx.flag_out[k][p] or ctx.xmins[k][p] < 20 or not avail[p]]
            bad = sorted(bad, key=lambda p: ctx.xmins[k][p])[:ft]
            for i in bad:
                pos = et[i]
                budget = bank + sell[i]
                base = [p for p in sq if p != i]
                cands = [j for j in np.where(avail & (et == pos) & (price <= budget) & (ctx.xmins[k] >= 60) & ~ctx.flag_out[k])[0] if j not in sq and team_ok(base, j)]
                if not cands:
                    continue
                j = int(max(cands, key=lambda j: wsum[j]))
                bank = bank + sell[i] - int(price[j]); purchase.pop(i); purchase[j] = int(price[j])
                sq = base + [j]; tr_out.append(i); tr_in.append(j); n_tr += 1
        hits = max(n_tr - ft, 0)
        # XI, captain
        v0 = FHx[0]
        lineup, bench = pick_xi(sq, v0, et)
        cap_pool = [p for p in lineup]
        if pol.captain == "own":  # most-owned squad member provided he is expected to play >= 60 minutes
            c = max(lineup, key=lambda p: ctx.sel[k][p])
            cap = c if ctx.xmins[k][c] >= 60 and not ctx.flag_out[k][c] else max(lineup, key=lambda p: v0[p])
        else:
            cap = max(lineup, key=lambda p: v0[p])
        vice = max([p for p in lineup if p != cap], key=lambda p: v0[p])
        pts = {int(p): float(ctx.pts[k][p]) for p in sq}; mins = {int(p): float(ctx.mins[k][p]) for p in sq}
        gross = realised_points(lineup, bench, cap, vice, et, pts, mins)
        # chip-layer inputs (no chip is played here): BB and TC realisable forecast and realised gain
        bb_real = realised_points(lineup, bench, cap, vice, et, pts, mins, bench_boost=True) - gross
        tc_real = realised_points(lineup, bench, cap, vice, et, pts, mins, captain_multiplier=3) - gross
        # hindsight diagnostics within the chosen squad (for decision-regret decomposition; NOT available to any policy)
        ap = ctx.pts[k]
        orc = xi_value(sq, ap, et)  # best XI by actual points + best captain doubled (autosubs not needed in hindsight)
        cap_best = float(max(ap[p] for p in lineup))
        bb_fc = float(sum(v0[p] for p in bench))
        tc_fc = float(v0[cap])
        # roll state
        n_next = ctx.price[min(k + 1, 39)]
        ft_next = min(max(ft - n_tr, 0) + 1, 5)
        rows.append({"season": ctx.season, "policy": pol.name, "gw": k, "gross": gross, "points": gross - 4 * hits, "hits": hits,
                     "transfers": n_tr, "ft": ft, "captain_pts": pts[cap], "cap": cap, "bb_real": bb_real, "tc_real": tc_real,
                     "bb_fc": bb_fc, "tc_fc": tc_fc, "xp_xi": float(sum(v0[p] for p in lineup) + v0[cap]), "oracle_xi": float(orc), "cap_best": cap_best, "squad": list(map(int, sq)),
                     "ins": tr_in, "outs": tr_out, "bank": bank})
        ft = ft_next
    return pd.DataFrame(rows)


def policies():
    P = []
    # --- simple strategies (identical simulator) ---
    P.append(Policy("S3_fixed_squad_bestXI", transfers="none"))
    P.append(Policy("S2_roll_forced_only_fcCap", transfers="forced"))
    P.append(Policy("S1_roll_forced_ownCap", transfers="forced", captain="own"))
    P.append(Policy("S3b_fixed_squad_ownCap", transfers="none", captain="own"))
    P.append(Policy("S4_form_fixture_H1", model="fixture_ppg", H=1, transfers="greedy", xi_model="fixture_ppg"))
    P.append(Policy("S4b_form_fixture_H3", model="fixture_ppg", H=3, transfers="greedy", xi_model="fixture_ppg"))
    P.append(Policy("S4c_ppg_only_H3", model="ppg", H=3, transfers="greedy", xi_model="ppg"))
    P.append(Policy("S4d_last5_only_H3", model="last5", H=3, transfers="greedy", xi_model="last5"))
    for th in (0.0, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0):  # threshold chosen on EARLIER seasons only, in analysis
        P.append(Policy(f"S5_lowT_thr{th}", transfers="lowT", H=5, thr=th))
    # --- greedy approximation of the pipeline objective + ablations ---
    P.append(Policy("G_pipe_H5"))
    P.append(Policy("G_pipe_H3", H=3))
    P.append(Policy("G_pipe_H1", H=1))
    P.append(Policy("G_pipe_H5_noFT", ft_on=False))
    P.append(Policy("G_pipe_H5_curse083", curse=0.83))
    P.append(Policy("G_pipe_H5_curse070", curse=0.70))
    P.append(Policy("G_pipe_H5_struct", model="structural", xi_model="structural"))
    P.append(Policy("G_pipe_H5_ridge", model="ridge", xi_model="ridge"))
    P.append(Policy("G_pipe_H5_mkt", model="ensemble_mkt", xi_model="ensemble_mkt"))
    P.append(Policy("G_pipe_H5_noflags", flags=False))
    P.append(Policy("G_pipe_H5_decay1", decay=1.0))
    P.append(Policy("G_pipe_H5_itb", itb=0.08))
    return P


def main():
    fc = load_fc()
    from elitefpl.evaluation.baselines import add_baselines
    sub, _ = add_baselines(fc.copy())
    fc = fc.merge(sub[["season", "k", "t", "player_id", "fixture_ppg"]], on=["season", "k", "t", "player_id"], how="left")
    fc["fixture_ppg"] = fc["fixture_ppg"].fillna(fc["ppg"])
    fc["last5"] = fc["last5"].fillna(0.0)
    squad0 = json.loads((SCR / "squad0.json").read_text())
    models = ["ctrl", "structural", "ridge", "ensemble_mkt", "ppg", "last5", "fixture_ppg"]
    only = sys.argv[2] if len(sys.argv) > 2 else None
    for s in SEASONS:
        if only and s != only:
            continue
        ctx = Ctx(s, fc, models)
        out = []
        for pol in policies():
            r = run_season(ctx, pol, squad0[s]); out.append(r)
            print(s, pol.name, round(r.points.sum()), int(r.hits.sum()), int(r.transfers.sum()), flush=True)
        df = pd.concat(out); df["ins"] = df["ins"].map(list); df["outs"] = df["outs"].map(list); df["squad"] = df["squad"].map(list)
        df.to_parquet(SCR / f"greedy_{s}.parquet")


if __name__ == "__main__":
    main()
