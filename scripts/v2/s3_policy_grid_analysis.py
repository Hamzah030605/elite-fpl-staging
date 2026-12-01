"""Analyse the season-policy grid: totals per season, weekly paired differences against the default (H3, decay 0.9, heuristic FT values), intervals,
minimum detectable effects, hits, transfers and churn. Development evidence; two seasons, so power is low and is reported."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.evaluation.bootstrap import circular_block_bootstrap, minimum_detectable_effect
from elitefpl.experiments.policy_sim import churn

D = config.PROCESSED_DIR / "v2" / "policy_grid"
REF = "FT_heuristic"  # = H3, decay 0.9, heuristic FT values and 0.2 transfer penalty (the pipeline's short-horizon default)


def main() -> int:
    paths = {}
    for f in D.glob("*.json"):
        season, name = f.stem.split("__")
        paths[(season, name)] = pd.read_json(f, orient="records")
    names = sorted({n for _, n in paths})
    ref = {s: paths[(s, REF)].set_index("gw") for s in ("2024-25", "2025-26")}
    rows = []
    for n in names:
        seasons = [s for s in ("2024-25", "2025-26") if (s, n) in paths]
        diffs, tot, hits, tr, ch, fb = [], {}, 0, 0, [], 0
        for s in seasons:
            p = paths[(s, n)].set_index("gw")
            tot[s] = float(p["points"].sum())
            j = p[["points"]].join(ref[s][["points"]], rsuffix="_ref", how="inner")
            diffs.append((j["points"] - j["points_ref"]).to_numpy())
            hits += int(p["hits"].sum())
            tr += int(p["transfers"].sum())
            ch.append(churn(paths[(s, n)].assign(ins=lambda d: d["ins"].map(list), outs=lambda d: d["outs"].map(list))))
            fb += int((p["solve_failure"] != "").sum())
        d = np.concatenate(diffs)
        iv = circular_block_bootstrap(d, block=4, n_boot=4000, seed=1)
        rows.append({"config": n, "seasons": len(seasons), **{f"total_{s}": tot.get(s) for s in ("2024-25", "2025-26")}, "mean_total": float(np.mean(list(tot.values()))),
                     "weekly_diff_vs_default": float(d.mean()), "ci95": [iv.lo, iv.hi], "season_equivalent_diff": float(d.mean() * 36), "mde_weekly_80pct": float(minimum_detectable_effect(iv.se)),
                     "hits": hits, "transfers": tr, "churn_within_3_gw": float(np.mean(ch)), "solver_fallbacks": fb, "weeks": int(len(d))})
    out = pd.DataFrame(rows).sort_values("config")
    Path(config.PROJECT_ROOT, "docs", "v2", "stage3", "s3_policy_grid.json").write_text(json.dumps(json.loads(out.to_json(orient="records")), indent=2))
    pd.set_option("display.width", 250)
    print(out[["config", "total_2024-25", "total_2025-26", "mean_total", "weekly_diff_vs_default", "season_equivalent_diff", "mde_weekly_80pct", "hits", "transfers", "churn_within_3_gw", "solver_fallbacks"]].round(3).to_string(index=False))
    print()
    for r in rows:
        print(f"{r['config']:26s} weekly diff {r['weekly_diff_vs_default']:+.2f} [{r['ci95'][0]:+.2f}, {r['ci95'][1]:+.2f}]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
