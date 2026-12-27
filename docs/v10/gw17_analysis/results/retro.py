"""A. GW16 retrospective, read-only. Scores every pre-registered GW16 plan against actual outcomes under identical rules."""
import json, sys
from collections import Counter
import numpy as np, pandas as pd

D = json.load(open("api_dump.json"))
RUN = "/Users/malikyousufadem/elite-fpl-ledger/engine/GW16/20261219T101205Z-77509/"
boot = D["boot"]; el = {e["id"]: e for e in boot["elements"]}; teams = {t["id"]: t["short_name"] for t in boot["teams"]}
nm = lambda i: el[i]["web_name"]; pos = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}
live = {e["id"]: e["stats"] for e in D["live16"]["elements"]}
act = {i: s["total_points"] for i, s in live.items()}; mins = {i: s["minutes"] for i, s in live.items()}
ev = {e["id"]: e for e in boot["events"]}[16]
print(f"GW16: average entry score {ev['average_entry_score']}, highest {ev['highest_score']}, finished={ev['finished']}, data_checked={ev['data_checked']}")
E = pd.read_parquet(RUN + "engines.parquet"); E = E[E.t == 16].set_index("player_id")
MODELS = ["control", "struct", "ridge", "d4", "a1", "d5", "d6"]
XP = {k: E[k].to_dict() for k in MODELS}; XM = E["xmins"].to_dict()
xp = lambda i, k="control": 0.0 if XP[k].get(i) != XP[k].get(i) or XP[k].get(i) is None else float(XP[k][i])

def team_score(xi, bench, cap, vice, chip=None, hits=0, P=act, M=mins):
    """FPL scoring with automatic substitutions (bench in the given order) and captain/vice rules."""
    played = lambda i: M.get(i, 0) > 0
    if chip == "BB":
        used = [i for i in xi + bench if played(i)]
    else:
        used = [i for i in xi if played(i)]
        gks = [b for b in bench if el[b]["element_type"] == 1]; outf = [b for b in bench if el[b]["element_type"] != 1]
        for i in [j for j in xi if not played(j)]:
            if el[i]["element_type"] == 1:
                if gks and played(gks[0]): used.append(gks[0]); gks = gks[1:]
            else:
                for b in outf:
                    if b in used or not played(b): continue
                    cnt = Counter(el[j]["element_type"] for j in used + [b] if el[j]["element_type"] != 1)
                    if cnt[2] >= 3 and cnt[3] >= 2 and cnt[4] >= 1: used.append(b); outf = [o for o in outf if o != b]; break
    c = cap if played(cap) else (vice if played(vice) else None)
    tot = sum(P.get(i, 0) for i in used) + (P.get(c, 0) if c is not None else 0)
    return tot - 4 * hits, used, c

# 1. verify the actual result
pk = D["picks16"]["picks"]; xi_a = [p["element"] for p in pk[:11]]; bn_a = [p["element"] for p in pk[11:]]
cap_a = next(p["element"] for p in pk if p["is_captain"]); vc_a = next(p["element"] for p in pk if p["is_vice_captain"])
s, used, c = team_score(xi_a, bn_a, cap_a, vc_a)
eh = D["picks16"]["entry_history"]
print("\n=== 1. VERIFICATION OF THE ACTUAL RESULT ===")
print(f"API entry_history: points {eh['points']}, transfers cost {eh['event_transfers_cost']}, bench points {eh['points_on_bench']}, rank {eh['rank']} (overall {eh['overall_rank']}), total {eh['total_points']}, bank £{eh['bank'] / 10:.1f}m value £{eh['value'] / 10:.1f}m, active chip {D['picks16']['active_chip']}")
print(f"Recomputed from live per-player points and the picks: {s} (captain {nm(cap_a)} doubled; auto-subs: {D['picks16']['automatic_subs']})  -> {'MATCH' if s == eh['points'] else 'MISMATCH'}")
print(f"{'player':14s}{'pos':>5s}{'role':>9s}{'mins':>6s}{'pts':>5s}{'xP ctrl':>9s}{'xP avg7':>9s}{'resid':>7s}")
for k, i in enumerate(xi_a + bn_a):
    role = "C x2" if i == cap_a else ("VC" if i == vc_a else ("XI" if k < 11 else f"bench{k - 10}"))
    avg = np.mean([xp(i, m) for m in MODELS if XP[m].get(i) == XP[m].get(i) and XP[m].get(i) is not None])
    print(f"{nm(i):14s}{pos[el[i]['element_type']]:>5s}{role:>9s}{mins.get(i, 0):>6d}{act.get(i, 0):>5d}{xp(i):>9.2f}{avg:>9.2f}{act.get(i, 0) - xp(i):>+7.2f}")
