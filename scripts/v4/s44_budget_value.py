"""S4.4 value of budget and an upper bound on price-timing gains.

(a) Shadow price of budget: on states sampled every third gameweek of the default policy's 2025-26 path, the five-gameweek undiscounted optimum V(b) with the bank raised by
    0.1 / 0.5 / 1.0 million (no heuristic bank value, no free-transfer terms); points per 0.1m = (V(b+d) - V(b)) / (d / 0.1m).
(b) Oracle price timing: for each gameweek, take the 15 players with the best forecast points per million (a proxy for transfer targets); an oracle that buys each one gameweek before its rise saves
    max(0, price_{k+1} - price_k). Per-season saving = mean over targets x 38 transfers (one a week), expressed in 0.1m units and converted to points with (a).

    .venv/bin/python scripts/v4/s44_budget_value.py
"""

from __future__ import annotations

import copy
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.backtest.history import SeasonData
from elitefpl.backtest.policy import _projection_for
from elitefpl.experiments.policy_sim import initial_squad, simulate_config
from elitefpl.optimise.solver_adapter import run_solver

FC = config.PROCESSED_DIR / "v2" / "forecasts_h8.parquet"
OUT = Path(config.PROJECT_ROOT, "docs", "v4", "stage4", "s44_budget_value.json")
H = 5
DELTAS = [0, 1, 5, 10]  # extra bank in units of 0.1m
NOHEUR = {"objective": "regular", "ft_value": 0.0, "ft_value_list": {}, "ft_use_penalty": 0.0, "itb_value": 0.0, "no_transfer_last_gws": 0,
          "bench_weights": {"0": 0.03, "1": 0.21, "2": 0.06, "3": 0.002}}


def states(season: str):
    fc = pd.read_parquet(FC)
    fcs = fc[fc["season"] == season]
    squad0 = initial_squad(season, fcs, "ensemble", 3)
    log: list = []
    simulate_config(season, fc, "ensemble", squad0, 3, 33, 3, {}, secs=10, label="path", state_log=log)
    return [(season, e["k"], e["state"]) for e in log if e["k"] % 3 == 0]


def value(args):
    season, k, state, d = args
    fc = pd.read_parquet(FC)
    fcs = fc[fc["season"] == season]
    snap = SeasonData(season).snapshot(k)
    el = snap.players.set_index("id")
    proj = _projection_for(fcs, k, H, "ensemble", state.element_ids, el["price"])
    proj.players["element_type"] = el["element_type"].reindex(proj.players.index)
    st = copy.deepcopy(state)
    st.bank += d
    st.bank_replayed = st.bank
    try:
        r = run_solver(proj, st, snap.bootstrap, horizon=len(proj.gws), label=f"b{d}", overrides={"secs": 25, "gap": 0.001, "weekly_hit_limit": None, **NOHEUR})
        return {"season": season, "k": k, "delta": d, "V": float(r.objective), "total_xp": float(r.total_xp), "bank": int(state.bank), "optimality": r.optimality}
    except Exception as err:  # noqa: BLE001
        return {"season": season, "k": k, "delta": d, "error": f"{type(err).__name__}: {err}"}


def oracle(seasons: list[str]) -> dict:
    fc = pd.read_parquet(FC)
    out = {}
    for season in seasons:
        sd = SeasonData(season)
        g = sd.gw
        price = g.groupby(["player_id", "event"])["value"].last().unstack()
        f0 = fc[(fc["season"] == season) & (fc["t"] == fc["k"])]
        rows = []
        for k, grp in f0.groupby("k"):
            if k + 1 not in price.columns or k not in price.columns:
                continue
            grp = grp.assign(price=grp["player_id"].map(price[k]) / 10.0)
            grp = grp[(grp["price"] > 0) & (grp["nfix"] > 0)]
            tg = grp.assign(vp=grp["ensemble"] / grp["price"]).nlargest(15, "vp")
            dp = (tg["player_id"].map(price[k + 1]) - tg["player_id"].map(price[k])).dropna()
            allp = (price[k + 1] - price[k]).dropna()
            rows.append({"k": int(k), "target_rise_mean": float(np.maximum(dp, 0).mean()), "target_change_mean": float(dp.mean()), "all_rise_mean": float(np.maximum(allp, 0).mean()), "share_targets_rising": float((dp > 0).mean())})
        r = pd.DataFrame(rows)
        out[season] = {"mean_rise_per_target_units_0.1m": float(r["target_rise_mean"].mean()), "mean_change_per_target": float(r["target_change_mean"].mean()), "share_targets_rising": float(r["share_targets_rising"].mean()),
                       "all_players_mean_rise": float(r["all_rise_mean"].mean()), "gameweeks": int(len(r)),
                       "oracle_saving_per_season_units_0.1m_at_1_transfer_per_week": float(r["target_rise_mean"].mean() * 38)}
    return out


def main() -> int:
    t0 = time.time()
    st = states("2025-26")
    jobs = [(s, k, state, d) for s, k, state in st for d in DELTAS]
    with ProcessPoolExecutor(max_workers=3) as ex:
        res = list(ex.map(value, jobs, chunksize=1))
    df = pd.DataFrame(res)
    summ = {"states": len(st), "failed": int(df.get("error", pd.Series(dtype=object)).notna().sum()), "seconds": round(time.time() - t0)}
    ok = df[df.get("error").isna()] if "error" in df else df
    piv = ok.pivot_table(index=["season", "k"], columns="delta", values="V")
    per = {}
    for d in DELTAS[1:]:
        gain = (piv[d] - piv[0]).dropna()
        per[str(d)] = {"mean_total_gain_points": float(gain.mean()), "points_per_0.1m": float(gain.mean() / d), "median_points_per_0.1m": float(gain.median() / d), "share_states_with_gain": float((gain > 1e-6).mean()),
                       "max_points_per_0.1m": float(gain.max() / d), "n": int(len(gain))}
    summ["shadow_price"] = per
    summ["optimality_of_solves"] = ok["optimality"].value_counts().to_dict()
    summ["oracle_price_timing"] = oracle(["2023-24", "2024-25", "2025-26"])
    pp = per["1"]["points_per_0.1m"]
    for v in summ["oracle_price_timing"].values():
        v["upper_bound_points_per_season_using_shadow_price_of_0.1m_step"] = v["oracle_saving_per_season_units_0.1m_at_1_transfer_per_week"] * pp
    summ["rows"] = ok.round(3).to_dict("records")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summ, indent=2, default=float))
    print(json.dumps({k: v for k, v in summ.items() if k != "rows"}, indent=1, default=float))
    return 0


if __name__ == "__main__":
    sys.exit(main())
