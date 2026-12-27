#!/usr/bin/env python3
"""Stage 10 acceptance runs over archived gameweeks: cold, warm and partially invalidated timings, every chip scenario, and an independent rule check of every solved plan.

Each source is a frozen cache (the GW15 freezes, or gameweeks rebuilt by reconstruct_gw.py). Per source: cold (empty solve cache) -> warm (same data) -> partial (a price change) -> variants
(one chip only, no chips, a manufactured blank/double week). Scratch ledger and engine home only.

    PYTHONPATH=src .venv/bin/python scripts/v10/validate_scenarios.py --home <scratch> --replays <dir holding GW3 GW6 ...> [--only GW14 dec12] [--phases cold warm partial variants]
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

H = Path.home()
CHIPS = ("wildcard", "freehit", "3xc", "bboost")
SHORT = {"wildcard": "wc", "freehit": "fh", "3xc": "tc", "bboost": "bb"}
FIXED = {"dec12": (H / "elite-fpl-shadow-work/GW15_20261212T112505Z/frozen_cache", "2026-12-12T11:30:00+00:00"),
         "dec11": (H / "elite-fpl-shadow-work/GW15_20261211T171200Z/frozen_cache", "2026-12-11T18:00:00+00:00")}
for _k, (_p, _t) in json.loads(os.environ.get("V10_EXTRA_SOURCES", "{}")).items():  # extra frozen sources: {"name": ["<frozen dir>", "<ISO time of the freeze>"]} (the GW15 shadow-work folders were cleaned up)
    FIXED[_k] = (Path(_p), _t)
RUNNER = """
import json, sys
from datetime import datetime
from pathlib import Path
from elitefpl.engine import plan as P, run as R
a = json.loads(sys.argv[1])
try:
    rec = R.execute(P.Settings(workers=a["workers"], budget_s=a["budget"]), replay=Path(a["replay"]), now=datetime.fromisoformat(a["now"]), overrides_boot=a.get("overrides"))
    out = {"state": "done", "run_dir": rec["run_dir"]}
except Exception as err:
    out = {"state": "failed", "message": f"{type(err).__name__}: {err}"}
