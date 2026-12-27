"""The manual investigations of GW14 and GW15, computed from the run's own solves and forecasts. No solving, no network, nothing here decides anything.

``COVERAGE`` lists every investigation that was done by hand and says whether this engine now does it (``auto``), does part of it (``partial``) or cannot (``unsupported``).
"""
from __future__ import annotations

import numpy as np

from elitefpl.decision.evalx import plan_values, week_value
from elitefpl.engine import evaluate as EV
from elitefpl.engine.plan import TIE

SIMS = 5000
CHIP_NAME = {None: "no chip", "tc": "Triple Captain", "bb": "Bench Boost", "wc": "Wildcard", "fh": "Free Hit"}
# (key, title, candidate label). Every one present is shown side by side with the recommendation.
OPTIONS = [("roll", "Roll, no chip", "control|moves0:none"), ("one", "One transfer, no chip", "control|moves1:none"), ("two", "Two transfers, no chip", "control|moves2:none"),
           ("three", "Three transfers, no chip", "control|moves3:none"), ("roll_tc", "Roll + Triple Captain", "control|moves0:tc"), ("roll_bb", "Roll + Bench Boost", "control|moves0:bb"), ("one_bb", "One transfer + Bench Boost", "control|moves1:bb"), ("two_bb", "Two transfers + Bench Boost", "control|moves2:bb"),
           ("none", "Best plan without a chip now", "control:best none"), ("tc", "Best Triple Captain plan", "control:best tc"), ("bb", "Best Bench Boost plan", "control:best bb"),
           ("wc", "Best Wildcard", "control:best wc"), ("wc_keep", "Wildcard keeping established players", "control|wc:retain-established"),
           ("fh", "Best Free Hit", "control:best fh"), ("fh_keep", "Free Hit keeping established players", "control|fh:retain-established")]


def chips_text(schedule_id: str) -> str:
    """ "WC15-TC16" -> "WC GW15, TC GW16"."""
    return "no chip in the window" if schedule_id == "nochips" else ", ".join(f"{x.rstrip('0123456789')} GW{x[len(x.rstrip('0123456789')):]}" for x in schedule_id.split("-"))


def per_week(weeks: list[dict], es, ext: int, eng: str = "control") -> dict[int, float]:
    """Net expected points of each gameweek: the plan's weeks, then the last permanent squad held."""
    per = {r["gw"]: r["net"] for r in plan_values(weeks, es, eng)["weeks"]}
    perm = [w for w in weeks if str(w.get("chip") or "").lower() != "fh"] or weeks
    ids = perm[-1]["xi_ids"] + perm[-1]["bench_ids"]
    for g in range(max(per) + 1, ext + 1):
        if g in es.weeks:
            per[g] = week_value(ids, es.vec(eng, g), es.pos)
    return per


def simulate(proj, ids: list[int], gw: int, scoring: dict) -> dict[int, np.ndarray]:
    from elitefpl.models.simulate import simulate_players

    sims = simulate_players(proj, sorted(set(ids)), gw, scoring, n=SIMS, seed=gw)
    return {i: np.asarray(sims[i], dtype=float) for i in sorted(set(ids))}


def _lineup_draws(sims: dict, xi: list[int], bench: list[int], captain: int, chip: str | None) -> np.ndarray:
    total = sum(sims[i] for i in xi) + (2 if chip == "tc" else 1) * sims[captain]
    return total + sum(sims[i] for i in bench) if chip == "bb" else total


def _find(cands: list[dict], label: str) -> dict | None:
    return next((c for c in cands if label in c["labels"] and "control" in c["gens"]), None)


