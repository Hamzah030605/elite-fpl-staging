"""S3.5 Chip timing under uncertainty: fixed commitments versus adaptive thresholds for Bench Boost and Triple Captain.

Template squads (the 15 most-owned legal players of each gameweek), forecasts from the walk-forward control ensemble (eight-week archive), realised
points after the fact. The chip windows are GW3-19 and GW20-38 (first and second set); each chip is played once per window and must be played by its
last gameweek. Gains: Bench Boost = points of the four benched players; Triple Captain = one extra copy of the captain's points.
  FIXED     at the first week of the window choose the week with the highest forecast gain among the next eight and commit to it (information: that
            gameweek's forecasts, so later news cannot be used);
  ADAPTIVE  each week play the chip if this week's forecast gain (made at that deadline) reaches a threshold; the threshold is chosen on EARLIER seasons
            only (the value maximising realised gain there), the default for the first season being the median forecast gain; forced play in the last week;
  AVERAGE   the mean realised gain of the window's weeks (what an arbitrary week yields);   ORACLE the best realised week (unattainable bound).
Six windows per chip: this experiment has almost no power; results are descriptive.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.experiments import metrics as M

FC = config.PROCESSED_DIR / "v2" / "forecasts_h8.parquet"
WINDOWS = {"first": (3, 19), "second": (20, 38)}


def gains(g: pd.DataFrame, squad_idx, score_col: str):
    sub = g.loc[squad_idx]
    et = sub["element_type"].astype(int).to_numpy()
    xi, bench, cap, _vice = M.choose_xi(sub[score_col].to_numpy(), et)
    return {"bb_fc": float(sub[score_col].to_numpy()[bench].sum()), "bb_real": float(sub["actual"].to_numpy()[bench].sum()),
            "tc_fc": float(sub[score_col].to_numpy()[cap]), "tc_real": float(sub["actual"].to_numpy()[cap])}


def main() -> int:
    fc = pd.read_parquet(FC)
    fc = fc[fc["ensemble"].notna() & (fc["nfix"] >= 0)]
    teams = pd.read_parquet(config.PROCESSED_DIR / "v2" / "stage2_frame.parquet", columns=["season", "k", "t", "player_id", "team"])
    fc = fc.merge(teams, on=["season", "k", "t", "player_id"], how="left").dropna(subset=["team"]).reset_index(drop=True)
    rows = []
    for (season, k), g in fc[fc["lead"] == 0].groupby(["season", "k"]):
        sq = M.template_squad(g)
        if len(sq) == 15:
            rows.append({"season": season, "k": int(k), **gains(g, sq, "ensemble")})
    lead0 = pd.DataFrame(rows)
    # forecasts made at k0 for week t (lead 0-7), template squad fixed at k0
    fixed = []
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
    fixed = pd.DataFrame(fixed)
    out = {"windows": {}, "note": "six windows per chip; descriptive only"}
    seasons = sorted(lead0["season"].unique())
    summary = []
    for chip in ("bb", "tc"):
        for half, (a, b) in WINDOWS.items():
            for si, season in enumerate(seasons):
                w = lead0[(lead0["season"] == season) & lead0["k"].between(a, b)].sort_values("k")
                if len(w) < 8:
                    continue
                real, fcst = w[f"{chip}_real"].to_numpy(), w[f"{chip}_fc"].to_numpy()
                # fixed commitment at the window start
                k0 = int(w["k"].min())
                cand = fixed[(fixed["season"] == season) & (fixed["k0"] == k0) & fixed["t"].between(k0, min(k0 + 7, b))]
                t_star = int(cand.loc[cand[f"{chip}_fc"].idxmax(), "t"]) if len(cand) else k0
                fixed_gain = float(w.loc[w["k"] == t_star, f"{chip}_real"].iloc[0]) if (w["k"] == t_star).any() else np.nan
                # adaptive threshold from earlier seasons only
                prev = lead0[lead0["season"].isin(seasons[:si]) & lead0["k"].between(a, b)]
                if len(prev):
                    best_tau, best_val = None, -1e9
                    for tau in np.quantile(prev[f"{chip}_fc"], np.linspace(0.5, 0.98, 25)):
                        vals = []
                        for _s2, pw in prev.groupby("season"):
                            pw = pw.sort_values("k")
                            hit = pw[pw[f"{chip}_fc"] >= tau]
                            vals.append(float((hit if len(hit) else pw.tail(1)).iloc[0][f"{chip}_real"]))
                        if np.mean(vals) > best_val:
                            best_tau, best_val = tau, float(np.mean(vals))
                else:
                    best_tau = float(np.median(fcst))
                hit = np.where(fcst >= best_tau)[0]
                ad_gain = float(real[hit[0] if len(hit) else -1])
                summary.append({"chip": chip, "half": half, "season": season, "fixed_week": t_star, "fixed": fixed_gain, "adaptive": ad_gain, "adaptive_week": int(w["k"].iloc[hit[0] if len(hit) else -1]),
                                "average_week": float(real.mean()), "oracle": float(real.max()), "tau": float(best_tau)})
    s = pd.DataFrame(summary)
    out["windows"] = json.loads(s.to_json(orient="records"))
    out["means"] = {c: {p: float(s[s["chip"] == c][p].mean()) for p in ("fixed", "adaptive", "average_week", "oracle")} for c in ("bb", "tc")}
    out["adaptive_minus_fixed"] = {c: {"mean": float((s[s["chip"] == c]["adaptive"] - s[s["chip"] == c]["fixed"]).mean()), "windows": int((s["chip"] == c).sum()),
                                       "sd": float((s[s["chip"] == c]["adaptive"] - s[s["chip"] == c]["fixed"]).std())} for c in ("bb", "tc")}
    p = Path(config.PROJECT_ROOT, "docs", "v2", "stage3")
    p.mkdir(exist_ok=True)
    (p / "s35_chip_timing.json").write_text(json.dumps(out, indent=2, default=float))
    print(s.round(2).to_string(index=False))
    print(json.dumps({"means": out["means"], "adaptive_minus_fixed": out["adaptive_minus_fixed"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
