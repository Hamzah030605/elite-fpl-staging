"""Live PROSPECTIVE evidence: candidate archives GW13-GW17 (forecasts stored before each deadline) scored against official final points (read-only)."""
import numpy as np, pandas as pd, glob, json
from pathlib import Path
pd.set_option("display.width", 250)
LED = Path.home() / "elite-fpl-ledger/candidates"; OUT = Path.home() / "elite-fpl-staging-2/docs/v10/model_risk_audit/D"
SC = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm/official_20261228T161616Z")
def live(ev):
    d = json.load(open(SC / ("event_17_live.json" if ev == 17 else f"live_event_{ev}.json")))
    return pd.DataFrame([{"player_id": x["id"], "t": ev, "actual": x["stats"]["total_points"]} for x in d["elements"]])
act = pd.concat([live(e) for e in range(13, 18)])
fr = []
for g in range(13, 18):
    f = sorted(glob.glob(str(LED / f"GW{g}/*/forecasts.parquet")))[-1]
    d = pd.read_parquet(f); d["origin"] = g; fr.append(d)
D = pd.concat(fr).merge(act, on=["player_id", "t"], how="inner")
D["ridge"] = 2 * D["control_ensemble"] - D["structural"]; D["cl"] = D["origin"].astype(str) + "|" + D["t"].astype(str)
D["tcl"] = D["t"]
print("rows scored", len(D), "origins", D.origin.nunique(), "target GWs", sorted(D.t.unique()), "leads", D.groupby("lead").size().to_dict())
rng = np.random.default_rng(3)
def table(sub, models, label):
    rows = []
    cl = sub.tcl.to_numpy(); u = np.unique(cl)
    for m in models:
        e2 = ((sub.actual - sub[m]) ** 2).to_numpy(); c2 = ((sub.actual - sub["control_ensemble"]) ** 2).to_numpy()
        S = np.array([[ (e2[cl == c]).sum(), (c2[cl == c]).sum(), (cl == c).sum() ] for c in u])
        pt = (S[:, 0].sum() - S[:, 1].sum()) / S[:, 2].sum()
        bs = [(S[ii, 0].sum() - S[ii, 1].sum()) / S[ii, 2].sum() for ii in (rng.integers(0, len(u), len(u)) for _ in range(2000))]
        rows.append(dict(sample=label, model=m, n=len(sub), target_gws=len(u), rmse=np.sqrt(S[:, 0].sum() / S[:, 2].sum()), dMSE_vs_control=pt, lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5)))
    return rows
out = []
base = ["control_ensemble", "structural", "ridge", "ens_A1_global", "ens_D4_stacked", "shrunk_ppg", "naive_ppg"]
for lname, sub in [("lead0", D[D.lead == 0]), ("all_leads", D)]:
    out += table(sub, base, f"{lname}|GW13-17 origins")
    s5 = sub[sub.origin >= 14]; out += table(s5, ["ens_D5"], f"{lname}|GW14-17 origins (D5 available)")
    s6 = sub[sub.origin >= 15]; out += table(s6, ["ens_D6"], f"{lname}|GW15-17 origins (D6 available)")
R = pd.DataFrame(out); R.to_csv(OUT / "d09_prospective_live_archives.csv", index=False); print(R.round(4).to_string(index=False))
# error correlation among the stored live engines (lead 0, origins >=15 so that all present)
s = D[(D.lead == 0) & (D.origin >= 15)]
cols = ["control_ensemble", "structural", "ridge", "ens_A1_global", "ens_D4_stacked", "ens_D5", "ens_D6"]
E = pd.DataFrame({c: s.actual - s[c] for c in cols}); C = E.corr(); lam = np.linalg.eigvalsh(C.to_numpy())[::-1]
print(C.round(3).to_string()); print("PR of errors (lead0, n=%d):" % len(s), lam.sum() ** 2 / (lam ** 2).sum())
dev = pd.DataFrame({c: s[c] - s["control_ensemble"] for c in cols if c not in ("control_ensemble", "structural")}); print(dev.corr().round(3).to_string())
# disagreement vs error (lead 0, all origins; units struct,ridge,A1,D4)
for lname, sub in [("lead0", D[D.lead == 0]), ("all", D)]:
    U = sub[["structural", "ridge", "ens_A1_global", "ens_D4_stacked"]]; Dd = U.std(1, ddof=0); ae = (sub.actual - sub.control_ensemble).abs()
    q = pd.qcut(sub.control_ensemble.rank(method="first"), 10, labels=False)
    dd = Dd - Dd.groupby(q).transform("mean"); y = ae - ae.groupby(q).transform("mean")
    print(lname, "n", len(sub), "within-decile corr(D,|e|)", round(float((dd * y).sum() / np.sqrt((dd ** 2).sum() * (y ** 2).sum())), 3), "raw", round(float(np.corrcoef(Dd, ae)[0, 1]), 3), "mean D", round(float(Dd.mean()), 3))
