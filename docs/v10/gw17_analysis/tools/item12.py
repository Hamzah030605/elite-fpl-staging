"""Items 1, 2, 8, 9: squads re-optimised at Fernandes cuts; control-built retain-Gabriel/Hill/7-transfer squads; Petrovic; static evaluation + bench reliability + suspension + flexibility."""
import sys, os, json, itertools, pickle
ARGS = sys.argv[1:]
SPD = "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/"
sys.argv = [sys.argv[0]] + [SPD + f for f in ("res_batch1.json", "res_batch2.json", "res_batch4.json", "res_batch9.json", "res_batch10.json", "res_batch11.json", "res_batch13.json")]
sys.path.insert(0, SPD + "tools")
import schedlib as S, pw, prof as PF
from common import *
from elitefpl.decision.evalx import week_value
es = S.es; M3 = ["control", "struct", "ridge"]; F = pid("B.Fernandes")
by = {x["id"]: x for x in S.SOLVES if "weeks" in x}
def sq(i): x = by[i]; w = x["weeks"][0]; return tuple(sorted(w["xi_ids"] + w["bench_ids"])), w
SQ = {}
def add(n, i): 
    if i in by: SQ[n] = (i,) + sq(i)
add("S9 (control, H5)", "control|WC17-BB19"); add("S1 published", "avg|WC17-BB19"); add("S13 Petrović variant", "control|WC17-BB19|units4H5")
add("G5 keep Gabriel (control H5)", "control|WC17-BB19|RkeepGabrielH5"); add("G10 keep Gabriel (control H10)", "control|WC17-BB19|RkeepGabrielH10")
add("H5 keep Hill (control H5)", "control|WC17-BB19|RkeepHillH5"); add("H10 keep Hill (control H10)", "control|WC17-BB19|RkeepHillH10")
add("W5 seven transfers (control H5)", "control|WC17-BB19|RWCn7H5"); add("W10 seven transfers (control H10)", "control|WC17-BB19|RWCn7H10")
add("N5 no Fernandes (re-opt at 5% cut, H5)", "control|WC17-BB19|FC5H5"); add("N10 H10 optimum at 3% cut", "control|WC17-BB19|FC3H10"); add("O10 H10 optimum at 10% cut", "control|WC17-BB19|FC10H10")
add("T10 H10 optimum at 0% (control)", "control|WC17-BB19|FC0H10")
dup = {}; seen = {}
for n in list(SQ):
    k = SQ[n][1]
    if k in seen: dup.setdefault(seen[k], []).append(n); del SQ[n]
    else: seen[k] = n
def jobs_for(ids):
    j = []
    for t in range(17, 27):
        for e in M3:
            for s in (1.0, 0.5): j.append((ids, "bb" if t == 19 else None, e, s, t, 0, 0.0))
    for t in range(17, 22): j.append((ids, "bb" if t == 19 else None, "control", 2.0, t, 0, 0.0))
    for e in M3:
        for s in (1.0, 0.5): j.append((ids, None, e, s, 19, 0, 0.0))
    if F in ids:
        for c in (0.03, 0.05, 0.10, -0.05):
            for t in range(17, 27): j.append((ids, "bb" if t == 19 else None, "control", 1.0, t, 0, c))
    return j
def yshr(i):
    h = [x for x in PF.summ(i).get("history", []) if x["minutes"] > 0]; return (sum(x["yellow_cards"] for x in h) + 12 * 0.13) / (len(h) + 12)
def ban_dist(y, p, n):
    need = 5 - y; out = [0.0] * n
    if need <= 0: return out
    for seq in itertools.product((0, 1), repeat=n):
        pr = np.prod([p if s else 1 - p for s in seq]); c = 0
        for m, s in enumerate(seq):
            c += s
            if c == need: out[m] += pr; break
    return out
def susp(ids, n=3):
    tot = 0.0
    for i in ids:
        y = el[i]["yellow_cards"]
        if y < 3: continue
        for k, pb in enumerate(ban_dist(y, yshr(i), n)):
            t = 18 + k; v = es.vec("control", t); chip = "bb" if t == 19 else None
            full = week_value(list(ids), v, es.pos, chip); v2 = v.copy(); v2[i] = 0.0; tot += pb * (full - week_value(list(ids), v2, es.pos, chip))
    return tot
