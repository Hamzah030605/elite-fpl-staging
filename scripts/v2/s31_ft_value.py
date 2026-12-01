"""S3.1 Estimate the marginal value of a banked free transfer from the optimiser itself, on states of real season paths.

V(f) = optimal expected points over the next five gameweeks (undiscounted, exact -4 hits, no heuristic FT terms, no 'no transfers in the last two weeks'
rule) when the manager starts with f free transfers from the squad of the state; M(f) = V(f+1) - V(f). In the stationary view, M(f) is also the value of
carrying f+1 rather than f transfers into the next planning period, which is what the solver's terminal FT valuation tries to represent.
Compared with the solver's heuristic marginal values (1.5, 2.0, 1.6, 1.3, 1.1 for the 1st..5th banked transfer). States: every third gameweek of the
default policy's path in 2024-25 and 2025-26 (forecasts: walk-forward ensemble). Conditioning variables recorded per state: quality of the squad (best-XI
expected points next gameweek), bank, fixture ease of the squad (mean expected goals for), price pressure not available historically; injuries are not
archived, so conditioning on injuries can only be shown on the live state (below).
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
from elitefpl.optimise.solver_adapter import best_xi_for_squad, run_solver

FC = config.PROCESSED_DIR / "v2" / "forecasts_h8.parquet"
H = 5
NO_HEURISTICS = {"objective": "regular", "ft_value": 0.0, "ft_value_list": {}, "ft_use_penalty": 0.0, "itb_value": 0.0, "no_transfer_last_gws": 0, "bench_weights": {"0": 0.03, "1": 0.21, "2": 0.06, "3": 0.002}}


def states_for(season):
    fc = pd.read_parquet(FC)
    fcs = fc[fc["season"] == season]
    squad0 = initial_squad(season, fcs, "ensemble", 3)
    log: list = []
    simulate_config(season, fc, "ensemble", squad0, 3, 33, 3, {}, secs=10, label="path", state_log=log)
    return [(season, e["k"], e["state"]) for e in log if e["k"] % 3 == 0]


def value(args):
    season, k, state, f = args
    fc = pd.read_parquet(FC)
    fcs = fc[fc["season"] == season]
    sd = SeasonData(season)
    snap = sd.snapshot(k)
    el = snap.players.set_index("id")
    proj = _projection_for(fcs, k, H, "ensemble", state.element_ids, el["price"])
    proj.players["element_type"] = el["element_type"].reindex(proj.players.index)
    st = copy.deepcopy(state)
    st.free_transfers = f
    try:
        plan = run_solver(proj, st, snap.bootstrap, horizon=len(proj.gws), label=f"ft{f}", overrides={"secs": 20, "gap": 0.003, "weekly_hit_limit": None, **NO_HEURISTICS})
        _, _, _, _, xi_now = best_xi_for_squad(proj, state.element_ids, proj.gws[0])
        sub = fcs[(fcs["k"] == k) & (fcs["player_id"].isin(state.element_ids)) & (fcs["t"] == k)]
        return {"season": season, "k": k, "f": f, "V": float(plan.objective), "squad_xi_next": float(xi_now), "bank": state.bank, "fixture_ease": float(sub["ensemble"].mean()) if len(sub) else np.nan}
    except Exception as err:  # noqa: BLE001
        return {"season": season, "k": k, "f": f, "error": f"{type(err).__name__}: {err}"}


def main() -> int:
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=2) as ex:
        states = [s for part in ex.map(states_for, ("2024-25", "2025-26")) for s in part]
    print("states", len(states), round(time.time() - t0), "s", flush=True)
    import pickle

    (config.PROCESSED_DIR / "v2" / "s3_states.pkl").write_bytes(pickle.dumps(states))  # reused by the pool-loss test (S3.8)
    jobs = [(s, k, st, f) for s, k, st in states for f in range(1, 6)]
    with ProcessPoolExecutor(max_workers=4) as ex:
        rows = list(ex.map(value, jobs))
    df = pd.DataFrame(rows)
    ok = df[df.get("error").isna()] if "error" in df else df
    piv = ok.pivot_table(index=["season", "k"], columns="f", values="V")
    meta = ok.groupby(["season", "k"])[["squad_xi_next", "bank", "fixture_ease"]].first()
    marg = pd.DataFrame({f"M{f}": piv[f + 1] - piv[f] for f in range(1, 5)}).join(meta)
    marg.to_csv(config.PROCESSED_DIR / "v2" / "s31_marginals.csv")
    return summarise(marg, t0)


def summarise(marg: pd.DataFrame, t0: float) -> int:
    summ = {f"M{f}": {"mean": float(marg[f"M{f}"].mean()), "median": float(marg[f"M{f}"].median()), "sd": float(marg[f"M{f}"].std()), "se": float(marg[f"M{f}"].std() / np.sqrt(marg[f"M{f}"].count())),
                      "n": int(marg[f"M{f}"].count()), "p10": float(marg[f"M{f}"].quantile(0.1)), "p90": float(marg[f"M{f}"].quantile(0.9)), "min": float(marg[f"M{f}"].min()), "max": float(marg[f"M{f}"].max())} for f in range(1, 5)}
    cond = {}
    for f in range(1, 5):
        x = marg[["squad_xi_next", "fixture_ease"]].assign(bank=marg["bank"] / 10)
        y = marg[f"M{f}"]
        ok_ = y.notna()
        if ok_.sum() > 6:
            X = np.c_[np.ones(ok_.sum()), (x[ok_] - x[ok_].mean()) / x[ok_].std()]
            beta, *_ = np.linalg.lstsq(X, y[ok_].to_numpy(), rcond=None)
            cond[f"M{f}"] = {"intercept": float(beta[0]), "per_sd_squad_quality": float(beta[1]), "per_sd_fixture_ease": float(beta[2]), "per_sd_bank": float(beta[3])}
    est = {str(f + 1): round(max(summ[f"M{f}"]["median"], 0.0), 2) for f in range(1, 5)}  # medians: one unconverged solve can wreck a mean
    out = {"horizon_weeks": H, "states": int(len(marg)), "marginal_value_by_banked_transfers": summ, "conditioning_regression_standardised": cond, "heuristic_marginals": {"1st": 1.5, "2nd": 2.0, "3rd": 1.6, "4th": 1.3, "5th": 1.1},
           "estimated_ft_value_list": est, "note": "M(f) is the value of the (f+1)th banked transfer; the estimated list maps it to the solver's ft_value_list keys 2..5 (the 1st stays at the heuristic 1.5)", "seconds": round(time.time() - t0)}
    p = Path(config.PROJECT_ROOT, "docs", "v2", "stage3")
    p.mkdir(exist_ok=True)
    (p / "s31_ft_value.json").write_text(json.dumps(out, indent=2, default=float))
    print(json.dumps({"M": summ, "estimated": est, "conditioning": cond}, indent=1, default=float))
    return 0


if __name__ == "__main__":
    if "--from-csv" in sys.argv:
        sys.exit(summarise(pd.read_csv(config.PROCESSED_DIR / "v2" / "s31_marginals.csv", index_col=[0, 1]), time.time()))
    sys.exit(main())