def options_table(cands: list[dict], pick: dict, es, gws: list[int], el: dict, sell: dict, sims: dict | None, window_end: int) -> list[dict]:
    """The recommendation beside every plan the manual reviews compared (roll, chip on the current squad, rebuilds, rebuilds keeping established players, dependence exclusions)."""
    first = gws[0]
    wanted = [(k, t, _find(cands, lbl)) for k, t, lbl in OPTIONS]
    wanted += [(f"without_{lbl.rsplit(':', 1)[1]}", f"Same chip without {lbl.rsplit(':', 1)[1]}", c) for c in cands for lbl in c["labels"] if ":exclude:" in lbl]
    out: list[dict] = []
    seen: dict[int, dict] = {}
    for key, title, c in [("recommended", "Recommendation", pick), *wanted]:
        if c is None:
            continue
        if id(c) in seen:
            seen[id(c)]["keys"].append(key)
            seen[id(c)]["also"].append(title)
            continue
        w0 = c["weeks"][0]
        chip = c["chip"]
        ahead = sum(c["cross_engine"][e] > pick["cross_engine"][e] + 0.05 for e in EV.ENGINES)
        behind = sum(c["cross_engine"][e] < pick["cross_engine"][e] - 0.05 for e in EV.ENGINES)
        if c is pick:
            bounds = "-"
        elif pick["LB"] > c["UB"]:
            bounds = "behind, beyond solver gaps"
        elif c["LB"] > pick["UB"]:
            bounds = "ahead, beyond solver gaps"
        else:
            bounds = "inside solver uncertainty"
        v = es.vec("control", first)
        xi, bench = EV.split_xi(w0, es)
        xp = sum(float(v.get(i, 0)) for i in xi) + (2 if chip == "tc" else 1) * float(v.get(w0["captain"], 0)) + (sum(float(v.get(i, 0)) for i in bench) if chip == "bb" else 0.0) - 4 * w0["hits"]
        row = {"key": key, "keys": [key], "title": title, "also": [], "chip": chip, "hits": c["hits"], "chips_played": chips_text(c["schedule"]),
               "transfers": [f"{el[o]['web_name']} -> {el[i]['web_name']}" for o, i in zip(_by_pos(c["out_ids"], el, v), _by_pos(c["in_ids"], el, v), strict=False)],
               "out_ids": c["out_ids"], "in_ids": c["in_ids"],
               "team": {"xi": xi, "bench": bench, "captain": w0["captain"], "vice": w0["vice"]},
               "cumulative": EV.horizons(c["weeks"], es, "control", first, window_end), "objective": round(c["objective"], 3), "margin": round(c["objective"] - pick["objective"], 3),
               "pure_margin": round(c["pure_net_points"] - pick["pure_net_points"], 3), "bounds": bounds, "engines_ahead": ahead, "engines_behind": behind, "gw_points": round(xp, 2),
               "bank_after": round(float(w0["itb_after"]), 1), "ft_path": [w["free_transfers"] for w in c["weeks"]], "hits_path": [w["hits"] for w in c["weeks"]],
               "per_week": {g: round(x, 2) for g, x in per_week(c["weeks"], es, min(window_end + 5, max(es.weeks))).items()}}
        if sims:
            d = _lineup_draws(sims, row["team"]["xi"], row["team"]["bench"], w0["captain"], chip) - 4 * w0["hits"]
            row["p10"], row["p90"] = round(float(np.quantile(d, 0.10)), 1), round(float(np.quantile(d, 0.90)), 1)
        seen[id(c)] = row
        out.append(row)
    return out


def _by_pos(ids, el, v):
    return sorted(ids, key=lambda i: (el[i]["element_type"], -float(v.get(i, 0))))


def recovery(options: list[dict]) -> list[dict]:
    """Cumulative expected points of the recommendation minus each reference plan, week by week: when a sacrifice now is recovered."""
    rec = options[0]["per_week"]
    out = []
    refs = [o for o in options[1:] if set(o["keys"]) & {"roll", "roll_tc", "none", "tc"}][:3]
    for o in refs:
        total, rows = 0.0, []
        for g in sorted(rec):
            total += rec[g] - o["per_week"].get(g, rec[g])
            rows.append({"gw": g, "cumulative_lead": round(total, 2)})
        behind = rows[0]["cumulative_lead"] < 0
        back = next((r["gw"] for r in rows if r["cumulative_lead"] >= 0), None) if behind else None
        out.append({"against": f"{o['title']} (chips: {o.get('chips_played', 'as solved')})", "weeks": rows, "behind_in_first_week": behind, "recovered_in": back})
    return out


