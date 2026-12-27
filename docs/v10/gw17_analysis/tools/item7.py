import sys, json, itertools
SPD = "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/"
sys.argv = [sys.argv[0], SPD + "res_batch14.json"]
sys.path.insert(0, SPD + "tools")
import schedlib as S, pw
from common import *
M3 = ["control", "struct", "ridge"]
def main():
    res = {x["id"]: x for x in S.SOLVES if "weeks" in x}
    SQ = {"S9": tuple(sorted(res["control|S9|BB19|ccc"]["weeks"][0]["xi_ids"] + res["control|S9|BB19|ccc"]["weeks"][0]["bench_ids"])), "S1": tuple(sorted(res["control|S1|BB19|ccc"]["weeks"][0]["xi_ids"] + res["control|S1|BB19|ccc"]["weeks"][0]["bench_ids"]))}
    jobs = [(ids, ch, e, s, t, sh, 0.0) for ids in SQ.values() for t in (18, 19) for ch in ("bb", None) for e in M3 for s in (1.0, 0.5) for sh in (0,)] + [(ids, ch, "control", 1.0, t, -10, 0.0) for ids in SQ.values() for t in (18, 19) for ch in ("bb", None)]
    cache = pw.run(jobs, workers=3)
    print("NET BENCH BOOST VALUE by week (all-15 minus normal XI+subs; control/struct/ridge x no-play rate 1.0/0.5), and under a rotation shock (-10 expected minutes, control)")
    print(f"{'squad':6s}{'GW18 net':>10s}{'GW19 net':>10s}{'GW19-GW18':>11s}{'GW18 rot':>10s}{'GW19 rot':>10s}")
    for n, ids in SQ.items():
        nb = lambda t, sh=0: np.mean([pw.val(cache, ids, "bb", m, s, t, sh) - pw.val(cache, ids, None, m, s, t, sh) for m in (M3 if sh == 0 else ["control"]) for s in ((1.0, 0.5) if sh == 0 else (1.0,))])
        print(f"{n:6s}{nb(18):10.2f}{nb(19):10.2f}{nb(19) - nb(18):+11.2f}{nb(18, -10):10.2f}{nb(19, -10):10.2f}")
    print("\nALL THREE SUSPENDED IN THE BENCH BOOST WEEK (bbb, probability 0.004) and the worst realistic cases, S9 vs S1 (BB19):")
    q = None
    for sq in ("S9", "S1"):
        for tag in ("bbb", "bbc", "ccc"):
            x = res.get(f"control|{sq}|BB19|{tag}")
            if x:
                w = x["weeks"]; print(f"  {sq} {tag}: " + " ; ".join(f"GW{k['gw']}: {','.join(k['in_names']) or '-'} <- {','.join(k['out_names']) or '-'} hits {k['hits']} bank £{k['itb_after']:.1f}m FT {k['free_transfers']}" for k in w[1:4]))
if __name__ == "__main__": main()
