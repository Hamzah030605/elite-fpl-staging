"""Frozen live-engine outputs (the nine engines): copy structure, native coverage, deviation correlations, and (only where outcomes are final) errors."""
import numpy as np, pandas as pd, json, glob
from pathlib import Path
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
ROOT = Path.home() / "elite-fpl-ledger/engine"; OUT = Path.home() / "elite-fpl-staging-2/docs/v10/model_risk_audit/D"
SC = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm/official_20261228T161616Z")
def live(ev):
    d = json.load(open(SC / ("event_17_live.json" if ev == 17 else f"live_event_{ev}.json")))
    return pd.DataFrame([{"player_id": x["id"], "t": ev, "actual": x["stats"]["total_points"], "minutes": x["stats"]["minutes"]} for x in d["elements"]])
act = pd.concat([live(16), live(17)])           # official final GW16 and GW17 (read-only copies)
print("official actual rows", act.groupby("t").size().to_dict())
runs = sorted(glob.glob(str(ROOT / "GW1[678]/*/engines.parquet")))
rows_cp = []; frames = []
for f in runs:
    run = Path(f).parent; ev = run.parent.name; meta = json.load(open(run / "engines_meta.json"))
    e = pd.read_parquet(f); e["avg"] = (e.control + e.d4) / 2; e["cons3"] = (e.control + e.d4 + e.ridge) / 3
    e["run"] = run.name; e["event"] = ev
    frames.append(e)
    for t, g in e.groupby("t"):
        rows_cp.append(dict(event=ev, run=run.name[:20], t=t, n=len(g), d4_equals_control=(np.abs(g.d4 - g.control) < 1e-9).mean(), d5_nonnull=g.d5.notna().mean(), a1_nonnull=g.a1.notna().mean(),
                            d6_equals_control=(np.abs(g.d6 - g.control) < 1e-6).mean(), struct_ridge_blend_resid=np.abs(g.control - 0.5 * g.struct - 0.5 * g.ridge).max(),
                            d4_native=(t in meta["native_leads"]["d4"]), d4_trained_through=meta["d4"]["trained_through_event"], stale=meta["d4"].get("stale_by_gameweeks")))
cp = pd.DataFrame(rows_cp); cp.to_csv(OUT / "d06_engine_copy_structure.csv", index=False)
print(cp[cp.run.str.startswith("20261229T16")].round(3).to_string(index=False))
print(cp.groupby("event")[["d4_equals_control", "d5_nonnull", "a1_nonnull", "struct_ridge_blend_resid"]].agg(["mean", "max"]).round(4).to_string())
E = pd.concat(frames)
last = E[E.run == E.run.max()]                       # latest GW18 run (final deadline run)
# deviation correlations from control among native rows of the latest run, by horizon
res = []
for t, g in last.groupby("t"):
    gg = g.dropna(subset=["d4", "d5", "a1"])
    if len(gg) < 50: continue
    D = pd.DataFrame({c: gg[c] - gg.control for c in ["d4", "d5", "d6", "a1", "ridge"]})
    c = D.corr()
    res.append(dict(t=t, n=len(gg), d4_d5=c.loc["d4", "d5"], d4_a1=c.loc["d4", "a1"], d4_d6=c.loc["d4", "d6"], d4_ridge=c.loc["d4", "ridge"], a1_ridge=c.loc["a1", "ridge"], d5_d6=c.loc["d5", "d6"]))
print(pd.DataFrame(res).round(3).to_string(index=False)); pd.DataFrame(res).to_csv(OUT / "d06_latest_run_deviation_corr.csv", index=False)
# rank-dimension of the nine engines (linear dependence): rank of the stacked forecast matrix on native rows
gg = last.dropna(subset=["d4", "d5", "a1"])
M = gg[["control", "d4", "d5", "d6", "a1", "struct", "ridge", "avg", "cons3"]].to_numpy()
sv = np.linalg.svd(M - M.mean(0), compute_uv=False)
print("singular values of 9 engines (centred):", np.round(sv, 3), " rank(tol 1e-8)=", int((sv > 1e-8 * sv[0]).sum()))
# --- outcomes: GW16 and GW17 final where lead 0
outs = []
for ev, t in [("GW16", 16), ("GW17", 17)]:
    rr = sorted(glob.glob(str(ROOT / ev / "*/engines.parquet")))[-1]
    e = pd.read_parquet(rr); e["avg"] = (e.control + e.d4) / 2; e["cons3"] = (e.control + e.d4 + e.ridge) / 3
    g = e[e.t == t].merge(act[act.t == t], on=["player_id", "t"], how="left"); assert g["actual"].notna().all()
    g["event"] = ev; outs.append(g)
O = pd.concat(outs); Og = O.dropna(subset=["d4", "d5", "a1"]); Og = Og[Og.minutes.fillna(0) >= 0]
cols = ["control", "d4", "d5", "d6", "a1", "struct", "ridge", "avg", "cons3"]
print("lead-0 sample with all engines:", len(Og), Og.groupby("event").size().to_dict(), "all-players:", len(O))
Er = pd.DataFrame({c: Og.actual - Og[c] for c in cols})
print("RMSE", np.sqrt((Er ** 2).mean()).round(4).to_dict())
C = Er.corr(); print(C.round(3).to_string()); C.to_csv(OUT / "d06_lead0_error_corr_GW16_17.csv")
dev = Er.drop(columns="control").sub(Er["control"], axis=0).corr(); print(dev.round(3).to_string())
lam = np.linalg.eigvalsh(C.to_numpy())[::-1]; print("PR(nine engines, errors, GW16+17 lead0)", lam.sum() ** 2 / (lam ** 2).sum())
json.dump({"n": int(len(Og)), "rmse": {c: float((Er[c] ** 2).mean() ** .5) for c in cols}, "PR_errors": float(lam.sum() ** 2 / (lam ** 2).sum()), "sv": [float(x) for x in sv]}, open(OUT / "d06_lead0_summary.json", "w"), indent=1)
