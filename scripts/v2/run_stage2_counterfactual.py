"""Transfer-decision performance of the Stage 2 finalists (paired counterfactual decisions, see evaluation/counterfactual.py).

Reference path: the control ensemble from a from-scratch squad at GW3. At every second gameweek the real state on that path is
branched: the first week is decided by the control or by a candidate forecast, the next three weeks by the control, and
realised net points (hits included) are compared. Candidates: ens_A1_global (Exp. A), ens_D4_stacked (Exp. D), B1_linear (Exp. B).
Decisions from 2025-26 GW20 onward belong to the holdout and are reported separately (and registered).
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from elitefpl import config
from elitefpl.evaluation.bootstrap import cluster_bootstrap, summarise_power
from elitefpl.evaluation.counterfactual import decision_task, reference_path
from elitefpl.experiments import common as C

V2 = config.PROCESSED_DIR / "v2"
FC = V2 / "forecasts_s2.parquet"
CANDS = ["ens_A1_global", "ens_D4_stacked", "B1_linear"]
MODELS = ["ensemble", *CANDS]


def build_fc() -> None:
    fc = pd.read_parquet(V2 / "forecasts_v2.parquet")
    keys = ["season", "k", "t", "player_id"]
    a = pd.read_parquet(V2 / "expA_predictions.parquet")[[*keys, "ens_A1_global"]]
    d = pd.read_parquet(V2 / "expD_predictions.parquet")[[*keys, "ens_D4_stacked"]]
    b = pd.read_parquet(V2 / "expB_predictions.parquet")[[*keys, "B1_linear"]]
    fc = fc.merge(a, on=keys, how="left").merge(d, on=keys, how="left").merge(b, on=keys, how="left")
    for c in CANDS:
        fc[c] = fc[c].fillna(fc["ensemble"])  # only the first blocks of the first season lack a candidate forecast
    fc.to_parquet(FC)


def main(seasons=("2024-25", "2025-26"), stride: int = 2, L: int = 4) -> int:
    t0 = time.time()
    build_fc()
    fc = pd.read_parquet(FC)
    tasks = []
    for s in seasons:
        states = reference_path(s, fc, "ensemble", start=3, end=34)
        print(s, "reference path built", round(time.time() - t0), "s", flush=True)
        for k in range(8, 35 - L, stride):
            for transfer_only in (False, True):
                tasks.append((s, str(FC), k, states[k], MODELS, "ensemble", L, 3, 15, transfer_only))
    with ProcessPoolExecutor(max_workers=4) as ex:
        rows = [r for part in ex.map(decision_task, tasks) for r in part]
    df = pd.DataFrame(rows)
    df["holdout"] = (df["season"] == "2025-26") & (df["k"] >= 20)
    df.to_parquet(V2 / "counterfactual_stage2.parquet")
    res = []
    for split, hold in (("dev", False), ("holdout", True)):
        sub = df[df["holdout"] == hold]
        if hold:
            for m in CANDS:
                C.register_holdout_use("transfer_counterfactual", m, {"stride": stride, "L": L, "candidates": CANDS})
        for mode in ("full_decision", "transfer_only"):
            piv = sub[sub["mode"] == mode].pivot_table(index=["season", "k"], columns="first_policy", values="net_points")
            for m in CANDS:
                d = (piv[m] - piv["ensemble"]).dropna()
                ci = cluster_bootstrap(d.to_numpy(), (d.index.get_level_values("season").astype(str) + "-" + d.index.get_level_values("k").astype(str)).to_numpy(), seed=5)
                res.append({"split": split, "mode": mode, "candidate": m, "decisions": int(len(d)), "candidate_minus_ensemble_L_week_points": ci.as_dict(), "sd_per_decision": float(d.std(ddof=1)),
                            "power": summarise_power(d.to_numpy(), se=ci.se, effect_of_interest=2.0)})
    out = {"seconds": round(time.time() - t0), "L_weeks": L, "stride": stride, "results": res}
    Path(config.PROJECT_ROOT, "docs", "v2", "stage2", "counterfactual_stage2.json").write_text(json.dumps(out, indent=2, default=float))
    for r in res:
        c = r["candidate_minus_ensemble_L_week_points"]
        print(f"{r['split']:8s} {r['mode']:14s} {r['candidate']:15s} n={r['decisions']:2d}  candidate-minus-ensemble over {L} wks: {c['mean']:+.2f} [{c['ci95'][0]:+.2f}, {c['ci95'][1]:+.2f}]  sd {r['sd_per_decision']:.1f}  MDE {r['power']['mde_80pct_power']:.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