def chip_weeks(merged: dict, sched_info: dict, gws: list[int]) -> dict:
    """Best solved plan with each chip in each week (control). 'screened' values come from the reduced player pool; the others were re-solved on every player."""
    out: dict = {}
    for chip, info in sched_info.items():
        rows = []
        for g in info["weeks"]:
            tag = f"{chip.upper()}{g}"
            hits = [r for rid, r in merged.items() if rid.startswith("control|") and r.get("tags", {}).get("kind") == "schedule" and tag in rid.split("|", 1)[1].split("-")]
            if not hits:
                continue
            best = max(hits, key=lambda r: r["LB"])
            rows.append({"gw": g, "objective": round(best["LB"], 2), "upper": round(best["UB"], 2), "schedule": best["id"].split("|", 1)[1], "full_pool": best["tier"] == "full"})
        out[chip] = rows
    return out


def captain_weeks(base_weeks: list[dict], es, proj, boot: dict, fixtures: list[dict], sims_by_week: dict) -> list[dict]:
    """Triple Captain and Bench Boost opportunities week by week on the chip-free plan."""
    teams = {t["id"]: t["short_name"] for t in boot["teams"]}
    el = {e["id"]: e for e in boot["elements"]}
    out = []
    for w in base_weeks:
        g = w["gw"]
        v = es.vec("control", g)
        ids = w["xi_ids"] + w["bench_ids"]
        top = sorted(ids, key=lambda i: -float(v.get(i, 0)))[:2]
        best_any = max(el, key=lambda i: float(v.get(i, 0)))
        bench = EV.split_xi(w, es)[1]
        rows = []
        for i in top:
            s = sims_by_week.get(g, {}).get(i)
            rows.append({"name": el[i]["web_name"], "xp": round(float(v.get(i, 0)), 2), "fixture": _fixture_text(i, g, el, teams, fixtures),
                         "p_blank": round(float((s <= 2).mean()), 2) if s is not None else None})
        d = proj.detail[(proj.detail.event == g) & (proj.detail.player_id.isin(bench))]
        out.append({"gw": g, "chip_in_plan": w.get("chip"), "captains": rows, "best_any": {"name": el[best_any]["web_name"], "xp": round(float(v.get(best_any, 0)), 2)},
                    "bench_points": round(float(sum(v.get(i, 0) for i in bench)), 2), "bench_p_start": round(float(d.p_start_fx.clip(upper=1).mean()), 2) if len(d) else None})
    return out


def _fixture_text(pid: int, g: int, el: dict, teams: dict, fixtures: list[dict]) -> str:
    t = el[pid]["team"]
    out = [f"{teams[f['team_a' if f['team_h'] == t else 'team_h']]} ({'H' if f['team_h'] == t else 'A'})" for f in fixtures if f.get("event") == g and t in (f["team_h"], f["team_a"])]
    return ", ".join(out) or "blank"


def captain_table(pick_ids: list[int], es, gw: int, boot: dict, fixtures: list[dict], sims: dict, market: dict[int, float]) -> list[dict]:
    """Best captains in the recommended squad and in the league: every engine, the chance of a blank and the betting market's goal expectation for the team."""
    el = {e["id"]: e for e in boot["elements"]}
    teams = {t["id"]: t["short_name"] for t in boot["teams"]}
    v = es.vec("control", gw)
    mine = sorted(pick_ids, key=lambda i: -float(v.get(i, 0)))[:4]
    league = sorted(el, key=lambda i: -float(v.get(i, 0)))[:3]
    out = []
    for i in dict.fromkeys(mine + league):
        s = sims.get(i)
        out.append({"id": int(i), "name": el[i]["web_name"], "in_squad": i in pick_ids, "fixture": _fixture_text(i, gw, el, teams, fixtures),
                    "xp": {e: round(float(es.vec(e, gw).get(i, 0)), 2) for e in EV.ENGINES}, "p_blank": round(float((s <= 2).mean()), 2) if s is not None else None,
                    "p_double_digits": round(float((s >= 10).mean()), 2) if s is not None else None, "market_team_goals": market.get(el[i]["team"])})
    return sorted(out, key=lambda r: -r["xp"]["control"])


