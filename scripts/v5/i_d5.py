"""Experiment I: D5 expected-minutes challenger, ablation against frozen D4 / the control. See docs/v4/EXPERIMENT_REGISTRY.md (Stage 5, I) and src/elitefpl/experiments/returner.py.

    .venv/bin/python scripts/v5/i_d5.py fit        # features + walk-forward class probabilities for every variant (cached)
    .venv/bin/python scripts/v5/i_d5.py analyse    # minutes metrics, returner cohort, paired intervals
    .venv/bin/python scripts/v5/i_d5.py stack dev  # downstream ensemble on development data
"""

from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.backtest.history import SeasonData
from elitefpl.evaluation.bootstrap import cluster_bootstrap
from elitefpl.experiments import common as C
from elitefpl.experiments import models as MD
from elitefpl.experiments import returner as RET
from elitefpl.forward.candidates import training_frame

OUT = Path(config.PROJECT_ROOT, "docs", "v5", "stage5")
CACHE = config.PROCESSED_DIR / "v5" / "d5_frame_probs.parquet"
LGBP = {**MD.LGB, "n_jobs": 2}
V0 = MD.BASE + MD.SUSP
VARIANTS = {"V0_D4features": V0, "V1_layoff": V0 + RET.LAYOFF, "V2_layoff_team": V0 + RET.LAYOFF + RET.TEAM, "V3_layoff_comp": V0 + RET.LAYOFF + RET.COMP, "V4_all": V0 + RET.ALL}


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, str(Path(__file__).resolve().parents[1] / "v2" / path))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def build_frame() -> pd.DataFrame:
    df, _ = training_frame()  # control forecasts, D4 history features and the stored D4 stack inputs, interactions
    ref = pd.read_parquet(config.PROCESSED_DIR / "v2" / "expD_predictions.parquet")[["season", "k", "t", "player_id", "D4_stacked", "ens_D4_stacked"]]
    df = df.merge(ref, on=["season", "k", "t", "player_id"], how="left")
    sd = {}
    for s in sorted(df["season"].unique()):
        d = SeasonData(s)
        sd[s] = (d.gw[["player_id", "event", "kickoff_time", "minutes", "starts", "team_id", "fixture"]], d.fixtures)
    df = RET.add_features(df, sd)
    df["d_p0_ref"], df["d_p1_ref"], df["d_p2_ref"] = df["d_p0"], df["d_p1"], df["d_p2"]
    return df.reset_index(drop=True)


def fit() -> None:
    t0 = time.time()
    D = _load("expd", "exp_d_minutes.py")
    df = build_frame()
    print(f"frame {len(df)} rows, features built in {time.time() - t0:.0f}s", flush=True)
    one = (df["nfix"] == 1) & df["actual_minutes"].notna()
    for name, feats in VARIANTS.items():
        p = D.walk_forward_probs(df, one, lambda: lgb.LGBMClassifier(objective="multiclass", **LGBP), feats)
        for i in range(3):
            df[f"{name}_p{i}"] = p[:, i]
        print(name, "done", f"{time.time() - t0:.0f}s", flush=True)
    cm = D.class_means(df, one)
    df["cm1"], df["cm2"] = cm[:, 0], cm[:, 1]
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    keep = ["season", "k", "t", "lead", "player_id", "element_type", "nfix", "actual_minutes", "y", "team", "structural", "ridge", "ensemble", "actual", "D4_stacked", "ens_D4_stacked",
            "d_p0_ref", "d_p1_ref", "d_p2_ref", "cm1", "cm2", *RET.ALL, "h_zero_run", "eb_pstart"] + [f"{n}_p{i}" for n in VARIANTS for i in range(3)]
    df[keep].to_parquet(CACHE)
    print("saved", CACHE, f"{time.time() - t0:.0f}s")


