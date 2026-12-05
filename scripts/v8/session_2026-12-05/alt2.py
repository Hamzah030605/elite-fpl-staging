import json, math, os, sys
exec(open(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "alt.py")).read().split("A = [385")[0])  # reuse setup, vectors and helpers (no solves)
A = [385, 332, 566, 60, 4, 366, 453, 426, 166, 346, 411, 497, 173, 613, 212]
J = json.load(open("docs/v8/stage8/gw14_alt_squads.json")); S = {x["label"].split(":")[0]: x for x in J["squads"] if "error" not in x}
rows = []
cons = ENG["cons3(ctrl,D4,ridge)"]
for lo, hi in ((8, 55), (8, 60), (8, 65), (8, 70)):
    unrel = [i for i in idx if lo < mins[i] < hi]
    for vec_name in ("avg(ctrl,D4)", "cons3(ctrl,D4,ridge)"):
        try:
            r, p = solve(ENG[vec_name], (), unrel, secs=90); ids = list(p.lineup) + list(p.bench)
            row = squad_row(f"BAL[{lo}<xMins<{hi} banned; {vec_name}]", ids, {"n_banned": len(unrel), "solver_gap": r.diagnostics.get("bound_gap_points")}); rows.append(row); print(row["label"], "| cost", row["cost"], "| xp ctrl", row["xp_control"], "D4", row["xp_D4"], "| in vs A", [n for i, n in zip(row["ids"], row["names"]) if i not in set(A)], flush=True)
        except Exception as e: print(f"BAL[{lo},{hi}] {vec_name} infeasible/failed:", str(e)[:90], flush=True)
J["balanced"] = rows
# pairwise difference with uncertainty under the ensemble (independent per-player SD from the production run; XI chosen by control)
def xi_of(x): return set(x["xi_ids"])
def pair(a, b, vec=ctrl):
    xa, xb = xi_of(a), xi_of(b); only_a, only_b = xa - xb, xb - xa
    d_ = sum(vec[i] for i in only_a) - sum(vec[i] for i in only_b); sdv = math.sqrt(sum(sd[i] ** 2 for i in only_a | only_b))
    return d_, sdv, 0.5 * (1 + math.erf(d_ / sdv / math.sqrt(2))) if sdv > 0 else None, [nm(i) for i in only_a], [nm(i) for i in only_b]
out = []
for other in ("R4-ctrl", "S-avg", "S-D4", "S-ctrl", "CUR", "N-ctrl", "S-ridge"):
    if other not in S: continue
    d_, sdv, pw, oa, ob = pair(S["A"] if "A" in S else rows[0], S[other]); out.append({"A_vs": other, "xi_only_A": oa, "xi_only_other": ob, "ctrl_diff": round(d_, 2), "sd_diff": round(sdv, 2), "p_A_higher_realised_(normal,uncalibrated)": round(pw, 2) if pw else None})
    print(f"A vs {other}: control diff {d_:+.2f} (XI differences only), SD {sdv:.2f}, P(A realises more) ~ {pw:.2f} | only in A: {oa} | only in {other}: {ob}")
J["pairwise"] = out
json.dump(J, open("docs/v8/stage8/gw14_alt_squads.json", "w"), indent=1, default=float)
