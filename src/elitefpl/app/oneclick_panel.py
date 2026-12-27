"""Dashboard panel: one button runs the full gameweek analysis (detached process), shows progress, then the recommendation. Read-only towards FPL."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import UTC, datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from elitefpl import config
from elitefpl.engine import health as HEALTH
from elitefpl.engine import investigate as INV
from elitefpl.engine import prospective as PR
from elitefpl.engine import publish as PUB
from elitefpl.engine import run as R
from elitefpl.engine import state as STATE

CHIP = {None: "No chip", "tc": "Triple Captain", "bb": "Bench Boost", "wc": "Wildcard", "fh": "Free Hit"}
STAGE_TEXT = {"starting": "Starting", "collect": "Collecting live data", "forecast": "Forecasting", "screen": "Screening chip schedules", "confirm": "Confirming the leaders on all players",
              "candidates": "Alternative squads and simpler moves", "evaluate": "Substitution-aware evaluation", "review": "Challenging the recommendation", "publish": "Writing the recommendation", "done": "Done"}


def start_run() -> None:
    log = R.engine_home() / "logs"
    log.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONWARNINGS": "ignore"}
    out = open(log / f"dashboard-{datetime.now(UTC):%Y%m%dT%H%M%SZ}.out", "w")  # noqa: SIM115 - handed to the child
    subprocess.Popen([sys.executable, "-m", "elitefpl.engine", "run", "--quiet"], cwd=str(config.PROJECT_ROOT), stdout=out, stderr=subprocess.STDOUT, start_new_session=True, env=env)  # noqa: S603


def _signed(x, none: str = "not comparable") -> str:
    """Records written before 2026-12-27 can carry infinity or nothing here; the page never prints it as a number."""
    import math

    return none if x is None or not isinstance(x, (int, float)) or not math.isfinite(x) else f"{x:+.2f}"


def _hours_to(deadline: str) -> float:
    return (datetime.fromisoformat(deadline) - datetime.now(UTC)).total_seconds() / 3600


def pitch(team: dict, title: str) -> go.Figure:
    fig = go.Figure()
    w, h = 100, 110
    line = {"color": "rgba(255,255,255,0.45)", "width": 2}
    fig.add_shape(type="rect", x0=0, y0=0, x1=w, y1=h, fillcolor="#2f6b3a", line=line, layer="below")
    for y0, y1 in ((0, 14), (h - 12, h)):
        fig.add_shape(type="rect", x0=25, y0=y0, x1=75, y1=y1, line=line, layer="below")
    fig.add_shape(type="line", x0=0, y0=h / 2, x1=w, y1=h / 2, line=line, layer="below")
    rows_y = {"GK": 9, "DEF": 34, "MID": 72, "FWD": 92}
    xs, ys, texts, colors = [], [], [], []
    for pos, y in rows_y.items():
        grp = [p for p in team["xi"] if p["pos"] == pos]
        for k, p in enumerate(grp):
            xs.append((k + 1) * w / (len(grp) + 1))
            ys.append(y)
            tag = " (C)" if p["id"] == team["captain"] else " (V)" if p["id"] == team["vice"] else ""
            texts.append(f"<b>{p['name']}{tag}</b><br>{p['club']} · {p['xp']:.1f}")
            colors.append("#eda100" if p["id"] == team["captain"] else "#2a78d6")
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers+text", text=texts, textposition="bottom center", textfont={"color": "white", "size": 12}, hoverinfo="text", marker={"size": 24, "color": colors, "line": {"color": "white", "width": 2}}))
    fig.update_layout(title=title, height=560, margin={"l": 0, "r": 0, "t": 36, "b": 0}, showlegend=False, xaxis={"visible": False, "range": [0, w]}, yaxis={"visible": False, "range": [-4, h + 6]}, plot_bgcolor="#2f6b3a")
    return fig


@st.fragment(run_every="2s")
def _progress() -> None:
    s = R.read_status()
    prev = st.session_state.get("_engine_state")
    st.session_state["_engine_state"] = s.get("state")
    if s.get("state") == "running":
        st.progress(min(1.0, float(s.get("progress", 0))), text=f"{STAGE_TEXT.get(s.get('stage'), s.get('stage'))}: {s.get('message', '')}")
        c1, c2, c3 = st.columns(3)
        c1.metric("Elapsed", f"{s.get('elapsed_s', 0):.0f} s")
        c2.metric("Estimated time left", f"{s.get('eta_s', 0):.0f} s")
        c3.metric("Budget", f"{s.get('budget_s', 600):.0f} s")
        for w in s.get("warnings", []):
            st.warning(w)
        if st.button("Cancel this run"):
            R.cancel()
    elif s.get("state") in ("failed", "cancelled"):
        st.error(f"Last run {s['state']}: {s.get('message', '')}")
    if prev == "running" and s.get("state") != "running":
        st.rerun(scope="app")


def _next_deadline() -> tuple[int, str] | None:
    """The next official deadline as the hourly snapshot last saw it (no network call from the page)."""
    try:
        h = json.loads((R.ledger_root() / "health.json").read_text())
        return int(h["next_event"]), h["next_deadline"]
    except (OSError, ValueError, KeyError):
        return None


def _header(rec: dict | None) -> None:
    nd = _next_deadline()
    if nd:
        hrs = _hours_to(nd[1])
        when = datetime.fromisoformat(nd[1]).strftime("%a %d %b %H:%M UTC")
        st.markdown(f"**Next deadline:** GW{nd[0]}, {when} ({'in ' + format(hrs, '.1f') + ' h' if hrs > 0 else 'passed'})")
    if rec is None:
        st.info("No recommendation yet. Press the button.")
        return
    if nd and rec["event"] != nd[0]:
        st.info(f"The latest recommendation is for GW{rec['event']}. Press the button for GW{nd[0]}.")
    hrs = _hours_to(rec["deadline"])
    age = (datetime.now(UTC) - datetime.fromisoformat(rec["data_fetched_at"])).total_seconds() / 3600
    c = st.columns(5)
    c[0].metric("Gameweek", f"GW{rec['event']}", f"{hrs:.1f} h to deadline" if hrs > 0 else "deadline passed", delta_color="off")
    c[1].metric("Bank", f"£{rec['bank_now']:.1f}m")
    c[2].metric("Free transfers", rec["free_transfers_now"])
    c[3].metric("Chips", ", ".join(CHIP[x] for x in rec["chips_available"]) or "none")
    c[4].metric("Data age", f"{age:.1f} h")
    with st.expander("Current squad"):
        st.write(", ".join(f"{p['name']} ({p['pos']})" for p in rec["squad_now"]))



ICON = {"verified": "✅", "provisional": "🟠", "incomplete": "⚠️", "stale": "⏳", "failed": "❌", "none": "ℹ️"}
SHOW = {"verified": "success", "provisional": "warning", "incomplete": "warning", "stale": "error", "failed": "error", "none": "info"}


def status_banner(cls: dict) -> None:
    """The one place that says what the owner may believe. Failed and stale recommendations are never shown as current."""
    getattr(st, SHOW[cls["state"]])(f"{ICON[cls['state']]} **{cls['label']}**" + ("" if cls["actionable"] else " · do not act on the recommendation below") + "\n\n" + "\n\n".join(f"- {r}" for r in cls["reasons"]))
    for a in HEALTH.open_alerts():
        (st.error if a["level"] == "critical" else st.warning)(f"**{a['title']}** ({a['at'][:16]} UTC): {a['text']}")


def _sheet(rec: dict, cls: dict | None = None) -> None:
    a = rec["action"]
    cls = cls or STATE.classify(rec, R.read_status(), HEALTH.read(), datetime.now(UTC))
    getattr(st, SHOW[cls["state"]])(f"{ICON[cls['state']]} {cls['label']} recommendation for GW{rec['event']} · confidence {rec['confidence']}" + (" · close call" if rec["close_call"] else ""))
    for w in rec["warnings"]:
        st.warning(w)
    moves = "; ".join(f"**{m['out']}** → **{m['in']}**" for m in a["transfers"]) or "none (roll the free transfer)"
    st.markdown(f"### {CHIP[a['chip']]} · Transfers: {moves}")
    c = st.columns(6)
    c[0].metric("Points deduction", a["points_deduction"])
    c[1].metric("Bank after", f"£{rec['bank_after']:.1f}m")
    c[2].metric("Free transfers next", rec["free_transfers_next"])
    c[3].metric("Expected this GW", f"{rec['expected_gw_points']:.1f}")
    c[4].metric("With auto-subs", f"{rec['expected_gw_autosub']:.1f}")
    last = list(rec["cumulative"])[-1]
    c[5].metric(last, f"{rec['cumulative'][last]:.0f}")
    left, right = st.columns([3, 2])
    with left:
        form = "-".join(str(x) for x in rec["team"]["formation"])
        st.plotly_chart(pitch(rec["team"], f"GW{rec['event']} · {form}"), width="stretch")
    with right:
        names = {p["id"]: p["name"] for p in rec["team"]["xi"] + rec["team"]["bench"]}
        st.markdown(f"**Captain:** {names[rec['team']['captain']]}  \n**Vice-captain:** {names[rec['team']['vice']]}")
        st.markdown("**Bench, in order:** " + ", ".join(p["name"] for p in rec["team"]["bench"]))
        st.markdown("**Submission checklist** (copy)")
        st.code("\n".join(f"[ ] {x}" for x in rec["checklist"]), language=None)
        st.markdown("**Strongest counterargument**")
        st.write(rec["counterargument"])


def _details(rec: dict) -> None:
    alt = rec.get("alternative")
    with st.expander("Why this, and what would reverse it", expanded=True):
        for r in rec["reasons"]:
            st.markdown(f"- {r}")
        st.markdown("**Would reverse it:**")
        for r in rec["reverse_if"]:
            st.markdown(f"- {r}")
        st.markdown(f"**Chip plan:** {rec['chip_plan']}")
        rows = [{"Horizon": k, "Recommendation": v, "Alternative": (alt or {}).get("cumulative", {}).get(k)} for k, v in rec["cumulative"].items()]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        u = rec["utility_split"]
        st.caption(f"Pure net forecast points {u['pure_net_points']:.2f}; heuristic utility {u['heuristic_utility']:.2f} (banked transfers, bank, bench and vice weights); solver objective {u['objective']:.2f}.")
    with st.expander("Automated adversarial review"):
        st.dataframe(pd.DataFrame([{"Check": c["check"].replace("_", " "), "Result": c["status"], "Detail": c["text"]} for c in rec["checks"]]), hide_index=True, width="stretch")
        for t in rec.get("thresholds", []):
            st.markdown(f"- {t}")
    if alt:
        with st.expander(f"Strongest alternative: {alt['label']} ({_signed(alt['margin'])} objective points; {_signed(alt.get('margin_pure'))} pure points)"):
            st.write(f"Chip: {CHIP[alt['chip']]}. Transfers: {', '.join(alt['transfers']) or 'none'}.")
            st.plotly_chart(pitch({**alt["team"], "formation": []}, "Alternative team"), width="stretch")
    if rec["players_in"]:
        with st.expander("Transfers in detail"):
            def rows(ps, tag):
                return [{"": tag, "Player": p["name"], "Club": p["club"], "Price": p["price"], "xP this GW": p["xp_gw"], "xP window": p["xp_window"], "xP 5 weeks further": p.get("xp_ext"), "xMins": p["xmins"], "P(start)": p["p_start"],
                         "Last 6 pts": p["last6"]["points"], "Last 6 xGI": p["last6"]["xgi"], "Fixtures (FDR)": " ".join(f"{f['opp']}{'h' if f['home'] else 'a'}{f['difficulty']}" for f in p["fixtures"])} for p in ps]
            st.dataframe(pd.DataFrame(rows(rec["players_out"], "OUT") + rows(rec["players_in"], "IN")), hide_index=True, width="stretch")
    with st.expander("Every candidate and engine"):
        st.dataframe(pd.DataFrame([{"Candidate": c["label"], "Action": CHIP.get(c["family"], c["family"]), "Eligible": c["eligible"], "Score": c["score"], "Pure pts": c["pure"], "In": ", ".join(c["in"]), **c["cross_engine"]} for c in rec["candidates"]]),
                     hide_index=True, width="stretch")
    with st.expander("Engine and solver status"):
        st.json({"solver": rec["solver"], "timings": rec["timings"], "families": rec["families"], "odds": rec.get("odds"), "run": rec["run_id"]})


def _moves_text(moves: list[dict]) -> str:
    return "; ".join(f"**{m['out']}** → **{m['in']}**" for m in moves) or "none (roll the free transfer)"


def _challenger_view(rec: dict) -> None:
    ch = rec.get("challenger")
    st.caption("A second opinion that discounts forecast gains which rest on newly bought players. It is recorded and scored, but it never changes the recommendation.")
    if not ch:
        st.info("This recommendation was made by an earlier version without a challenger. Press the button again.")
        return
    if ch["agrees"]:
        st.success(f"Agrees with the mechanical recommendation. {ch['summary']}")
    else:
        st.warning(f"Disagrees. {ch['summary']}")
        st.markdown(f"### {ch['label']}\nTransfers: {_moves_text(ch['transfers'])}")
        c = st.columns(3)
        c[0].metric("Expected this GW", f"{ch['expected_gw_points']:.1f}", f"{ch['expected_gw_points'] - rec['expected_gw_points']:+.1f} vs recommendation")
        last = list(rec["cumulative"])[-1]
        c[1].metric(last, f"{ch['cumulative'][last]:.0f}", f"{ch['cumulative'][last] - rec['cumulative'][last]:+.1f}")
        c[2].metric("Bank after", f"£{ch['bank_after']:.1f}m")
        st.plotly_chart(pitch(ch["team"], f"Challenger · GW{rec['event']}"), width="stretch", key="pitch_challenger")
        st.caption("Bench, in order: " + ", ".join(p["name"] for p in ch["team"]["bench"]))
    alt = rec.get("alternative")
    if rec.get("close_call") and alt:
        st.info(f"Close call: '{alt['label']}' is within reach ({_signed(alt['margin'])} objective points; {_signed(alt.get('margin_pure'))} pure points). This is the closest alternative, not the challenger's claim.")


def _decision_view(rec: dict) -> None:
    root = R.record_root()
    st.caption("Optional. What you actually play is read from your public team page after the deadline and recorded automatically; this only notes your intention and reason. Nothing is sent to FPL.")
    past = PR.choices(root, rec["event"])
    if past:
        last = past[-1]
        st.success(f"Recorded {last['recorded_at'][:16].replace('T', ' ')} UTC: {last['choice']}" + (f" ({last['note']})" if last["note"] else ""))
    if _hours_to(rec["deadline"]) <= 0:
        st.info("The deadline has passed; choices are closed.")
        return
    ch = rec.get("challenger")
    options = {"mechanical": "I will follow the mechanical recommendation", **({"challenger": "I will follow the challenger"} if ch and not ch["agrees"] else {}), "other": "I will do something else"}
    choice = st.radio("Your decision", list(options), format_func=options.get, key=f"owner_choice_{rec['run_id']}")
    note = st.text_input("Why (optional)", key=f"owner_note_{rec['run_id']}", max_chars=500)
    if st.button("Record my decision"):
        PR.record_choice(root, rec["event"], rec["run_id"], choice, note)
        st.rerun()


def _investigation_views(rec: dict) -> None:
    names = {p["id"]: p["name"] for p in rec["team"]["xi"] + rec["team"]["bench"]}
    if rec.get("options"):
        with st.expander("Plans compared (roll, chips, keeping established players)"):
            st.dataframe(pd.DataFrame([{"Plan": " = ".join([o["title"], *o["also"]]), "Chip now": CHIP[o["chip"]], "Chips played": o.get("chips_played", ""), "Transfers": ", ".join(o["transfers"]) or "-", "vs recommendation": (o["margin"] if o["margin"] is not None and abs(o["margin"]) != float("inf") and o["margin"] == o["margin"] else None), **o["cumulative"],
                                        "Engines ahead/behind": f"{o['engines_ahead']}/{o['engines_behind']}", "Solver": o["bounds"], "GW p10": o.get("p10"), "GW p90": o.get("p90"), "Bank": o["bank_after"],
                                        "Free transfers by week": " ".join(str(x) for x in o["ft_path"])} for o in rec["options"]]), hide_index=True, width="stretch")
            st.caption("Cumulative columns are pure net forecast points. p10/p90 come from the structural simulator without automatic substitutions; real outcomes spread wider.")
            if rec.get("recovery"):
                st.markdown("**When points given up now come back** (cumulative lead of the recommendation)")
                st.dataframe(pd.DataFrame([{"Against": r["against"], **{f"GW{w['gw']}": w["cumulative_lead"] for w in r["weeks"]}} for r in rec["recovery"]]), hide_index=True, width="stretch")
    if rec.get("week_table"):
        with st.expander("Captain and chips week by week"):
            st.dataframe(pd.DataFrame([{"GW": w["gw"], "Best captains in squad": "; ".join(f"{c['name']} {c['xp']:.2f} v {c['fixture']}" for c in w["captains"]),
                                        "Best any player": f"{w['best_any']['name']} {w['best_any']['xp']:.2f}", "Bench xP": w["bench_points"], "Bench start chance": w["bench_p_start"]} for w in rec["week_table"]]), hide_index=True, width="stretch")
            for chip, rows in (rec.get("chip_weeks") or {}).items():
                st.markdown(f"**{CHIP[chip]}, best solved plan by week:** " + "; ".join(f"GW{r['gw']} {r['objective']:.2f}{'' if r['full_pool'] else ' (screened)'}" for r in rows))
    if rec.get("captains"):
        with st.expander("Captain options this week, under every forecasting engine"):
            st.dataframe(pd.DataFrame([{"Player": c["name"], "In squad": c["in_squad"], "Fixture": c["fixture"], **c["xp"], "Blank chance": c["p_blank"], "10+ chance": c["p_double_digits"],
                                        "Market team goals": c["market_team_goals"]} for c in rec["captains"]]), hide_index=True, width="stretch")
    sl = rec.get("since_last")
    if sl:
        with st.expander("What changed since the last recommendation"):
            for x in sl["plan"] + sl["players"]:
                st.markdown(f"- {x}")
            if not sl["previous_squad_affordable"]:
                st.markdown(f"- The previous squad is no longer affordable (short by £{sl['previous_squad_short_by']:.1f}m).")
    flags = [p for p in rec["team"]["xi"] + rec["team"]["bench"] if p.get("status", "a") != "a" or p.get("news")]
    news = rec.get("news")
    with st.expander(f"Team news: {len(flags)} official flag(s), {len(news['headlines']) if news else 0} headline(s)", expanded=bool(flags or (news and news["headlines"]))):
        for p in flags:
            st.warning(f"{names.get(p['id'], p['name'])}: {p.get('news') or p.get('status')}")
        if not flags:
            st.markdown("No official FPL flag on anyone in the recommended squad. The forecasts use these flags.")
        if news:
            for h in news["headlines"]:
                st.markdown(f"- **{h['player']}**: {h['title']} ({h['source']}, {h['published'][:10]})" + (f" [read]({h['link']})" if h["link"] else ""))
            st.caption(f"Headlines from {news['feeds_read']} free feeds, matched by name. They are NOT used by the forecasts, and finding none does not show anyone is fit. Press conferences are not covered.")


def _history_views() -> None:
    rows = PR.summary(R.record_root())
    with st.expander(f"Prospective record ({len(rows)} gameweek(s))"):
        if rows:
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        else:
            st.caption("Fills in automatically: the team you played after each deadline, points once the gameweek is final.")
        r = PR.realisation(R.record_root())
        if r["pairs"]:
            st.caption(f"Of the forecast differences between recorded plans ({r['pairs']} pairs, {r['forecast_difference']} points), {r['realised_difference']} points actually happened.")
    tw = [x for x in (PR.three_way(R.record_root(), int(d.name[2:])) for d in sorted(R.record_root().glob("GW*")) if d.name[2:].isdigit()) if x]
    if tw:
        with st.expander(f"Mechanical vs challenger vs final judgement, scored with official points ({len(tw)} gameweek(s))"):
            for x in tw:
                st.markdown(f"**GW{x['event']}**: {x['n_candidates'] or 0} preserved candidates scored; best {x['best_preserved_candidate_net']}, median {x['median_candidate_net']}. Mechanical equals challenger: {x['mechanical_equals_challenger']}.")
                st.dataframe(pd.DataFrame(x["rows"]), hide_index=True, width="stretch")
            st.caption("Regret is measured only against candidates that were solved and preserved before the deadline (hindsight-only squads and time-limited solves are excluded). One gameweek does not judge a policy.")
    with st.expander("What this does and does not do (every check the manual reviews made)"):
        label = {INV.A: "automatic", INV.P: "partly", INV.U: "NOT supported", INV.R_: "redundant", INV.V_: "not validated: not automated"}
        st.dataframe(pd.DataFrame([{"Ref": k, "Question": q, "Here": label[s_], "How / limit": w} for k, q, s_, w in INV.COVERAGE]), hide_index=True, width="stretch")


def _decision_features(rec: dict) -> None:
    sr = rec.get("statistical_resolution")
    if sr and sr.get("rows"):
        with st.expander("Statistical resolution: can the evidence tell the recommendation from its alternatives?", expanded=bool(sr.get("stop"))):
            (st.warning if sr.get("stop") else st.info)(sr["advice"])
            st.dataframe(pd.DataFrame([{"Alternative": r["alternative"], "Pure-point lead of the recommendation": r["delta_pure"], "sd": r["sd"], "P(recommendation better)": r["p_pick_better"], "Verdict": r["category"]} for r in sr["rows"]]), hide_index=True, width="stretch")
            st.caption(f"Verdicts follow the historical win rate of the forecast's choice (indistinguishable below 55%, lean 55-65%, clear above); spread inflated by {sr['inflation']} as measured on this league. No tie-break rule has been shown to beat the forecast.")
    srv = rec.get("strategy_reviews")
    if srv:
        with st.expander("Equal review of every leading strategy"):
            st.dataframe(pd.DataFrame([{"Strategy": x["label"] + (" (recommended)" if x.get("recommended") else ""), "Chip": CHIP.get(x.get("chip")), "Transfers": x.get("transfers"), "Hits": x.get("hits"), "Legal": x.get("legal"), "XI verified": x.get("xi_ok"),
                                        "Confidence": x.get("confidence"), "Close call": x.get("close_call"), "Not ok": ", ".join(f"{k}: {v}" for k, v in (x.get("checks") or {}).items() if v in ("warn", "fail")) or x.get("error", "-")} for x in srv]), hide_index=True, width="stretch")
            st.caption("The same checks, the same code, for each of the five strongest plans by pure expected points. Single-player-dependence and 'simpler alternative' re-solves exist only for the recommendation.")
    t = rec.get("suspension_tree")
    if t:
        with st.expander(f"Suspension response: GW{t['week']} with {t['free_transfers']} free transfer(s)" + (" and the Bench Boost" if t.get("chip") == "bb" else "")):
            st.markdown(f"At risk (one booking from a ban): " + ", ".join(f"{a['name']} ({a['p']:.0%})" for a in t["at_risk"]) + f". P(nobody banned) **{t['p_no_ban']:.0%}**; by number banned: {t['p_by_number_banned']}. Expected value of the week **{t['expected_with_response']:.1f}** with the best response, {t['expected_no_response']:.1f} without.")
            st.dataframe(pd.DataFrame([{"Banned": ", ".join(x["banned_names"]) or "nobody", "Probability": round(x["probability"], 3), "Best response": "; ".join(f"{a} -> {b}" for a, b in x.get("move_names", [])) or "none", "Hit": x["hits"], "Gain": round(x["gain"], 2)} for x in t["scenarios"]]), hide_index=True, width="stretch")
    sh = rec.get("shadow_minutes")
    if sh:
        with st.expander("Shadow: minutes challenger M1 (recorded, never used)"):
            if not sh.get("ok"):
                st.warning(f"Not recorded this run: {sh.get('error')}")
            else:
                im = sh["impact"]
                names = {p["id"]: p["name"] for p in rec["team"]["xi"] + rec["team"]["bench"]}
                st.markdown(f"Model {sh['model']} (sha {str(sh['sha256'])[:8]}). With its start probabilities the XI would change by {len(im['xi_changes'])} player(s) {[names.get(i, i) for i in im['xi_changes']]}; captain {names.get(im['captain_model'])} vs {names.get(im['captain_challenger'])}; "
                            f"bench total {im['bench_total_model']} vs {im['bench_total_challenger']}; chance every XI player starts {im['p_all_xi_start_model']:.0%} (model) vs {im['p_all_xi_start_challenger']:.0%} (challenger).")
                st.dataframe(pd.DataFrame([{"Player": names.get(p["id"], p["id"]), "P(start) model": p["p_model"], "P(start) challenger": p["p_challenger"], "Ratio": p["ratio"]} for p in im["players"]]), hide_index=True, width="stretch")


def _body(rec: dict, cls: dict, running: bool) -> None:
    if running:
        st.caption("Below: the last published recommendation (the new run replaces it only if it completes).")
    mech, chall, mine = st.tabs(["1 · Mechanical recommendation", "2 · Uncertainty-aware challenger" + (" (disagrees)" if rec.get("challenger") and not rec["challenger"]["agrees"] else ""), "3 · Your decision"])
    with mech:
        _sheet(rec, cls)
    with chall:
        _challenger_view(rec)
    with mine:
        _decision_view(rec)
    _details(rec)
    _decision_features(rec)
    _investigation_views(rec)


def render() -> None:
    st.header("Full gameweek analysis")
    s = R.read_status()
    running = s.get("state") == "running"
    rec = PUB.latest(R.engine_root())
    _header(rec)
    nd = _next_deadline()
    cls = STATE.classify(rec, s, HEALTH.read(), datetime.now(UTC), next_event=nd[0] if nd else None)
    status_banner(cls)
    if st.button("▶ Run Full Gameweek Analysis", type="primary", disabled=running, width="stretch"):
        start_run()
        st.session_state["_engine_state"] = "running"
        st.toast("Analysis started; you can close this page, it keeps running.")
    _progress()
    rec = PUB.latest(R.engine_root())
    if rec is not None:
        if cls["state"] in ("failed", "stale"):  # never shown as if current: it sits behind a label that says so
            with st.expander(f"Previous recommendation for GW{rec['event']}: NOT CURRENT, do not act on it", expanded=False):
                _body(rec, cls, running)
        else:
            _body(rec, cls, running)
    _history_views()
