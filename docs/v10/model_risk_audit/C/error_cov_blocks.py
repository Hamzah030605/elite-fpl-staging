"""Within-club error correlation by position pair (lead-0, expected starters), and the variance inflation of an XI total relative to independent errors.
Reuses the standardisation of error_structure.py (z = (e - mean_pos)/s(F,pos))."""
import sys, pickle
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
SC = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/C")
D = pickle.load(open(SC / "D.pkl", "rb"))
rows = []
for (s, k), d in D.items():
    rows.append(pd.DataFrame({"blk": f"{s}|{k}", "team": d.team.values, "pos": d.pos.values, "xm": d.xm.values, "F": d.F0.values, "e": (d.A0 - d.F0).values}))
L = pd.concat(rows, ignore_index=True)
L["s"] = np.nan
for p in (1, 2, 3, 4):
    m = L.pos == p; c = np.polyfit(L.F[m], L.e[m] ** 2, 2); L.loc[m, "s"] = np.sqrt(np.clip(np.polyval(c, L.F[m]), 0.5, None))
L["z"] = (L.e - L.groupby("pos").e.transform("mean")) / L.s
x = L[L.xm >= 60]
names = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}
acc = {}
for (b, tm), g in x.groupby(["blk", "team"]):
    z = g.z.values; p = g.pos.values
    for i in range(len(z)):
        for j in range(len(z)):
            if i == j: continue
            key = tuple(sorted((p[i], p[j])))
            a = acc.setdefault(key, [0.0, 0]); a[0] += z[i] * z[j]; a[1] += 1
out = ["WITHIN-CLUB ERROR CORRELATION BY POSITION PAIR (standardised weekly errors, lead 0, expected starters xm>=60, 3 seasons x GW8-34)"]
for key, (sm, n) in sorted(acc.items()):
    out.append(f"  {names[key[0]]}-{names[key[1]]}: rho = {sm / n:+.3f} (ordered pairs {n:,})")
# XI variance inflation: for a typical XI (1 GK, 4 DEF, 4 MID, 2 FWD) with <=3 per club, pairs same club
rho = {k: sm / n for k, (sm, n) in acc.items()}
mean_same_club_rho = np.mean(list(rho.values()))
out.append("  Reading: the dependence is a DEFENSIVE-BLOCK clean-sheet effect (GK-DEF 0.43, DEF-DEF 0.32), not a club-wide attack effect (MID-MID/MID-FWD ~0.06). Var of a sum of n equicorrelated unit-variance errors = n(1+(n-1)rho): three same-club defenders (rho 0.32) carry 1.64x the variance of three independent defenders; GK+2 DEF ~1.8x.")
Path("error_cov_blocks.txt").write_text("\n".join(out)); print("\n".join(out))
