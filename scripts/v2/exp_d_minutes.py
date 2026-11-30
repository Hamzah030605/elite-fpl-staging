"""Experiment D: expected minutes as a full distribution.

Classes per fixture: 0 = did not play, 1 = 1-59 min, 2 = 60+ min. The structural model implies class probabilities and an
expected-minutes figure; this experiment compares (on single-fixture rows, where the three probabilities are real
probabilities):
  D0   structural (production)           D1  multinomial logit, minutes history + empirical-Bayes availability
  D2   gradient boosting, same inputs    D3  D2 + exact suspension tracking (red cards, yellow-card ban thresholds)
Scored by log-loss, multiclass Brier, ranked probability score (classes are ordered), calibration error of P(60+) and P(absent),
and MAE of expected minutes (class-conditional means by position, estimated on earlier data). Downstream: the D3 outputs are
stacked into the per-position ridge of Experiment A and evaluated for forecast accuracy, captaincy and lineup selection.
"""
from __future__ import annotations

import sys
import time

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from elitefpl.evaluation.nested import outer_blocks
from elitefpl.experiments import common as C
from elitefpl.experiments import minutes as MN
from elitefpl.experiments import runner as R

BASE = ["f_last5_min", "f_last3_min", "f_season_min", "f_prev_min", "f_n_matches", "element_type", "price", "lead", "c_xmins", "c_p60", "c_p_start_fx",
        "c_pts_app", "m_home", "eb_p60", "eb_papp", "eb_pstart", "h_last_min", "h_zero_run"]
SUSP = ["susp_red", "susp_yellow", "yc_to_ban", "h_rc_last", "h_yc_last", "h_yc", "h_red_age"]
LGB = dict(n_estimators=250, learning_rate=0.05, num_leaves=15, min_child_samples=100, subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=5.0, verbose=-1, random_state=0)


def walk_forward_probs(df, mask, make_model, features, block=5, min_train=5000):
    out = np.full((len(df), 3), np.nan)
    d = C.add_time(df)
    for _, test_idx, train_idx in outer_blocks(d, block):
        tr = d.loc[train_idx][mask.loc[train_idx]]
        te = d.loc[test_idx][mask.loc[test_idx]]
        if len(tr) < min_train or len(te) == 0:
            continue
        med = tr[features].median()
        m = make_model().fit(tr[features].fillna(med).fillna(0), tr["y"])
        p = m.predict_proba(te[features].fillna(med).fillna(0))
        full = np.zeros((len(te), 3))
        full[:, m.classes_.astype(int)] = p
        out[d.index.get_indexer(te.index)] = full
    return out


def class_means(df, mask):
    """Class-conditional mean minutes by position from earlier rows (walk-forward at the block level)."""
    d = C.add_time(df)
    out = np.full((len(df), 2), np.nan)
    for _, test_idx, train_idx in outer_blocks(d, 5):
        tr = d.loc[train_idx][mask.loc[train_idx]]
        if len(tr) < 5000:
            continue
        te = d.loc[test_idx]
        tab = tr.groupby(["element_type", "y"])["actual_minutes"].mean().unstack()
        for et in (1, 2, 3, 4):
            sel = (te["element_type"] == et).to_numpy()
            if sel.any() and et in tab.index:
                out[d.index.get_indexer(te.index[sel]), 0] = tab.loc[et, 1]
                out[d.index.get_indexer(te.index[sel]), 1] = tab.loc[et, 2]
    return out


def score(p, y, emin, actual_min, gw):
    y = y.astype(int)
    p = np.clip(p, 1e-6, 1)
    p = p / p.sum(1, keepdims=True)
    oh = np.eye(3)[y]
    ll = -np.log(p[np.arange(len(y)), y])
    brier = ((p - oh) ** 2).sum(1)
    cp, co = np.cumsum(p, 1)[:, :2], np.cumsum(oh, 1)[:, :2]
    rps = ((cp - co) ** 2).sum(1) / 2
    ae = np.abs(emin - actual_min)

    def ece(prob, event, bins=10):
        q = pd.qcut(prob, bins, duplicates="drop")
        g = pd.DataFrame({"p": prob, "e": event, "q": q}).groupby("q", observed=True).agg(p=("p", "mean"), e=("e", "mean"), n=("p", "size"))
        return float((g["n"] * (g["p"] - g["e"]).abs()).sum() / g["n"].sum())

    return {"logloss": ll, "brier": brier, "rps": rps, "mae_min": ae, "ece_p60": ece(p[:, 2], (y == 2).astype(float)), "ece_absent": ece(p[:, 0], (y == 0).astype(float)), "gw": gw}