def main():
    jobs = []
    for n, (pid_, ids, w0) in SQ.items(): jobs += jobs_for(ids)
    cache = pw.run(jobs, workers=3)
    def sub(ids, models, ts, scales=(1.0, 0.5), cut=0.0):
        return float(np.mean([np.mean([sum(pw.val(cache, ids, "bb" if t == 19 else None, m, s, t, 0, cut) for t in ts) for s in scales]) for m in models]))
    print("=" * 150, "\nITEM 1/2: SQUADS (first-week Wildcard; transfers; bank)")
    for n, (pid_, ids, w0) in SQ.items():
        buys = sum(el[i]["now_cost"] for i in ids if i not in squad); sold = sum(sell[i] for i in squad if i not in ids)
        print(f"{n}  [{pid_}]" + (f" (also {dup[n]})" if n in dup else "") + f"\n    in {w0['in_names']} out {w0['out_names']} | bank £{(BANK + sold - buys) / 10:.1f}m | Fernandes {F in ids} | kept: {N([i for i in ids if i in squad])}")
    print("\n" + "=" * 150, "\nITEM 1: VALUE UNDER FERNANDES FORECAST CUTS (substitution-aware control/struct/ridge x 2 no-play rates, GW17-26, BB19; cut applies to all weeks). Re-optimised squads vs S9 and S1.")
    print(f"{'squad':44s}{'0%':>9s}{'-3%':>9s}{'-5%':>9s}{'-10%':>9s}{'+5%':>9s}")
    # cut jobs were computed for control scale 1.0 only; M3 mean at cut uses control only -> report control scale-1.0 sub-aware GW17-26
    rows = {}
    for n, (pid_, ids, w0) in SQ.items():
        v = [sum(pw.val(cache, ids, "bb" if t == 19 else None, "control", 1.0, t, 0, (c if F in ids else 0.0)) for t in range(17, 27)) for c in (0.0, 0.03, 0.05, 0.10, -0.05)]
        rows[n] = v; print(f"{n:44s}" + "".join(f"{x:9.2f}" for x in v))
    for j, c in enumerate(("0%", "3%", "5%", "10%", "+5%")):
        b = max(rows, key=lambda n: rows[n][j]); print(f"   best at {c}: {b} ({rows[b][j]:.2f}); S9 is {rows['S9 (control, H5)'][j] - rows[b][j]:+.2f} from it; S1 {rows['S1 published'][j] - rows[b][j]:+.2f}")
    print("\n" + "=" * 150, "\nITEM 2/8: ROBUSTNESS, BENCH RELIABILITY, SUSPENSION, FLEXIBILITY")
    print(f"{'squad':44s}{'sub17-21':>9s}{'sub17-26':>9s}{'netBB19':>8s}{'XI20-26':>8s}{'abs x2':>8s}{'bench xmins':>12s}{'bench P(play)':>14s}{'susp loss':>10s}{'bank':>6s}{'rise/fall buys':>16s}")
    from elitefpl.decision.evalx import AutoSub
    a = AutoSub(es, seed=17, n=300)
    out = {}
    for n, (pid_, ids, w0) in SQ.items():
        _, xi, bench, p = xi_of(list(ids), "control", 19)
        bm = [xm[(i, 19)] for i in bench]; pp = [a.p_play(xm[(i, 19)], el[i]["element_type"] == 1) for i in bench]
        buys = [i for i in ids if i not in squad]; rise = sum(float(el[i].get("price_change_percent") or 0) >= 75 for i in buys); fall = sum(float(el[i].get("price_change_percent") or 0) <= -10 for i in ids)
        nb = np.mean([pw.val(cache, ids, "bb", m, s, 19) - pw.val(cache, ids, None, m, s, 19) for m in M3 for s in (1.0, 0.5)])
        xi_after = np.mean([sum(week_value(list(ids), es.vec(m, t), es.pos, None) for t in range(20, 27)) for m in M3])
        ab = sum(pw.val(cache, ids, "bb" if t == 19 else None, "control", 2.0, t) for t in range(17, 22))
        buysc = sum(el[i]["now_cost"] for i in buys); sold = sum(sell[i] for i in squad if i not in ids)
        out[n] = dict(s21=sub(ids, M3, list(R(17, 21))), s26=sub(ids, M3, list(R(17, 26))), nb=nb, xi=xi_after, ab=ab, susp=susp(list(ids)), bank=(BANK + sold - buysc) / 10)
        o = out[n]
        print(f"{n:44s}{o['s21']:9.2f}{o['s26']:9.2f}{nb:8.2f}{xi_after:8.1f}{ab:8.1f}{np.mean(bm):12.0f}{np.mean(pp):14.2f}{o['susp']:10.2f}{o['bank']:6.1f}{rise:>8d}/{fall:<7d}  bench {N(bench)}")
    pickle.dump(out, open(SPD + "item12_res.pkl", "wb"))
if __name__ == "__main__": main()
