"""Experiment H (historical part): Bench Boost / Triple Captain timing over every six-gameweek sliding window (the GW14-19 situation), three realistic policies on template squads.

  FIXED     at the window start choose the week with the highest forecast gain among the window and commit to it;
  ROLLING   (the incumbent's behaviour: the schedule search is re-run every week) play in week w if w is the argmax of the forecasts *made at w* for the remaining weeks; forced in the last week;
  ADAPTIVE  play in the first week whose forecast gain (made at that deadline) reaches a threshold tau fitted on EARLIER seasons only (median forecast gain for the first season); forced in the last week.
  AVERAGE   mean realised gain of the window's weeks (an arbitrary week);  ORACLE  best realised week (unattainable diagnostic bound).
Realised gains: Bench Boost = points of the four benched players of the template squad; Triple Captain = the captain's points (one extra copy). Windows overlap (they slide by one gameweek), so
uncertainty uses a circular block bootstrap over windows in time order (block = 6) and the effective number of independent windows is reported.

    .venv/bin/python scripts/v5/h_windows.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.evaluation.bootstrap import circular_block_bootstrap, effective_sample_size, minimum_detectable_effect
from elitefpl.experiments import metrics as M

FC = config.PROCESSED_DIR / "v2" / "forecasts_h8.parquet"
OUT = Path(config.PROJECT_ROOT, "docs", "v5", "stage5", "h_windows.json")
L = 6


def prep():
    fc = pd.read_parquet(FC)
    fc = fc[fc["ensemble"].notna() & (fc["nfix"] >= 0)]
    teams = pd.read_parquet(config.PROCESSED_DIR / "v2" / "stage2_frame.parquet", columns=["season", "k", "t", "player_id", "team"])
    fc = fc.merge(teams, on=["season", "k", "t", "player_id"], how="left").dropna(subset=["team"]).reset_index(drop=True)
    real = []
    for (season, k), g in fc[fc["lead"] == 0].groupby(["season", "k"]):
        sq = M.template_squad(g)
        if len(sq) != 15:
            continue
        sub = g.loc[sq]
        et = sub["element_type"].astype(int).to_numpy()
        xi, bench, cap, _ = M.choose_xi(sub["ensemble"].to_numpy(), et)
        real.append({"season": season, "k": int(k), "bb_fc": float(sub["ensemble"].to_numpy()[bench].sum()), "bb_real": float(sub["actual"].to_numpy()[bench].sum()),
                     "tc_fc": float(sub["ensemble"].to_numpy()[cap]), "tc_real": float(sub["actual"].to_numpy()[cap])})
    lead0 = pd.DataFrame(real)
    fixed = []  # forecasts made at k0 for week t, for the squad template chosen at k0
    for (season, k0), g0 in fc.groupby(["season", "k"]):
        sq = M.template_squad(g0[g0["lead"] == 0])
        if len(sq) < 15:
            continue
        ids = g0[g0["lead"] == 0].loc[sq, "player_id"].tolist()
        for t, gt in g0.groupby("t"):
            sub = gt[gt["player_id"].isin(ids)].set_index("player_id").reindex(ids)
            if sub["ensemble"].isna().any():
                continue
            et = sub["element_type"].astype(int).to_numpy()
            xi, bench, cap, _ = M.choose_xi(sub["ensemble"].to_numpy(), et)
            fixed.append({"season": season, "k0": int(k0), "t": int(t), "bb_fc": float(sub["ensemble"].to_numpy()[bench].sum()), "tc_fc": float(sub["ensemble"].to_numpy()[cap])})
    return lead0, pd.DataFrame(fixed)


def main() -> None:
    lead0, fixed = prep()
    seasons = sorted(lead0["season"].unique())
    rows = []
    for chip in ("bb", "tc"):
        for si, season in enumerate(seasons):
            ls = lead0[lead0["season"] == season].sort_values("k")
            ks = ls["k"].to_numpy()
            prev = lead0[lead0["season"].isin(seasons[:si])]
            # threshold fitted on earlier seasons: the quantile of the forecast gain that maximises the mean realised gain of the adaptive rule over their windows
            tau = float(np.median(ls[f"{chip}_fc"]))
            if len(prev):
                best = -1e9
                pk = {s: g.sort_values("k") for s, g in prev.groupby("season")}
                for q in np.linspace(0.4, 0.98, 30):
                    cand = float(np.quantile(prev[f"{chip}_fc"], q))
                    vals = []
                    for g in pk.values():
                        f, r = g[f"{chip}_fc"].to_numpy(), g[f"{chip}_real"].to_numpy()
                        for s0 in range(0, len(g) - L + 1):
                            hit = np.where(f[s0:s0 + L] >= cand)[0]
                            vals.append(r[s0 + (hit[0] if len(hit) else L - 1)])
                    if np.mean(vals) > best:
                        best, tau = float(np.mean(vals)), cand
            for s0 in range(0, len(ls) - L + 1):
                w = ls.iloc[s0:s0 + L]
                k0 = int(ks[s0])
                f, r = w[f"{chip}_fc"].to_numpy(), w[f"{chip}_real"].to_numpy()
                cand = fixed[(fixed["season"] == season) & (fixed["k0"] == k0) & fixed["t"].between(k0, k0 + L - 1)].sort_values("t")
                fx_week = int(cand.loc[cand[f"{chip}_fc"].idxmax(), "t"]) if len(cand) else k0
                fixed_gain = float(w.loc[w["k"] == fx_week, f"{chip}_real"].iloc[0]) if (w["k"] == fx_week).any() else np.nan
                # rolling: re-plan at every deadline with the forecasts made at that deadline for the remaining weeks
                roll_gain = np.nan
                for i, kk in enumerate(w["k"].to_numpy()):
                    rem = fixed[(fixed["season"] == season) & (fixed["k0"] == kk) & fixed["t"].between(kk, k0 + L - 1)].sort_values("t")
                    if i == L - 1 or (len(rem) and int(rem.loc[rem[f"{chip}_fc"].idxmax(), "t"]) == kk):
                        roll_gain = float(r[i])
                        break
                hit = np.where(f >= tau)[0]
                rows.append({"chip": chip, "season": season, "start": k0, "fixed": fixed_gain, "rolling": roll_gain, "adaptive": float(r[hit[0] if len(hit) else L - 1]), "average": float(r.mean()), "oracle": float(r.max()), "tau": tau})
    d = pd.DataFrame(rows).dropna()
    res: dict = {"window_length": L, "windows": {c: int((d.chip == c).sum()) for c in ("bb", "tc")}}
    for chip in ("bb", "tc"):
        x = d[d.chip == chip]
        res[chip] = {"mean_gain": {p: float(x[p].mean()) for p in ("fixed", "rolling", "adaptive", "average", "oracle")}, "paired_vs_rolling": {}}
        for p in ("fixed", "adaptive", "average"):
            diff = (x[p] - x["rolling"]).to_numpy()
            b = circular_block_bootstrap(diff, block=L, n_boot=4000)
            res[chip]["paired_vs_rolling"][p] = {**b.as_dict(), "effective_n": float(effective_sample_size(diff)), "mde_80pct_power": float(minimum_detectable_effect(b.se))}
        res[chip]["by_season"] = {s: {p: float(g[p].mean()) for p in ("fixed", "rolling", "adaptive", "average", "oracle")} for s, g in x.groupby("season")}
        res[chip]["share_of_oracle"] = {p: float(x[p].mean() / x["oracle"].mean()) for p in ("fixed", "rolling", "adaptive", "average")}
    OUT.write_text(json.dumps(res, indent=2, default=float))
    for chip in ("bb", "tc"):
        r = res[chip]
        print(f"\n{chip.upper()}  windows {res['windows'][chip]}  mean realised gain per window:", {k: round(v, 2) for k, v in r["mean_gain"].items()})
        for p, v in r["paired_vs_rolling"].items():
            print(f"   {p:9s} minus rolling: {v['mean']:+.2f}  95% [{v['ci95'][0]:+.2f}, {v['ci95'][1]:+.2f}]  effective n {v['effective_n']:.0f}  MDE {v['mde_80pct_power']:.2f}")
        print("   share of oracle:", {k: round(v, 2) for k, v in r["share_of_oracle"].items()}, "| by season rolling:", {s: round(v["rolling"], 2) for s, v in r["by_season"].items()})


if __name__ == "__main__":
    main()