print("BENCH " + json.dumps(out))
"""


def battery() -> tuple[int, bool]:
    from elitefpl.decision.common import power_state

    pct, ac = power_state()
    return (100 if pct is None else pct), ac


def wait_for_power(start_at: int = 30, floor: int = 15) -> None:
    """Never start a heavy run unplugged or nearly empty: wait for mains, and once below ``floor`` wait until ``start_at``."""
    pct, ac = battery()
    if ac and pct >= floor:
        return
    print(f"waiting for power (battery {pct}%, mains {ac}) until {start_at}% on mains", flush=True)
    while not (ac and pct >= start_at):
        time.sleep(60)
        pct, ac = battery()


def data(frozen: Path, name: str):
    return json.loads((frozen / f"{name}.json").read_text())["data"]


# ------------------------------------------------------------------------------------------------ independent rule check
def squad_state(frozen: Path):
    """Bank and selling prices derived from the frozen account data (offline)."""
    from elitefpl import config
    from elitefpl.data.fpl_client import FPLClient
    from elitefpl.data.myteam import load_squad_state

    client = FPLClient(cache_dir=frozen, offline=True)
    return load_squad_state(config.MANAGER_ID, client, bootstrap=client.bootstrap(), force=False)



def check_plans(run_dir: Path, allowed_chips: set[str] | None) -> dict:
    """Re-check every solved plan of a run against the FPL rules from the frozen data alone (not the engine's own legality function)."""
    frozen = run_dir / "frozen"
    boot = data(frozen, "bootstrap-static")
    el = {e["id"]: e for e in boot["elements"]}
    freeze = json.loads((frozen / "_freeze.json").read_text())
    squad0 = set(freeze["squad"])
    state = squad_state(frozen)
    price = {i: e["now_cost"] for i, e in el.items()}
    results = [r for r in json.loads((run_dir / "solves.json").read_text()) if "weeks" in r]
    bad: Counter = Counter()
    examples: dict[str, str] = {}
    plans_with: Counter = Counter()

    def fail(kind: str, what: str) -> None:
        bad[kind] += 1
        examples.setdefault(kind, what)

    for r in results:
        permanent, prev = set(squad0), None
        bank, sell = state.bank, {p.element: p.selling_price for p in state.picks}  # tenths of a million, carried week by week
        used: Counter = Counter()
        for w in r["weeks"]:
            ids = w["xi_ids"] + w["bench_ids"]
            squad = set(ids)
            chip = SHORT.get((w["chip"] or "").lower(), (w["chip"] or "").lower() or None)
            where = f"{r['id']} GW{w['gw']}"
            if len(ids) != 15 or len(squad) != 15:
                fail("squad_size", where)
            if sorted(Counter(el[i]["element_type"] for i in squad).items()) != [(1, 2), (2, 5), (3, 5), (4, 3)]:
                fail("squad_shape", where)
            if max(Counter(el[i]["team"] for i in squad).values()) > 3:
                fail("club_limit", where)
            xi = Counter(el[i]["element_type"] for i in w["xi_ids"])
            if chip != "bb" and not (len(w["xi_ids"]) == 11 and xi[1] == 1 and 3 <= xi[2] <= 5 and 2 <= xi[3] <= 5 and 1 <= xi[4] <= 3):
                fail("formation", where)
            if w["captain"] not in w["xi_ids"] or w["vice"] not in w["xi_ids"] or w["captain"] == w["vice"]:
                fail("captaincy", where)
            if w["itb_after"] < -1e-6:
                fail("budget", where)
            if chip == "fh":  # a temporary squad: nothing permanent changes, and it must be affordable from the permanent squad's selling value plus bank
                if w["in"] or w["out"]:
                    fail("free_hit_permanent_transfer", where)
                if sum(sell[i] if i in permanent else price[i] for i in squad) > bank + sum(sell[i] for i in permanent):
                    fail("free_hit_budget", where)
            else:
                if squad != (permanent - set(w["out"])) | set(w["in"]):
                    fail("transfer_bookkeeping" if prev is None or prev[0] != "fh" else "free_hit_reversion", where)
                bank += sum(sell.get(i, price[i]) for i in w["out"]) - sum(price[i] for i in w["in"])
                for i in w["in"]:
                    sell[i] = price[i]  # no price changes inside the forecast
                if bank < 0:
                    fail("budget_arithmetic", f"{where}: bank {bank / 10:.1f}")
                elif abs(bank / 10 - w["itb_after"]) > 0.05:
                    fail("bank_mismatch", f"{where}: computed {bank / 10:.1f}, solver {w['itb_after']:.1f}")
            if chip:
                used[chip] += 1
                plans_with[chip] += 1
                if chip in ("wc", "fh", "tc", "bb") and allowed_chips is not None and chip not in allowed_chips:
                    fail("chip_not_available", f"{where}: {chip}")
            if prev is not None:
                pchip, pft, pn = prev
                expect = pft if pchip in ("wc", "fh") else min(5, max(1, pft - pn + 1))  # saved transfers are kept through a Wildcard or Free Hit; a hit buys nothing later
                if w["free_transfers"] != expect:
                    fail("free_transfer_rule", f"{where}: {w['free_transfers']} expected {expect} after chip={pchip} ft={pft} n={pn}")
            if chip not in ("wc", "fh") and w["hits"] != max(0, len(w["in"]) - w["free_transfers"]):
                fail("hits", f"{where}: {len(w['in'])} in, {w['free_transfers']} free, {w['hits']} hits")
            prev = (chip, w["free_transfers"], len(w["in"]))
            if chip != "fh":
                permanent = squad
        if any(v > 1 for v in used.values()):
            fail("chip_used_twice", r["id"])
    return {"plans_checked": len(results), "weeks_with_chip": dict(plans_with), "violations": dict(bad), "examples": examples}


def check_recommendation(run_dir: Path, allowed: set[str] | None) -> dict:
    rec = json.loads((run_dir / "recommendation.json").read_text())
    frozen = run_dir / "frozen"
    boot = data(frozen, "bootstrap-static")
    el = {e["id"]: e for e in boot["elements"]}
    fx = data(frozen, "fixtures")
    playing = {t for f in fx if f.get("event") == rec["event"] for t in (f["team_h"], f["team_a"])}
    problems = []
    for name, t in (("mechanical", rec["team"]), ("challenger", rec["challenger"]["team"])):
        xi, bench = [p["id"] for p in t["xi"]], [p["id"] for p in t["bench"]]
        shape = Counter(el[i]["element_type"] for i in xi)
        if not (len(xi) == 11 and len(bench) == 4 and len(set(xi + bench)) == 15 and shape[1] == 1 and shape[2] >= 3 and shape[3] >= 2 and shape[4] >= 1 and t["captain"] in xi and t["vice"] in xi):
            problems.append(f"{name}: illegal team sheet")
    chip = rec["action"]["chip"]
    if allowed is not None and chip is not None and chip not in allowed:
        problems.append(f"recommends unavailable chip {chip}")
    if not rec["legality"]["ok"]:
        problems.append(f"legality: {rec['legality']['problems']}")
    s = rec["solver"]
    return {"status": rec["status"], "chip": chip, "family": rec["action"]["family"], "transfers": len(rec["action"]["transfers"]), "hits": rec["action"]["hits"],
            "captain": next(p["name"] for p in rec["team"]["xi"] if p["id"] == rec["team"]["captain"]), "bank_after": rec["bank_after"], "free_transfers": rec["free_transfers_now"],
            "chips_available": rec["chips_available"], "families": {a: f["LB"] for a, f in rec["families"]["control"].items()}, "xi_without_fixture": sum(el[p["id"]]["team"] not in playing for p in rec["team"]["xi"]),
            "options": [o["key"] for o in rec["options"]], "problems": problems, "timings": rec["timings"], "solver": s, "warnings": rec["warnings"], "confidence": rec["confidence"], "close_call": rec["close_call"]}


# ------------------------------------------------------------------------------------------------ scenarios
def availability(natural: set[str], only: str | None) -> dict:
    return {"state": {"chips": {c: (SHORT[c] == only and SHORT[c] in natural) for c in CHIPS}}}


def price_change(frozen: Path, squad: set[int]) -> dict:
    """One squad player (the most expensive midfielder) rises by £0.1m: everything that depends on him must be solved again, the rest reused."""
    boot = data(frozen, "bootstrap-static")
    p = max((e for e in boot["elements"] if e["id"] in squad and e["element_type"] == 3), key=lambda e: e["now_cost"])
    return {"elements": {str(p["id"]): {"now_cost": p["now_cost"] + 1}}}


def fringe_price_change(frozen: Path, squad: set[int]) -> dict:
    """A price change of a player nobody would buy (no minutes this season): the reduced screening pool is unaffected, the full-pool solves are."""
    boot = data(frozen, "bootstrap-static")
    p = next(e for e in sorted(boot["elements"], key=lambda e: (e["now_cost"], e["id"])) if e["id"] not in squad and e["minutes"] == 0 and e["status"] == "a")
    return {"elements": {str(p["id"]): {"now_cost": p["now_cost"] + 1}}}


def late_injury(frozen: Path, squad: set[int]) -> dict:
    """A late injury to the squad's most expensive player (a certain starter and captain candidate): official flag 'out', no chance of playing. The run must replace him and say why."""
    boot = data(frozen, "bootstrap-static")
    p = max((e for e in boot["elements"] if e["id"] in squad), key=lambda e: e["now_cost"])
    return {"elements": {str(p["id"]): {"status": "i", "chance_of_playing_next_round": 0, "chance_of_playing_this_round": 0, "news": "Late injury (scenario)"}}}


def blank_double(frozen: Path, event: int, n: int = 4) -> dict:
    """Move ``n`` of this gameweek's fixtures to the next one: eight clubs blank now and play twice next week."""
    fx = sorted((f for f in data(frozen, "fixtures") if f.get("event") == event), key=lambda f: f["id"])[:n]
    return {"fixtures": {str(f["id"]): {"event": event + 1} for f in fx}}


def run(a, name: str, source: str, frozen: Path, now: str, home: Path, overrides: dict | None, allowed: set[str] | None, phase: str, results: list, out: Path) -> dict:
    done = next((r for r in results if (r["source"], r["scenario"], r["phase"]) == (source, name, phase) and r["state"] == "done"), None)
    if done:
        return done  # resumed series: already measured
    env = {**os.environ, "ELITEFPL_LEDGER_DIR": str(home / "ledger"), "ELITEFPL_ENGINE_HOME": str(home / "engine"), "PYTHONWARNINGS": "ignore"}
    arg = {"workers": a.workers, "budget": a.budget, "replay": str(frozen), "now": now, "overrides": overrides}
    cache, attempts = home / "engine" / "cache", 0
    while True:
        wait_for_power()
        before = battery()
        t0, mono = time.time(), time.monotonic()
        p = subprocess.run([sys.executable, "-c", RUNNER, json.dumps(arg)], env=env, capture_output=True, text=True, timeout=a.budget + 600)  # noqa: S603
        wall = round(time.time() - t0, 1)
        slept = round(wall - (time.monotonic() - mono), 1)  # the monotonic clock stops while the Mac sleeps
        if slept <= 5:
            break
        attempts += 1
        removed = [f for f in cache.rglob("*.json") if f.stat().st_mtime >= t0]
        for f in removed:  # restore the cache this run started from, so the repeat measures the same thing
            f.unlink()
        print(f"{source:6s} {name:14s} {phase}: the Mac slept {slept:.0f}s during the run; discarding it ({len(removed)} cache entries removed)", flush=True)
        if attempts >= 3:
            break
    line = next((x for x in reversed(p.stdout.splitlines()) if x.startswith("BENCH ")), None)
    res = json.loads(line[6:]) if line else {"state": "crashed", "tail": p.stdout[-500:] + p.stderr[-800:]}
    row = {"source": source, "scenario": name, "phase": phase, "slept_s": max(0.0, slept), "repeats_after_sleep": attempts, "wall_s": wall, "within_budget": wall <= a.budget, "state": res["state"], "message": res.get("message"), "tail": res.get("tail"),
           "battery_before": before[0], "battery_after": battery()[0], "on_mains": battery()[1]}
    if res["state"] == "done":
        d = Path(res["run_dir"])
        row.update(run_dir=str(d), recommendation=check_recommendation(d, allowed), rules=check_plans(d, allowed))
    results.append(row)
    out.write_text(json.dumps(results, indent=1))
    rec, rules = row.get("recommendation") or {}, row.get("rules") or {}
    print(f"{source:6s} {name:14s} {wall:6.1f}s {row['state']:7s} chip={rec.get('chip')} n={rec.get('transfers')} hits={rec.get('hits')} cap={rec.get('captain')} solves={rec.get('solver', {}).get('solves')} "
          f"cached={rec.get('solver', {}).get('cache_hits')} plans={rules.get('plans_checked')} violations={rules.get('violations')} problems={rec.get('problems')} {row.get('message') or ''}", flush=True)
    return row


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", type=Path, required=True)
    ap.add_argument("--replays", type=Path, required=True)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--phases", nargs="*", default=["cold", "warm", "partial", "variants"])
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--budget", type=float, default=600.0)
    ap.add_argument("--recheck", action="store_true", help="re-apply the rule and recommendation checks to the finished runs (no solving)")
    a = ap.parse_args()
    a.home.mkdir(parents=True, exist_ok=True)
    out = a.home / "scenarios.json"
    results = json.loads(out.read_text()) if out.exists() else []
    if a.recheck:
        for row in results:
            if row.get("run_dir"):
                allowed = set() if row["scenario"] == "no_chips" else {row["scenario"][5:]} if row["scenario"].startswith("only_") else {"fh"} if row["scenario"] == "blank_double" else None
                row.update(recommendation=check_recommendation(Path(row["run_dir"]), allowed), rules=check_plans(Path(row["run_dir"]), allowed))
                print(f"{row['source']:6s} {row['scenario']:14s} {row['phase']:8s} plans={row['rules']['plans_checked']} violations={row['rules']['violations']} problems={row['recommendation']['problems']}")
        out.write_text(json.dumps(results, indent=1))
        return 0
    sources = dict(FIXED)
    for d in sorted(a.replays.glob("GW*"), key=lambda p: int(p.name[2:])):
        info = json.loads((d / "_reconstruction.json").read_text())
        sources[d.name] = (d, (datetime.fromisoformat(info["deadline"]) - timedelta(hours=2)).isoformat())
    for source, (frozen, now) in sources.items():
        if a.only and source not in a.only:
            continue
        home = a.home / source
        rebuilt = source.startswith("GW")
        if "cold" in a.phases and not any(r["source"] == source and r["phase"] == "cold" and r["state"] == "done" for r in results):
            shutil.rmtree(home, ignore_errors=True)
        cold = run(a, "natural", source, frozen, now, home, None, None, "cold", results, out) if "cold" in a.phases else next(r for r in results if r["source"] == source and r["phase"] == "cold")
        if cold["state"] != "done":
            continue
        natural = set(cold["recommendation"]["chips_available"])
        event = json.loads((Path(cold["run_dir"]) / "recommendation.json").read_text())["event"]
        if "warm" in a.phases:
            run(a, "natural", source, frozen, now, home, None, None, "warm", results, out)
        if "partial" in a.phases:
            squad = {p["id"] for p in json.loads((Path(cold["run_dir"]) / "recommendation.json").read_text())["squad_now"]}
            run(a, "price_squad", source, frozen, now, home, price_change(frozen, squad), None, "partial", results, out)
            run(a, "price_fringe", source, frozen, now, home, fringe_price_change(frozen, squad), None, "partial", results, out)
            run(a, "late_injury", source, frozen, now, home, late_injury(frozen, squad), None, "partial", results, out)
        if "variants" in a.phases and rebuilt:
            for only in [c for c in ("fh", "wc", "tc", "bb") if c in natural] + [None]:
                run(a, f"only_{only}" if only else "no_chips", source, frozen, now, home, availability(natural, only), {only} if only else set(), "variant", results, out)
            if "fh" in natural:
                run(a, "blank_double", source, frozen, now, home, {**blank_double(frozen, event), **availability(natural, "fh")}, {"fh"}, "variant", results, out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
