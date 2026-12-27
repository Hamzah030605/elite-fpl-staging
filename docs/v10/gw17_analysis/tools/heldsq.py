"""Fair comparison of the first-week squads alone: each squad held GW17-21 (no later transfers, no chips), XI/captain re-chosen weekly. Pure (6 models) and substitution-aware (control+D4, both rates)."""
import sys, json
SPD = "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/"
sys.argv = [sys.argv[0]] + [SPD + f for f in ("res_batch1.json", "res_batch2.json", "res_batch4.json", "res_batch7.json", "res_batch8.json")]
sys.path.insert(0, SPD + "tools")
import schedlib as S, autoplan as AP
from common import *
def main():
    by = {x["id"]: x for x in S.SOLVES if "weeks" in x}
    ids = {"A published WC squad (avg/d4)": "avg|WC17-BB19", "A2 control-built WC squad": "control|WC17-BB19", "A3 keep-Hill WC squad": "avg|WC17-BB19|keepHill", "P heuristics-removed WC squad (control)": "control|WC17-BB19|PURE",
           "P2 heuristics-removed WC squad (avg)": "avg|WC17-BB19|PURE", "R risk-adjusted WC squad": "control|WC17-BB19|riskadj", "H WC17+BB18 squad": "control|WC17-BB18", "2T Fernandes+Kusi-Asare (no chip)": "avg|WC18-BB19|N2",
           "1T Evanilson>Thiago": "d4|WC18-BB19|N1", "current squad (roll)": "d4|WC18-BB19|N0", "BB now + Silva,Barry": "control|WC18-BB17|N2"}
    sq = {n: tuple(sorted(by[i]["weeks"][0]["xi_ids"] + by[i]["weeks"][0]["bench_ids"])) for n, i in ids.items() if i in by}
    M6 = models_for(17, 21)
    jobs = [(s, None, e, sc, t) for s in sq.values() for t in range(17, 22) for e in ("control", "d4") for sc in (1.0, 0.5)]
    _, cache = AP.run(list(dict.fromkeys(jobs)), workers=4)
    print(f"{'first-week squad, held GW17-21 (no later moves, no chips)':58s}{'pure 6-model':>13s}{'sub-aware':>10s}{'GW17 sub':>9s}{'bank':>6s}  models>=current(pure)")
    cur = sq["current squad (roll)"]; base = {m: held(list(cur), m, list(R(17, 21))) for m in M6}
    for n, s in sorted(sq.items(), key=lambda kv: -np.mean([cache[AP.key((kv[1], None, e, sc, t))]["autosub_xp"] for e in ("control", "d4") for sc in (1.0, 0.5) for t in range(17, 22)])):
        pure = {m: held(list(s), m, list(R(17, 21))) for m in M6}
        sub = np.mean([sum(cache[AP.key((s, None, e, sc, t))]["autosub_xp"] for t in range(17, 22)) for e in ("control", "d4") for sc in (1.0, 0.5)])
        g17 = np.mean([cache[AP.key((s, None, e, sc, 17))]["autosub_xp"] for e in ("control", "d4") for sc in (1.0, 0.5)])
        cost = sum(el[i]["now_cost"] for i in s); bank = (sum(sell.values()) + BANK - cost) / 10 if set(s) != set(squad) else BANK / 10
        # bank approximated from total budget; exact for squads built from the current one via the solver is reported in the plan tables
        print(f"{n:58s}{np.mean(list(pure.values())):13.2f}{sub:10.2f}{g17:9.2f}{bank:6.1f}  {sum(pure[m] >= base[m] for m in M6)}/{len(M6)}")
if __name__ == "__main__": main()
