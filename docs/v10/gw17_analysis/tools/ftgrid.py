"""H: free-transfer valuation 0..2 step 0.25 on the leading plans; pure vs substitution-aware points; immediate vs terminal; cap; exact switch points."""
import sys, json
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
import autoplan as AP, strat as ST
from common import *
T = ST.table(); cache = json.load(open(AP.CACHE))
IDS = {"A WC now": "avg|WC17-BB19", "B 2T Fernandes+WC18": "avg|WC18-BB19|N2", "D BB now+2T+WC18": "control|WC18-BB17|N2", "C BB now+1T+WC18": "control|WC18-BB17|N1", "E 1T+WC18": "d4|WC18-BB19|N1", "F roll+WC18": "d4|WC18-BB19|N0", "G roll+WC19": "control|WC19-BB18|N0", "H WC17+BB18": "control|WC17-BB18"}
def sub_total(plan):
    tot = []
    for e in ("control", "d4"):
        for s in (1.0, 0.5):
            v = 0
            for k in plan:
                if k["gw"] > 21: continue
                chip = (k["chip"] or "").lower(); chip = chip if chip in ("bb", "tc") else None
                v += cache[AP.key((tuple(sorted(k["xi_ids"] + k["bench_ids"])), chip, e, s, k["gw"]))]["autosub_xp"] - 4 * k["hits"]
            tot.append(v)
    return float(np.mean(tot))
R_ = {}
for n, i in IDS.items():
    r = T[T.id == i]
    if len(r): R_[n] = r.iloc[0]
names = list(R_); pure = {n: R_[n].g1721 for n in names}; sub = {n: sub_total(R_[n].plan) for n in names}
print("H1. PLANS: FT held, and expected points on both bases (GW17-21)")
print(f"{'plan':22s}{'pure(no subs)':>14s}{'sub-aware':>11s}{'FT@18':>7s}{'FT@19':>7s}{'FT@21':>7s}{'FT@22':>7s}{'transfers by wk':>20s}  chips")
for n in names:
    r = R_[n]; f = [k["free_transfers"] for k in r.plan]
    print(f"{n:22s}{pure[n]:14.2f}{sub[n]:11.2f}{f[1]:7d}{f[2]:7d}{f[4]:7d}{r.ft22:7d}{str(r.moves):>20s}  {r.chips}")
def grid(metric, col, lab):
    print(f"\n{lab}\n{'v':>6s}" + "".join(f"{n[:14]:>16s}" for n in names) + "  | leader (margin over A WC now)")
    sw = []
    for v in np.arange(0, 2.01, 0.25):
        vals = {n: metric[n] + v * (R_[n].ft22 if col == "ft22" else R_[n].ft18) for n in names}; b = max(vals, key=vals.get)
        print(f"{v:6.2f}" + "".join(f"{vals[n]:16.2f}" for n in names) + f"  | {b} ({vals[b] - vals['A WC now']:+.2f})")
for mn, m in (("PURE points (no substitution credit)", pure), ("SUBSTITUTION-AWARE points", sub)):
    grid(m, "ft22", f"{mn} + v x FT held at the START of GW22 (terminal, engine style, cap 5)")
    grid(m, "ft18", f"{mn} + v x FT available at GW18 (immediate flexibility)")
print("\nH3. EXACT SWITCH POINTS vs A (v = points per free transfer at which the plan ties A)")
for mn, m in (("pure", pure), ("sub-aware", sub)):
    for col, lab in (("ft22", "terminal"), ("ft18", "immediate")):
        for n in names:
            if n == "A WC now": continue
            dp = m[n] - m["A WC now"]; df = (R_[n].ft22 if col == "ft22" else R_[n].ft18) - (R_["A WC now"].ft22 if col == "ft22" else R_["A WC now"].ft18)
            if df == 0: print(f"   {mn:9s} {lab:9s} {n:22s}: same FT; difference {dp:+.2f} for every v"); continue
            v = -dp / df
            print(f"   {mn:9s} {lab:9s} {n:22s}: points {dp:+.2f}, FT {df:+d}: ties A at v = {v:.2f}; {n} is ahead for v {'>' if df > 0 else '<'} {v:.2f}" + ("  (negative: never)" if v < 0 and df > 0 else ""))
print("\nH4. DOUBLE COUNTING AND THE CAP")
for n in names:
    r = R_[n]; print(f"   {n:22s}: transfers made GW18-21: {sum(r.moves[1:])}; FT 5 reached: {'yes - further saving is lost' if r.ft22 >= 5 else 'no'}")
print("   A plan that makes no transfers in GW18-21 never *uses* its banked transfers inside the horizon, so crediting them at v each counts value that the plan's own forecasts say is zero; their worth is the real-world option")
print("   of covering injuries, price moves and new information without a -4 hit. The cap stops accumulation at 5: with 2 now, A reaches the cap at GW21 and wastes any further week of saving.")
