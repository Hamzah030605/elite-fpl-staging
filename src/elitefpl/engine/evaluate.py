"""Evaluation of candidate plans: pure points versus utility terms, horizons, every engine, substitution-aware value, team sheet, legality, player comparisons."""
from __future__ import annotations

import collections
import json
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from elitefpl.decision.evalx import EngineSet, best_xi, horizon_table, plan_values, week_value

ENGINES = ["control", "struct", "ridge", "a1", "d4", "d5", "d6", "avg", "cons3"]
SCORE_ENGINES = ["control", "d4", "avg", "cons3"]
FT_VALUE, ITB_VALUE = 1.5, 0.08  # the solver's own terminal heuristics: reported, never added to forecast-backed numbers
POS = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}


def load_engines(forecast_dir: Path) -> EngineSet:
    from elitefpl.decision import engines as E

    return EngineSet(*E.load(forecast_dir))


def split_xi(week: dict, es: EngineSet) -> tuple[list[int], list[int]]:
    """Starting XI and bench of a solved week. In a Bench Boost week the solver lists all fifteen as starters: they are split into the best legal XI and the rest."""
    if week["bench_ids"]:
        return list(week["xi_ids"]), list(week["bench_ids"])
    v = es.vec("control", week["gw"])
    xi = best_xi(week["xi_ids"], v, es.pos)[1]
    return list(xi), sorted((i for i in week["xi_ids"] if i not in xi), key=lambda i: (es.pos[i] != 1, -float(v.get(i, 0))))


def pure_points(weeks: list[dict]) -> float:
    return float(sum(w["xp_lineup"] - 4 * w["hits"] for w in weeks))


def split_utility(r: dict) -> dict:
    pure = pure_points(r["weeks"])
    return {"objective": float(r["objective"]), "pure_net_points": pure, "heuristic_utility": float(r["objective"]) - pure}


def horizons(weeks: list[dict], es: EngineSet, eng: str, first: int, window_end: int) -> dict:
    last = max(es.weeks)
    hz = {f"GW{first}": first, f"GW{first}-{min(first + 1, last)}": min(first + 1, last), f"GW{first}-{min(first + 2, last)}": min(first + 2, last), f"GW{first}-{window_end}": window_end}
    ext = min(window_end + 5, last)
    if ext > window_end:
        hz[f"GW{first}-{ext} (squad held)"] = ext
    t = horizon_table(weeks, es, eng, first, hz, ext)
    return {k: round(v["net"], 3) for k, v in t.items()}


def cross_engine(weeks: list[dict], es: EngineSet) -> dict:
    return {e: round(plan_values(weeks, es, e)["net"], 3) for e in ENGINES}


UNITS = {"structural": "struct", "ridge": "ridge", "D4/D5/D6 (one design)": "d4", "A1": "a1"}  # independent information units; control, avg and cons3 are blends of these and are not counted


def unit_diffs(pick_weeks: list[dict], alt_weeks: list[dict], es: EngineSet) -> dict:
    """Pure net points of the pick minus the alternative under each independent unit, over the weeks that unit forecasts natively (never a copy of control's value)."""
    out: dict = {}
    for unit, eng in UNITS.items():
        nat = es.native_weeks(eng)
        a, b = [w for w in pick_weeks if w["gw"] in nat], [w for w in alt_weeks if w["gw"] in nat]
        if a and b and len(a) == len(b):
            out[unit] = {"diff": round(plan_values(a, es, eng)["net"] - plan_values(b, es, eng)["net"], 3), "weeks": [w["gw"] for w in a]}
    return out


def chip_neutral_gain(weeks: list[dict], es: EngineSet, current_ids: list[int]) -> float:
    """Window points the plan's squads add over keeping today's squad, chips switched off: the part of a forecast advantage that rests on newly bought players."""
    return float(sum(week_value(w["xi_ids"] + w["bench_ids"], es.vec("control", w["gw"]), es.pos) - week_value(current_ids, es.vec("control", w["gw"]), es.pos) for w in weeks))


# ------------------------------------------------------------------------------------------------ substitution-aware value and team sheet
_A: dict = {}


def _auto_init(parent: int, forecast_dir: str, n: int) -> None:
    from elitefpl.decision.evalx import AutoSub
    from elitefpl.engine.solver import die_with_parent

    die_with_parent(parent)
    es = load_engines(Path(forecast_dir))
    _A.update(es=es, asub=AutoSub(es, seed=es.weeks[0], n=n))