def market_goals(work_data, boot: dict, fixtures: list[dict], gw: int) -> dict[int, float]:
    """Team id -> bookmaker-implied expected goals this gameweek, from the free odds file already in the work directory (empty if absent)."""
    path = work_data / "raw" / "football_data" / "fixtures_upcoming.csv"
    if not path.exists():
        return {}
    try:
        import pandas as pd

        from elitefpl.data import odds as O

        df = O._read(path.read_text(encoding="utf-8-sig", errors="replace"))
        df = df[df["Div"] == "E0"]
        m = O.fixture_odds(df, pd.DataFrame(boot["teams"]), pd.DataFrame(fixtures))
        out: dict[int, float] = {}
        for r in m[m["event"] == gw].itertuples():
            out[int(r.team_h)] = out.get(int(r.team_h), 0.0) + round(float(r.lam_home), 2)
            out[int(r.team_a)] = out.get(int(r.team_a), 0.0) + round(float(r.lam_away), 2)
        return out
    except Exception:  # noqa: BLE001 - optional context only
        return {}


def thresholds(sheet: dict, chip: str | None, captains: list[dict], tc_timing: dict | None, options: list[dict], rows_in: list[dict], boot: dict) -> list[str]:
    """Break-even statements (arithmetic on the forecasts; no re-optimisation)."""
    el = {e["id"]: e for e in boot["elements"]}
    xp = {r["id"]: r["xp"]["control"] for r in captains}
    cap = sheet["captain"]
    out = []
    others = [(r["xp"]["control"], r["name"]) for r in captains if r["in_squad"] and r["id"] != cap]
    if cap in xp and others:
        second, name = max(others)
        out.append(f"{el[cap]['web_name']} stays the best captain while forecast above {second:.2f} ({name}); now {xp[cap]:.2f}, a margin of {max(0.0, 1 - second / xp[cap]):.0%}.")
    if chip == "tc" and tc_timing:
        floor = tc_timing["best_later"] - TIE
        out.append(f"Triple Captain is kept while this week's best captain is forecast at {floor:.2f} or more (now {tc_timing['now']:.2f}; best later week GW{tc_timing['later_gw']} {tc_timing['best_later']:.2f}).")
    alt = next((o for o in sorted(options[1:], key=lambda o: -o["objective"]) if o["margin"] <= 0 and not o["key"].startswith("without_")), None)
    if alt and rows_in:
        lead = -alt["margin"]
        top = max(rows_in, key=lambda p: p["xp_window"])
        if top["xp_window"] > 0:
            out.append(f"The lead over '{alt['title']}' is {lead:.2f}: about a {min(1.0, lead / top['xp_window']):.0%} fall in {top['name']}'s five-week forecast would erase it (approximate).")
    return out


