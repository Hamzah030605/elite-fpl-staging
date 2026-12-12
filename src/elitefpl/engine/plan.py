"""What to solve, and the pre-registered (incumbent) selection rules.

Enumeration. Every legal placement of the available chips in the optimisation window (one chip per week, each at most once) is solved for each first action. Triple Captain and Bench Boost whose
window closes inside the horizon are use-or-lose, so leaving them unused is weakly dominated and not enumerated; Wildcard and Free Hit may stay unused. A chip whose window extends BEYOND the
horizon may always be kept, and using it inside the horizon is charged a reservation value (the median single-chip gain across the horizon weeks), an assumption that is reported.

Selection rules are those of the validated weekly pipeline (decision/stages_b.py), unchanged:
  chip   : under the control engine a chip counts only if its best feasible objective exceeds the upper bound of no chip; chips within TIE of the best are tied and the least restructuring wins.
  squad  : candidates generated on control (or a consensus including it) are eligible; score = mean of control/D4/average/consensus window net + solver terminal terms + first-week substitution-aware
           value at half the archive no-play rate; ties within SQUAD_TIE broken by fewer hits, fewer transfers, broader consensus, more established players kept, score.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field

CHIPS = ("wc", "fh", "tc", "bb")
OPTIONAL = ("wc", "fh")
RESTRUCTURE_ORDER = ("tc", "bb", "fh", "wc")
TIE = 0.30
SQUAD_TIE = 0.5
CONTEND = 0.5  # a screened schedule whose proven bound comes within this many points of its family's best screened value is re-solved on the full pool (0.5 covers pruning loss beyond the gap)
MATERIAL = 1.0  # a lead smaller than this over the window is economically negligible: the recommendation is shown as a close call beside the alternative
MAX_EXHAUSTIVE = 100  # above this many schedules (four chips available) use the validated additive screen
ALLOWANCE = 1.5  # interaction allowance of the H2 study (observed interactions -1.2 to +0.9 points)


@dataclass
class Settings:
    horizon: int = 5
    screen_secs: int = 120
    screen_gap: float = 0.005
    full_secs: int = 120
    full_gap: float = 0.0005
    cand_secs: int = 120
    cand_gap: float = 0.005
    engines: tuple = ("control", "d4")
    contend: float = CONTEND
    budget_s: float = 600.0
    workers: int = 6
    reserve_report_s: float = 25.0
    extra: dict = field(default_factory=dict)


def schedule_id(f: dict) -> str:
    return "-".join(f"{c.upper()}{f[c]}" for c in CHIPS if c in f) or "nochips"


def first_action(f: dict, gws: list[int]) -> str:
    return next((c for c in CHIPS if f.get(c) == gws[0]), "none")


def schedules(windows: dict[str, tuple[int, int]], gws: list[int]) -> tuple[list[dict], dict]:
    """Every legal chip placement in the window; returns (schedules, info about optionality)."""
    opts, info = [], {}
    for c in CHIPS:
        if c not in windows:
            continue
        lo, hi = windows[c]
        weeks = [g for g in gws if lo <= g <= hi]
        if not weeks:
            continue
        beyond = hi > gws[-1]
        optional = c in OPTIONAL or beyond
        info[c] = {"weeks": weeks, "optional": optional, "window_extends_beyond_horizon": beyond, "expires_gw": hi}
        opts.append([(c, w) for w in weeks] + ([(c, None)] if optional else []))
    out = []
    for combo in itertools.product(*opts) if opts else [()]:
        used = [w for _, w in combo if w is not None]
        if len(used) != len(set(used)):
            continue
        out.append({c: w for c, w in combo if w is not None})
    return out, info


def single_chip_schedules(sched_info: dict) -> list[dict]:
    return [{}] + [{c: w} for c, v in sched_info.items() for w in v["weeks"]]


def additive_screen(sched: list[dict], singles: dict[str, float], gws: list[int], per_family: int = 16, cap: int = 30) -> list[dict]:
    """The H2 screen: rank each completion by base + the sum of its single-chip gains; per first action keep everything within ALLOWANCE of the best estimate (at least ``per_family``, at
    most ``cap``). ``singles`` maps schedule id (including "nochips") to its solved objective."""
    base = singles["nochips"]
    gain = {sid: v - base for sid, v in singles.items()}
    fam: dict[str, list] = {}
    for s in sched:
        est = base + sum(gain.get(f"{c.upper()}{w}", 0.0) for c, w in s.items())
        fam.setdefault(first_action(s, gws), []).append((est, s))
    keep = []
    for rows in fam.values():
        rows.sort(key=lambda t: -t[0])
        within = [r for r in rows if r[0] >= rows[0][0] - ALLOWANCE]
        n = min(cap, max(per_family, len(within)))
        keep += [s for _, s in rows[:n]]
    return keep


def chip_jobs(sched: list[dict], engines: tuple, gws: list[int], tier: str, secs: int, gap: float, horizon: int) -> list[dict]:
    jobs = []
    for eng in engines:
        for f in sched:
            jobs.append({"id": f"{eng}|{schedule_id(f)}", "engine": eng, "forced": f, "horizon": horizon, "secs": secs, "gap": gap, "tier": tier, "tags": {"kind": "schedule", "first": first_action(f, gws)}})
    return jobs


def upper(r: dict) -> float:
    d = r.get("dual_bound")
    return float(d) if d is not None and d == d and abs(d) < 1e29 else r["objective"] + (r.get("bound_gap_points") or 0.0)


def merge_best(results: list[dict]) -> dict:
    """Per id: the best plan found by any solve, with the bound proven on the full pool. A plan from the screen is a legal plan of the full problem (its players are a subset), so a full-pool solve
    that was cut short must not replace a better one; a bound proven on the screen's pool, on the other hand, says nothing about the full problem."""
    out: dict = {}
    for r in results:
        if "objective" not in r:
            continue
        rid, full = r["id"], r.get("tier") == "full"
        cur = out.get(rid)
        if cur is None:
            out[rid] = {**r, "LB": r["objective"], "UB": upper(r)}
            continue
        cur_full = cur["tier"] == "full"
        ub = upper(r) if full and not cur_full else cur["UB"] if cur_full and not full else min(cur["UB"], upper(r))
        lb = max(cur["LB"], r["objective"])
        out[rid] = {**(r if r["objective"] > cur["LB"] else cur), "tier": "full" if full or cur_full else cur["tier"], "LB": lb, "UB": max(ub, lb)}
    return out


