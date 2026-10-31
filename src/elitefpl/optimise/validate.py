"""Independent FPL legality checks for any recommended plan.

Written separately from the MILP so that a modelling bug in the optimiser is
caught rather than trusted. Every recommendation passes through ``check_plan``.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from elitefpl.data.myteam import SquadState


@dataclass
class Validation:
    ok: bool
    errors: list[str] = field(default_factory=list)


def check_squad(squad: list[int], elements: dict[int, dict], rules: dict, element_types: list[dict]) -> list[str]:
    errs = []
    if len(squad) != rules["squad_squadsize"]:
        errs.append(f"squad has {len(squad)} players, expected {rules['squad_squadsize']}")
    if len(set(squad)) != len(squad):
        errs.append("duplicate player in squad")
    pos = Counter(elements[p]["element_type"] for p in squad)
    for t in element_types:
        if pos.get(t["id"], 0) != t["squad_select"]:
            errs.append(f"{t['singular_name_short']}: {pos.get(t['id'], 0)} selected, need {t['squad_select']}")
    clubs = Counter(elements[p]["team"] for p in squad)
    over = {c: n for c, n in clubs.items() if n > rules["squad_team_limit"]}
    if over:
        errs.append(f"more than {rules['squad_team_limit']} players from club(s) {over}")
    for p in squad:
        if not elements[p].get("can_select", True):
            errs.append(f"player {elements[p]['web_name']} cannot be selected")
    return errs


def check_lineup(lineup: list[int], bench: list[int], squad: list[int], captain: int, vice: int,
                 elements: dict[int, dict], element_types: list[dict], bench_boost: bool = False) -> list[str]:
    errs = []
    if len(lineup) != 11 and not bench_boost:
        errs.append(f"lineup has {len(lineup)} players")
    if set(lineup) - set(squad) or set(bench) - set(squad):
        errs.append("lineup/bench contains players outside the squad")
    if not bench_boost and set(lineup) & set(bench):
        errs.append("player both in lineup and on bench")
    if not bench_boost:
        pos = Counter(elements[p]["element_type"] for p in lineup)
        for t in element_types:
            n = pos.get(t["id"], 0)
            if not t["squad_min_play"] <= n <= t["squad_max_play"]:
                errs.append(f"formation: {n} {t['singular_name_short']} (allowed {t['squad_min_play']}-{t['squad_max_play']})")
        if bench and elements[bench[0]]["element_type"] != 1:
            errs.append("first bench slot must be the substitute goalkeeper")
    if captain not in lineup:
        errs.append("captain not in starting lineup")
    if vice not in lineup:
        errs.append("vice-captain not in starting lineup")
    if captain == vice:
        errs.append("captain and vice-captain are the same player")
    return errs


def check_transfers(prev_squad: list[int], new_squad: list[int], t_in: list[int], t_out: list[int],
                    bank_before: int, sell_price: dict[int, int], elements: dict[int, dict]) -> tuple[list[str], int]:
    """Returns (errors, bank_after) in tenths of a million."""
    errs = []
    if len(t_in) != len(t_out):
        errs.append("number of players in and out differ")
    if set(t_out) - set(prev_squad):
        errs.append("selling a player not in the squad")
    if set(t_in) & set(prev_squad):
        errs.append("buying a player already owned")
    expected = (set(prev_squad) - set(t_out)) | set(t_in)
    if expected != set(new_squad):
        errs.append("squad after transfers does not match transfers made")
    bank = bank_before + sum(sell_price.get(p, elements[p]["now_cost"]) for p in t_out) - sum(
        elements[p]["now_cost"] for p in t_in)
    if bank < 0:
        errs.append(f"budget exceeded: bank after transfers {bank / 10:.1f}m")
    return errs, bank


def check_plan(plan, state: SquadState, bootstrap: dict) -> Validation:
    elements = {e["id"]: e for e in bootstrap["elements"]}
    rules = bootstrap["game_config"]["rules"]
    types = bootstrap["element_types"]
    sell = {p.element: p.selling_price for p in state.picks}
    errs: list[str] = []
    squad = list(state.element_ids)
    bank = state.bank
    for gp in plan.plans:
        new_squad = gp.lineup + gp.bench
        if gp.chip == "FH":
            errs += [f"GW{gp.gw} FH: {e}" for e in check_squad(new_squad, elements, rules, types)]
            errs += [f"GW{gp.gw} FH: {e}" for e in check_lineup(gp.lineup, gp.bench, new_squad, gp.captain,
                                                                 gp.vice_captain, elements, types)]
            continue  # FH squad reverts; real squad and bank unchanged
        t_errs, bank = check_transfers(squad, new_squad, gp.transfers_in, gp.transfers_out, bank, sell, elements)
        errs += [f"GW{gp.gw}: {e}" for e in t_errs]
        errs += [f"GW{gp.gw}: {e}" for e in check_squad(new_squad, elements, rules, types)]
        errs += [f"GW{gp.gw}: {e}" for e in check_lineup(gp.lineup, gp.bench, new_squad, gp.captain, gp.vice_captain,
                                                         elements, types, bench_boost=gp.chip == "BB")]
        for p in gp.transfers_in:  # bought now: future sale price = purchase price at today's cost
            sell[p] = elements[p]["now_cost"]
        squad = new_squad
    return Validation(ok=not errs, errors=errs)
