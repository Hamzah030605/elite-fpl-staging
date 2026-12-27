import sys, itertools, json
ARGS = sys.argv[1:]
SPD = "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/"
sys.argv = [sys.argv[0]] + [SPD + f for f in ("res_batch1.json", "res_batch2.json", "res_batch12.json")]
sys.path.insert(0, SPD + "tools")
import schedlib as S, pw, prof as PF
from common import *
from elitefpl.decision.evalx import week_value
es = S.es; M3 = ["control", "struct", "ridge"]
def yshr(i):
    h = [x for x in PF.summ(i).get("history", []) if x["minutes"] > 0]; apps = len(h); y = sum(x["yellow_cards"] for x in h); return (y + 12 * 0.13) / (apps + 12)
def ban_dist(y, p, nmatch):
    need = 5 - y; out = [0.0] * nmatch
    if need <= 0: return out
    for seq in itertools.product((0, 1), repeat=nmatch):
        pr = np.prod([p if s else 1 - p for s in seq]); c = 0
        for m, s in enumerate(seq):
            c += s
            if c == need: out[m] += pr; break
    return out
def susp_loss(ids, nmatch):
    tot = 0.0; miss = 0.0
    for i in ids:
        y = el[i]["yellow_cards"]
        if y < 3: continue
        for k, pb in enumerate(ban_dist(y, yshr(i), nmatch)):
            t = 18 + k; v = es.vec("control", t); chip = "bb" if t == 19 else None
            full = week_value(ids, v, es.pos, chip); v2 = v.copy(); v2[i] = 0.0; tot += pb * (full - week_value(ids, v2, es.pos, chip)); miss += pb
    return tot, miss
def main():
    by = {x["id"]: x for x in S.SOLVES if "weeks" in x}
    cand = {"S9 control-built": "control|WC17-BB19", "S1 published (avg/d4)": "avg|WC17-BB19", "control, without Silva": "control|WC17-BB19|sus_noSilva", "control, without Groß": "control|WC17-BB19|sus_noGross", "control, without De Cuyper": "control|WC17-BB19|sus_noDeCuyper", "control, without all three": "control|WC17-BB19|sus_noTrio",
            "avg, without Groß": "avg|WC17-BB19|sus_noGross", "avg, without all three": "avg|WC17-BB19|sus_noTrio"}
    sq = {n: tuple(sorted(by[i]["weeks"][0]["xi_ids"] + by[i]["weeks"][0]["bench_ids"])) for n, i in cand.items() if i in by}
    jobs = []
    for ids in sq.values():
        for t in range(17, 27):
            for e in M3:
                for s in (1.0, 0.5): jobs.append((ids, "bb" if t == 19 else None, e, s, t, 0, 0.0))
    cache = pw.run(jobs, workers=3)
    sub = lambda ids: float(np.mean([np.mean([sum(pw.val(cache, ids, "bb" if t == 19 else None, m, s, t) for t in range(17, 27)) for s in (1.0, 0.5)]) for m in M3]))
    print(f"{'Wildcard squad':32s}{'on 4 yel':>9s}{'sub17-26':>10s}{'E[ban] 3m':>10s}{'loss 3m':>9s}{'net 3m':>9s}{'loss 2m':>9s}{'net 2m':>9s}  changes vs S9")
    base = None
    for n, ids in sq.items():
        v = sub(ids); l3, m3 = susp_loss(list(ids), 3); l2, m2 = susp_loss(list(ids), 2); four = sum(el[i]["yellow_cards"] == 4 for i in ids)
        if base is None: base = (v - l3, v - l2)
        print(f"{n:32s}{four:9d}{v:10.2f}{m3:10.2f}{l3:9.2f}{v - l3:9.2f}{l2:9.2f}{v - l2:9.2f}  net3 {v - l3 - base[0]:+.2f} net2 {v - l2 - base[1]:+.2f}  (+{N(set(ids) - set(sq['S9 control-built']))} -{N(set(sq['S9 control-built']) - set(ids))})")
if __name__ == "__main__": main()
