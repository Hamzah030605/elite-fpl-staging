"""Robustness: re-do headline intervals with 3-gameweek non-overlapping blocks (accounts for short-range autocorrelation between adjacent GWs)."""
import sys, pickle, numpy as np, pandas as pd
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from b1_common import *
acc = pickle.load(open(SCR / "s1_acc.pkl", "rb")); blks = acc["blks"]
grp = np.array([f"{b.split('|')[0]}|{(int(b.split('|')[1]) - 1) // 3}" for b in blks]); ug = sorted(set(grp)); gi = {g: i for i, g in enumerate(ug)}
M = np.zeros((len(ug), len(blks)))
for j, g in enumerate(grp): M[gi[g], j] = 1
W = boot_W(len(ug), seed=61)
def agg(key): return M @ acc["acc"][key]
def r(S): Tt = S.sum(0); Tb = W @ S; return Tt[0] / Tt[1], Tb[:, 0] / Tb[:, 1]
out = []
def P(s): print(s); out.append(s)
P(f"3-GW blocks: {len(ug)} blocks (vs {len(blks)} single-GW blocks); B=2000")
for name, mk in (("pair acc (all pos, lead 0)", lambda m: (m, 0, 5, "pair", "acc")), ("Spearman real lead 0", lambda m: (m, 0, 0, "real", "spearman")), ("top3 pts real lead 0", lambda m: (m, 0, 0, "real", "top3_pts")), ("top1 pts real lead 0", lambda m: (m, 0, 0, "real", "top1_pts")), ("top5 pts real lead 0", lambda m: (m, 0, 0, "real", "top5_pts"))):
    c = agg(mk("ensemble")); vc, bc = r(c)
    s = f"{name}: control {vc:.4f} [{pct(bc)[0]:.4f},{pct(bc)[1]:.4f}]"
    for m in ("structural", "ridge", "ensemble_mkt", "ppg", "last5"):
        v, b = r(agg(mk(m))); s += f" | {m} {v - vc:+.4f} [{pct(b - bc)[0]:+.4f},{pct(b - bc)[1]:+.4f}]"
    P(s)
(OUT / "s5_block_robustness.txt").write_text("\n".join(out))
