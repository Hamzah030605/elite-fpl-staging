"""Balanced minimax regret: Fernandes +/-5%, +/-10%, forecast units, stress, suspension. Also S1-vs-S9 head to head."""
import sys, pickle
ARGS = sys.argv[1:]
import final_squads as FS
from common import *
import pw
SQ = FS.SQ; F = FS.F; M3 = FS.M3
def main():
    jobs = []
    for n, d in SQ.items():
        jobs += FS.jobs_for(d["ids"])
        if F in d["ids"]:
            for c in (-0.05, -0.10):
                for t in range(17, 27): jobs.append((d["ids"], "bb" if t == 19 else None, "control", 1.0, t, 0, c))
    cache = pw.run(jobs, workers=3)
    r2 = pickle.load(open(FS.SPD + "final2_res.pkl", "rb")); SUS = r2["SUS"]
    def S_(ids, models, ts, scales=(1.0, 0.5), cut=0.0, shift=0):
        out = []
        for m in models:
            ss = scales if m not in ("d5", "a1") else (1.0,)
            out.append(np.mean([sum(pw.val(cache, ids, "bb" if t == 19 else None, m, s, t, shift, cut) for t in ts) for s in ss]))
        return float(np.mean(out))
    names = list(SQ); cols = {}
    for u, ms in (("struct21", ["struct"]), ("ridge21", ["ridge"]), ("d45_21", ["d4", "d5"]), ("a1_21", ["a1"])): cols[u] = {n: S_(list(SQ[n]["ids"]), ms, list(R(17, 21))) for n in names}
    for u, m in (("struct26", "struct"), ("ridge26", "ridge")): cols[u] = {n: S_(list(SQ[n]["ids"]), [m], list(R(17, 26))) for n in names}
    cols["rot-10"] = {n: S_(list(SQ[n]["ids"]), ["control"], list(R(17, 21)), scales=(1.0,), shift=-10) for n in names}
    cols["abs x2"] = {n: S_(list(SQ[n]["ids"]), ["control"], list(R(17, 21)), scales=(2.0,)) for n in names}
    base26 = {n: S_(list(SQ[n]["ids"]), ["control"], list(R(17, 26)), scales=(1.0,)) for n in names}
    cols["suspension"] = {n: base26[n] - SUS[n][("3", "shrunk")][1] for n in names}
    for c, lab in ((-0.10, "F+10%"), (-0.05, "F+5%"), (0.05, "F-5%"), (0.10, "F-10%")):
        cols[lab] = {n: S_(list(SQ[n]["ids"]), ["control"], list(R(17, 26)), scales=(1.0,), cut=(c if F in SQ[n]["ids"] else 0.0)) for n in names}
    cn = list(cols); best = {c: max(cols[c].values()) for c in cn}
    print("BALANCED MINIMAX REGRET (Fernandes +/-5, +/-10%; forecast units; stress; suspension). Regret = best squad in that scenario minus this squad (points).")
    print(f"{'squad':46s}" + "".join(f"{c:>10s}" for c in cn) + f"{'MAX':>7s}{'MEAN':>7s}")
    out = {}
    for n in names:
        reg = [best[c] - cols[c][n] for c in cn]; out[n] = (max(reg), np.mean(reg))
        print(f"{n:46s}" + "".join(f"{r:10.2f}" for r in reg) + f"{max(reg):7.2f}{np.mean(reg):7.2f}")
    print("   ranking by max regret:", [(k.split(' ')[0], round(v[0], 2)) for k, v in sorted(out.items(), key=lambda kv: kv[1][0])][:6])
    print("   ranking by mean regret:", [(k.split(' ')[0], round(v[1], 2)) for k, v in sorted(out.items(), key=lambda kv: kv[1][1])][:6])
    # Fernandes break-even between S1 and S7
    for a, b in (("S1 recommended (published)", "S7 exclude Fernandes"), ("S9 control-built (fallback)", "S7 exclude Fernandes")):
        v0a = base26[a]; v0b = base26[b]; slope = (cols["F-10%"][a] - base26[a]) / 0.10
        print(f"   {a.split(' ')[0]} vs {b.split(' ')[0]} (control, GW17-26, scale 1): {v0a:.2f} vs {v0b:.2f}; break-even Fernandes cut {(v0a - v0b) / -slope * 100:+.1f}% (positive = the Fernandes squad still ahead until his forecast is cut that much)")
    a, b = "S1 recommended (published)", "S9 control-built (fallback)"
    print("\nHEAD TO HEAD S9 minus S1 by scenario:", {c: round(cols[c][b] - cols[c][a], 2) for c in cn})
if __name__ == "__main__":
    main()