print(f"Sum XI pts {sum(act[i] for i in xi_a)}, captain bonus +{act[cap_a]}, bench points {sum(act[i] for i in bn_a)} (the 19 bench points were not counted: no auto-sub was triggered)")
hist = D["history"]["current"]
print("Season so far: " + ", ".join(f"GW{h['event']}={h['points']}" for h in hist[-5:]), "| total", hist[-1]["total_points"], "| overall rank", hist[-2]["overall_rank"], "->", hist[-1]["overall_rank"])

# 2. score every pre-registered plan
sv = json.load(open(RUN + "solves.json")); sv = list(sv.values()) if isinstance(sv, dict) else sv
rec = json.load(open(RUN + "recommendation.json"))
plans = {}
for x in sv:
    if "weeks" not in x: continue
    w = x["weeks"][0]; sq = tuple(sorted(w["xi_ids"] + w["bench_ids"]))
    key = (w["chip"], sq, w["captain"], tuple(w["xi_ids"]))
    plans.setdefault(key, []).append(x["id"])
def label_of(ids):
    return ids[0] + (f" (+{len(ids) - 1} same)" if len(ids) > 1 else "")
rows = []
for (chip, sq, cap, xi), ids in plans.items():
    x = next(s for s in sv if s["id"] == ids[0] and "weeks" in s and tuple(sorted(s["weeks"][0]["xi_ids"] + s["weeks"][0]["bench_ids"])) == sq); w = x["weeks"][0]
    xi_l, bn_l = w["xi_ids"], w["bench_ids"]
    gk = [b for b in bn_l if el[b]["element_type"] == 1]; of = sorted([b for b in bn_l if el[b]["element_type"] != 1], key=lambda i: -xp(i))
    bench = gk + of
    real, used, c = team_score(xi_l, bench, w["captain"], w["vice"], chip="BB" if (chip or "").upper() == "BB" else None, hits=w["hits"])
    exp_ = sum(xp(i) for i in (xi_l + bn_l if (chip or "").upper() == "BB" else xi_l)) + xp(w["captain"]) - 4 * w["hits"]
    rows.append(dict(plan=label_of(ids), chip=chip or "-", n_in=len(w["in"]), hits=w["hits"], ins=",".join(w["in_names"]), outs=",".join(w["out_names"]), expected=exp_, actual=real, cap=nm(w["captain"])))
R = pd.DataFrame(rows).sort_values("actual", ascending=False)
R["resid"] = R.actual - R.expected
print("\n=== 2. EVERY PRE-REGISTERED GW16 PLAN SCORED ON ACTUAL POINTS (same rules; XI/captain/bench as the plan chose; auto-subs by real minutes; hits deducted) ===")
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 70); pd.set_option("display.max_rows", 200)
print(R[["plan", "chip", "n_in", "hits", "cap", "expected", "actual", "resid", "ins"]].to_string(index=False, float_format=lambda v: f"{v:.1f}"))
R.to_csv("gw16_plans_scored.csv", index=False)

# 3. the named strategies side by side
def pick(pred):
    m = R[R.apply(pred, axis=1)]; return m.iloc[0] if len(m) else None
