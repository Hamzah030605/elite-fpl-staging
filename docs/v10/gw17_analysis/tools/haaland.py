import sys
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
import prof as PF
from common import *
H, Fe = pid("Haaland"), pid("B.Fernandes")
def dist(i):
    h = PF.summ(i)["history"]; rows = [(x["minutes"], x["total_points"]) for x in h]
    full = [p for m, p in rows if m >= 60]; short = [p for m, p in rows if 0 < m < 60]; none = [p for m, p in rows if m == 0]
    return rows, full, short, none
print("MINUTES AND POINTS THIS SEASON (all gameweeks of the season, from the official history)")
for i in (H, Fe):
    rows, full, short, none = dist(i); n = len(rows)
    print(f"{nm(i):12s} games {n}: >=60 min {len(full)} (mean {np.mean(full):.2f} pts, sd {np.std(full):.2f}), 1-59 min {len(short)} (mean {np.mean(short) if short else float('nan'):.2f}), 0 min {len(none)}; minutes list {[m for m, p in rows]}")
    print(f"             points when >=60: {sorted(full)}; short: {short}")
rowsH, fH, sH, nH = dist(H); rowsF, fF, sF, nF = dist(Fe)
muHf, muHs = np.mean(fH), (np.mean(sH) if sH else 2.0); muFf, muFs = np.mean(fF), (np.mean(sF) if sF else 2.0)
print(f"\nGW17 model forecasts: Haaland xP control {xv('control', H, 17):.2f} (xmins {xm[(H, 17)]:.0f}), avg6 {np.mean([xv(k, H, 17) for k in ENG]):.2f}; Fernandes {xv('control', Fe, 17):.2f} (xmins {xm[(Fe, 17)]:.0f}), avg6 {np.mean([xv(k, Fe, 17) for k in ENG]):.2f}")
print("Fernandes plays Sunday 27 Dec 16:30 (home v Forest, FDR 2); Haaland plays Saturday 26 Dec 20:00 (away at Newcastle, FDR 4).\n")
print("CAPTAIN EXPECTED EXTRA POINTS (the doubled player's points are counted once more). Rule: the armband passes to the vice-captain ONLY if the captain plays zero minutes; a short substitute appearance keeps the armband (and doubles a small score).")
print("Fernandes state probabilities fixed from his own history (shrunk): none 4%, short 6%, full 90%. Haaland scenarios vary.")
pF = dict(none=0.04, short=0.06, full=0.90)
EF = pF["short"] * muFs + pF["full"] * muFf; EH = lambda p: p["short"] * muHs + p["full"] * muHf
print(f"{'Haaland: P(0 min), P(1-59), P(>=60)':44s}{'C=Haaland (VC Fernandes)':>26s}{'C=Fernandes (VC Haaland)':>26s}{'difference':>12s}")
rows = []
for p0, ps in [(0.03, 0.05), (0.03, 0.10), (0.07, 0.10), (0.10, 0.15), (0.15, 0.20), (0.20, 0.25), (0.25, 0.30), (0.35, 0.30)]:
    pH = dict(none=p0, short=ps, full=1 - p0 - ps)
    # C = Haaland: if he plays 0 -> Fernandes (vice) doubled if he plays
    cH = EH(pH) + pH["none"] * EF
    # C = Fernandes: if Fernandes plays 0 -> Haaland (vice) doubled if he plays
    cF = EF + pF["none"] * EH(pH)
    rows.append((p0, ps, cH, cF))
    print(f"P0 {p0:4.0%}, short {ps:4.0%}, full {1 - p0 - ps:4.0%}{'':>16s}{cH:26.2f}{cF:26.2f}{cH - cF:+12.2f}")
# break-even
lo = None
for p0 in np.arange(0.0, 0.7, 0.005):
    for ps in (0.10,):
        pH = dict(none=p0, short=ps, full=1 - p0 - ps)
        if pH["full"] < 0: continue
        if EH(pH) + pH["none"] * EF < EF + pF["none"] * EH(pH): lo = p0; break
    if lo is not None: break
print(f"\nBreak-even (with a 10% chance of a short appearance): Fernandes becomes the better captain when P(Haaland plays 0 minutes) exceeds about {lo:.1%} (or equivalently when his full-game chance falls below {1 - (lo or 0) - 0.10:.0%}).")
# model-implied: how much of the xP edge survives
print("\nMODEL VIEW: Haaland xP minus Fernandes xP by model (GW17):", {k: round(xv(k, H, 17) - xv(k, Fe, 17), 2) for k in ENG})
print("Mean full-game points: Haaland %.2f vs Fernandes %.2f; sd %.2f vs %.2f (Fernandes is the more volatile captain per game)." % (muHf, muFf, np.std(fH), np.std(fF)))
