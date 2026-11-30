"""Evaluation bundle shared by all Stage 2 experiments, plus result persistence.

``evaluate_bundle`` reports, for the same rows and the same gameweeks, forecast accuracy (one gameweek and three-gameweek sums),
top-end calibration, captaincy and lineup selection, each with an effect size against the control and a gameweek-cluster or
block-bootstrap interval. Transfer-decision performance needs the counterfactual simulator and is run separately for finalists
(``scripts/v2/run_stage2_counterfactual.py``).
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.experiments import common as C
from elitefpl.experiments import metrics as M

OUT = Path(config.PROJECT_ROOT, "docs", "v2", "stage2")


def _clean(o):
    if isinstance(o, pd.DataFrame):
        return json.loads(o.to_json(orient="records", double_precision=6))
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    return o


def evaluate_bundle(df: pd.DataFrame, models: list[str], split: str, control: str = "ensemble", experiment: str | None = None, cfg: dict | None = None,
                    finalists: list[str] | None = None, captain_effect: float = 0.3) -> dict:
    """``split`` is 'dev' or 'holdout'. A holdout evaluation is registered (and refused if the same configuration was already read)."""
    if split == "holdout":
        for f in finalists or models:
            if f != control:
                C.register_holdout_use(experiment or "unnamed", f, {**(cfg or {}), "models": sorted(models)})
        mask = C.holdout_mask(df)
    else:
        mask = C.dev_mask(df)
    d = df[mask]
    t0 = time.time()
    res: dict = {"split": split, "rows": int(len(d)), "models": models, "control": control}
    res["accuracy_1gw"] = M.accuracy(d, models, control)
    res["accuracy_3gw_sum"] = M.accuracy(d, models, control, horizon=3)
    res["topn_calibration"] = M.topn_calibration(d, models)
    for pool in ("selected20", "union"):
        tab = M.captain_table(d, models, pool)
        res[f"captaincy_{pool}"] = M.captain_summary(tab, models, control, captain_effect)
    lt = M.lineup_table(d, models)
    res["lineup_template_squad"] = M.lineup_summary(lt, models, control)
    res["seconds"] = round(time.time() - t0, 1)
    return res


def save(name: str, res: dict, extra: dict | None = None) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / f"{name}.json"
    p.write_text(json.dumps({**{k: _clean(v) for k, v in res.items()}, **(extra or {})}, indent=2, default=_clean))
    return p


def show(res: dict, keys=("accuracy_1gw", "topn_calibration", "captaincy_selected20", "lineup_template_squad")) -> None:
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    for k in keys:
        print(f"--- {k} ({res['split']})")
        t = res[k].copy()
        for c in t.columns:
            if t[c].dtype == object and len(t) and isinstance(t[c].iloc[0], list):
                t[c] = t[c].map(lambda v: "[" + ", ".join(f"{x:+.3f}" for x in v) + "]" if isinstance(v, list) else v)
        print(t.round(3).to_string(index=False))
