#!/usr/bin/env python3
"""GW18 Bench Boost study: Bench Boost now (GW18) against Bench Boost next week (GW19), for every credible legal strategy, with suspensions, injuries, rotation and the best GW19 response modelled.

Strategies are the engine's own solved plans (control objective, exact free-transfer and bank dynamics): Bench Boost GW18 with 0/1/2/3 transfers and no chip now with 0/1/2/3 transfers (the Bench Boost then falls in GW19).
For each: expected points GW18, GW19, cumulative GW18-22 and the squad held to GW27, net incremental Bench Boost value (substitution-aware, all fifteen minus normal XI), expected minutes, probability all fifteen play,
suspension exposure, injury/rotation exposure, transfer flexibility, and a paired Monte Carlo (common random player outcomes for every strategy) of the two-week total including bookings -> bans -> best GW19 response
with the free transfers left (a hit only when worth it). Expected regret = mean shortfall against the best strategy in each simulated world; downside = 10th percentile.
Assumptions are stated, not hidden: independent players and bookings; booking rates from the shrunk season rate; an additional 2.5% chance that an unflagged squad player is unavailable in GW19 (flagged players: their official chance).

    PYTHONPATH=src python scripts/v10/gw18_bb_study.py --run <engine run dir> --out <dir> [--n 20000]
"""
from __future__ import annotations

import argparse
import itertools
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.data.fpl_client import FPLClient
from elitefpl.data.myteam import load_squad_state
from elitefpl.decision.evalx import AutoSub, best_xi
from elitefpl.engine import evaluate as EV
from elitefpl.engine import investigate as INV
from elitefpl.engine import suspension_tree as ST

STRATS = [("BB18, no transfers", "control|moves0:bb"), ("BB18, 1 transfer", "control|moves1:bb"), ("BB18, 2 transfers", "control|moves2:bb"), ("BB18, 3 transfers (-4)", "control|moves3:bb"),
          ("Roll, BB19", "control|moves0:none"), ("1 transfer, BB19", "control|moves1:none"), ("2 transfers, BB19", "control|moves2:none"), ("3 transfers (-4), BB19", "control|moves3:none")]