def since_last(prev: dict | None, boot: dict, state, pick: dict, sheet: dict, es, gw: int) -> dict | None:
    """What changed since the previous recommendation for this gameweek: the plan, and the players in it."""
    if not prev or prev.get("event") != gw:
        return None
    el = {e["id"]: e for e in boot["elements"]}
    v = es.vec("control", gw)
    old_xi = [p["id"] for p in prev["team"]["xi"]]
    old_bench = [p["id"] for p in prev["team"]["bench"]]
    old_ids = set(old_xi + old_bench)
    plan = []
    if prev["action"]["chip"] != pick["chip"]:
        plan.append(f"Chip: {CHIP_NAME[prev['action']['chip']]} -> {CHIP_NAME[pick['chip']]}.")
    old_in = {m["in_id"] for m in prev["action"]["transfers"]}
    for label, ids in (("Now buying", set(pick["in_ids"]) - old_in), ("No longer buying", old_in - set(pick["in_ids"]))):
        if ids:
            plan.append(f"{label}: {', '.join(el[i]['web_name'] for i in sorted(ids) if i in el)}.")
    if prev["team"]["captain"] != sheet["captain"]:
        plan.append(f"Captain: {el.get(prev['team']['captain'], {}).get('web_name', '?')} -> {el[sheet['captain']]['web_name']}.")
    players = []
    for p in {p["id"]: p for p in prev["team"]["xi"] + prev["team"]["bench"] + prev["squad_now"]}.values():
        e = el.get(p["id"])
        if not e:
            continue
        d = []
        if abs(e["now_cost"] / 10 - p["price"]) > 1e-9:
            d.append(f"price £{p['price']:.1f}m -> £{e['now_cost'] / 10:.1f}m")
        if "status" in p and (e["status"], e.get("news") or "") != (p["status"], p.get("news") or ""):
            d.append(f"news: {e.get('news') or 'flag cleared'}")
        if abs(float(v.get(p["id"], 0)) - p["xp"]) >= 0.3:
            d.append(f"forecast {p['xp']:.2f} -> {float(v.get(p['id'], 0)):.2f}")
        if d:
            players.append(f"{e['web_name']}: {'; '.join(d)}")
    sell = {p.element: p.selling_price for p in state.picks}
    out_ids = [i for i in sell if i not in old_ids]
    in_ids = [i for i in old_ids if i not in sell]
    short = (sum(el[i]["now_cost"] for i in in_ids if i in el) - state.bank - sum(sell[i] for i in out_ids)) / 10
    return {"previous_run": prev["run_id"], "generated_at": prev["generated_at"], "plan": plan or ["Same chip, transfers and captain."], "players": players,
            "previous_squad_affordable": short <= 0, "previous_squad_short_by": round(max(0.0, short), 1)}


# ------------------------------------------------------------------------------------------------ suspension exposure
CAUTION_LIMIT, CAUTION_CUTOFF = 5, 19  # Premier League handbook 2026-27: five cautions up to and including the club's 19th league match = a one-match ban (ten up to the 32nd = two)
CARD_PRIOR_N, CARD_PRIOR_RATE = 12, 0.13  # shrink a player's booking rate toward the league rate


def suspension_exposure(ids: list[int], el: dict, fixtures: list[dict], horizon: int = 3) -> list[dict]:
    """Players one booking short of a ban while the cut-off still applies, with the chance of being booked in each of the next gameweeks and the cumulative chance (independent matches)."""
    played: dict[int, int] = {}
    for f in fixtures:
        if f.get("finished") or f.get("finished_provisional"):
            for t in (f["team_h"], f["team_a"]):
                played[t] = played.get(t, 0) + 1
    out = []
    for i in ids:
        e = el[i]
        y = int(e.get("yellow_cards") or 0)
        m = played.get(e["team"], 0)
        if y % CAUTION_LIMIT != CAUTION_LIMIT - 1 or m >= (CAUTION_CUTOFF if y < 9 else 32):
            continue
        apps = max(1, int(e.get("starts") or 0) + (1 if (e.get("minutes") or 0) > 0 and not e.get("starts") else 0))
        p = (y + CARD_PRIOR_N * CARD_PRIOR_RATE) / (apps + CARD_PRIOR_N)
        out.append({"id": i, "name": e["web_name"], "yellows": y, "club_matches_played": m, "p_booked_per_match": round(p, 3), "p_booked_within": [round(1 - (1 - p) ** k, 3) for k in range(1, horizon + 1)]})
    return sorted(out, key=lambda r: -r["p_booked_per_match"])


