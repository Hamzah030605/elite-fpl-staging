import sys, pickle
ARGS = sys.argv[1:]
import item12 as I
from common import *
import pw
F = I.F; M3 = I.M3; SQ = I.SQ
PICK = ["S9 (control, H5)", "S13 Petrović variant", "S1 published", "G5 keep Gabriel (control H5)", "G10 keep Gabriel (control H10)", "H5 keep Hill (control H5)", "H10 keep Hill (control H10)", "W5 seven transfers (control H5)", "W10 seven transfers (control H10)", "N5 no Fernandes (re-opt at 5% cut, H5)"]
def main():
    jobs = []
    for n in PICK:
        if n not in SQ: continue
        ids = SQ[n][1]; jobs += I.jobs_for(ids)
        for t in range(17, 22):
            ch = "bb" if t == 19 else None
            for e, ss in (("d4", (1.0, 0.5)), ("d5", (1.0,)), ("a1", (1.0,))):
                for s in ss: jobs.append((ids, ch, e, s, t, 0, 0.0))
        for c in (-0.05, 0.03, 0.05, 0.10):
            if F in ids:
                for t in range(17, 27): jobs.append((ids, "bb" if t == 19 else None, "control", 1.0, t, 0, c))
    cache = pw.run(jobs, workers=3)
    V = lambda ids, ch, e, s, t, c=0.0: pw.val(cache, ids, ch, e, s, t, 0, c)
    def sub(ids, models, ts, scales=(1.0, 0.5), c=0.0):
        return float(np.mean([np.mean([sum(V(ids, "bb" if t == 19 else None, m, s, t, c) for t in ts) for s in (scales if m not in ("d5", "a1") else (1.0,))]) for m in models]))
    names = [n for n in PICK if n in SQ]; cols = {}
    cols["central17-21"] = {n: sub(SQ[n][1], M3, list(R(17, 21))) for n in names}; cols["central17-26"] = {n: sub(SQ[n][1], M3, list(R(17, 26))) for n in names}
    cols["struct17-21"] = {n: sub(SQ[n][1], ["struct"], list(R(17, 21))) for n in names}; cols["ridge17-21"] = {n: sub(SQ[n][1], ["ridge"], list(R(17, 21))) for n in names}
    cols["D4/D5"] = {n: sub(SQ[n][1], ["d4", "d5"], list(R(17, 21))) for n in names}; cols["A1"] = {n: sub(SQ[n][1], ["a1"], list(R(17, 21))) for n in names}
    cols["struct17-26"] = {n: sub(SQ[n][1], ["struct"], list(R(17, 26))) for n in names}; cols["ridge17-26"] = {n: sub(SQ[n][1], ["ridge"], list(R(17, 26))) for n in names}
    cols["abs x2"] = {n: sum(V(SQ[n][1], "bb" if t == 19 else None, "control", 2.0, t) for t in range(17, 22)) for n in names}
    base26 = {n: sum(V(SQ[n][1], "bb" if t == 19 else None, "control", 1.0, t) for t in range(17, 27)) for n in names}
    cols["suspension"] = {n: base26[n] - I.susp(list(SQ[n][1])) for n in names}
    for c, lab in ((0.10, "F-10%"), (0.05, "F-5%"), (0.03, "F-3%"), (-0.05, "F+5%")):
        cols[lab] = {n: sum(V(SQ[n][1], "bb" if t == 19 else None, "control", 1.0, t, (c if F in SQ[n][1] else 0.0)) for t in range(17, 27)) for n in names}
    cn = list(cols); best = {c: max(cols[c].values()) for c in cn}
    short = lambda n: n.split(" (")[0][:30]
    print("MINIMAX REGRET (points; substitution-aware, squad held, BB19). Scenarios: central GW17-21/17-26 (control+struct+ridge), struct, ridge, D4/D5, A1, doubled absences, suspension (expected loss, 3-match window), Fernandes -10/-5/-3/+5%.")
    print(f"{'squad':36s}" + "".join(f"{c:>11s}" for c in cn) + f"{'MAX':>7s}{'MEAN':>7s}")
    out = {}
    for n in names:
        reg = [best[c] - cols[c][n] for c in cn]; out[n] = (max(reg), np.mean(reg)); print(f"{short(n):36s}" + "".join(f"{r:11.2f}" for r in reg) + f"{max(reg):7.2f}{np.mean(reg):7.2f}")
    print("\n   ranking by max regret :", [(short(k), round(v[0], 2)) for k, v in sorted(out.items(), key=lambda kv: kv[1][0])][:6])
    print("   ranking by mean regret:", [(short(k), round(v[1], 2)) for k, v in sorted(out.items(), key=lambda kv: kv[1][1])][:6])
    print("   (excluding the Fernandes-free squad, whose only strength is the Fernandes columns:)")
    o2 = {k: v for k, v in out.items() if "no Fernandes" not in k}; print("   by max regret:", [(short(k), round(v[0], 2)) for k, v in sorted(o2.items(), key=lambda kv: kv[1][0])][:6])
    print("\nPRICE CHANGES (not modelled as a scenario in value terms): prices are frozen until the nightly change after the 11:00 deadline. Slack and exposure per squad if the three near-rise buys (Trafford 77%, Tzolakis 78%, Hume 81% of the way to +0.1) rose before you applied:")
    for n in names:
        ids = SQ[n][1]; buys = [i for i in ids if i not in squad]; sold = sum(I.sell[i] for i in squad if i not in ids) if hasattr(I, "sell") else sum(sell[i] for i in squad if i not in ids)
        cost = sum(el[i]["now_cost"] for i in buys); slack = BANK + sold - cost; near = [nm(i) for i in buys if float(el[i].get("price_change_percent") or 0) >= 75]
        print(f"   {short(n):36s} slack £{slack / 10:.1f}m; near-rise buys {near}; if all rose: bank {(slack - 1 * len(near)) / 10:+.1f}m -> {'still legal' if slack - len(near) >= 0 else 'needs a repair swap'}")
    pickle.dump((cols, out), open(SPD + "item9_res.pkl", "wb"))
if __name__ == "__main__": main()
