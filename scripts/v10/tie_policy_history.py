#!/usr/bin/env python3
"""Phase 7: which tie-break, if any, beats chance among near-tied alternatives? Historical test on three seasons of walk-forward forecasts (2023-24 .. 2025-26).

Unit of analysis: two players of the same position, same gameweek, both expected to play at least 45 minutes, whose ensemble forecasts differ by less than a tolerance. A rule picks one player using only
information available at the deadline; success = the picked player scores more points (ties count one half). Rules are chosen and fitted on 2023-24 and 2024-25 and confirmed on 2025-26 once.
A rule is called validated only if it beats the plain forecast pick AND chance with a bootstrap interval that excludes zero on BOTH the development seasons and the confirmation season.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path.home() / "elite-fpl-staging-2/data/processed/backtest/forecasts_all.parquet"
F = pd.read_parquet(ROOT)
F = F[(F.lead == 0) & (F.nfix == 1) & F.ensemble.notna() & F.structural.notna() & F.ridge.notna() & (F.c_xmins >= 45)].copy()
F["pos"] = F.element_type
RULES = {  # each returns a score; the higher score is picked
    "higher ensemble forecast (current)": lambda x: x.ensemble,
    "more expected minutes": lambda x: x.c_xmins,
    "higher start probability": lambda x: x.c_p_start_fx.clip(upper=1),
    "higher chance of 60+ minutes": lambda x: x.c_p60.clip(upper=1),
    "both models agree (structural and ridge); else forecast": lambda x: np.where((x.structural - x.ridge).abs() < 0.15, x.ensemble, x.ensemble),  # placeholder replaced below
    "more recent minutes (last 5)": lambda x: x.f_last5_min.fillna(0),
    "better recent points (last 5)": lambda x: x.f_last5_pts.fillna(0),
    "season points per game (shrunk)": lambda x: x.f_ppg_shrunk.fillna(0),
    "higher ownership": lambda x: x.selected.fillna(0),
    "higher price": lambda x: x.price,
    "lower price (cheaper, more upside per cost)": lambda x: -x.price,
    "lower structural-ridge disagreement": lambda x: -(x.structural - x.ridge).abs(),
}
TOL = 0.5
rng = np.random.default_rng(11)


def pairs(df, per_group=400):
    out = []
    for (s, t, p), g in df.groupby(["season", "t", "pos"]):
        if len(g) < 4:
            continue
        idx = rng.choice(len(g), (min(per_group, len(g) * 5), 2))
        idx = idx[idx[:, 0] != idx[:, 1]]
        a, b = g.iloc[idx[:, 0]].reset_index(drop=True), g.iloc[idx[:, 1]].reset_index(drop=True)
        keep = (a.ensemble - b.ensemble).abs() < TOL
        a, b = a[keep].reset_index(drop=True), b[keep].reset_index(drop=True)
        out.append((a, b, np.full(len(a), s)))
    return out


def evaluate(blocks, seasons):
    res = {k: [] for k in RULES}
    rand = []
    for a, b, s in blocks:
        if len(a) == 0 or s[0] not in seasons:
            continue
        gain = np.sign(a.actual - b.actual)  # +1 if a scored more
        for k, fn in RULES.items():
            va, vb = np.asarray(fn(a), float), np.asarray(fn(b), float)
            if k.startswith("both models agree"):
                agree = ((a.structural - a.ridge).abs() < 0.15) & ((b.structural - b.ridge).abs() < 0.15)
                va, vb = np.where(agree, a.c_xmins, a.ensemble), np.where(agree, b.c_xmins, b.ensemble)
            pick = np.where(va > vb, 1, np.where(va < vb, -1, 0))
            res[k].append(np.where(pick == 0, 0.5, np.where(pick == gain, 1.0, np.where(gain == 0, 0.5, 0.0))))
        rand.append(np.where(gain == 0, 0.5, (rng.random(len(gain)) < 0.5) * 1.0))
    return {k: np.concatenate(v) for k, v in res.items()}, np.concatenate(rand)


def ci(x, B=400):
    m = [rng.choice(x, len(x)).mean() for _ in range(B)]
    return np.percentile(m, 2.5), np.percentile(m, 97.5)


blocks = pairs(F)
print(f"near-tie pairs: tolerance {TOL} forecast points, same position, same gameweek, both expected to play >= 45 min: {sum(len(a) for a, _, _ in blocks)} pairs from {F.season.nunique()} seasons")
dev, devr = evaluate(blocks, {"2023-24", "2024-25"})
tst, tstr = evaluate(blocks, {"2025-26"})
rows = []
cur_d, cur_t = dev["higher ensemble forecast (current)"], tst["higher ensemble forecast (current)"]
for k in RULES:
    d, t = dev[k], tst[k]
    ld, hd = ci(d - cur_d) if k != "higher ensemble forecast (current)" else (0, 0)
    lt, ht = ci(t - cur_t) if k != "higher ensemble forecast (current)" else (0, 0)
    cd, ct = ci(d), ci(t)
    ok = k != "higher ensemble forecast (current)" and ld > 0 and lt > 0
    rows.append({"rule": k, "dev win rate": round(d.mean(), 4), "dev 95%": f"[{cd[0]:.3f},{cd[1]:.3f}]", "confirm win rate": round(t.mean(), 4), "confirm 95%": f"[{ct[0]:.3f},{ct[1]:.3f}]",
                 "beats current pick (dev CI)": f"{d.mean() - cur_d.mean():+.4f} [{ld:+.3f},{hd:+.3f}]", "beats current pick (confirm CI)": f"{t.mean() - cur_t.mean():+.4f} [{lt:+.3f},{ht:+.3f}]", "validated": ok})
T = pd.DataFrame(rows)
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 60)
print(T.to_string(index=False))
print(f"chance: dev {devr.mean():.3f}, confirm {tstr.mean():.3f}")
T.to_csv(sys.argv[1] + "/history_tiebreak_rules.csv", index=False)