def summarise(name, s, base):
    out = {"model": name, "n": len(s["logloss"])}
    ids = np.unique(s["gw"])
    pos = {g: i for i, g in enumerate(ids)}
    gi = np.array([pos[g] for g in s["gw"]])
    cnt = np.bincount(gi).astype(float)
    rng = np.random.default_rng(0)
    pick = rng.integers(0, len(ids), size=(2000, len(ids)))
    for m in ("logloss", "brier", "rps", "mae_min"):
        v = np.bincount(gi, weights=s[m])
        out[m] = float(v.sum() / cnt.sum())
        if base is not None:
            vb = np.bincount(gi, weights=base[m])
            diff = v[pick].sum(1) / cnt[pick].sum(1) - vb[pick].sum(1) / cnt[pick].sum(1)
            out[f"{m}_minus_structural"] = float(v.sum() / cnt.sum() - vb.sum() / cnt.sum())
            out[f"{m}_ci95"] = [float(np.quantile(diff, 0.025)), float(np.quantile(diff, 0.975))]
    out["ece_p60"], out["ece_absent"] = s["ece_p60"], s["ece_absent"]
    return out


def main() -> int:
    t0 = time.time()
    df = C.load()
    df = MN.add_history(df).reset_index(drop=True)
    one = (df["nfix"] == 1) & df["actual_minutes"].notna()
    df["y"] = MN.class_of(df["actual_minutes"])
    sp = MN.structural_class_probs(df)
    models = {"D1_logit": (lambda: make_pipeline(StandardScaler(), LogisticRegression(C=0.5, max_iter=300)), BASE),
              "D2_boosted": (lambda: lgb.LGBMClassifier(objective="multiclass", **LGB), BASE),
              "D3_boosted_susp": (lambda: lgb.LGBMClassifier(objective="multiclass", **LGB), BASE + SUSP)}
    probs = {"D0_structural": sp}
    for name, (mk, feats) in models.items():
        probs[name] = walk_forward_probs(df, one, mk, feats)
        print(name, "fitted", round(time.time() - t0), "s", flush=True)
    cm = class_means(df, one)
    df["gw"] = R.M.gw_key(df)
    res = {}
    skip_hold = "--no-holdout" in sys.argv
    for split in ("dev",) if skip_hold else ("dev", "holdout"):
        msk = (C.dev_mask(df) if split == "dev" else C.holdout_mask(df)) & one
        ok = msk.copy()
        for p in probs.values():
            ok &= ~np.isnan(p).any(1)
        ok &= ~np.isnan(cm).any(1)
        if split == "holdout":
            # v1 of this experiment (crude suspension flags) already read the holdout; D1/D2 are unchanged and are recomputed
            # identically (registered as repeats). D3 changed after the v1 holdout diagnostics were seen, so it is a new
            # configuration whose holdout result is exploratory; the v1 figures remain the primary prospective numbers.
            for f in ("D1_logit", "D2_boosted"):
                C.register_holdout_use("D_minutes", f, {"features": f, "block": 5}, allow_repeat=True)
            C.register_holdout_use("D_minutes", "D3_boosted_susp", {"features": "D3_boosted_susp", "block": 5, "version": "v2_exact_suspension", "informed_by_v1_holdout_diagnostics": True})
        rows, base = [], None
        y = df.loc[ok, "y"].to_numpy()
        am = df.loc[ok, "actual_minutes"].to_numpy()
        gw = df.loc[ok, "gw"].to_numpy()
        for name, p in probs.items():
            pp = p[ok.to_numpy()]
            emin = pp[:, 1] * cm[ok.to_numpy(), 0] + pp[:, 2] * cm[ok.to_numpy(), 1] if name != "D0_structural" else df.loc[ok, "c_xmins"].to_numpy()
            s = score(pp, y, emin, am, gw)
            base = s if name == "D0_structural" else base
            rows.append(summarise(name, s, None if name == "D0_structural" else base))
        res[split] = {"rows": int(ok.sum()), "gameweeks": int(len(np.unique(gw))), "models": rows}
        print(f"--- {split}: {ok.sum()} single-fixture rows, {len(np.unique(gw))} gameweeks")
        print(pd.DataFrame(rows)[["model", "logloss", "logloss_minus_structural", "brier", "rps", "mae_min", "ece_p60", "ece_absent"]].round(4).to_string(index=False), flush=True)
        # suspension tracking diagnostics
        d = df[ok]
        diag = {}
        for flag in ("susp_red", "susp_yellow"):
            f = d[d[flag] > 0]
            if len(f):
                diag[flag] = {"flagged_rows": int(len(f)), "share_actually_absent": float((f["y"] == 0).mean()), "share_absent_unflagged": float((d[d[flag] == 0]["y"] == 0).mean()),
                              "structural_mean_p_absent_on_flagged": float(sp[f.index.to_numpy(), 0].mean())}
        res[split]["suspension_diagnostics"] = diag
        print("suspension diagnostics:", diag, flush=True)
    # downstream: stack D3 outputs into the per-position ridge of experiment A
    pd3 = probs["D3_boosted_susp"]
    for i, c in enumerate(("d_p0", "d_p1", "d_p2")):
        df[c] = np.where(np.isnan(pd3[:, i]), sp[:, i], pd3[:, i])
    df["d_emin"] = df["d_p1"] * np.nanmean(cm[:, 0]) + df["d_p2"] * np.nanmean(cm[:, 1])
    import importlib.util

    spec = importlib.util.spec_from_file_location("expA", str(R.Path(__file__).parent / "exp_a_fixture_ridge.py"))
    A = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(A)
    for c in ("lam_for", "lam_against", "p_cs"):
        df[f"x_{c}"] = df["nfix"] * df[f"m_{c}"]
    dstack = ["d_p0", "d_p1", "d_p2", "d_emin"]
    df["A3_ref"] = C.walk_forward(df, A.fit_predict(A.F0 + A.FX + ["structural"], True, 100.0))
    df["D4_stacked"] = C.walk_forward(df, A.fit_predict(A.F0 + A.FX + ["structural"] + dstack, True, 100.0))
    df["ens_A3_ref"] = 0.5 * df["structural"] + 0.5 * df["A3_ref"]
    df["ens_D4_stacked"] = 0.5 * df["structural"] + 0.5 * df["D4_stacked"]
    cmp = ["ensemble", "ridge", "structural", "A3_ref", "D4_stacked", "ens_A3_ref", "ens_D4_stacked"]
    common = df.dropna(subset=cmp)
    dev_b = R.evaluate_bundle(common, cmp, "dev")
    R.show(dev_b, keys=("accuracy_1gw", "captaincy_selected20", "lineup_template_squad"))
    df[["season", "k", "t", "player_id", "d_p0", "d_p1", "d_p2", "d_emin", "D4_stacked", "ens_D4_stacked", "A3_ref", "ens_A3_ref"]].to_parquet(C.config.PROCESSED_DIR / "v2" / "expD_predictions.parquet")
    if skip_hold:
        print("done (no holdout read)", round(time.time() - t0), "s")
        return 0
    hold_b = R.evaluate_bundle(common, cmp, "holdout", experiment="D_minutes_stacked", cfg={"stack": dstack, "alpha": 100.0, "version": "v2_exact_suspension", "informed_by_v1_holdout_diagnostics": True}, finalists=["D4_stacked", "ens_D4_stacked"])
    R.show(hold_b, keys=("accuracy_1gw", "captaincy_selected20", "lineup_template_squad"))
    R.save("expD", {"split": "both", "rows": int(len(df)), "models": cmp, "control": "ensemble", "classification": res, "downstream_dev": {k: v for k, v in dev_b.items() if k not in ("split", "rows", "models", "control")},
                    "downstream_holdout": {k: v for k, v in hold_b.items() if k not in ("split", "rows", "models", "control")}}, {"seconds": round(time.time() - t0)})
    print("done", round(time.time() - t0), "s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
