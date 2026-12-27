"""Statistical resolution of the recommendation: how well can the evidence tell the recommended plan from each leading alternative, and when is more optimisation pointless?

For two plans the expected pure-point difference over the plan window is compared with its standard deviation, built from the model's own per-player-week variances for the players that
differ (independent players and weeks) and inflated by the empirical factor measured on this league's 392 manager-weeks (1.07; the spread of weekly score differences was 1.07, 0.99 and 0.92
over 1, 3 and 5 gameweeks, so the independence assumption is not understating accumulated spread). P(better) = Phi(difference / (1.07 sd)).

Categories are defined by the historical win rate of the forecast's choice, not by an arbitrary tolerance: over 41,366 near-tied pairs (three seasons, 2025-26 held out) the higher forecast scored more
52.0% of the time when the gap was under 0.25, 56.1% for 0.25-0.5, 59.2% for 0.5-1.0, 64.0% for 1.0-1.5 and 74.5% beyond 2.5. So P(better) < 0.55 is called ``indistinguishable`` (a call no better
than the 52-55% region), 0.55-0.65 ``lean`` and above 0.65 ``clear``. No tie-break (minutes, start chance, form, ownership, price, model agreement) beat following the forecast in that test.
"""
from __future__ import annotations

import math

INFLATION = 1.07
CUTS = (0.55, 0.65)
TOP_K = 3


def phi(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def category(p: float) -> str:
    q = max(p, 1 - p)
    return "indistinguishable" if q < CUTS[0] else ("lean" if q < CUTS[1] else "clear")


def _weights(week: dict, es, best_xi) -> dict[int, float]:
    ids = week["xi_ids"] + week["bench_ids"]
    vec = es.vec("control", week["gw"])
    v, xi, _, cap, _ = best_xi(ids, vec, es.pos)
    chip = str(week.get("chip") or "").lower()
    w = {i: (1.0 if (chip == "bb" or i in xi) else 0.0) for i in ids}
    w[cap] = w.get(cap, 0.0) + (2.0 if chip == "tc" else 1.0)
    return w


def plan_difference(weeks_a: list[dict], weeks_b: list[dict], es, var: dict, best_xi) -> dict:
    """Expected pure-point difference (a - b) and its standard deviation over the weeks both plans cover."""
    gws = sorted({w["gw"] for w in weeks_a} & {w["gw"] for w in weeks_b})
    A, B = {w["gw"]: w for w in weeks_a}, {w["gw"]: w for w in weeks_b}
    d, v = 0.0, 0.0
    for g in gws:
        wa, wb = _weights(A[g], es, best_xi), _weights(B[g], es, best_xi)
        vec = es.vec("control", g)
        for i in set(wa) | set(wb):
            dw = wa.get(i, 0.0) - wb.get(i, 0.0)
            if dw:
                d += dw * float(vec.get(i, 0.0))
                v += dw * dw * float(var.get((i, g), 4.0))
        d -= 4.0 * (A[g].get("hits", 0) - B[g].get("hits", 0))
    return {"delta": d, "sd": math.sqrt(v) * INFLATION, "weeks": gws}


def assess(pick: dict, others: list[dict], es, var: dict, best_xi, label=lambda c: c["label"]) -> dict:
    """Pick against each leading alternative; ``stop`` is true when none of the top alternatives can be separated from the pick."""
    rows = []
    for c in others:
        r = plan_difference(pick["weeks"], c["weeks"], es, var, best_xi)
        z = r["delta"] / r["sd"] if r["sd"] > 0 else 0.0
        p = phi(z)
        rows.append({"alternative": label(c), "chip": c.get("chip"), "transfers": c.get("n_in"), "delta_pure": round(r["delta"], 3), "sd": round(r["sd"], 3), "p_pick_better": round(p, 3), "category": category(p), "weeks": r["weeks"]})
    rows.sort(key=lambda r: -abs(r["delta_pure"]))
    top = rows[:TOP_K]
    stop = bool(top) and all(r["category"] == "indistinguishable" for r in top)
    return {"rows": rows, "stop": stop, "advice": ("The recommendation cannot be separated from its closest alternatives on expected points: further optimisation of these differences has no demonstrated value. Choose among them on risk, flexibility and "
                                                    "availability, and do not read the ranking as a verdict." if stop else "At least one close alternative is separable from the recommendation; see the table for how strongly."),
            "cuts": CUTS, "inflation": INFLATION}
