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
from elitefpl.engine import publish as PUB
from elitefpl.engine import run as R

CHIP = {None: "No chip", "tc": "Triple Captain", "bb": "Bench Boost", "wc": "Wildcard", "fh": "Free Hit"}
STAGE_TEXT = {"starting": "Starting", "collect": "Collecting live data", "forecast": "Forecasting", "screen": "Screening chip schedules", "confirm": "Confirming the leaders on all players",
              "candidates": "Alternative squads and simpler moves", "evaluate": "Substitution-aware evaluation", "review": "Challenging the recommendation", "publish": "Writing the recommendation", "done": "Done"}


def start_run() -> None:
    log = R.engine_home() / "logs"
    log.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONWARNINGS": "ignore"}
    out = open(log / f"dashboard-{datetime.now(UTC):%Y%m%dT%H%M%SZ}.out", "w")  # noqa: SIM115 - handed to the child
    subprocess.Popen([sys.executable, "-m", "elitefpl.engine", "run", "--quiet"], cwd=str(config.PROJECT_ROOT), stdout=out, stderr=subprocess.STDOUT, start_new_session=True, env=env)  # noqa: S603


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
    if hrs <= 0:
        st.error(f"This recommendation is for GW{rec['event']}, whose deadline has passed. Run the analysis again for the next gameweek.")
    elif age > 6:
        st.warning(f"STALE: the data are {age:.1f} hours old. Press the button to refresh before the deadline.")


def _sheet(rec: dict) -> None:
    a = rec["action"]
    status = {"verified": ("✅ VERIFIED", st.success), "qualified": ("⚠️ QUALIFIED", st.warning), "failed": ("❌ FAILED", st.error)}[rec["status"]]
    status[1](f"{status[0]} recommendation for GW{rec['event']} · confidence {rec['confidence']}" + (" · close call" if rec["close_call"] else ""))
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
        v2 = rec.get("policy_v2") or {}
        if v2:
            st.caption("Shadow policy v2 (recorded, not deciding): " + v2.get("summary", ""))
    if alt:
        with st.expander(f"Strongest alternative: {alt['label']} ({alt['margin']:+.2f} objective points)"):
            st.write(f"Chip: {CHIP[alt['chip']]}. Transfers: {', '.join(alt['transfers']) or 'none'}.")
            st.plotly_chart(pitch({**alt["team"], "formation": []}, "Alternative team"), width="stretch")
    if rec["players_in"]:
        with st.expander("Transfers in detail"):
            def rows(ps, tag):
                return [{"": tag, "Player": p["name"], "Club": p["club"], "Price": p["price"], "xP this GW": p["xp_gw"], "xP window": p["xp_window"], "xMins": p["xmins"], "P(start)": p["p_start"],
                         "Last 6 pts": p["last6"]["points"], "Last 6 xGI": p["last6"]["xgi"], "Fixtures (FDR)": " ".join(f"{f['opp']}{'h' if f['home'] else 'a'}{f['difficulty']}" for f in p["fixtures"])} for p in ps]
            st.dataframe(pd.DataFrame(rows(rec["players_out"], "OUT") + rows(rec["players_in"], "IN")), hide_index=True, width="stretch")
    with st.expander("Every candidate and engine"):
        st.dataframe(pd.DataFrame([{"Candidate": c["label"], "Action": CHIP.get(c["family"], c["family"]), "Eligible": c["eligible"], "Score": c["score"], "Pure pts": c["pure"], "In": ", ".join(c["in"]), **c["cross_engine"]} for c in rec["candidates"]]),
                     hide_index=True, width="stretch")
    with st.expander("Engine and solver status"):
        st.json({"solver": rec["solver"], "timings": rec["timings"], "families": rec["families"], "odds": rec.get("odds"), "run": rec["run_id"]})


def render() -> None:
    st.header("Full gameweek analysis")
    s = R.read_status()
    running = s.get("state") == "running"
    rec = PUB.latest(R.engine_root())
    _header(rec)
    if st.button("▶ Run Full Gameweek Analysis", type="primary", disabled=running, width="stretch"):
        start_run()
        st.session_state["_engine_state"] = "running"
        st.toast("Analysis started; you can close this page, it keeps running.")
    _progress()
    rec = PUB.latest(R.engine_root())
    if rec is not None:
        if running:
            st.caption("Below: the last published recommendation (the new run replaces it only if it completes).")
        _sheet(rec)
        _details(rec)
