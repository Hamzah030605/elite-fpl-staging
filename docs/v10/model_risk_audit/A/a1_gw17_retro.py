#!/usr/bin/env python3
"""Audit workstream A, section 1: FINAL GW17 retrospective (read-only; official data fetched 2026-12-28T16:16:16Z, data_checked=true).
Run: PYTHONPATH=$HOME/elite-fpl-staging-2/src PYTHONWARNINGS=ignore nice -n 15 python a1_gw17_retro.py
Writes results text/CSV to this folder. No tuning to GW17: every comparison is an after-the-fact scoring of pre-deadline archived values."""
import json, itertools, sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy.stats import spearmanr, kendalltau

SC = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm")
OFF = SC / "official_20261228T161616Z"
OUT = Path(__file__).parent
RUN = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17g/ledger/engine/GW17/20261226T093157Z-10368")
log = open(OUT / "a1_results.txt", "w")
def P(*a):
    s = " ".join(str(x) for x in a); print(s); log.write(s + "\n"); log.flush()

bs = json.load(open(OFF / "bootstrap-static.json"))
el = {e["id"]: e for e in bs["elements"]}
live = {x["id"]: x["stats"] for x in json.load(open(OFF / "event_17_live.json"))["elements"]}
pts = lambda i: live.get(i, {}).get("total_points", 0)
mins = lambda i: live.get(i, {}).get("minutes", 0)
nm = lambda i: el[i]["web_name"]
ev17 = [e for e in bs["events"] if e["id"] == 17][0]
P(f"GW17 data_checked={ev17['data_checked']} finished={ev17['finished']} average={ev17['average_entry_score']} highest={ev17['highest_score']}")
hist = json.load(open(OFF / "entry_5804101_history.json"))["current"]
h17 = [r for r in hist if r["event"] == 17][0]
P("OFFICIAL entry history GW17:", h17)
avg_by_gw = {e["id"]: e["average_entry_score"] for e in bs["events"] if e["finished"]}
P("owner GW1-16 mean", np.mean([r["points"] for r in hist if r["event"] <= 16]), "average entry GW1-16 mean", np.mean([avg_by_gw[g] for g in range(1, 17)]))
P("GW17 rank 7,669,020 (percentile 70 = bottom-30%); overall rank 462,572 -> 642,483; league: Steve 1067, owner 1065 (2nd), Louis 1060")

# ---------------- scorer ----------------
def valid_formation(ids):
    c = {k: sum(el[i]["element_type"] == k for i in ids) for k in (1, 2, 3, 4)}
    return c[1] == 1 and c[2] >= 3 and c[3] >= 2 and c[4] >= 1 and len(ids) == 11
def score(xi, bench, cap, vice, chip=None):
    if chip == "bboost":
        sq = list(xi) + list(bench); c = cap if mins(cap) > 0 else vice
        return sum(pts(i) for i in sq) + pts(c)
    xi = list(xi); used = []
    for s in list(xi):
        if mins(s) > 0: continue
        for b in bench:
            if b in used or mins(b) <= 0: continue
            if (el[s]["element_type"] == 1) != (el[b]["element_type"] == 1): continue
            cand = [x for x in xi if x != s] + [b]
            if valid_formation(cand): xi = cand; used.append(b); break
    c = cap if mins(cap) > 0 else vice
    return sum(pts(i) for i in xi) + pts(c)
pk = json.load(open(OFF / "picks_event_17.json"))
xi17 = [p["element"] for p in pk["picks"] if p["position"] <= 11]; bench17 = [p["element"] for p in pk["picks"] if p["position"] > 11]
cap17 = [p["element"] for p in pk["picks"] if p["is_captain"]][0]; vice17 = [p["element"] for p in pk["picks"] if p["is_vice_captain"]][0]
P("scorer reproduces official GW17 score:", score(xi17, bench17, cap17, vice17), "official", h17["points"], "| chip", pk["active_chip"])
sq17 = xi17 + bench17
P("S9 players (pts): XI", [(nm(i), pts(i), mins(i)) for i in xi17], "bench", [(nm(i), pts(i)) for i in bench17], "captain", nm(cap17), "vice", nm(vice17))

