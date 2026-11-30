"""Did the 2026/27 BPS tweaks (official: 'reduce overlap with defensive contribution points and improve the bonus-point
prospects of goalkeepers, full-backs and attacking players') shift realised bonus per 90 versus 2025/26 (same gameweeks)?
Exact scoring is unaffected (bonus is a recorded field); this concerns the *predictive* bonus model."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.backtest.history import SeasonData

rng = np.random.default_rng(0)
names = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}


def load(season, max_gw=None):
    g = SeasonData(season).gw
    g = g[g.minutes > 0]
    return g[g.event <= max_gw] if max_gw else g


def rate(d):
    return d.bonus.sum() / d.minutes.sum() * 90


def boot_diff(a, b, n=2000):
    ga = {i: x for i, x in a.groupby("player_id")}
    gb = {i: x for i, x in b.groupby("player_id")}
    ia, ib = np.array(list(ga)), np.array(list(gb))
    out = []
    for _ in range(n):
        pa = pd.concat([ga[i] for i in rng.choice(ia, len(ia))])
        pb = pd.concat([gb[i] for i in rng.choice(ib, len(ib))])
        out.append(rate(pb) / rate(pa) - 1)
    return np.percentile(out, [2.5, 97.5])


last = int(load("2026-27").event.max())
A, C = load("2025-26", last), load("2026-27")
res = {"gameweeks": last, "by_position": {}}
for p in (1, 2, 3, 4):
    a, c = A[A.element_type == p], C[C.element_type == p]
    lo, hi = boot_diff(a, c, 800)
    res["by_position"][names[p]] = {"bonus_per90_2025_26": rate(a), "bonus_per90_2026_27": rate(c), "relative_change": rate(c) / rate(a) - 1,
                                    "ci95_relative_change": [float(lo), float(hi)], "share_2025_26": float(a.bonus.sum() / A.bonus.sum()), "share_2026_27": float(c.bonus.sum() / C.bonus.sum())}
Path(config.PROJECT_ROOT, "docs", "v2", "bonus_shift.json").write_text(json.dumps(res, indent=2))
print(f"GW1-{last}: bonus per 90 minutes, 2026/27 vs 2025/26 same gameweeks (95% player-bootstrap CI of the relative change)")
for k, v in res["by_position"].items():
    print(f"  {k:4s} {v['bonus_per90_2025_26']:.3f} -> {v['bonus_per90_2026_27']:.3f}  {v['relative_change']:+7.1%}  [{v['ci95_relative_change'][0]:+.0%}, {v['ci95_relative_change'][1]:+.0%}]  share of all bonus {v['share_2025_26']:.1%} -> {v['share_2026_27']:.1%}")
