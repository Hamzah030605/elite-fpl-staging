"""MC selection inflation expressed in 5-week points: classical-error model f = m + u, slope beta (population, per position) => var(u) = (1-beta)/beta * var(m)... derived from var(F5), team-dependent u (rho_def 0.32 for the defensive block).
Selection: best n of a candidate pool by f; compare with the observed 'bought player' gaps (incumbent_pairs.txt) and top-q gaps (error_structure.txt)."""
import sys, pickle
from pathlib import Path
import numpy as np, pandas as pd
SC = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/C")
D = pickle.load(open(SC / "D.pkl", "rb"))
rng = np.random.default_rng(4)
sdF = {}
for p in (1, 2, 3, 4):
    v = []
    for (s, k), d in D.items():
        x = d[d.pos == p]; F5 = x[[f"F{h}" for h in range(5)]].sum(axis=1); v.append(F5.std())
    sdF[p] = float(np.mean(v))
beta = {1: 1.014, 2: 0.877, 3: 0.957, 4: 0.868}  # from error_structure.txt (4)
out = ["within-position sd of the 5-week forecast F5: " + ", ".join(f"pos{p} {sdF[p]:.2f}" for p in sdF)]
def inflation(p, N, nsel, rho=0.0, groups=10, B=4000):
    b = min(beta[p], 0.999)
    sd_f = sdF[p]; sd_m = np.sqrt(b) * sd_f; sd_u = np.sqrt(max(1 - b, 1e-9)) * sd_f  # classical: slope = var(m)/var(f)=b
    infl = []
    grp = np.repeat(np.arange(groups), int(np.ceil(N / groups)))[:N]
    for _ in range(B):
        m = rng.normal(0, sd_m, N); tf = rng.normal(0, 1, groups)[grp]
        u = sd_u * (np.sqrt(rho) * tf + np.sqrt(1 - rho) * rng.normal(0, 1, N)); f = m + u
        ix = np.argsort(-f)[:nsel]; infl.append((f[ix] - m[ix]).mean())
    return np.mean(infl), np.std(infl)
out.append("Expected per-player inflation (forecast minus true expectation, 5-week points) of the n best of N candidates (position-specific beta; rho = within-club error correlation of the 'u' component):")
for p, nm, N in ((2, "DEF", 128), (3, "MID", 182), (4, "FWD", 39)):
    for nsel, pool in ((1, N), (2, N), (1, 10), (1, 25)):
        a = inflation(p, pool, nsel); bb = inflation(p, pool, nsel, rho=0.3)
        out.append(f"  {nm} best {nsel} of {pool:3d}: inflation {a[0]:+.2f} per bought player (sd {a[1]:.2f}); with clubs correlated rho=0.3: {bb[0]:+.2f}")
out.append("Observed forecast-minus-realised gap of exact-optimiser purchases (incumbent_pairs.txt (c)): R squads T=1..5: +1.4,+0.8,-0.6,-0.4 per bought player (CIs +-1.5..2.8); L squads: -0.1,-1.9,-0.9,-0.2. Top-2%/5%/10% by F5 gap: +1.35,+0.43,+0.45 (error_structure.txt (4)).")
Path("mc_points.txt").write_text("\n".join(out)); print("\n".join(out))