want = {
    "Mechanical Wildcard (published)": lambda r: set(r.ins.split(",")) == {"Trafford", "Tzolakis", "Muharemović", "Jacquet", "O'Nien", "Groß", "Ødegaard"} and r.chip == "WC",
    "Challenger (Van Hecke>Hill, Gomez>Groß)": lambda r: set(r.ins.split(",")) == {"Hill", "Groß"} and r.chip == "-" and r.n_in == 2,
    "Final judgement = applied (Van Hecke>Hill)": lambda r: r.ins == "Hill" and r.chip == "-" and r.n_in == 1,
    "Bench Boost now, no transfer": lambda r: r.chip == "BB" and r.n_in == 0,
    "Bench Boost now + Van Hecke>Hill": lambda r: r.chip == "BB" and r.ins == "Hill",
    "Roll both transfers (no moves)": lambda r: r.chip == "-" and r.n_in == 0,
}
print("\n=== 3. NAMED STRATEGIES ===")
print(f"{'strategy':44s}{'expected':>9s}{'actual':>8s}{'resid':>7s}{'regret vs applied':>19s}")
app = pick(want["Final judgement = applied (Van Hecke>Hill)"])
sel = {}
for n, f in want.items():
    r = pick(f)
    if r is None: print(f"{n:44s} not found among pre-registered plans"); continue
    sel[n] = r; print(f"{n:44s}{r.expected:9.1f}{r.actual:8.0f}{r.resid:+7.1f}{r.actual - app.actual:+19.0f}")
print(f"Applied team recomputed from the picks you really made: {s}  (plan row above uses the solver's XI/bench order: {app.actual:.0f})")
print(f"Best plan in hindsight among all {len(R)} pre-registered: {R.iloc[0].plan} {R.iloc[0].ins} = {R.iloc[0].actual:.0f}; worst {R.iloc[-1].plan} = {R.iloc[-1].actual:.0f}; median {R.actual.median():.0f}")
print(f"Rank of the applied plan by actual points: {int((R.actual > app.actual).sum()) + 1} of {len(R)}; by expected points: {int((R.expected > app.expected).sum()) + 1} of {len(R)}")

# 4. forecast errors, whole pool
print("\n=== 4. FORECAST ERRORS (GW16, all players with a forecast xP > 0.5 or who played) ===")
ids = [i for i in E.index if i in el and (xp(i) > 0.5 or mins.get(i, 0) > 0)]
A = np.array([act.get(i, 0) for i in ids], float)
print(f"players {len(ids)}; mean actual points per player {A.mean():.2f}")
out = []
for k in MODELS:
    p = np.array([xp(i, k) if XP[k].get(i) == XP[k].get(i) and XP[k].get(i) is not None else np.nan for i in ids]); ok = ~np.isnan(p)
    out.append((k, ok.sum(), np.mean(np.abs(p[ok] - A[ok])), np.mean(p[ok] - A[ok]), np.sqrt(np.mean((p[ok] - A[ok]) ** 2)), np.corrcoef(p[ok], A[ok])[0, 1]))
ens = np.nanmean(np.array([[xp(i, k) if XP[k].get(i) == XP[k].get(i) and XP[k].get(i) is not None else np.nan for i in ids] for k in MODELS]), axis=0)
out.append(("avg of 7", len(ids), np.mean(np.abs(ens - A)), np.mean(ens - A), np.sqrt(np.mean((ens - A) ** 2)), np.corrcoef(ens, A)[0, 1]))
print(f"{'model':10s}{'n':>5s}{'MAE':>7s}{'bias(f-a)':>11s}{'RMSE':>7s}{'corr':>7s}"); [print(f"{k:10s}{n:5d}{a:7.2f}{b:+11.2f}{r:7.2f}{c:7.3f}") for k, n, a, b, r, c in out]
top = sorted(ids, key=lambda i: -act.get(i, 0))[:12]
print("\nTop scorers of GW16 vs forecast (control xP, avg7, rank by xP among all):")
rk = {i: r for r, i in enumerate(sorted(ids, key=lambda i: -xp(i)), 1)}
for i in top: print(f"   {nm(i):14s}{teams[el[i]['team']]:>4s} {pos[el[i]['element_type']]:>4s} pts {act[i]:3d} mins {mins.get(i, 0):3d} xP {xp(i):5.2f} xmins {XM.get(i, 0):4.0f} xP-rank {rk[i]:4d}  owned {el[i]['selected_by_percent']}%")
print("\nBy position (control xP): mean forecast vs mean actual, MAE")
for k in (1, 2, 3, 4):
    sel_ = [j for j, i in enumerate(ids) if el[i]["element_type"] == k and XM.get(i, 0) > 45]; p = np.array([xp(ids[j]) for j in sel_]); a = A[sel_]
    print(f"   {pos[k]:4s} n={len(sel_):3d} (xmins>45) forecast {p.mean():.2f} actual {a.mean():.2f} MAE {np.mean(np.abs(p - a)):.2f}")
