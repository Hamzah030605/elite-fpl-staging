"""Pilot of paired counterfactual decision evaluation (see evaluation/counterfactual.py).

Reference path = the ensemble policy from a from-scratch squad at GW3. At every ``stride``-th gameweek we take the real
state on that path and play the first week with each candidate policy, continuing with the ensemble, for L weeks.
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

FC = config.PROCESSED_DIR / "v2" / "forecasts_v2.parquet"
MODELS = ["ensemble", "structural", "naive_ppg", "ppg", "last5", "fixture_ppg"]


def main(seasons=("2024-25", "2025-26"), stride: int = 3, L: int = 4) -> int:
    t0 = time.time()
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
    df.to_parquet(config.PROCESSED_DIR / "v2" / "counterfactual_pilot.parquet")
    res = []
    for mode, m in [(mode, m) for mode in ("full_decision", "transfer_only") for m in MODELS if m != "ensemble"]:
        piv = df[df["mode"] == mode].pivot_table(index=["season", "k"], columns="first_policy", values="net_points")
        d = (piv["ensemble"] - piv[m]).dropna()
        ci = cluster_bootstrap(d.to_numpy(), (d.index.get_level_values("season").astype(str) + "-" + d.index.get_level_values("k").astype(str)).to_numpy(), seed=5)
        res.append({"mode": mode, "alternative": m, "decisions": int(len(d)), "ensemble_minus_alt_L_week_points": ci.as_dict(), "sd_per_decision": float(d.std(ddof=1)),
                    "power": summarise_power(d.to_numpy(), se=ci.se, effect_of_interest=2.0)})
    out = {"seconds": round(time.time() - t0), "L_weeks": L, "decisions_per_policy": int(piv.shape[0]), "results": res}
    Path(config.PROJECT_ROOT, "docs", "v2", "counterfactual_pilot.json").write_text(json.dumps(out, indent=2, default=float))
    for r in res:
        c = r["ensemble_minus_alt_L_week_points"]
        print(f"{r['mode']:14s} {r['alternative']:12s} n={r['decisions']} ensemble-minus-alt over {L} wks: {c['mean']:+.2f} [{c['ci95'][0]:+.2f}, {c['ci95'][1]:+.2f}]  sd/decision {r['sd_per_decision']:.1f}  MDE {r['power']['mde_80pct_power']:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