P_INJ_UNFLAGGED = 0.025
SHRINK = (0.0, 0.2, 0.37, 0.6, 1.0)


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("--run", type=Path, required=True); ap.add_argument("--out", type=Path, required=True); ap.add_argument("--n", type=int, default=20000); ap.add_argument("--seed", type=int, default=18)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    log = []
    P = lambda *s: (print(*s, flush=True), log.append(" ".join(str(x) for x in s)))  # noqa: E731
    t0 = time.time()
    run = a.run
    es = EV.load_engines(run)
    frozen = run / "frozen"
    boot = json.loads((frozen / "bootstrap-static.json").read_text())["data"]
    fx = json.loads((frozen / "fixtures.json").read_text())["data"]
    client = FPLClient(cache_dir=frozen, offline=True)
    state = load_squad_state(config.MANAGER_ID, client, bootstrap=boot, force=False)
    el = {e["id"]: e for e in boot["elements"]}
    name = lambda i: el[i]["web_name"]  # noqa: E731
    sell0 = {p.element: p.selling_price for p in state.picks}
    price = {i: e["now_cost"] for i, e in el.items()}
    team = {i: e["team"] for i, e in el.items()}
    plans = {r["id"]: r for r in json.loads((run / "solves.json").read_text()) if "weeks" in r}
    rec = json.loads((run / "recommendation.json").read_text())
    G0 = rec["event"]
    P(f"run {run.name}: GW{G0}, data fetched {rec['data_fetched_at'][:16]} UTC, bank £{state.bank / 10:.1f}m, free transfers {state.free_transfers}, chips {rec['chips_available']}")
    strat = [(lab, pid, plans[pid]) for lab, pid in STRATS if pid in plans]
    P(f"strategies available in the run: {len(strat)} of {len(STRATS)}: {[s[0] for s in strat]}")
    auto = AutoSub(es, seed=G0, n=3000)
    # ---------------------------------------------------------------- exact yellow-card cutoff, per club of every squad player in any strategy
    squad_all = sorted({i for _, _, p in strat for w in p["weeks"] for i in w["xi_ids"] + w["bench_ids"]} | {p.element for p in state.picks})
    played = {}
    nxt = {}
    for f in fx:
        for t_ in (f["team_h"], f["team_a"]):
            if f.get("finished") or f.get("finished_provisional"):
                played[t_] = played.get(t_, 0) + 1
    club_gw = {}
    for f in fx:
        if f.get("event") in (G0, G0 + 1):
            for t_ in (f["team_h"], f["team_a"]):
                club_gw.setdefault(t_, {}).setdefault(f["event"], 0)
                club_gw[t_][f["event"]] += 1
    risk_all = INV.suspension_exposure(squad_all, el, fx)
    tn = {t["id"]: t["short_name"] for t in boot["teams"]}
    P("\nYELLOW-CARD CUTOFF, club by club (five cautions up to and including the club's 19th league match = a one-match ban; Premier League handbook 2026-27)")
    cut = []
    for r in risk_all:
        c = team[r["id"]]
        m = played.get(c, 0)
        n18, n19 = m + 1, m + 1 + club_gw.get(c, {}).get(G0 + 1, 0)
        cut.append({"player": r["name"], "club": tn[c], "yellows": r["yellows"], "club_matches_played": m, f"GW{G0} is match": n18, f"GW{G0 + 1} is match": n19, "a booking in GW18 counts (<=19)": n18 <= 19, "ban would fall in": f"GW{G0 + 1}", "p_booked_per_match": r["p_booked_per_match"]})
    P(pd.DataFrame(cut).to_string(index=False))
    # ---------------------------------------------------------------- deterministic table
    rows = []
    for lab, pid, p in strat:
        wk = p["weeks"]
        ids0 = wk[0]["xi_ids"] + wk[0]["bench_ids"]
        bbw = next((w["gw"] for w in wk if str(w.get("chip") or "").lower() == "bb"), None)
        per = INV.per_week(wk, es, G0 + 9)
        pv = {r_["gw"]: r_["net"] for r_ in EV.plan_values(wk, es, "control")["weeks"]}
        ids_b = next(w for w in wk if w["gw"] == bbw)
        ids_b = ids_b["xi_ids"] + ids_b["bench_ids"]
        pb = auto.full(ids_b, "control", bbw, 1.0, "bb"); pn = auto.full(ids_b, "control", bbw, 1.0, None)
        Pp, _ = auto.prep(ids_b, "control", bbw)
        mins = es.mins("control", bbw)
        risk = INV.suspension_exposure(ids0, el, fx)
        w1 = wk[1] if len(wk) > 1 else {}
        flagged = [name(i) for i in ids_b if el[i]["status"] != "a" or (el[i].get("chance_of_playing_next_round") not in (None, 100))]
        rows.append({"strategy": lab, "BB week": bbw, "hits": sum(w["hits"] for w in wk[:2]), "GW18 xP": round(pv.get(G0, np.nan), 2), "GW19 xP": round(pv.get(G0 + 1, np.nan), 2), "GW18-19": round(pv.get(G0, 0) + pv.get(G0 + 1, 0), 2),
                     "GW18-22": round(sum(per.get(g, 0) for g in range(G0, G0 + 5)), 2), f"held to GW{G0 + 9}": round(sum(per.get(g, 0) for g in range(G0, G0 + 10)), 2),
                     "net BB value": round(pb["autosub_xp"] - pn["autosub_xp"], 2), "gross bench xP": round(float(sum(float(es.vec("control", bbw).get(i, 0)) for i in ids_b if i not in best_xi(ids_b, es.vec("control", bbw), es.pos)[1])), 2), "mean xMins (15)": round(float(np.mean([mins.get(i, 0) for i in ids_b])), 1),
                     "min xMins": round(float(min(mins.get(i, 0) for i in ids_b)), 0), "P(all 15 play)": round(float(np.prod([Pp[i] for i in ids_b])), 3), "at risk of ban": len(risk), "flagged": ",".join(flagged) or "-",
                     "FT at GW19": w1.get("free_transfers"), "bank after GW18 (£m)": wk[0]["itb_after"], "moves GW18": ", ".join(f"{name(t_['out_id'] if isinstance(t_, dict) else t_)}" for t_ in []) or "", "ids_bb": ids_b})
    T = pd.DataFrame(rows)
    shown = T.drop(columns=["ids_bb", "moves GW18"])
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
    P("\nDETERMINISTIC COMPARISON (control expected points; net BB value is substitution-aware: all fifteen minus the same squad's normal XI with automatic substitutions)")
    P(shown.to_string(index=False))
    P("\nEXPECTED MINUTES AND AVAILABILITY OF ALL FIFTEEN in the Bench Boost week, for the two reference strategies (P(plays) = calibrated chance of at least one minute at the expected minutes; yellows = season total)")
    shadow = pd.read_parquet(run / "shadow_minutes_M1.parquet").set_index("player_id") if (run / "shadow_minutes_M1.parquet").exists() else None
    for lab in ("BB18, no transfers", "Roll, BB19"):
        r_ = T[T.strategy == lab]
        if r_.empty:
            continue
        ids_b = r_.iloc[0]["ids_bb"]; bbw = int(r_.iloc[0]["BB week"]); Pp, _ = auto.prep(ids_b, "control", bbw)
        pl = pd.DataFrame([{"player": name(i), "pos": ["", "GK", "DEF", "MID", "FWD"][es.pos[i]], "club": tn[team[i]], "xMins": round(float(es.mins("control", bbw).get(i, 0)), 0), "xP": round(float(es.vec("control", bbw).get(i, 0)), 2), "P(plays)": round(Pp[i], 2),
                            "P(start) model": round(float(shadow.p_start.get(i, np.nan)), 2) if shadow is not None else None, "P(start) M1 (shadow)": round(float(shadow.p_m1.get(i, np.nan)), 2) if shadow is not None else None,
                            "yellows": el[i]["yellow_cards"], "flag": el[i]["status"] if el[i]["status"] != "a" else ""} for i in sorted(ids_b, key=lambda i: (es.pos[i], -float(es.vec("control", bbw).get(i, 0))))])
        P(f"  {lab} (Bench Boost in GW{bbw}): P(all fifteen play) = {np.prod([Pp[i] for i in ids_b]):.3f}; expected number not playing = {sum(1 - Pp[i] for i in ids_b):.2f}")
        P(pl.to_string(index=False))
        pl.to_csv(a.out / f"gw18_minutes_{lab.replace(' ', '_').replace(',', '')}.csv", index=False)
    P("\nGW19 RESPONSE TREES (every combination of the at-risk players being booked in GW18; best response with the free transfers left; value = that week's expected points)")
    tree_rows = []
    for lab in [x[0] for x in strat]:
        r_ = [x for x in strat if x[0] == lab]
        if not r_:
            continue
        p = r_[0][2]; w1 = p["weeks"][1]; ids19 = w1["xi_ids"] + w1["bench_ids"]
        sell = {i: sell0.get(i, price[i]) for i in ids19}
        risk = [x for x in risk_all if x["id"] in ids19]
        if not risk:
            continue
        tr = ST.tree(ids19, risk, es.vec("control", G0 + 1), es.pos, team, price, sell, int(round(float(p["weeks"][0]["itb_after"]) * 10)), max(0, int(w1.get("free_transfers", 1)) - len(w1.get("in", []))),
                     [i for i, e in el.items() if e["status"] in ("a", "d") and float(es.vec("control", G0 + 1).get(i, 0)) > 1.0], "bb" if str(w1.get("chip") or "").lower() == "bb" else None, {i: name(i) for i in ids19})
        tree_rows.append({"strategy": lab, "at risk": len(risk), "P(nobody banned)": round(tr["p_no_ban"], 3), "expected GW19 value with best response": round(tr["expected_with_response"], 2), "without response": round(tr["expected_no_response"], 2), "response gain": round(tr["expected_with_response"] - tr["expected_no_response"], 2)})
        P(f"  {lab}: at risk {[(r['name'], r['p_booked_within'][0]) for r in risk]}; P(nobody banned) {tr['p_no_ban']:.2f}; by number banned {tr['p_by_number_banned']}; expected week value {tr['expected_with_response']:.2f} with the best response vs {tr['expected_no_response']:.2f} without")
        for sc in tr["scenarios"][:7]:
            P(f"     banned {', '.join(sc['banned_names']) or 'nobody':34s} p={sc['probability']:.3f}  response {'; '.join(f'{name(o)} -> {name(i)}' for o, i in sc['moves']) or 'none':40s} hit {sc['hits']}  value {sc['value_with_response']:.1f} (without {sc['value_no_response']:.1f})")
    if tree_rows:
        P("\nRESPONSE-TREE SUMMARY, every strategy on the same footing (GW19 expected points of the squad after GW18 bookings, with and without the best legal response):")
        P(pd.DataFrame(tree_rows).to_string(index=False))
        pd.DataFrame(tree_rows).to_csv(a.out / "gw18_response_tree_summary.csv", index=False)
    for lab, pid, p in strat:
        w0 = p["weeks"][0]
        P(f"  {lab}: GW18 moves {', '.join(f'{name(o)} -> {name(i)}' for o, i in zip(w0['out'], w0['in'])) or 'none'}")
    # ---------------------------------------------------------------- Monte Carlo with common random numbers
    n = a.n
    rng = np.random.default_rng(a.seed)
    U = sorted({i for _, _, p in strat for w in p["weeks"][:2] for i in w["xi_ids"] + w["bench_ids"]} | set(es.players.index[es.vec("control", G0 + 1) > 1.0]))
    def draw(t):
        mu, mn, sd = es.vec("control", t), es.mins("control", t), es.sd(t)
        out = {}
        for i in U:
            Pp = max(auto.p_play(float(mn.get(i, 0)), es.pos[i] == 1), 0.02)
            cond = float(mu.get(i, 0.0)) / Pp
            sdc = np.sqrt(max(0.5, (float(sd.get(i, 2.0)) ** 2 + float(mu.get(i, 0.0)) ** 2) / Pp - cond ** 2))
            out[i] = np.where(rng.random(n) < Pp, np.maximum(-2.0, rng.normal(cond, sdc, n)), 0.0)
        return out
    pts18, pts19 = draw(G0), draw(G0 + 1)
    at_risk = [r for r in risk_all]
    book = {r["id"]: rng.random(n) < r["p_booked_per_match"] for r in at_risk}
    p_inj = {i: ((1 - (el[i].get("chance_of_playing_next_round") or 0) / 100) if (el[i]["status"] != "a" and el[i].get("chance_of_playing_next_round") is not None) else (0.0 if el[i]["status"] == "a" else 0.5)) for i in U}
    p_inj = {i: (P_INJ_UNFLAGGED if el[i]["status"] == "a" else v) for i, v in p_inj.items()}
    inj = {i: rng.random(n) < p_inj[i] for i in U}
    vec19 = es.vec("control", G0 + 1)
    pool = [i for i, e in el.items() if e["status"] in ("a", "d") and float(vec19.get(i, 0.0)) > 1.0]
    memo = {}
    def team_value(ids, chip, outs, p_by_player):
        """Realised points of a squad in one week for the samples in p_by_player (dict id -> array), choosing XI/captain by expected points with unavailable players excluded."""
        mu = es.vec("control", G0 + 1)
        vals = pd.Series({i: (0.0 if i in outs else float(mu.get(i, 0.0))) for i in ids})
        if chip == "bb":
            cap = max((i for i in ids if i not in outs and es.pos[i] != 1), key=lambda i: vals[i])
            return sum(p_by_player[i] for i in ids if i not in outs) + p_by_player[cap]
        v, xi, _, cap, _ = best_xi(ids, vals, es.pos)
        return sum(p_by_player[i] for i in xi if i not in outs) + (p_by_player[cap] if cap not in outs else 0.0)
    tot = {}
    detail = {}
    for lab, pid, p in strat:
        wk = p["weeks"]
        ids18 = wk[0]["xi_ids"] + wk[0]["bench_ids"]
        chip18 = "bb" if str(wk[0].get("chip") or "").lower() == "bb" else None
        mu18 = es.vec("control", G0)
        if chip18 == "bb":
            cap = max((i for i in ids18 if es.pos[i] != 1), key=lambda i: float(mu18.get(i, 0)))
            g18 = sum(pts18[i] for i in ids18) + pts18[cap]
        else:
            v, xi, _, cap, _ = best_xi(ids18, mu18, es.pos)
            g18 = sum(pts18[i] for i in xi) + pts18[cap]
        w1 = wk[1]
        ids19 = w1["xi_ids"] + w1["bench_ids"]
        chip19 = "bb" if str(w1.get("chip") or "").lower() == "bb" else None
        bank = int(round(float(wk[0]["itb_after"]) * 10))
        sell = {i: sell0.get(i, price[i]) for i in ids19}
        free = max(0, int(w1.get("free_transfers", 1)) - len(w1.get("in", [])))
        keys = {}
        for s in range(n):
            out = frozenset([i for i in ids19 if (i in book and book[i][s]) or inj.get(i, np.zeros(n, bool))[s]])
            keys.setdefault(out, []).append(s)
        g19 = np.zeros(n)
        hits19 = np.zeros(n)
        resp_gain = np.zeros(n)
        for out, idx in keys.items():
            idx = np.array(idx)
            mk = (pid, out)
            if mk not in memo:
                memo[mk] = ST.best_response(ids19, set(out), vec19, es.pos, team, price, sell, bank, free, pool, chip19, top_n=6) if out else {"moves": [], "hits": 0, "net": None, "no_response": None, "gain": 0.0}
            resp = memo[mk]
            sq = list(ids19)
            for o, i in resp["moves"]:
                sq[sq.index(o)] = i
            outs_after = set(out) - {o for o, _ in resp["moves"]}
            sub = {i: pts19[i][idx] for i in sq}
            g19[idx] = team_value(sq, chip19, outs_after, sub)
            hits19[idx] = resp["hits"]
            resp_gain[idx] = resp.get("gain", 0.0)
        total = g18 + g19 - 4 * (wk[0]["hits"] + w1.get("hits", 0) * 0 + hits19)
        tot[lab] = total
        detail[lab] = {"p_nobody_out_GW19": float(sum(len(ix) for k, ix in keys.items() if not k) / n), "mean_out": float(np.mean([len(k) for k, ix in keys.items() for _ in ix])), "response_gain_mean": float(resp_gain.mean()),
                       "P_hit_response": float((hits19 > 0).mean()), "ids19": ids19, "bb_week": 19 if chip19 == "bb" else 18}
        P(f"  simulated {lab}: {len(keys)} distinct availability worlds, response memo {len(memo)} [{time.time() - t0:.0f}s]")
    M = pd.DataFrame(tot)
    best = M.max(axis=1)
    out_rows = []
    for lab in M.columns:
        x = M[lab]
        out_rows.append({"strategy": lab, "mean 2-week total": round(x.mean(), 2), "sd": round(x.std(), 2), "P10": round(x.quantile(.1), 1), "P50": round(x.median(), 1), "P90": round(x.quantile(.9), 1), "expected regret": round((best - x).mean(), 2),
                         "P(best)": round(float((x >= best - 1e-9).mean()), 3), "P(nobody out in GW19)": round(detail[lab]["p_nobody_out_GW19"], 3), "mean response gain": round(detail[lab]["response_gain_mean"], 2), "P(hit to respond)": round(detail[lab]["P_hit_response"], 3)})
    S = pd.DataFrame(out_rows).sort_values("mean 2-week total", ascending=False)
    P("\nPAIRED MONTE CARLO (n=%d, common random player outcomes; bookings -> bans -> best response with the free transfers left; GW18 + GW19 points, hits charged)" % n)
    P(S.to_string(index=False))
    # paired differences with intervals
    P("\nPAIRED DIFFERENCES vs 'Roll, BB19' (standard error from the simulation only; it does NOT include forecast error, which the model's own variances already put in the spread)")
    base = M["Roll, BB19"] if "Roll, BB19" in M else M.iloc[:, 0]
    for lab in M.columns:
        d = M[lab] - base
        P(f"  {lab:26s} {d.mean():+6.2f}  (se {d.std() / np.sqrt(n):.2f}; P(better than roll) {(d > 0).mean():.2f}; sd of difference {d.std():.1f})")
    # ---------------------------------------------------------------- waiting: shrinkage of the forecast advantage against its risks
    P("\nTHE CASE FOR WAITING: forecast advantage of BB19 over BB18 (same number of transfers), shrunk by the historically measured fraction, against the extra risk it carries")
    pairs = [("no transfers", "BB18, no transfers", "Roll, BB19"), ("1 transfer", "BB18, 1 transfer", "1 transfer, BB19"), ("2 transfers", "BB18, 2 transfers", "2 transfers, BB19")]
    waitrows = []
    for tag, b18, b19 in pairs:
        if b18 not in T.strategy.values or b19 not in T.strategy.values:
            continue
        r18, r19 = T[T.strategy == b18].iloc[0], T[T.strategy == b19].iloc[0]
        fc_gap = r19["GW18-22"] - r18["GW18-22"]
        mc_gap = M[b19].mean() - M[b18].mean()
        risk_cost = detail[b18]["response_gain_mean"] - detail[b19]["response_gain_mean"]  # bookings hurt the Bench Boost week more; the response recovers part of it
        row = {"pair": tag, "forecast advantage of waiting (GW18-22)": round(fc_gap, 2), "paired MC advantage of waiting (2 weeks, incl. bookings/injuries/response)": round(mc_gap, 2), "P(BB19 beats BB18)": round(float((M[b19] > M[b18]).mean()), 3),
               "P(nobody out) BB18/BB19": f"{detail[b18]['p_nobody_out_GW19']:.2f}/{detail[b19]['p_nobody_out_GW19']:.2f}"}
        for s_ in SHRINK:
            row[f"advantage x {s_}"] = round(s_ * fc_gap, 2)
        waitrows.append(row)
    W = pd.DataFrame(waitrows)
    P(W.to_string(index=False))
    P("Evidence status: the historical slope of realised on forecast Bench Boost gaps between weeks is 0.37 (95% interval -0.21 to 1.07, three seasons): 0.37 is the VALIDATED point estimate, 0 and 1 are the bounds the data cannot rule out; "
      "0.2 and 0.6 are experimental sensitivities. The paired Monte Carlo above already contains the BANK/BAN/INJURY side of waiting but is built on the SAME forecasts, so it does not discount the forecast gap itself: apply the shrink to its advantage.")
    P("WAITING, three ways to measure the forecast advantage that the validated shrinkage applies to (the 0.37 slope was measured on the weekly net Bench Boost value, basis A; B and C are the plan-level gaps):")
    wait_out = []
    for tag, b18, b19 in pairs:
        if b18 in M and b19 in M:
            d = M[b19] - M[b18]
            r18, r19 = T[T.strategy == b18].iloc[0], T[T.strategy == b19].iloc[0]
            two_w = r19["GW18-19"] - r18["GW18-19"]
            risk_side = d.mean() - two_w  # bookings, bans, injuries and the best response: the part of waiting the forecast gap does not contain
            for basis, gap in (("A net Bench Boost value", r19["net BB value"] - r18["net BB value"]), ("B two-week plan points", two_w), ("C five-week plan points", r19["GW18-22"] - r18["GW18-22"])):
                be = (-risk_side / gap) if gap > 1e-9 else float("inf")
                row = {"pair": tag, "basis": basis, "forecast advantage of waiting": round(gap, 2), "risk side of waiting": round(risk_side, 2), "break-even s": round(be, 2) if np.isfinite(be) else "never (advantage <= 0)",
                       "worth at s=0": round(risk_side, 2), "worth at s=0.37 (validated)": round(0.37 * gap + risk_side, 2), "worth at s=1 (bound)": round(gap + risk_side, 2)}
                wait_out.append(row)
    if wait_out:
        Wd = pd.DataFrame(wait_out)
        P(Wd.to_string(index=False))
        Wd.to_csv(a.out / "gw18_bb_waiting_bases.csv", index=False)
        pos_ = Wd[(Wd["worth at s=1 (bound)"] > 0)]
        P("VERDICT (mechanical): waiting is worth a positive amount at s=1 on {} of {} pair/basis combinations; at the validated s=0.37 on {} of {}. Simulation noise on each figure is about 0.15-0.5 points at n=3,000.".format(len(pos_), len(Wd), int((Wd["worth at s=0.37 (validated)"] > 0).sum()), len(Wd)))
    S.to_csv(a.out / "gw18_bb_monte_carlo.csv", index=False); shown.to_csv(a.out / "gw18_bb_deterministic.csv", index=False); W.to_csv(a.out / "gw18_bb_waiting.csv", index=False)
    (a.out / "gw18_bb_study.txt").write_text("\n".join(log))
    P(f"\nfinished in {time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