print("\nSquad-level errors for the three leading squads (control xP vs actual, per player)")
for n, key in (("applied", None),):
    pass
exp_sq = sum(xp(i) for i in xi_a); act_sq = sum(act[i] for i in xi_a); print(f"   applied XI: forecast sum {exp_sq:.1f} actual sum {act_sq} (captain extra: forecast {xp(cap_a):.2f} actual {act[cap_a]})")
# captain choice quality
cands = sorted([i for i in xi_a], key=lambda i: -xp(i))[:4]
print("   captain options in the applied XI: " + ", ".join(f"{nm(i)} xP {xp(i):.2f} actual {act[i]}" for i in cands))
# league-wide reference: how lucky was the week for everyone
print(f"\nGW16 average entry score {ev['average_entry_score']} vs an average-xP team: the player pool over-delivered by {np.mean(A - ens):+.2f} points per forecast player (mean actual - mean forecast).")

# 5. decision quality vs luck: paired differences judged against ordinary single-week noise
print("\n=== 5. DECISION QUALITY VS LUCK (noise measured from this week's cross-section; descriptive only, nothing is tuned) ===")
band = [(j, i) for j, i in enumerate(ids) if 2.5 <= xp(i) <= 6.5 and XM.get(i, 0) > 45]
res = np.array([act.get(i, 0) - xp(i) for _, i in band]); SD = float(np.sqrt(np.mean((res - res.mean()) ** 2)))
print(f"Residual sd for a regular starter (xP 2.5-6.5, xmins>45, n={len(band)}): {SD:.2f}; mean residual {res.mean():+.2f}")
def plan_weights(row_key):
    r = sel[row_key]; x = next(s for s in sv if s["id"] == r.plan.split(" ")[0] and "weeks" in s and (",".join(s["weeks"][0]["in_names"]) == r.ins)); w = x["weeks"][0]
    wt = {}
    isbb = (w["chip"] or "").upper() == "BB"
    for i in (w["xi_ids"] + w["bench_ids"] if isbb else w["xi_ids"]): wt[i] = wt.get(i, 0) + 1
    wt[w["captain"]] = wt.get(w["captain"], 0) + 1
    return wt
names = [n for n in want if n in sel and n != "Final judgement = applied (Van Hecke>Hill)"]
wa = plan_weights("Final judgement = applied (Van Hecke>Hill)")
print(f"{'alternative minus applied':44s}{'exp diff':>9s}{'real diff':>10s}{'sd of diff':>11s}{'z':>6s}")
for n in names:
    wb = plan_weights(n); keys = set(wa) | set(wb); var = sum(((wb.get(i, 0) - wa.get(i, 0)) * SD) ** 2 for i in keys)
    ed = sel[n].expected - app.expected; rd = sel[n].actual - app.actual; sd = np.sqrt(var)
    print(f"{n:44s}{ed:+9.1f}{rd:+10.0f}{sd:11.1f}{(rd - ed) / sd:+6.2f}")
print("Reading: |z| below about 1.5 means the realised gap is ordinary noise for a single gameweek; none of these comparisons can establish that a decision was good or bad.")
tot_res = app.actual - app.expected
print(f"Applied team: expected {app.expected:.1f} (before autosubs), actual 103: +{tot_res:.1f}; Barnes +{act[453] - xp(453):.1f}, Gomez +{act[127] - xp(127):.1f}, De Cuyper +{act[115] - xp(115):.1f}, Haaland (captained) +{(act[411] - xp(411)) * 2:.1f}, Verbruggen +{act[109] - xp(109):.1f} together = {sum([act[453] - xp(453), act[127] - xp(127), act[115] - xp(115), (act[411] - xp(411)) * 2, act[109] - xp(109)]):.1f} of the surplus")
print("The Wildcard plans sold Barnes (18 pts) and, for the d4/avg candidate, Evanilson/Tavernier; the single-gameweek ranking is dominated by who was retained.")