# ---------------- forecasts (pre-deadline 09:31 frozen run: control etc.) ----------------
E = pd.read_parquet(RUN / "engines.parquet"); E = E[E.t == 17].set_index("player_id")
sd17 = pd.read_parquet(SC / "out/struct_detail_gw17.parquet").set_index("player_id")
pre = pd.read_csv(OUT.parent.parent / "gw17_postmortem/results/gw17_candidates_scored.csv") if False else None
fc = E.control
def best_xi(ids, val, vcap=None):
    """best legal XI + captain by value val (dict); returns (value, xi). formation search by sorting."""
    by = {k: sorted([i for i in ids if el[i]["element_type"] == k], key=lambda i: -val[i]) for k in (1, 2, 3, 4)}
    best = None
    for d in (3, 4, 5):
        for m in (2, 3, 4, 5):
            f = 10 - d - m
            if f < 1 or f > 3: continue
            xi = by[1][:1] + by[2][:d] + by[3][:m] + by[4][:f]
            if len(xi) != 11: continue
            v = sum(val[i] for i in xi) + max(val[i] for i in xi)
            if best is None or v > best[0]: best = (v, xi)
    return best
fcv = {i: float(fc.get(i, 0.0)) for i in sq17}
rv = {i: float(pts(i)) for i in sq17}
v_f, xi_f = best_xi(sq17, fcv)
P(f"\n=== 1a. XI / captaincy (same squad S9, final data) ===")
P(f"forecast-optimal XI expected {v_f:.2f}; submitted XI == forecast-optimal: {set(xi_f) == set(xi17)}; realised submitted 55")
hind_v, hind_xi = best_xi(sq17, rv)
P(f"hindsight-optimal XI+captain of S9 (autosub-free upper bound): {hind_v:.0f} -> hindsight XI regret = {hind_v - 55:.0f}  [{[nm(i) for i in hind_xi]}]")
P("captain: submitted Haaland pts", pts(cap17), "-> captain bonus +%d" % pts(cap17), "| best captain in XI (hindsight):", max(((pts(i), nm(i)) for i in xi17)), "| captain hindsight regret vs best XI captain:", max(pts(i) for i in xi17) - pts(cap17))
rk = sorted(xi17, key=lambda i: -fcv[i])
P("captain candidates ex ante (control xP) and realised points:", [(nm(i), round(fcv[i], 2), pts(i)) for i in rk[:4]])
P("captain regret vs ex-ante runner-up/third:", [(nm(i), pts(i) - pts(cap17)) for i in rk[1:4]])
# near-tie XI set
X = pd.read_csv(SC / "out/gw17_all_xis_s9.csv")
X["best"] = X.xp_pre.max()
tie = X[X.xp_pre >= X.xp_pre.max() - 1.0]
P(f"550 legal XIs; submitted rank 1 xp {X.xp_pre.max():.2f}; XIs within 1.0 xP: {len(tie)} realised range {tie.so_far.min()}-{tie.so_far.max()} mean {tie.so_far.mean():.1f} sd {tie.so_far.std():.1f}")
P(f"  realised percentile of submitted XI (55) among all 550 XIs: {(X.so_far < 55).mean():.3f} below; among near-ties(29): {(tie.so_far < 55).mean():.3f} below, {(tie.so_far == 55).mean():.3f} equal")
P(f"  regret of submitted vs best near-tie XI {tie.so_far.max() - 55}; vs mean of near-tie XIs {tie.so_far.mean() - 55:+.1f} (= expected regret from choosing argmax of a coin-flip set)")
P(f"  Spearman(xp_pre, realised) over 550 XIs = {spearmanr(X.xp_pre, X.so_far)[0]:+.3f}; xp-expected total of the 550 XIs: sd {X.xp_pre.std():.2f} vs realised sd {X.so_far.std():.2f}")