# ------------------------------------------------------------------------------------------------ coverage of the manual work
A, P, U = "auto", "partial", "unsupported"
R_, V_ = "redundant", "not validated"
COVERAGE: list[tuple[str, str, str, str]] = [
    # GW15 challenge before the Wildcard (23 questions)
    ("Q1", "Why does this outweigh the case for waiting; what changed since the last answer?", A, "'What changed since the last recommendation' and the value-of-waiting check."),
    ("Q2", "Advantage in pure expected points, without heuristic terms", A, "Options table (pure margin) and the utility split."),
    ("Q3", "Does it hold under all nine forecasting engines?", A, "Options table (engines ahead/behind) and the model-agreement check."),
    ("Q4", "Why follow control when D4 barely agrees?", A, "Reasons: the fixed rule (control decides, D4 corroborates) and what D4 picks."),
    ("Q5", "Solver bounds and optimality gaps", A, "Options table (bounds column), candidate and engine expanders."),
    ("Q6", "Why remove established performers?", P, "Funding-move check and per-player comparison. No narrative beyond the forecasts."),
    ("Q7", "Per-transfer points, minutes, start chance, recent numbers, fixtures", A, "Transfers in detail."),
    ("Q8", "Why these goalkeepers?", P, "Per-player comparison and forced-exclusion re-solves of the three largest incoming players only."),
    ("Q9", "Are the cheap incomings reliable for Bench Boost?", A, "Transfers in detail (start chance) and the Bench Boost week table."),
    ("Q10", "Is a swap an upgrade or only budget-enabling?", A, "Funding-move check."),
    ("Q11", "Is one player the whole reason?", A, "Re-solves without each of the three largest incoming players."),
    ("Q12", "Alternative keeping established players", A, "Options table: chip keeping established players."),
    ("Q13", "Cumulative points over several horizons and the rest of the season", P, "Horizons up to five weeks past the window. Nothing beyond the forecast range; no rest-of-season forecast."),
    ("Q14", "Weeks to recover points given up now", A, "Recovery table."),
    ("Q15", "Why give up this Triple Captain opportunity?", A, "Chip-by-week and captain-by-week tables."),
    ("Q16", "Exact revised Triple Captain / Bench Boost schedule and player", A, "Chip plan, chip-by-week table."),
    ("Q17", "Are we financially constrained afterwards?", A, "Price knife-edge check and bank after."),
    ("Q18", "Consequences for free transfers and flexibility", A, "Free-transfer path per option."),
    ("Q19", "Was the full method run on current inputs?", A, "Verified/qualified status, engine status, data age."),
    ("Q20", "Did the new squad get the same robustness analysis?", A, "Every candidate is scored by the same code."),
    ("Q21", "Quantify the optimiser's curse", A, "Optimiser's-curse check and the curse-adjusted challenger (ratio from archive data, wide interval)."),
    ("Q22", "Why did price changes move the squad?", P, "Lists the changes and whether the previous squad is still affordable. No counterfactual re-solve at old prices."),
    ("Q23", "Verify transfers, prices, budget, club limit, chips, free transfers live", P, "Legality check and final live re-check. Selling prices are derived: the public API cannot show them; check the transfers page."),
    # GW16 and GW17 investigations, inventoried honestly on 2026-12-27 (status: auto / partial / unsupported / redundant / not validated)
    ("G16-1", "Score every archived pre-deadline candidate with final outcomes after each gameweek", P, "The published recommendation and the owner's choice are scored automatically; the full candidate archive is scored by scripts/v10 + docs/v10/gw17_postmortem tools, not yet by the tick."),
    ("G16-2", "Bench Boost valued net of normal automatic substitutions (not gross bench points)", A, "Candidate score uses the calibrated automatic-substitution model."),
    ("G16-3", "Only models that natively cover the horizon; copies of control are not evidence", A, "Model agreement counts four independent units over natively forecast weeks (EngineSet.native_weeks, evaluate.unit_diffs)."),
    ("G17-1", "Squad variants: keep Gabriel/Hill, seven-transfer Wildcard, Fernandes-free, Petrovic swap", P, "Options table keeps established players and re-solves without the three largest incoming players; named keep-X variants and forecast-haircut grids are not generated."),
    ("G17-2", "Player verification cards (minutes, starts, competition for the place, underlying vs actual returns)", P, "Transfers-in detail shows start chance, minutes, recent numbers and fixtures; competition for the place and underlying-vs-actual are not computed."),
    ("G17-3", "Suspension rule and ban scenarios for the Bench Boost week", P, "suspension_exposure(): players one booking from a ban (5 cautions up to the club's 19th league match) with booking probabilities by week; the full ban-response transfer tree is not generated."),
    ("G17-4", "Bench Boost timing, this week against later weeks", A, "Chip-by-week table and the opportunity-cost check, which now states how much of a between-week forecast gap has historically been real (slope 0.37, interval -0.21 to 1.07)."),
    ("G17-5", "Minimax regret across forecast, haircut, suspension and absence scenarios", V_, "The scenario set omitted gameweek-wide outcome shocks and the simulations were never calibrated: not automated until validated."),
    ("G17-6", "Overnight price, flag and news watch with re-runs", A, "The scheduled tick re-runs on a material change and escalates repeated failures."),
    ("G17-7", "Repeated identical full runs through the night", R_, "A re-run with no material change returns the identical recommendation (eight of nine GW17 runs did); the tick no longer repeats them."),
    ("G17-8", "Forecast-haircut break-even for one player (Fernandes 3%)", V_, "A single-player haircut has no validated size; the calibration slope (0.89) is reported instead."),
    ("G17-9", "Mini-league projections and the chance of regaining first place", V_, "Pairwise weekly win probabilities can be calibrated (docs/v10); multi-week league standings cannot: not shown as a probability."),
    ("G17-10", "Independent exhaustive check of the starting XI", A, "All 1,365 subsets of fifteen are enumerated by an independent routine in the post-mortem tools; the engine's formation search matched it on 453 comparisons."),
    # GW14 pipeline (22 steps)
    ("S1", "Hourly ledger snapshots", A, "Existing scheduler."), ("S2", "External capture (odds, ep_next)", A, "Existing scheduler."),
    ("S3", "One frozen information set for every model", A, "Freeze at the start of each run."), ("S4", "Candidate forecasts archive", A, "Engines archived with each run."),
    ("S5", "Pre-deadline orchestration", A, "Scheduled jobs call this engine."), ("S6", "Production versus development comparison", P, "One code base; D4 is the challenger model. No separate second pipeline."),
    ("S7", "Chip study, control", A, "Every legal schedule, or the validated additive screen with four chips."), ("S8", "Chip study, D4", A, "D4 screen and confirm on the leading schedules."),
    ("S9", "Structural and ridge sensitivity", P, "Plans re-valued under both; they are not re-optimised separately."), ("S10", "Paired first-gameweek simulation", A, "Substitution-aware evaluation with common random numbers."),
    ("S11", "Chip decision rule", A, "Unchanged incumbent rule."), ("S12", "Final recommendation write-up", A, "Report and dashboard."),
    ("S13", "Optimal squads under other engines", P, "Re-optimised under control, average and consensus; D4 for the chip schedules; not under structural or ridge alone."),
    ("S14", "Automatic-substitution scoring", A, "Candidate score."), ("S15", "Captain, vice-captain, bench order", A, "Team-sheet search."),
    ("S16", "Forced inclusion and exclusion tests", P, "Exclusions of the three largest incoming players and keeping established players. No user-specified player tests."),
    ("S17", "Horizon analysis", A, "Cumulative horizons."), ("S18", "Archive model tests", U, "Research on historical data; not part of a weekly run."),
    ("S19", "Price, budget and fallback ladder", P, "Budget and legality checked; no fallback ladder, press the button again after a price change."),
    ("S20", "Free-transfer and chip rules", A, "Rules applied by the solver and legality check."), ("S21", "Final live availability check", A, "Before publishing."), ("S22", "Report and sealed record", A, "Sealed run directory and prospective record."),
    # Triple Captain review
    ("T1", "Every Triple Captain week compared", A, "Chip-by-week and captain-by-week tables."), ("T2", "Best captain under every engine, blank and haul chances, market view", A, "Captain table."),
    ("T3", "Break-even thresholds", P, "Arithmetic thresholds; not verified by re-solving under perturbed forecasts."),
    ("T4", "Simulated value of waiting and regret distributions", U, "Research simulation over archive revisions; the run reports the fixed-schedule comparison only."),
    ("T5", "Historical walk-forward validation", U, "Research; policy changes are pre-registered and tested separately."),
    ("T6", "Press conferences, rotation hints, cup congestion, predicted line-ups", U, "No reliable free structured source. Official FPL flags feed the forecasts; matching news headlines are listed for you to read."),
    ("U1", "Why the models disagree (narrative explanation)", U, "The numbers per engine are shown; the explanation is not generated."),
]