def contenders(screen: list[dict], contend: float) -> list[str]:
    """Ids (per engine and first action) worth a full-pool solve: everything within ``contend`` of the family's best screened value, or whose bound reaches it."""
    fam: dict = {}
    for r in screen:
        if "objective" in r:
            fam.setdefault((r["engine"], r["tags"]["first"]), []).append(r)
    ids = []
    for rows in fam.values():
        best = max(x["objective"] for x in rows)
        rows.sort(key=lambda x: -x["objective"])
        ids += [x["id"] for x in rows if upper(x) >= best - contend]
    return ids


def reservation_values(results: dict, engine: str, sched_info: dict, gws: list[int]) -> dict[str, float]:
    """Value of KEEPING a chip whose window extends beyond the horizon: median single-chip gain across the horizon weeks (assumption, reported)."""
    base = results.get(f"{engine}|nochips")
    out = {}
    for c, inf in sched_info.items():
        if not inf["window_extends_beyond_horizon"] or base is None:
            continue
        gains = sorted(results[f"{engine}|{c.upper()}{w}"]["LB"] - base["LB"] for w in inf["weeks"] if f"{engine}|{c.upper()}{w}" in results)
        if gains:
            out[c] = float(gains[len(gains) // 2])
    return out


def families(results: dict, engine: str, gws: list[int], reserve: dict[str, float]) -> dict:
    """Best plan and bounds per first action for one engine (reservation values charged)."""
    fam: dict = {}
    for rid, r in results.items():
        if not rid.startswith(engine + "|") or r.get("tags", {}).get("kind") != "schedule":
            continue
        forced = r["forced"]
        pen = sum(reserve.get(c, 0.0) for c in forced)
        a = first_action(forced, gws)
        row = {"id": rid, "forced": forced, "LB": r["LB"] - pen, "UB": r["UB"] - pen, "reservation_charged": pen, "tier": r["tier"]}
        fam.setdefault(a, []).append(row)
    out = {}
    for a, rows in fam.items():
        full = [x for x in rows if x["tier"] == "full"] or rows
        best = max(full, key=lambda x: x["LB"])
        out[a] = {"best": best, "LB": best["LB"], "UB": max(x["UB"] for x in full), "n": len(rows), "n_full": sum(x["tier"] == "full" for x in rows)}
    return out


def chip_pick(fam: dict) -> tuple[str, list[str], dict]:
    """The incumbent rule. Returns (action, tied set, separation margins)."""
    ub_none = fam["none"]["UB"] if "none" in fam else float("-inf")
    sep = [a for a in fam if a != "none" and fam[a]["LB"] > ub_none]
    margins = {a: round(fam[a]["LB"] - ub_none, 4) for a in fam if a != "none"}
    if not sep:
        return "none", [], margins
    best = max(fam[a]["LB"] for a in sep)
    tied = [a for a in sep if fam[a]["LB"] >= best - TIE]
    return min(tied, key=RESTRUCTURE_ORDER.index), sorted(tied), margins


def select_squad(cands: list[dict], rebuild: bool) -> tuple[dict, list[dict]]:
    """The incumbent squad rule over scored candidates (each: score, hits, n_in, gens, retained, eligible)."""
    pool = [c for c in cands if c["eligible"]]
    if not pool:
        raise ValueError("no eligible candidate squad")
    best = max(c["score"] for c in pool)
    tied = [c for c in pool if c["score"] >= best - SQUAD_TIE]
    tied.sort(key=lambda c: (c["hits"], 0 if rebuild else c["n_in"], -len(c["gens"]), -c["retained"], -c["score"]))
    return tied[0], tied