# ---------------- candidates ----------------
C = pd.read_csv(SC / "out/gw17_candidates_scored.csv")
C["real"] = C.so_far
P("\n=== 1b. every archived candidate, FINAL realised (control-XI protocol rows = identical XI rule for all squads; plan-XI rows = engine's own XI) ===")
for proto, d in C.groupby("proto"):
    P(f"-- protocol {proto}: n={len(d)}")
    for fam, g in d.groupby("chip"):
        sp = spearmanr(g.xp_pre, g.real)[0] if len(g) > 4 else np.nan
        lead = g.sort_values("xp_pre", ascending=False).iloc[0]
        P(f"   chip {fam:>2}: n={len(g):3d} mean xp_pre {g.xp_pre.mean():5.1f} mean realised {g.real.mean():5.1f} (realised-expected {g.real.mean() - g.xp_pre.mean():+.1f}) sd realised {g.real.std():4.1f}; Spearman(xp,real)={sp:+.2f}; ex-ante leader '{lead.label[:38]}' xp {lead.xp_pre:.1f} realised {lead.real:.0f}; best-in-hindsight {g.real.max():.0f}; hindsight-optimal-XI-of-leader {lead.hind:.0f}")
d = C[C.proto == "control-XI"].drop_duplicates(["chip", "xp_pre", "real", "n_tr"])
s9 = 55
P(f"control-XI distinct rows n={len(d)}: S9 realised 55 is at percentile {(d.real < s9).mean():.3f} below / {(d.real <= s9).mean():.3f} at-or-below among all candidates")
for fam in ("wc", "-", "bb"):
    g = d[d.chip == fam]
    P(f"   family {fam}: S9 55 vs family mean {g.real.mean():.1f} (S9 regret vs mean {g.real.mean() - s9:+.1f}); vs ex-ante leader: {g.sort_values('xp_pre').iloc[-1].real - s9:+.0f}; vs hindsight best {g.real.max() - s9:+.0f}")