def _auto_full(args) -> tuple:
    ids, eng, k, scale, shift, chip = args
    a = _A["asub"]
    a.shift = float(shift)
    try:
        r = a.full(ids, eng, k, scale, chip=chip)
    finally:
        a.shift = 0.0
    return (tuple(ids), chip, eng, scale, shift), {x: r[x] for x in ("autosub_xp", "no_autosub_xp", "p_all_xi_play", "exp_xi_not_playing", "xi", "bench", "captain", "vice", "formation")}


class AutoSubPool:
    """Substitution-aware evaluations in parallel processes (each holds the engines once)."""

    def __init__(self, forecast_dir: Path, workers: int, n: int = 3000):
        self.ex = ProcessPoolExecutor(max_workers=max(1, workers), initializer=_auto_init, initargs=(os.getpid(), str(forecast_dir), n))
        self.cache: dict = {}

    def full_many(self, requests: list[tuple], timeout: float) -> dict:
        todo = [r for r in requests if (tuple(r[0]), r[5], r[1], r[3], r[4]) not in self.cache]
        for key, val in self.ex.map(_auto_full, todo, timeout=max(5.0, timeout)):
            self.cache[key] = val
        return self.cache

    def close(self) -> None:
        self.ex.shutdown(wait=False, cancel_futures=True)


def auto_requests(cands: list[dict], k: int) -> list[tuple]:
    out = []
    for c in cands:
        for eng in ("control", "d4"):
            out.append((c["ids"], eng, k, 0.5, 0, c["chip_play"]))
            out.append((c["ids"], eng, k, 1.0, 0, c["chip_play"]))
        out.append((c["ids"], "control", k, 1.0, -10, c["chip_play"]))  # ten fewer expected minutes for everyone: the rotation stress test
    return out


def score_candidate(c: dict, es: EngineSet, auto: dict, k: int) -> dict:
    weeks = c["weeks"]
    m4 = [plan_values(weeks, es, e)["net"] for e in SCORE_ENGINES]
    p1 = [plan_values(weeks[:1], es, e)["net"] for e in ("control", "d4")]
    hits = int(weeks[0]["hits"])
    half = [auto[(tuple(c["ids"]), c["chip_play"], e, 0.5, 0)]["autosub_xp"] - 4 * hits for e in ("control", "d4")]
    term = FT_VALUE * weeks[-1]["free_transfers"] + ITB_VALUE * weeks[-1]["itb_after"]
    a_half, P1 = float(np.mean(half)), float(np.mean(p1))
    c.update(score=float(np.mean(m4)) + term + (a_half - P1), window_mean=float(np.mean(m4)), first_week_autosub=a_half, hits=hits, terminal_terms=term,
             stress_first_week=auto[(tuple(c["ids"]), c["chip_play"], "control", 1.0, -10)]["autosub_xp"])
    return c


def team_sheet(ids: list[int], es: EngineSet, k: int, chip: str | None, auto_n: int = 3000) -> dict:
    """The XI, bench order, captain and vice with the best mean substitution-aware value across control/D4 at both no-play rates."""
    from elitefpl.decision.evalx import AutoSub

    a = AutoSub(es, seed=k, n=auto_n)
    chip = chip if chip in ("tc", "bb") else None
    settings = [("control", 1.0), ("d4", 1.0), ("control", 0.5), ("d4", 0.5)]
    setups = {}
    for eng, sc in settings:
        b, _, _ = a.best_setup(ids, eng, k, sc, chip=chip)
        setups[(tuple(b[1]), tuple(b[2]), b[3], b[4])] = b[5]
    scored = []
    for (xi, bench, cap, vice), form in setups.items():
        vals = [a.evaluate(list(xi), list(bench), cap, vice, *a.prep(ids, e, k, s), chip=chip)[0] for e, s in settings]
        scored.append((float(np.mean(vals)), xi, bench, cap, vice, form))
    scored.sort(key=lambda z: -z[0])
    m, xi, bench, cap, vice, form = scored[0]
    mu = es.vec("control", k)
    mult = 3 if chip == "tc" else 2
    xi_pts = sum(mu.get(i, 0.0) for i in xi) + (mult - 1) * mu.get(cap, 0.0) + (sum(mu.get(i, 0.0) for i in bench) if chip == "bb" else 0.0)
    return {"xi": [int(i) for i in xi], "bench": [int(i) for i in bench], "captain": int(cap), "vice": int(vice), "formation": [int(x) for x in form], "autosub_value": round(m, 3), "expected_points_no_autosub": round(float(xi_pts), 3)}


