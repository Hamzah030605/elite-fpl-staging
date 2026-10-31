"""FPL rules logic: selling prices, free-transfer accrual, squad-state reconstruction."""

from __future__ import annotations

from elitefpl.data.myteam import load_squad_state, replay_free_transfers, selling_price


def test_selling_price_profit_halved_and_rounded_down():
    assert selling_price(50, 53) == 51  # +0.3m profit -> keep 0.1m (rounded down)
    assert selling_price(50, 54) == 52
    assert selling_price(155, 158) == 156  # Haaland example from the live squad


def test_selling_price_loss_is_full():
    assert selling_price(85, 82) == 82
    assert selling_price(60, 60) == 60


def test_free_transfer_replay_matches_manual_derivation():
    # GW2: 2 transfers (one -4), GW5: 3 transfers. Next GW 9.
    transfers = [{"event": 2}] * 2 + [{"event": 5}] * 3
    assert replay_free_transfers(transfers, first_event=1, next_event=9, wc_events=set(), fh_events=set()) == 4


def test_free_transfers_cap_at_five():
    assert replay_free_transfers([], first_event=1, next_event=12, wc_events=set(), fh_events=set()) == 5


def test_wildcard_week_preserves_bank():
    # GW2: 1 FT, GW3: 2, GW4: 3 -> wildcard in GW4 (10 moves) neither consumes nor accrues -> 3 in GW5, 4 in GW6.
    transfers = [{"event": 4}] * 10
    assert replay_free_transfers(transfers, 1, 5, wc_events={4}, fh_events=set()) == 3
    assert replay_free_transfers(transfers, 1, 6, wc_events={4}, fh_events=set()) == 4


class FakeClient:
    def __init__(self, bootstrap, entry, history, transfers, picks):
        self._b, self._e, self._h, self._t, self._p = bootstrap, entry, history, transfers, picks

    def bootstrap(self, force=False):
        return self._b

    def entry(self, entry_id, force=False):
        return self._e

    def entry_history(self, entry_id, force=False):
        return self._h

    def entry_transfers(self, entry_id, force=False):
        return self._t

    def entry_picks(self, entry_id, event, force=False):
        return {"picks": self._p[event]}


def _squad_15(world):
    el = world.bootstrap["elements"]
    by = {et: [e for e in el if e["element_type"] == et] for et in (1, 2, 3, 4)}
    chosen = by[1][:2] + by[2][:5] + by[3][:5] + by[4][:3]
    return [e["id"] for e in chosen]


def test_squad_state_bank_and_purchase_prices(world):
    squad = _squad_15(world)
    el = {e["id"]: e for e in world.bootstrap["elements"]}
    spend = sum(el[i]["now_cost"] for i in squad)
    picks = [{"element": i, "position": k + 1, "multiplier": 1, "is_captain": k == 0, "is_vice_captain": k == 1}
             for k, i in enumerate(squad)]
    sold, bought = squad[5], next(e["id"] for e in world.bootstrap["elements"]
                                  if e["element_type"] == el[squad[5]]["element_type"] and e["id"] not in squad)
    transfers = [{"event": 3, "element_in": bought, "element_in_cost": el[bought]["now_cost"], "element_out": sold,
                  "element_out_cost": el[sold]["now_cost"], "time": "2026-09-01T00:00:00Z"}]
    later = [bought if i == sold else i for i in squad]
    later_picks = [{**p, "element": later[k]} for k, p in enumerate(picks)]
    bank = 1000 - spend + el[sold]["now_cost"] - el[bought]["now_cost"]
    history = {"current": [{"event": e, "points": 50, "total_points": 50 * e, "bank": bank, "overall_rank": 1000}
                           for e in range(1, 7)], "chips": []}
    entry = {"name": "T", "player_first_name": "A", "player_last_name": "B", "last_deadline_bank": bank,
             "summary_overall_points": 300, "summary_overall_rank": 1000, "summary_event_points": 50}
    client = FakeClient(world.bootstrap, entry, history, transfers, {1: picks, 6: later_picks})
    st = load_squad_state(1, client=client, bootstrap=world.bootstrap)
    assert st.next_event == 7
    assert st.bank == bank == st.bank_replayed
    assert set(st.element_ids) == set(later)
    assert not st.warnings
    # 1 FT GW2, 2 in GW3 (1 used) -> 2 GW4, 3 GW5, 4 GW6, 5 GW7
    assert st.free_transfers == 5
    pp = {p.element: p.purchase_price for p in st.picks}
    assert pp[bought] == el[bought]["now_cost"]
    assert all(p.selling_price <= max(p.now_cost, p.purchase_price) for p in st.picks)