# winner's-curse check across candidates: top decile by xp_pre vs rest, within family
for fam in ("wc", "-"):
    g = d[d.chip == fam].copy(); k = max(3, len(g) // 10)
    top = g.sort_values("xp_pre").tail(k)
    P(f"   [{fam}] top-{k} by xp_pre: mean xp {top.xp_pre.mean():.1f} realised {top.real.mean():.1f} | all: xp {g.xp_pre.mean():.1f} realised {g.real.mean():.1f}  (candidates share most players: ONE draw, not independent)")
# expected-vs-real calibration of candidate differences vs S9
paired = pd.read_csv(SC / "out/paired_vs_s9.csv")
P("paired vs S9 (final; all fixtures finished): exp_diff, real_diff, sd, z:")
P(paired[["alt", "exp_diff_fin", "real_diff_fin", "sd", "z"]].round(2).to_string(index=False))
P("mean |z| %.2f; n alternatives with |z|>2: %d of %d (nominal expectation 5%%)" % (paired.z.abs().mean(), (paired.z.abs() > 2).sum(), paired.z.notna().sum()))

# ---------------- 1c. regret table ----------------
C[["label","kind","proto","chip","n_tr","xp_pre","real","hind","ins","outs"]].to_csv(OUT / "a1_candidates_final_realised.csv", index=False)
P("\n=== 1c. regret ladder (final points) ===")
orig = C[C.label == "Original squad, no transfers"].iloc[0]
P(f"actual 55 | expected pre-deadline 55.49 (outcome luck on the chosen XI+C: {55 - 55.49:+.2f})")
P(f"XI regret: hindsight-optimal XI of S9 {hind_v:.0f} -> {hind_v - 55:.0f} (hypothetical; bench scored 34 unused); optimiser XI error = 0.0 (submitted XI = exact argmax of control xP; exhaustive check on 1,365 subsets in the post-mortem)")
P(f"captaincy regret: Haaland {pts(cap17)}; hindsight-best in XI {max(pts(i) for i in xi17)} -> {max(pts(i) for i in xi17) - pts(cap17)} (Haaland WAS the top scorer in the XI: captain regret 0)")
P(f"squad-selection/transfer regret vs unchanged squad (control XI rule): original squad {orig.real:.0f} vs S9 55 -> {orig.real - 55:+.0f} (expected {orig.xp_pre - 55.485:+.2f}); vs best ex-ante no-chip 1-2 transfer leader: see 1b")
oneT = C[(C.kind == "enum-1/2T") & (C.proto == "control-XI")]
P(f"   one/two-transfer enumeration leaders in file (n={len(oneT)}): realised mean {oneT.real.mean():.1f}, best {oneT.real.max():.0f}, xp range {oneT.xp_pre.min():.1f}-{oneT.xp_pre.max():.1f}")
P("hindsight bounds (HYPOTHETICAL, not available ex ante): best 1-transfer 78, best 2-transfer 98, best Wildcard 147 (all vs S9 55; unchanged squad hindsight-XI 68)")
bbs = d[d.chip == "bb"]
P(f"chip strategy GW17-only: BB-now candidates realised mean {bbs.real.mean():.0f} range {bbs.real.min():.0f}-{bbs.real.max():.0f} (S9 55: gap {bbs.real.mean() - 55:+.0f}); engine's own 5-week objective: WC17+BB19 311.88 vs WC18+BB17 310.00 (BB-now cost 1.88 model points over 5 weeks while GW17-only it looked +13 better): GW17 alone cannot settle chip timing; BB19 realisation (net ~10.35 expected) is still in the future")
P("NOT AVAILABLE: realised GW18-21 for the Wildcard/Bench Boost plan; hence chip-strategy and Wildcard regret are open (single-week gap +18 for BB-now is one draw of a bench-value sd ~5.6 plus the GW17 clean-sheet shock).")

# ---------------- 1d. player rankings ----------------
P("\n=== 1d. forecast vs actual PLAYER rankings, GW17 ===")
pop = pd.DataFrame({"id": E.index, "control": E.control, "struct": E.struct, "ridge": E.ridge, "d4": E.d4, "xmins": E.xmins, "sd": E.sd})
pop["pos"] = [el[i]["element_type"] for i in pop.id]; pop["price"] = [el[i]["now_cost"] / 10 for i in pop.id]
pop["act"] = [pts(i) for i in pop.id]; pop["min"] = [mins(i) for i in pop.id]; pop["name"] = [nm(i) for i in pop.id]
pop["res"] = pop.act - pop.control
def rank_metrics(df, col="control", label=""):
    n = len(df); rho = spearmanr(df[col], df.act)[0]; tau = kendalltau(df[col], df.act)[0]
    f, a = df[col].values, df.act.values
    iu = np.triu_indices(n, 1); df_ = f[:, None] - f[None, :]; da = a[:, None] - a[None, :]
    m = (df_[iu] != 0) & (da[iu] != 0); conc = ((df_[iu][m] * da[iu][m]) > 0).mean()
    return rho, tau, conc, n
sq = pop[pop.id.isin(sq17)]
for col in ("control", "struct", "ridge", "d4"):
    rho, tau, conc, n = rank_metrics(sq, col)
    P(f"S9 15 players, {col}: Spearman {rho:+.2f}  Kendall {tau:+.2f}  pairwise concordance (ties dropped) {conc:.3f}  n={n}")
for k in (3, 5):
    tf = set(sq.sort_values("control", ascending=False).head(k).id); ta = set(sq.sort_values(["act", "control"], ascending=False).head(k).id)
    P(f"  top-{k} of 15: overlap forecast top-{k} vs actual top-{k}: {len(tf & ta)}/{k} (random expectation {k * k / 15:.1f})")
P("  per player (control xP, sd, actual, minutes, residual):", [(nm(i), round(fcv[i], 1), pts(i), mins(i)) for i in sorted(sq17, key=lambda i: -fcv[i])])
P("  note: squad-total residual (XI) -0.5 yet player-level abs residual sum over XI = %.1f (vs sum of model sds %.1f)" % (sum(abs(pts(i) - fcv[i]) for i in xi17), sum(float(E.sd.get(i, 0)) for i in xi17)))
rel = pop[pop.xmins >= 30]
P(f"population: all 686 rows n={len(pop)}; relevant pool (control xmins>=30) n={len(rel)}; bias (act-control) {rel.res.mean():+.2f} (se {rel.res.std() / np.sqrt(len(rel)):.2f}); all-player rmse {np.sqrt((pop.res**2).mean()):.2f}; relevant rmse {np.sqrt((rel.res**2).mean()):.2f}")
for lab, df in (("relevant pool", rel), ("xmins>=60", pop[pop.xmins >= 60]), ("all", pop)):
    for col in ("control", "struct", "ridge"):
        rho, tau, conc, n = rank_metrics(df, col)
        P(f"  {lab:14s} {col:7s}: Spearman {rho:+.3f} Kendall {tau:+.3f} pairwise {conc:.3f} (n={n})")
for k in (10, 20, 50):
    d_ = rel.sort_values("control", ascending=False)
    tf = set(d_.head(k).id); ta = set(rel.sort_values(["act", "control"], ascending=False).head(k).id)
    P(f"  relevant pool top-{k}: forecast-top mean actual {d_.head(k).act.mean():.2f} vs pool mean {rel.act.mean():.2f} vs actual-top mean {rel.sort_values('act', ascending=False).head(k).act.mean():.2f}; overlap {len(tf & ta)}/{k} (random {k * k / len(rel):.1f})")
for pos in (1, 2, 3, 4):
    g = rel[rel.pos == pos]
    if len(g) > 6:
        rho, tau, conc, n = rank_metrics(g)
        P(f"  pos {pos}: n={n} Spearman {rho:+.3f} pairwise {conc:.3f} bias {g.res.mean():+.2f}")
# realistic swap pairs: same position, |price gap|<=1.0, both xmins>=45 (affordable like-for-like alternatives)
g = pop[pop.xmins >= 45].reset_index(drop=True); rows = []
for pos in (1, 2, 3, 4):
    h = g[g.pos == pos]
    idx = h.index.values
    for a, b in itertools.combinations(idx, 2):
        if abs(g.price[a] - g.price[b]) <= 1.0:
            gap = g.control[a] - g.control[b]; da = g.act[a] - g.act[b]
            rows.append((pos, abs(gap), np.sign(gap) * da, g.id[a], g.id[b]))
S = pd.DataFrame(rows, columns=["pos", "gap", "win", "a", "b"])
S["y"] = (S.win > 0) + 0.5 * (S.win == 0)
P(f"affordable like-for-like swap pairs (same position, |price gap|<=£1.0m, both xmins>=45): n={len(S)}; higher forecast scored more in {S.y.mean():.3f}")
for lo, hi in ((0, .5), (.5, 1), (1, 2), (2, 9)):
    t = S[(S.gap >= lo) & (S.gap < hi)]
    # cluster bootstrap over players
    P(f"   gap [{lo},{hi}): n={len(t)} win rate {t.y.mean():.3f}")
S.to_csv(OUT / "a1_gw17_swap_pairs_summary.csv", index=False) if False else None
# selected-by-optimiser players vs population residual
sel_ids = set()
for s in C[C.chip == "wc"].ins.dropna():
    sel_ids |= {x for x in str(s).split(",")}
P(f"selection effect: S9's 8 transfers-IN residuals (act - control): {[(nm(i), round(pts(i) - fcv.get(i, float(fc.get(i, np.nan))), 1)) for i in [166, 426, 124] if False]}")
ins9 = C[C.label == "S9 (submitted)"].iloc[0].ins.split(",")
name2id = {el[i]["web_name"]: i for i in el}
ins_ids = [name2id[n] for n in ins9 if n in name2id]; outs_ids = [name2id[n] for n in C[C.label == "S9 (submitted)"].iloc[0].outs.split(",") if n in name2id]
for lab, ids in (("transfers IN", ins_ids), ("transfers OUT", outs_ids)):
    r = [(nm(i), round(float(fc.get(i, np.nan)), 2), pts(i)) for i in ids]
    P(f"  S9 {lab}: {r}; sum forecast {sum(x[1] for x in r):.1f} sum actual {sum(x[2] for x in r)}")
inr = np.mean([pts(i) - float(fc.get(i, 0)) for i in ins_ids]); outr = np.mean([pts(i) - float(fc.get(i, 0)) for i in outs_ids])
P(f"  mean residual of players bought {inr:+.2f}, sold {outr:+.2f}, relevant-pool mean {rel.res.mean():+.2f} (one week, n=8: no inference)")
pop.to_csv(OUT / "a1_gw17_population_forecast_vs_actual.csv", index=False)
log.close()
