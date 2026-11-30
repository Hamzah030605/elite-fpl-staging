"""Reconstruct a manager's current squad state from PUBLIC FPL endpoints only.

What is exact vs derived (and therefore flagged):

* squad: exact - the picks of the latest locked gameweek, plus any transfers the
  public transfers feed already lists for later gameweeks.
* purchase prices: exact for transferred-in players (``element_in_cost``); for
  original GW1 picks we use ``now_cost - cost_change_start`` (the season start
  price - prices are frozen until the GW1 deadline).
* selling prices: derived with the official rule (``transfers_sell_on_fee`` = 50%
  of profit, rounded down to 0.1m).
* bank: exact (``last_deadline_bank``) and cross-checked against a replay of the
  transfer history.
* free transfers: derived by replaying the official FT accrual rules. Only the
  authenticated ``/my-team/`` endpoint returns the authoritative number - it is
  not called by design, so the user can override it with ``--free-transfers``.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from elitefpl.data.fpl_client import FPLClient

CHIP_LABELS = {"wildcard": "Wildcard", "freehit": "Free Hit", "bboost": "Bench Boost", "3xc": "Triple Captain"}


@dataclass
class Pick:
    element: int
    element_type: int
    purchase_price: int  # tenths of a million
    selling_price: int
    now_cost: int
    position: int  # 1..15 squad slot in latest locked GW
    multiplier: int
    is_captain: bool
    is_vice_captain: bool


@dataclass
class ChipStatus:
    name: str
    label: str
    chip_id: int
    start_event: int
    stop_event: int
    used_event: int | None
    available_now: bool


@dataclass
class SquadState:
    entry_id: int
    team_name: str
    manager_name: str
    next_event: int
    based_on_event: int
    picks: list[Pick]
    bank: int  # tenths
    bank_replayed: int
    squad_value_sell: int
    free_transfers: int
    free_transfers_derived: bool
    overall_points: int
    overall_rank: int | None
    event_points: int
    event_rank: int | None
    chips: list[ChipStatus]
    history: list[dict]
    pending_transfers: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def element_ids(self) -> list[int]:
        return [p.element for p in self.picks]

    def to_dict(self) -> dict:
        return asdict(self)


def selling_price(purchase: int, now: int, sell_on_fee: float = 0.5) -> int:
    """Official FPL rule: you keep ``sell_on_fee`` of any profit, rounded down to 0.1m."""
    if now > purchase:
        return purchase + int((now - purchase) * sell_on_fee)
    return now


def replay_free_transfers(transfers: list[dict], first_event: int, next_event: int,
                          wc_events: set[int], fh_events: set[int], max_ft: int = 5) -> int:
    """Replay FT accrual: +1 per GW (cap ``max_ft``), each transfer consumes one (floor 0),
    and a WC/FH week neither consumes nor accrues (bank is preserved). The last point is empirically supported by public
    manager histories (docs/v2/rule_verification.json); the official pages do not state it."""
    made = {}
    for t in transfers:
        made[t["event"]] = made.get(t["event"], 0) + 1
    ft = 1  # available for first_event + 1
    for gw in range(first_event + 1, next_event):
        if gw in wc_events or gw in fh_events:
            continue  # chip week: FT count is carried unchanged
        ft = max(ft - made.get(gw, 0), 0) + 1
        ft = min(ft, max_ft)
    return ft


def load_squad_state(entry_id: int, client: FPLClient | None = None, bootstrap: dict | None = None,
                     force: bool = False) -> SquadState:
    client = client or FPLClient()
    bootstrap = bootstrap or client.bootstrap(force=force)
    elements = {e["id"]: e for e in bootstrap["elements"]}
    rules = bootstrap["game_config"]["rules"]
    sell_fee = float(rules.get("transfers_sell_on_fee", 0.5))
    max_ft = 1 + int(rules.get("max_extra_free_transfers", 4))
    events = bootstrap["events"]
    next_ev = next((e for e in events if e["is_next"]), None)
    if next_ev is None:
        raise RuntimeError("No upcoming gameweek: the season appears to be over.")
    next_event = int(next_ev["id"])

    entry = client.entry(entry_id, force=force)
    history = client.entry_history(entry_id, force=force)
    transfers = sorted(client.entry_transfers(entry_id, force=force), key=lambda t: t["time"])
    warnings: list[str] = []

    played = [h["event"] for h in history["current"]]
    if not played:
        raise RuntimeError("This entry has not played a gameweek yet - no public squad exists.")
    first_event = min(played)
    based_on = max(e for e in played if e < next_event)

    chips_used = history.get("chips", [])
    fh_events = {c["event"] for c in chips_used if c["name"] == "freehit"}
    wc_events = {c["event"] for c in chips_used if c["name"] == "wildcard"}

    # --- purchase prices by replaying the transfer feed from the first squad
    first_picks = client.entry_picks(entry_id, first_event)["picks"]
    start_price = {eid: e["now_cost"] - e["cost_change_start"] for eid, e in elements.items()}
    purchase: dict[int, int] = {p["element"]: start_price[p["element"]] for p in first_picks}
    bank_replay = int(bootstrap["game_config"]["rules"]["squad_total_spend"]) - sum(purchase.values())
    pending = []
    for t in transfers:
        if t["event"] in fh_events:
            continue  # free-hit squads revert
        bank_replay += t["element_out_cost"] - t["element_in_cost"]
        purchase.pop(t["element_out"], None)
        purchase[t["element_in"]] = t["element_in_cost"]
        if t["event"] >= next_event:
            pending.append(t)

    latest = client.entry_picks(entry_id, based_on)
    squad_ids = [p["element"] for p in latest["picks"]]
    # Free-hit week picks are temporary: the real squad is the one before it.
    if based_on in fh_events:
        prev = max(e for e in played if e < based_on)
        latest = client.entry_picks(entry_id, prev)
        squad_ids = [p["element"] for p in latest["picks"]]
        warnings.append(f"GW{based_on} was a Free Hit; squad reverted to GW{prev} picks.")
    for t in pending:
        squad_ids = [t["element_in"] if x == t["element_out"] else x for x in squad_ids]

    if set(squad_ids) != set(purchase):
        warnings.append("Transfer replay does not match current picks; purchase prices fall back to start prices "
                        f"for {sorted(set(squad_ids) - set(purchase))}.")

    pick_meta = {p["element"]: p for p in latest["picks"]}
    picks = []
    for slot, eid in enumerate(squad_ids, start=1):
        e = elements[eid]
        pp = purchase.get(eid, start_price[eid])
        meta = pick_meta.get(eid, {})
        picks.append(Pick(
            element=eid, element_type=int(e["element_type"]), purchase_price=int(pp),
            selling_price=selling_price(int(pp), int(e["now_cost"]), sell_fee), now_cost=int(e["now_cost"]),
            position=int(meta.get("position", slot)), multiplier=int(meta.get("multiplier", 0)),
            is_captain=bool(meta.get("is_captain", False)), is_vice_captain=bool(meta.get("is_vice_captain", False)),
        ))

    bank = int(entry.get("last_deadline_bank", history["current"][-1]["bank"]))
    if pending:
        bank = bank_replay  # pending transfers have already moved money
    if bank_replay != bank:
        warnings.append(f"Bank replay mismatch: official {bank / 10:.1f}m vs replayed {bank_replay / 10:.1f}m.")

    ft = replay_free_transfers([t for t in transfers if t["event"] < next_event], first_event, next_event,
                               wc_events, fh_events, max_ft)
    ft_pending_used = len(pending)
    ft = max(ft - ft_pending_used, 0)

    chip_status = []
    used_by_window: dict[tuple[str, int], int] = {}
    for c in chips_used:
        used_by_window[(c["name"], c["event"])] = c["event"]
    for c in bootstrap["chips"]:
        used = next((ev for (name, ev) in used_by_window if name == c["name"] and c["start_event"] <= ev <= c["stop_event"]), None)
        chip_status.append(ChipStatus(
            name=c["name"], label=CHIP_LABELS.get(c["name"], c["name"]), chip_id=int(c["id"]),
            start_event=int(c["start_event"]), stop_event=int(c["stop_event"]), used_event=used,
            available_now=used is None and c["start_event"] <= next_event <= c["stop_event"],
        ))

    last = history["current"][-1]
    return SquadState(
        entry_id=entry_id, team_name=entry["name"],
        manager_name=f"{entry.get('player_first_name', '')} {entry.get('player_last_name', '')}".strip(),
        next_event=next_event, based_on_event=based_on, picks=picks, bank=bank, bank_replayed=bank_replay,
        squad_value_sell=sum(p.selling_price for p in picks) + bank, free_transfers=ft, free_transfers_derived=True,
        overall_points=int(entry.get("summary_overall_points") or last["total_points"]),
        overall_rank=entry.get("summary_overall_rank"), event_points=int(entry.get("summary_event_points") or 0),
        event_rank=entry.get("summary_event_rank"), chips=chip_status, history=history["current"],
        pending_transfers=pending, warnings=warnings,
    )