def logloss(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    return -np.log(np.clip(p[np.arange(len(y)), y.astype(int)], 1e-6, 1))


def analyse() -> None:
    df = pd.read_parquet(CACHE)
    df["split"] = np.where(C.holdout_mask(df), "holdout", "dev")
    df["cl"] = df["season"] + "_" + df["k"].astype(str)
    base = df[(df["nfix"] == 1) & df["actual_minutes"].notna() & df["V0_D4features_p0"].notna()].copy()
    base["y"] = base["y"].astype(int)
    # cohorts (known at the deadline of the origin gameweek k)
    base["returner"] = (base["r_block_len"] == 1) & (base["r_gap_before"] >= 3) & (base["r_start_pre_gap"] >= 0.75)
    base["recent_return"] = (base["r_block_len"].between(1, 3)) & (base["r_gap_before"] >= 3)
    res: dict = {"rows": int(len(base)), "cohort_sizes": {s: {"returner_lead0": int(((base.split == s) & base.returner & (base.lead == 0)).sum()), "returner_all_leads": int(((base.split == s) & base.returner).sum()),
                                                              "recent_return_all_leads": int(((base.split == s) & base.recent_return).sum())} for s in ("dev", "holdout")}}
    names = list(VARIANTS)
    for n in names:
        P = base[[f"{n}_p0", f"{n}_p1", f"{n}_p2"]].to_numpy()
        base[f"{n}_ll"] = logloss(P, base["y"].to_numpy())
        base[f"{n}_p60"], base[f"{n}_papp"] = P[:, 2], 1 - P[:, 0]
        base[f"{n}_emin"] = P[:, 1] * base["cm1"] + P[:, 2] * base["cm2"]
    Pref = base[["d_p0_ref", "d_p1_ref", "d_p2_ref"]].to_numpy()
    base["D4_ref_ll"] = logloss(Pref, base["y"].to_numpy())
    res["check_V0_reproduces_stored_D4_logloss"] = {s: [float(base[base.split == s]["V0_D4features_ll"].mean()), float(base[base.split == s]["D4_ref_ll"].mean())] for s in ("dev", "holdout")}
    for split in ("dev", "holdout"):
        sub = base[base.split == split]
        r: dict = {}
        for scope, m in (("all_rows", sub), ("lead0", sub[sub.lead == 0]), ("returner", sub[sub.returner]), ("recent_return", sub[sub.recent_return]), ("regulars", sub[(sub.r_block_len >= 4) & (sub.r_gap_before == 0)])):
            tab = {}
            for n in names:
                row = {"logloss": float(m[f"{n}_ll"].mean()), "mean_pred_p60": float(m[f"{n}_p60"].mean()), "mean_pred_papp": float(m[f"{n}_papp"].mean()), "mean_pred_emin": float(m[f"{n}_emin"].mean())}
                if n != "V0_D4features":
                    d = (m[f"{n}_ll"] - m["V0_D4features_ll"]).to_numpy()
                    row["delta_logloss_vs_V0"] = cluster_bootstrap(d, m["cl"].to_numpy(), n_boot=3000).as_dict() if len(m) > 30 else None
                tab[n] = row
            tab["realised"] = {"p60": float((m["y"] == 2).mean()), "papp": float((m["y"] > 0).mean()), "emin": float(m["actual_minutes"].mean()), "n": int(len(m))}
            r[scope] = tab
        res[split] = r
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "i_d5_minutes.json").write_text(json.dumps(res, indent=2, default=float))
    print(json.dumps(res["check_V0_reproduces_stored_D4_logloss"]), res["cohort_sizes"])
    for split in ("dev", "holdout"):
        print(f"\n=== {split}")
        for scope in ("all_rows", "returner", "recent_return", "regulars"):
            t = res[split][scope]
            print(f" {scope:14s} n={t['realised']['n']:6d} realised P60 {t['realised']['p60']:.3f} Papp {t['realised']['papp']:.3f} emin {t['realised']['emin']:.1f}")
            for n in names:
                x = t[n]
                dl = x.get("delta_logloss_vs_V0")
                print(f"    {n:16s} ll {x['logloss']:.4f}  pred P60 {x['mean_pred_p60']:.3f} Papp {x['mean_pred_papp']:.3f} emin {x['mean_pred_emin']:.1f}" + (f"   dLL {dl['mean']:+.4f} [{dl['ci95'][0]:+.4f}, {dl['ci95'][1]:+.4f}]" if dl else ""))


def stack(split: str, variant: str) -> None:
    """Downstream: replace D4's minutes inputs by a variant's in the per-position stacked ridge, then evaluate the ensemble against the control and frozen D4."""
    from elitefpl.experiments import runner as R

    A = _load("expa", "exp_a_fixture_ridge.py")
    df = build_frame()
    c = pd.read_parquet(CACHE)
    key = ["season", "k", "t", "player_id"]
    df = df.merge(c[key + [f"{variant}_p{i}" for i in range(3)] + ["cm1", "cm2"]], on=key, how="left")
    for i, col in enumerate(("d_p0", "d_p1", "d_p2")):
        df[col] = np.where(df[f"{variant}_p{i}"].isna(), df[f"{col}_ref"], df[f"{variant}_p{i}"])
    df["d_emin"] = df["d_p1"] * np.nanmean(df["cm1"]) + df["d_p2"] * np.nanmean(df["cm2"])
    dstack = ["d_p0", "d_p1", "d_p2", "d_emin"]
    name = "D5_stacked"
    df[name] = C.walk_forward(df, A.fit_predict(A.F0 + A.FX + ["structural"] + dstack, True, 100.0))
    df["ens_D5"] = 0.5 * df["structural"] + 0.5 * df[name]
    models = ["ensemble", "ens_D4_stacked", "ens_D5"]
    R.OUT = OUT
    res = R.evaluate_bundle(df, models, split, control="ensemble", experiment="I-D5-" + variant, cfg={"variant": variant, "stack": dstack, "alpha": 100.0, "stage": 5}, finalists=["ens_D5"])
    R.save(f"i_d5_stack_{variant}_{split}", res)
    R.show(res)


if __name__ == "__main__":
    {"fit": fit, "analyse": analyse}.get(sys.argv[1], lambda: stack(sys.argv[2], sys.argv[3]))() if sys.argv[1] in ("fit", "analyse") else stack(sys.argv[2], sys.argv[3])