# ------------------------------------------------------------------------------------------------ legality and players
def legality(squad: list[int], out_ids: list[int], in_ids: list[int], boot: dict, state, chip: str | None, hits: int, free_transfers: int) -> dict:
    el = {e["id"]: e for e in boot["elements"]}
    sell = {p.element: p.selling_price for p in state.picks}
    funds = state.bank + sum(sell.get(i, 0) for i in out_ids)
    cost = sum(el[i]["now_cost"] for i in in_ids)
    problems = []
    if len(set(squad)) != 15:
        problems.append("squad is not 15 distinct players")
    if any(i not in sell for i in out_ids):
        problems.append("selling a player not in the squad")
    if cost > funds:
        problems.append(f"over budget by £{(cost - funds) / 10:.1f}m")
    shape = collections.Counter(el[i]["element_type"] for i in squad)
    if [shape.get(t, 0) for t in (1, 2, 3, 4)] != [2, 5, 5, 3]:
        problems.append(f"squad shape {dict(shape)} is not 2/5/5/3")
    over = {t: n for t, n in collections.Counter(el[i]["team"] for i in squad).items() if n > 3}
    if over:
        problems.append(f"more than three players from a club: {over}")
    bad = [el[i]["web_name"] for i in in_ids if el[i]["status"] in ("u", "n", "s")]
    if bad:
        problems.append(f"incoming players unavailable: {bad}")
    if chip in (None, "tc", "bb") and len(in_ids) > free_transfers + hits:
        problems.append(f"{len(in_ids)} transfers but {free_transfers} free and {hits} hits")
    return {"ok": not problems, "problems": problems, "bank_after": (funds - cost) / 10, "flags": [f"{el[i]['web_name']}: {el[i]['news']}" for i in squad if el[i]["status"] != "a"]}


def player_rows(ids: list[int], es: EngineSet, boot: dict, detail, k: int, window_end: int, frozen: Path, fixtures: list[dict]) -> list[dict]:
    """Per-player facts for comparisons: forecasts, minutes, start probability, recent underlying numbers, fixture difficulty."""
    el = {e["id"]: e for e in boot["elements"]}
    teams = {t["id"]: t["short_name"] for t in boot["teams"]}
    out = []
    for i in ids:
        e = el[i]
        d = detail[(detail.player_id == i) & (detail.event == k)]
        hist = []
        p = frozen / f"element-summary_{i}.json"
        if p.exists():
            j = json.loads(p.read_text())
            hist = (j.get("data") or j).get("history", [])[-6:]
        fx = []
        for g in range(k, window_end + 1):
            for f in fixtures:
                if f.get("event") == g and e["team"] in (f["team_h"], f["team_a"]):
                    home = f["team_h"] == e["team"]
                    fx.append({"gw": g, "opp": teams[f["team_a"] if home else f["team_h"]], "home": home, "difficulty": f["team_h_difficulty" if home else "team_a_difficulty"]})
        ext = min(window_end + 5, max(es.weeks))
        out.append({"id": int(i), "name": e["web_name"], "club": teams[e["team"]], "pos": POS[e["element_type"]], "price": e["now_cost"] / 10, "status": e["status"], "news": e["news"],
                    "xp_ext": round(float(sum(es.vec("control", g).get(i, 0) for g in range(k, ext + 1) if g in es.weeks)), 2), "ext_gw": ext,
                    "xp_gw": round(float(es.vec("control", k).get(i, 0)), 2), "xp_window": round(float(sum(es.vec("control", g).get(i, 0) for g in range(k, window_end + 1))), 2),
                    "xmins": round(float(es.mins("control", k).get(i, 0))), "p_start": round(float(d.p_start_fx.sum()), 2) if len(d) else None,
                    "last6": {"starts": int(sum(h.get("starts", 0) for h in hist)), "games": len(hist), "points": int(sum(h["total_points"] for h in hist)),
                              "xgi": round(float(sum(float(h.get("expected_goal_involvements") or 0) for h in hist)), 2)}, "fixtures": fx})
    return out
