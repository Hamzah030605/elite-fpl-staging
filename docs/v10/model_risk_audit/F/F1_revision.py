"""F1: forecast revision variance by lead and what it means for plan selection (walk-forward, 3 seasons).
For each (season, player, target t): forecasts made at origin k=t-L, L=0..4 (control 'ensemble').
All statistics are cluster-bootstrapped over (season, target week)."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from common import *
F = load_forecasts()
P = F.pivot_table(index=["season","player_id","t"], columns="lead", values="ensemble").dropna()
P.columns = [f"f{c}" for c in P.columns]
meta = F[F.lead==0].set_index(["season","player_id","t"])[["actual","price","element_type","c_xmins"]]
D = P.join(meta, how="inner").reset_index()
D["cl"] = D.season + "_" + D.t.astype(str)
print(f"players-weeks with all leads 0..4 present: n={len(D)}, clusters(season-week)={D.cl.nunique()}")
out=[]
for sub_name, sub in [("all players", D), ("regulars (c_xmins>=60)", D[D.c_xmins>=60]), ("fringe (c_xmins<60)", D[D.c_xmins<60])]:
    print(f"\n=== {sub_name}: n={len(sub)} ===")
    print(f"{'lead':>4} {'sd f_L':>7} {'sd rev=f0-fL':>12} {'rev var / var f0':>16} {'slope f0~fL [CI]':>26} {'RMSE vs actual':>14} {'corr(fL,act)':>12} {'slope act~fL [CI]':>26}")
    for L in range(5):
        fL=f"f{L}"
        rev = sub.f0 - sub[fL]
        rmse = np.sqrt(((sub.actual-sub[fL])**2).mean())
        c = np.corrcoef(sub[fL], sub.actual)[0,1]
        if L==0: s1 = (1.0,1.0,1.0,0)
        else: s1 = ols_boot(sub, fL, "f0", "cl", B=300)
        s2 = ols_boot(sub, fL, "actual", "cl", B=300)
        print(f"{L:>4} {sub[fL].std():7.3f} {rev.std():12.3f} {rev.var()/sub.f0.var():16.3f} {s1[0]:7.3f} [{s1[1]:5.3f},{s1[2]:5.3f}]      {rmse:14.3f} {c:12.3f} {s2[0]:7.3f} [{s2[1]:5.3f},{s2[2]:5.3f}]")
        out.append(dict(sub=sub_name,lead=L,n=len(sub),sd_rev=rev.std(),slope_f0_on_fL=s1[0],slope_act_on_fL=s2[0],slope_act_lo=s2[1],slope_act_hi=s2[2],rmse=rmse,corr=c))
pd.DataFrame(out).to_csv(Path(__file__).parent/"F1_revision_by_lead.csv", index=False)

# --- selection-weighted: the optimiser picks the top-n by f_L within each target week; compare forecast at origin, the later (lead-0) forecast, and the realised
print("\n=== selected-population calibration by lead: top-n by f_L per (season, target week); mean per player-week ===")
print("(optimism = mean f_L - mean actual; 'revision' = mean f_0 - mean f_L = how much the forecast of the SAME players falls/rises by the deadline)")
rows=[]
for n in (5, 15, 40):
    for L in range(5):
        d = D.sort_values(["cl", f"f{L}"], ascending=[True, False]).groupby("cl").head(n)
        d = d.assign(opt=d[f"f{L}"]-d.actual, rev=d.f0-d[f"f{L}"])
        eo = boot_mean(d.opt, d.cl, B=500); er = boot_mean(d.rev, d.cl, B=500)
        rows.append(dict(n=n, lead=L, mean_fL=d[f"f{L}"].mean(), mean_f0=d.f0.mean(), mean_act=d.actual.mean(), optimism=eo[0], opt_lo=eo[1], opt_hi=eo[2], rev=er[0], rev_lo=er[1], rev_hi=er[2]))
S = pd.DataFrame(rows)
print(S.round(3).to_string(index=False))
S.to_csv(Path(__file__).parent/"F1_selected_calibration_by_lead.csv", index=False)

# --- bench-sum (BB-relevant) revision: lowest-4 of a pseudo-squad is not defined here; use per-player low-forecast regulars: bench-type players (c_xmins 30-75)
print("\n=== bench-type players (30<=c_xmins<75) ===")
b = D[(D.c_xmins>=30)&(D.c_xmins<75)]
print(f"n={len(b)}")
for L in range(1,5):
    s1 = ols_boot(b, f"f{L}", "f0", "cl", B=300); s2 = ols_boot(b, f"f{L}", "actual", "cl", B=300)
    print(f" lead {L}: sd rev {(b.f0-b[f'f{L}']).std():.3f}; slope f0~fL {s1[0]:.3f} [{s1[1]:.3f},{s1[2]:.3f}]; slope actual~fL {s2[0]:.3f} [{s2[1]:.3f},{s2[2]:.3f}]")
