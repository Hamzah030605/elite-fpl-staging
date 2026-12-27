import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm/tools")
from pmlib import *
import pandas as pd, numpy as np, glob
from scipy import stats as ss
pd.set_option("display.width", 250)
LEDGER = "/Users/malikyousufadem/elite-fpl-ledger"
M = pd.read_parquet(PM + "/out/wf_struct_gw3_16.parquet")[["player_id", "event", "pts", "minutes"]]
# final pre-deadline archive for each event (the last capture before the deadline)
final = {}
for g in (13, 14, 15, 16, 17):
    ds = sorted(glob.glob(f"{LEDGER}/candidates/GW{g}/*")); final[g] = ds[-1]
rows = []
for g, d in final.items():
    f = pd.read_parquet(d + "/forecasts.parquet"); f = f[f.t == g]
    if g < 17: f = f.merge(M[M.event == g][["player_id", "pts", "minutes"]], on="player_id", how="left")
    else:
        f["pts"] = f.player_id.map(lambda i: raw_pts(i)); f["minutes"] = f.player_id.map(lambda i: minutes(i)); f = f[f.player_id.map(lambda i: i in el and team_state(el[i]["team"]) == "done")]
    f["pts"] = f["pts"].fillna(0); f["event"] = g; rows.append(f)
P = pd.concat(rows, ignore_index=True)
MODELS = ["control_ensemble", "structural", "ens_A1_global", "ens_D4_stacked", "ens_D5", "naive_ppg", "shrunk_ppg"]
print("archives:", {g: d.split('/')[-1] for g, d in final.items()}); print("rows per event:", P.groupby("event").size().to_dict(), "(GW17 = finished fixtures only: provisional)")
def metrics(df, m):
    e = df.pts - df[m]; return dict(n=len(df), bias=e.mean(), mae=e.abs().mean(), rmse=np.sqrt((e**2).mean()), rho=ss.spearmanr(df[m], df.pts).correlation)
def table(df, label):
    t = pd.DataFrame({m: metrics(df, m) for m in MODELS}).T; print(f"\n{label}"); print(t.round(3).to_string()); return t
for g in (13, 14, 15, 16, 17): table(P[P.event == g], f"GW{g} (n={int((P.event==g).sum())})")
T = table(P[P.event <= 16], "POOLED GW13-16 (4 complete gameweeks, prospective)"); T.to_csv(PM + "/out/prospective_pooled_gw13_16.csv")
T17 = table(P, "POOLED GW13-17 incl. provisional GW17 finished fixtures")
# paired differences in squared error vs control, bootstrap over player-weeks (n large) and by-gameweek sign
cc = P[P.event <= 16].copy(); print("\nPaired squared-error difference vs control (negative = model better), GW13-16, bootstrap CI over player-weeks:")
rng = np.random.default_rng(1)
for m in MODELS[1:]:
    d = ((cc.pts - cc[m])**2 - (cc.pts - cc["control_ensemble"])**2).to_numpy(); bs = [rng.choice(d, len(d)).mean() for _ in range(2000)]
    bg = [ (((cc[cc.event==g].pts - cc[cc.event==g][m])**2).mean() - ((cc[cc.event==g].pts - cc[cc.event==g]["control_ensemble"])**2).mean()) for g in (13,14,15,16)]
    print(f"  {m:18s} mean dSE {d.mean():+.4f}  95% CI [{np.percentile(bs,2.5):+.4f}, {np.percentile(bs,97.5):+.4f}]  per-GW {[round(x,3) for x in bg]}")
# relevant-pool (forecast >=3 points) subset: squad-relevant players
rel = cc[cc.control_ensemble >= 3.0]; table(rel, f"GW13-16, players forecast >=3.0 by control (n={len(rel)})")
# correlation structure
X = P[P.event <= 16][MODELS[:5]]; print("\nForecast-level correlation GW13-16:"); print(X.corr().round(3).to_string())
dev = X.sub(X["control_ensemble"], axis=0).drop(columns="control_ensemble"); print("\nCorrelation of deviations from control:"); print(dev.corr().round(2).to_string())
# incremental value: leave-one-gameweek-out stacking of residual on deviations
from numpy.linalg import lstsq
print("\nLeave-one-GW-out: does regressing (actual - control) on model deviations reduce out-of-sample MSE?")
base = []; stack = {}
for hold in (13, 14, 15, 16):
    for name, cols in {"A1": ["ens_A1_global"], "D4": ["ens_D4_stacked"], "D5": ["ens_D5"], "struct": ["structural"], "A1+D4+D5": ["ens_A1_global", "ens_D4_stacked", "ens_D5"]}.items():
        tr = cc[(cc.event != hold)].dropna(subset=cols); te = cc[cc.event == hold].dropna(subset=cols)
        if len(te) == 0: continue
        Xtr = tr[cols].sub(tr["control_ensemble"], axis=0).to_numpy(); ytr = (tr.pts - tr.control_ensemble).to_numpy()
        w = lstsq(Xtr, ytr, rcond=None)[0]; Xte = te[cols].sub(te["control_ensemble"], axis=0).to_numpy()
        stack.setdefault(name, []).append((((te.pts - te.control_ensemble - Xte @ w)**2).mean(), ((te.pts - te.control_ensemble)**2).mean(), w.round(2).tolist()))
for k, v in stack.items(): print(f"  +{k:9s} OOS MSE gain per held-out GW: {[round(b - a, 4) for a, b, _ in v]}  mean {np.mean([b-a for a,b,_ in v]):+.4f}  weights {v[-1][2]}")
P.to_parquet(PM + "/out/prospective_gw13_17.parquet")
# ---------------- ownership / price bias in the archived pool (is the pool bias selection or a real signal?)
cc = P[P.event <= 16].copy(); cc["err"] = cc.pts - cc.control_ensemble
cc["own"] = pd.cut(cc.selected, [-1, 1, 5, 15, 30, 100]); print("\nBias (actual - control) by pre-deadline ownership %, GW13-16"); print(cc.groupby("own").agg(n=("err","size"), fc=("control_ensemble","mean"), act=("pts","mean"), bias=("err","mean")).round(3).to_string())
sl = ss.linregress(cc.selected, cc.err); print(f"slope of error on ownership: {sl.slope:.4f}/pp (se {sl.stderr:.4f}), p={sl.pvalue:.4f}")
cc["pos"] = cc.element_type.map({1:"GK",2:"DEF",3:"MID",4:"FWD"}); print("\nBias by position (archived pool GW13-16)"); print(cc.groupby("pos").agg(n=("err","size"), fc=("control_ensemble","mean"), act=("pts","mean"), bias=("err","mean")).round(3).to_string())
