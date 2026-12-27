"""Suspension-response transfer tree. Players one booking short of a ban are booked in the coming gameweek with probability p (independent matches); a booking there bans them the week after. For every
subset of at-risk players that could be banned, the best response with the free transfers (and, if worth more than its cost, one hit) is searched exhaustively over the best replacements, and the tree
is summarised as expected value with and without the response. ``chip='bb'`` values the week with all fifteen counting (a banned player scores nothing); otherwise the best XI plus captain.
"""
from __future__ import annotations

import itertools


def _week_value(ids: list[int], vec, pos: dict, banned: set[int], chip: str | None) -> float:
    vals = {i: (0.0 if i in banned else float(vec.get(i, 0.0))) for i in ids}
    if chip == "bb":
        return sum(vals.values()) + max(vals.values())
    by = {k: sorted((vals[i] for i in ids if pos[i] == k), reverse=True) for k in (1, 2, 3, 4)}
    best = 0.0
    for d, m, f in ((d, m, f) for d in (3, 4, 5) for m in (2, 3, 4, 5) for f in (1, 2, 3) if d + m + f == 10):
        if len(by[2]) < d or len(by[3]) < m or len(by[4]) < f:
            continue
        best = max(best, by[1][0] + sum(by[2][:d]) + sum(by[3][:m]) + sum(by[4][:f]))
    return best + max(vals.values())


def best_response(ids: list[int], banned: set[int], vec, pos: dict, team: dict, price: dict, sell: dict, bank: int, free: int, pool: list[int], chip: str | None = None, hit_cost: float = 4.0, top_n: int = 10) -> dict:
    """Best set of at most ``free`` (or free + 1, paying the hit) replacements for banned players; money in tenths of a million. Exhaustive over the ``top_n`` best-scoring affordable replacements per position."""
    base = _week_value(ids, vec, pos, banned, chip)
    best = {"value": base, "moves": [], "hits": 0, "net": base}
    out_candidates = sorted(banned, key=lambda i: -float(vec.get(i, 0.0)))
    cand = {k: sorted((p for p in pool if pos[p] == k and p not in ids), key=lambda p: -float(vec.get(p, 0.0)))[: top_n * 2] for k in (1, 2, 3, 4)}
    for n_moves in range(1, min(len(out_candidates), free + 1) + 1):
        hits = max(0, n_moves - free)
        for outs in itertools.combinations(out_candidates, n_moves):
            options = [[p for p in cand[pos[o]] if p not in ids][:top_n] for o in outs]
            for ins in itertools.product(*options):
                if len(set(ins)) < len(ins):
                    continue
                new = [i for i in ids if i not in outs] + list(ins)
                if bank + sum(sell[o] for o in outs) < sum(price[i] for i in ins):
                    continue
                teams = {}
                for i in new:
                    teams[team[i]] = teams.get(team[i], 0) + 1
                if max(teams.values()) > 3:
                    continue
                v = _week_value(new, vec, pos, banned - set(outs), chip)
                net = v - hit_cost * hits
                if net > best["net"] + 1e-9:
                    best = {"value": v, "moves": [(int(o), int(i)) for o, i in zip(outs, ins)], "hits": hits, "net": net}
    best["no_response"] = base
    best["gain"] = best["net"] - base
    return best


def tree(ids: list[int], at_risk: list[dict], vec, pos: dict, team: dict, price: dict, sell: dict, bank: int, free: int, pool: list[int], chip: str | None, names: dict | None = None) -> dict:
    """Every subset of ``at_risk`` (dicts with id, p_booked_within[0]) with its probability, best response and values; plus probability-weighted summaries."""
    names = names or {}
    rows, e_resp, e_none = [], 0.0, 0.0
    for mask in itertools.product((0, 1), repeat=len(at_risk)):
        p = 1.0
        banned = set()
        for m, r in zip(mask, at_risk):
            q = float(r["p_booked_within"][0])
            p *= q if m else 1 - q
            if m:
                banned.add(r["id"])
        resp = best_response(ids, banned, vec, pos, team, price, sell, bank, free, pool, chip)
        e_resp += p * resp["net"]
        e_none += p * resp["no_response"]
        rows.append({"banned": sorted(banned), "banned_names": [names.get(i, str(i)) for i in sorted(banned)], "probability": p, "moves": resp["moves"], "hits": resp["hits"], "value_with_response": resp["net"], "value_no_response": resp["no_response"], "gain": resp["gain"]})
    n_banned = {}
    for r in rows:
        n_banned.setdefault(len(r["banned"]), 0.0)
        n_banned[len(r["banned"])] += r["probability"]
    rows.sort(key=lambda r: -r["probability"])
    return {"scenarios": rows, "expected_with_response": e_resp, "expected_no_response": e_none, "expected_loss_after_response": next((r["value_with_response"] for r in rows if not r["banned"]), 0.0) - e_resp,
            "p_by_number_banned": {str(k): round(v, 4) for k, v in sorted(n_banned.items())}, "p_no_ban": n_banned.get(0, 1.0)}
