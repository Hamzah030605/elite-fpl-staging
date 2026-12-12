"""Automated adversarial review: every material recommendation is challenged before publication, and the findings set the published confidence.

Inputs are plain dictionaries produced by the engine (no solving here). Each check returns {check, status: ok|warn|fail|info, text, numbers}. ``core`` checks (solver uncertainty, model agreement,
curse adjustment) drive the confidence label; the strongest counterargument is assembled from the worst findings.
"""
from __future__ import annotations

from elitefpl.engine.plan import MATERIAL, TIE

INDEPENDENCE_NOTE = ("The engines are not independent evidence: D4/D5 share a design, average and consensus are blends of the others, A1/D6 share inputs, and ridge has no fixture signal. "
                     "Agreement means the finding does not depend on one model's quirk, not that nine judges agree.")


def _c(check: str, status: str, text: str, core: bool = False, **numbers) -> dict:
    return {"check": check, "status": status, "text": text, "core": core, "numbers": numbers}


def review(ctx: dict) -> dict:
    pick, alt = ctx["pick"], ctx.get("alternative")
    checks: list[dict] = []
    fams = ctx["families"]["control"]
    action = ctx["action"]
    chip = ctx.get("chip")
    n_in = len(pick["in_ids"])

    if alt is not None:
        margin = pick["objective"] - alt["objective"]
        sep = pick.get("LB", pick["objective"]) - alt.get("UB", alt["objective"])
        if sep > 0:
            checks.append(_c("solver_uncertainty", "ok", f"Leads the strongest alternative ({alt['label']}) by {margin:+.2f} objective points, {sep:+.2f} beyond the solvers' proven gaps.", core=True, margin=margin, beyond_gaps=sep))
        else:
            checks.append(_c("solver_uncertainty", "warn", f"The lead over {alt['label']} ({margin:+.2f}) is inside solver uncertainty.", core=True, margin=margin, beyond_gaps=sep))
        ce_p, ce_a = pick["cross_engine"], alt["cross_engine"]
        diffs = {e: round(ce_p[e] - ce_a[e], 2) for e in ce_p}
        wins = [e for e, d in diffs.items() if d > 0.05]
        losses = [e for e, d in diffs.items() if d < -0.05]
        status = "ok" if len(wins) >= 7 and not losses[:3] else ("warn" if len(wins) >= len(losses) else "fail")
        checks.append(_c("model_agreement", status, f"Under the nine engines the recommendation beats {alt['label']} in {len(wins)}, loses in {len(losses)} ({', '.join(losses) or 'none'}), ties {9 - len(wins) - len(losses)}. {INDEPENDENCE_NOTE}", core=True, diffs=diffs))
        pure_margin = pick["pure_net_points"] - alt["pure_net_points"]
        G = max(0.0, pick.get("new_player_gain", 0.0) - alt.get("new_player_gain", 0.0))
        r = ctx["curse_ratio"]
        adj = pure_margin - (1 - r) * G
        checks.append(_c("optimisers_curse", "ok" if adj > 0 else "fail", f"Pure-points lead {pure_margin:+.2f}. {G:.2f} points of it rest on newly bought players; historically only {r:.0%} of such forecast advantage is realised, leaving {adj:+.2f}.",
                         core=True, pure_margin=pure_margin, new_player_gain=G, realisation_ratio=r, adjusted=adj))
        s_p, s_a = pick.get("stress_first_week"), alt.get("stress_first_week")
        if s_p is not None and s_a is not None:
            checks.append(_c("minutes_stress", "ok" if (s_p - s_a) * (pick["first_week_autosub"] - alt["first_week_autosub"]) >= 0 else "warn",
                             f"With ten fewer expected minutes for everyone, this week's substitution-aware gap to {alt['label']} moves from {pick['first_week_autosub'] - alt['first_week_autosub']:+.2f} to {s_p - s_a:+.2f}.",
                             normal=pick["first_week_autosub"] - alt["first_week_autosub"], stressed=s_p - s_a))
    if n_in >= 2:
        simple = ctx.get("simpler")
        if simple is not None:
            gap = pick["objective"] - simple["objective"]
            checks.append(_c("simpler_alternative", "warn" if gap < 1.0 else "ok", f"{simple['label']} gets within {gap:.2f} objective points of the recommendation with {len(simple['in_ids'])} transfer(s) against {n_in}.", gap=gap))
    drop = ctx.get("without_top_incoming")
    if drop is not None and alt is not None:
        rem = drop["objective"] - alt["objective"]
        checks.append(_c("single_player_dependence", "warn" if rem < TIE else "ok", f"Without {drop['banned']} the same move leads {alt['label']} by {rem:+.2f} (with him: {pick['objective'] - alt['objective']:+.2f}).", remaining=rem))
    if pick.get("funding_moves"):
        checks.append(_c("funding_moves", "warn", "Sold to pay for others (replacement forecast no better): " + "; ".join(pick["funding_moves"]) + ".", moves=pick["funding_moves"]))
    if n_in or chip in ("wc", "fh"):
        bank = pick["bank_after"]
        checks.append(_c("price_knife_edge", "warn" if bank < 0.15 else "ok", f"£{bank:.1f}m left after the moves" + (": one £0.1m price change can make this squad unaffordable or a different squad optimal." if bank < 0.15 else "."), bank=bank))
    if chip == "tc":
        tt = ctx.get("tc_timing") or {}
        later = tt.get("best_later")
        if later is not None:
            checks.append(_c("chip_opportunity_cost", "ok" if tt["now"] >= later - TIE else "warn", f"Triple Captain is worth {tt['now']:.2f} now ({tt['captain_now']}); best later week GW{tt['later_gw']} {later:.2f} ({tt['captain_later']}).", now=tt["now"], later=later))
    if chip == "bb":
        bb = ctx.get("bb") or {}
        checks.append(_c("chip_opportunity_cost", "ok" if bb.get("now", 0) >= bb.get("best_later", 0) - TIE else "warn", f"Bench Boost adds {bb.get('now', 0):.2f} now (bench start chance {bb.get('bench_p_start', 0):.0%}); best later week {bb.get('best_later', 0):.2f}.", **bb))
    if chip in ("wc", "fh"):
        later = [f for a, f in fams.items() if a != chip]
        if later:
            best_wait = max(later, key=lambda f: f["LB"])
            gap = fams[chip]["LB"] - best_wait["LB"]
            checks.append(_c("value_of_waiting", "warn" if gap < 1.0 else "ok",
                             f"Playing the {'Wildcard' if chip == 'wc' else 'Free Hit'} now beats the best plan that waits by {gap:+.2f} objective points. Waiting also buys next week's injuries, line-ups and prices, which the fixed-schedule solver cannot credit.", gap=gap))
    if n_in >= 4 or chip in ("wc", "fh"):
        checks.append(_c("irreversibility", "info", f"Permanent change: {n_in} transfers" + (" and a chip that cannot be taken back." if chip else "."), transfers=n_in))
    for p in ctx.get("warnings", []):
        checks.append(_c("data", "warn", p))

    core = [c for c in checks if c["core"]]
    n_fail = sum(c["status"] == "fail" for c in core)
    n_warn = sum(c["status"] == "warn" for c in checks)
    confidence = "low" if n_fail or sum(c["status"] == "warn" for c in core) >= 2 or (n_warn >= 4) else ("medium" if n_warn >= 1 else "high")
    bad = sorted((c for c in checks if c["status"] in ("fail", "warn")), key=lambda c: (c["status"] != "fail", not c["core"]))
    counter = " ".join(c["text"] for c in bad[:3]) if bad else "No check found a material weakness; the main risk is ordinary gameweek variance."
    close = bool(alt is not None and (any(c["status"] != "ok" for c in core) or pick["objective"] - alt["objective"] < MATERIAL or pick["pure_net_points"] - alt["pure_net_points"] < MATERIAL))
    return {"action": action, "checks": checks, "confidence": confidence, "close_call": close, "counterargument": counter}


def funding_moves(out_rows: list[dict], in_rows: list[dict]) -> list[str]:
    """Outgoing players whose replacement (matched by position) is not forecast to do better: the sale exists to fund someone else."""
    res = []
    spare = list(in_rows)
    for o in sorted(out_rows, key=lambda p: -p["xp_window"]):
        same = sorted((i for i in spare if i["pos"] == o["pos"]), key=lambda p: -p["xp_window"])
        if not same:
            continue
        i = same[0]
        spare.remove(i)
        if i["xp_window"] <= o["xp_window"] + 0.25:
            res.append(f"{o['name']} ({o['xp_window']:.1f}) for {i['name']} ({i['xp_window']:.1f})")
    return res
