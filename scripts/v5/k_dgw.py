"""Experiment K: why are two-fixture players under-forecast? Component decomposition, strata and a gameweek-level permutation test.

The structural forecast is a sum of components (appearance, goals, assists, clean sheets, goals conceded, saves, bonus, defensive contribution, cards), so its bias can be split exactly by
rebuilding the realised points of each component from the archive. (The ridge half of the ensemble is not decomposable.)

    .venv/bin/python scripts/v5/k_dgw.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.backtest.history import SeasonData, season_scoring
from elitefpl.evaluation.bootstrap import cluster_bootstrap

OUT = Path(config.PROJECT_ROOT, "docs", "v5", "stage5", "k_dgw.json")
POS = {1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"}
DC_THR = {2: 10, 3: 12, 4: 12}
COMP = ["app", "goals", "assists", "cs", "gc", "saves", "bonus", "dc", "cards"]


def actual_components(season: str) -> pd.DataFrame:
    """Realised points per (player, event) by scoring component, summed over the gameweek's fixtures."""
    sc = season_scoring(season)
    g = SeasonData(season).gw.copy()
    pos = g["element_type"].map(POS)
    g["a_app"] = np.where(g["minutes"] >= 60, sc["long_play"], np.where(g["minutes"] > 0, sc["short_play"], 0))
    g["a_goals"] = g["goals_scored"] * pos.map(sc["goals_scored"])
    g["a_assists"] = g["assists"] * sc["assists"]
    g["a_cs"] = (g["clean_sheets"] > 0) * pos.map(sc["clean_sheets"])
    g["a_gc"] = (g["goals_conceded"] // 2) * pos.map(sc["goals_conceded"])
    g["a_saves"] = (g["saves"] // 3) * sc["saves"]
    g["a_bonus"] = g["bonus"]
    thr = g["element_type"].map(DC_THR)
    g["a_dc"] = np.where(thr.notna() & (g["defensive_contribution"] >= thr.fillna(1e9)), pos.map(sc["defensive_contribution"]).fillna(0), 0)
    g["a_cards"] = g["yellow_cards"] * sc["yellow_cards"] + g["red_cards"] * sc["red_cards"]
    cols = [f"a_{c}" for c in COMP]
    out = g.groupby(["player_id", "event"])[[*cols, "total_points", "minutes"]].sum().reset_index().rename(columns={"event": "t"})
    out["season"] = season
    return out


def main() -> None:
    fr = pd.read_parquet(config.PROCESSED_DIR / "v2" / "stage2_frame_controls.parquet")
    fr = fr[(fr["lead"] == 0) & fr["nfix"].isin([1, 2])].dropna(subset=["structural", "ensemble"]).copy()
    act = pd.concat([actual_components(s) for s in sorted(fr["season"].unique())])
    d = fr.merge(act, on=["season", "t", "player_id"], how="inner")
    d["cl"] = d["season"] + "_" + d["k"].astype(str)
    d["dgw"] = d["nfix"] == 2
    # exact reconciliation of the archive with the component rebuild (appearance + components + own goals / penalties not in the list)
    comp_sum = d[[f"a_{c}" for c in COMP]].sum(axis=1)
    res: dict = {"rows": int(len(d)), "dgw_rows": int(d.dgw.sum()), "dgw_gameweeks": int(d[d.dgw].cl.nunique()), "component_rebuild_vs_total_points": {"mean_abs_gap": float((d["total_points"] - comp_sum).abs().mean()),
                 "share_rows_exact": float(((d["total_points"] - comp_sum).abs() < 1e-9).mean())}}

    def bias(m, forecast_col, actual_col):
        x = (m[actual_col] - m[forecast_col]).to_numpy()
        b = cluster_bootstrap(x, m["cl"].to_numpy(), n_boot=3000).as_dict()
        return {"mean": b["mean"], "ci95": b["ci95"]}

    tab = {}
    for scope, m in (("single fixture", d[~d.dgw]), ("double gameweek", d[d.dgw]), ("DGW starters (xmins>=140)", d[d.dgw & (d["c_xmins"] >= 140)]), ("single starters (xmins>=70)", d[~d.dgw & (d["c_xmins"] >= 70)])):
        row = {"n": int(len(m)), "total_structural_bias": bias(m, "structural", "total_points"), "total_ensemble_bias": bias(m, "ensemble", "total_points"), "components": {}}
        for c in COMP:
            row["components"][c] = {"forecast": float(m[f"c_pts_{c}"].mean()), "actual": float(m[f"a_{c}"].mean()), **bias(m, f"c_pts_{c}", f"a_{c}")}
        row["minutes"] = {"forecast": float(m["c_xmins"].mean()), "actual": float(m["minutes"].mean())}
        tab[scope] = row
    res["scopes"] = tab
    g2 = d[d.dgw]
    res["dgw_by_season"] = {s: {"n": int(len(x)), "gameweeks": int(x.cl.nunique()), "structural_bias": float((x.total_points - x.structural).mean()), "ensemble_bias": float((x.total_points - x.ensemble).mean())} for s, x in g2.groupby("season")}
    res["dgw_by_gameweek"] = {k: {"n": int(len(x)), "ensemble_bias": round(float((x.total_points - x.ensemble).mean()), 3)} for k, x in g2.groupby("cl")}
    res["dgw_by_position"] = {POS[int(p)]: {"n": int(len(x)), "ensemble_bias": float((x.total_points - x.ensemble).mean())} for p, x in g2.groupby("element_type")}
    # is the excess driven by a few gameweeks or by a few components?  (a) leave-one-gameweek-out
    gws = sorted(g2.cl.unique())
    loo = [float((g2[g2.cl != g].total_points - g2[g2.cl != g].ensemble).mean()) for g in gws]
    res["leave_one_dgw_out_ensemble_bias"] = {"min": min(loo), "max": max(loo)}
    # (b) permutation test over gameweeks: does a random set of gameweeks of the same size show a bias this large?
    rng = np.random.default_rng(0)
    allgw = np.array(sorted(d.cl.unique()))
    per_gw = d.groupby("cl").apply(lambda x: pd.Series({"s": (x.total_points - x.ensemble).sum(), "n": len(x)}), include_groups=False)
    obs = (d[d.dgw].total_points - d[d.dgw].ensemble).mean()
    n_dgw_rows = int(d.dgw.sum())
    sims = []
    for _ in range(4000):
        pick = rng.choice(allgw, size=len(gws), replace=False)
        s = per_gw.loc[pick]
        sims.append(float(s["s"].sum() / s["n"].sum()))
    res["permutation"] = {"observed_dgw_bias": float(obs), "null_mean": float(np.mean(sims)), "null_sd": float(np.std(sims)), "p_value_one_sided": float((np.array(sims) >= obs).mean()), "draws": 4000, "dgw_rows": n_dgw_rows}
    # (c) rate versus count: per-appearance points in DGW fixtures (is a player's per-90 output different when he plays twice?)
    for label, m in (("single starters", d[~d.dgw & (d.c_xmins >= 70)]), ("DGW starters", d[d.dgw & (d.c_xmins >= 140)])):
        res.setdefault("points_per_90", {})[label] = {"actual": float(m.total_points.sum() / m.minutes.sum() * 90), "forecast": float(m.ensemble.sum() / m.c_xmins.sum() * 90)}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=2, default=float))
    print(json.dumps({k: res[k] for k in ("rows", "dgw_rows", "dgw_gameweeks", "component_rebuild_vs_total_points", "permutation", "leave_one_dgw_out_ensemble_bias", "points_per_90", "dgw_by_season", "dgw_by_position")}, indent=1, default=float))
    for scope in ("double gameweek", "DGW starters (xmins>=140)"):
        t = tab[scope]
        print(f"\n{scope}: n={t['n']}  structural bias {t['total_structural_bias']['mean']:+.3f} {t['total_structural_bias']['ci95']}  ensemble {t['total_ensemble_bias']['mean']:+.3f}  minutes fc {t['minutes']['forecast']:.1f} act {t['minutes']['actual']:.1f}")
        for c in COMP:
            x = t["components"][c]
            print(f"   {c:8s} forecast {x['forecast']:+.3f} actual {x['actual']:+.3f}  bias {x['mean']:+.3f} [{x['ci95'][0]:+.3f}, {x['ci95'][1]:+.3f}]")


if __name__ == "__main__":
    main()
