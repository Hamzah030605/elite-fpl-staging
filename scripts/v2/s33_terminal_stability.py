"""S3.3 Does a terminal squad value make short planning horizons behave like a long one?

On 12 states of the historical policy paths, the reference is the eight-week plan (decay 0.9). Candidates plan with H = 1, 3, 5, or H = 3 plus a terminal value
(lambda 0.5 and 1.0 over weeks 4-5). For each candidate's first-week transfers we report (a) agreement with the reference first move, and (b) *regret under
the reference objective*: the eight-week objective with that first move forced, relative to the reference optimum (points). Lower regret = a more far-sighted
first move. Churn and realised points are measured by the policy grid (s3_policy_grid.py).
"""
from __future__ import annotations

import json
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.backtest.history import SeasonData
from elitefpl.backtest.policy import _projection_for
from elitefpl.experiments.policy_sim import terminal_values
from elitefpl.optimise.solver_adapter import run_solver

FC = config.PROCESSED_DIR / "v2" / "forecasts_h8.parquet"
CANDS = {"H1": (1, 0.0), "H3": (3, 0.0), "H5": (5, 0.0), "H3_TV0.5": (3, 0.5), "H3_TV1.0": (3, 1.0)}
BASE = {"objective": "decay", "decay_base": 0.9, "weekly_hit_limit": 1}


def job(args):
    season, k, state = args
    fc = pd.read_parquet(FC)
    fcs = fc[fc["season"] == season]
    snap = SeasonData(season).snapshot(k)
    el = snap.players.set_index("id")

    def projection(h):
        p = _projection_for(fcs, k, h, "ensemble", state.element_ids, el["price"])
        p.players["element_type"] = el["element_type"].reindex(p.players.index)
        return p

    ref_p = projection(8)
    if len(ref_p.gws) < 8:
        return []
    ref = run_solver(ref_p, state, snap.bootstrap, horizon=8, label="ref", overrides={"secs": 60, "gap": 0.003, **BASE})
    rows = []
    for name, (h, lam) in CANDS.items():
        p = projection(h)
        ov = {"secs": 30, "gap": 0.003, **BASE, **({"terminal_value": terminal_values(fcs, k, h, "ensemble", lam, 2)} if lam > 0 else {})}
        plan = run_solver(p, state, snap.bootstrap, horizon=h, label=name, overrides=ov)
        ins, outs = sorted(plan.first.transfers_in), sorted(plan.first.transfers_out)
        booked = [{"gw": k, "transfer_in": int(i)} for i in ins] + [{"gw": k, "transfer_out": int(o)} for o in outs]
        forced = run_solver(ref_p, state, snap.bootstrap, horizon=8, label=name + "f", overrides={"secs": 60, "gap": 0.003, **BASE, "booked_transfers": booked, "only_booked_transfers": True})
        rows.append({"season": season, "k": k, "candidate": name, "same_first_move": (ins == sorted(ref.first.transfers_in) and outs == sorted(ref.first.transfers_out)), "transfers": len(ins),
                     "regret_under_h8": float(ref.objective - forced.objective)})
    rows.append({"season": season, "k": k, "candidate": "reference_H8", "same_first_move": True, "transfers": len(ref.first.transfers_in), "regret_under_h8": 0.0})
    return rows


def main() -> int:
    t0 = time.time()
    states = pickle.loads((config.PROCESSED_DIR / "v2" / "s3_states.pkl").read_bytes())[1::2][:12]
    with ProcessPoolExecutor(max_workers=4) as ex:
        rows = [r for part in ex.map(job, states) for r in part]
    df = pd.DataFrame(rows)
    summ = df.groupby("candidate").agg(states=("k", "size"), agree_with_h8=("same_first_move", "mean"), mean_regret=("regret_under_h8", "mean"), median_regret=("regret_under_h8", "median"),
                                        max_regret=("regret_under_h8", "max"), mean_transfers=("transfers", "mean")).reset_index()
    # paired regret difference to H3 (bootstrap over states)
    piv = df.pivot_table(index=["season", "k"], columns="candidate", values="regret_under_h8")
    paired = {}
    rng = np.random.default_rng(0)
    for c in ("H3_TV0.5", "H3_TV1.0", "H5", "H1"):
        d = (piv[c] - piv["H3"]).dropna().to_numpy()
        boots = [rng.choice(d, len(d)).mean() for _ in range(3000)]
        paired[c] = {"mean_regret_minus_H3": float(d.mean()), "ci95": [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))], "states": int(len(d))}
    p = Path(config.PROJECT_ROOT, "docs", "v2", "stage3")
    p.mkdir(exist_ok=True)
    (p / "s33_terminal_stability.json").write_text(json.dumps({"summary": json.loads(summ.to_json(orient="records")), "paired_vs_H3": paired, "rows": json.loads(df.to_json(orient="records")),
                                                               "seconds": round(time.time() - t0)}, indent=2))
    print(summ.round(3).to_string(index=False))
    print(json.dumps(paired, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
