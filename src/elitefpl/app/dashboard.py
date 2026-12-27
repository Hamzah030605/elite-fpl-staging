"""Elite FPL dashboard.  Launch:  streamlit run src/elitefpl/app/dashboard.py"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))

from elitefpl import config  # noqa: E402
from elitefpl.app import refresh as RF  # noqa: E402
from elitefpl.reports.report import pair_transfers, solver_cell, solver_overview  # noqa: E402

LATEST = config.PROCESSED_DIR / "latest"
BT_DIR = config.PROCESSED_DIR / "backtest"
POS = {1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"}
# Validated categorical palette (dataviz reference instance), fixed order.
C = {"blue": "#2a78d6", "orange": "#eb6834", "aqua": "#1baf7a", "yellow": "#eda100", "magenta": "#e87ba4",
     "green": "#008300", "violet": "#6250d6", "red": "#e34948", "muted": "#898781", "grid": "#e1e0d9"}
STATUS = {"good": "#0ca30c", "warning": "#fab219", "serious": "#ec835a", "critical": "#d03b3b"}

st.set_page_config(page_title="Elite FPL", page_icon="⚽", layout="wide")
st.markdown("""
<style>
.block-container {padding-top: 3.2rem; max-width: 1400px;}
div[data-testid="stMetricValue"] {font-size: 1.6rem;}
.small-note {color: #898781; font-size: 0.85rem;}
.badge {display:inline-block; padding:2px 8px; border-radius:10px; font-size:0.8rem; margin-right:4px;
        border:1px solid rgba(128,128,128,0.35);}
</style>""", unsafe_allow_html=True)


# ----------------------------------------------------------------------------- data
@st.cache_data(ttl=60)
def load(mtime: float):
    summary = json.loads((LATEST / "summary.json").read_text())
    proj = pd.read_parquet(LATEST / "projections.parquet").set_index("player_id")
    players = pd.read_parquet(LATEST / "players.parquet").set_index("id")
    detail = pd.read_parquet(LATEST / "projection_detail.parquet")
    fixtures = pd.read_parquet(LATEST / "fixtures.parquet")
    teams_model = pd.read_parquet(LATEST / "team_model.parquet")
    sens = json.loads((LATEST / "sensitivity.json").read_text()) if (LATEST / "sensitivity.json").exists() else None
    cap = pd.read_parquet(LATEST / "captaincy.parquet") if (LATEST / "captaincy.parquet").exists() else None
    proj = proj.join(players[["team_short", "now_cost", "form", "total_points", "minutes", "expected_goals",
                              "expected_assists", "defensive_contribution", "penalties_order"]], how="left")
    return summary, proj, players, detail, fixtures, teams_model, sens, cap


def run_pipeline():
    """Stage 4: start a *detached* refresh (control engine + D4 challenger + robustness re-solves in an isolated work directory). Closing the page or
    rerunning Streamlit cannot kill it; the last validated result stays on screen until a new one has passed validation. See ``elitefpl.app.refresh``."""
    RF.start_detached(challenger="D4", sensitivity=16)


@st.fragment(run_every="5s")
def refresh_panel():
    """Live status of the refresh: running / ok / failed, with the reason and the log tail on failure. Re-renders the app once when a refresh publishes."""
    s = RF.read_status()
    seen = st.session_state.get("_refresh_state")
    st.session_state["_refresh_state"] = (s.get("state"), s.get("finished_at"))
    if s.get("state") == "running":
        started = pd.Timestamp(s["started_at"])
        st.info(f"Refresh running since {started.strftime('%H:%M:%S')} UTC ({(pd.Timestamp(datetime.now(UTC)) - started).total_seconds() / 60:.0f} min; "
                "about 10-15 min). The result on screen is the last validated one and will be replaced only if the new run passes validation.")
    elif s.get("state") == "failed":
        st.error(f"Last refresh FAILED ({s.get('finished_at', '')[:16]} UTC): {s.get('reason', 'unknown')}. Still showing the last validated result.")
        if s.get("log_tail"):
            with st.expander("Log tail"):
                st.code(s["log_tail"])
    elif s.get("state") == "ok" and seen and seen[0] == "running":
        st.cache_data.clear()
        st.rerun(scope="app")
    elif s.get("state") == "ok":
        for w in s.get("warnings") or []:
            st.warning(w)


from elitefpl.app import oneclick_panel  # noqa: E402  (Stage 10: independent of the standard pipeline output)

oneclick_panel.render()
st.divider()

if not (LATEST / "summary.json").exists():
    st.title("Elite FPL")
    st.warning("No pipeline output yet. Run `elitefpl run` (or press the button) to fetch data and optimise.")
    if st.button("Run pipeline now"):
        run_pipeline()
    refresh_panel()
    st.stop()

summary, proj, players, detail, fixtures, team_model, sens, captaincy = load((LATEST / "summary.json").stat().st_mtime)


@st.fragment(run_every="60s")
def _watch_for_new_runs():
    """Re-render automatically when a scheduled refresh (cron / launchd / CI) writes a new run."""
    mtime = (LATEST / "summary.json").stat().st_mtime
    seen = st.session_state.setdefault("_summary_mtime", mtime)
    if mtime != seen:
        st.session_state["_summary_mtime"] = mtime
        st.rerun(scope="app")


_watch_for_new_runs()
state = summary["squad_state"]
gws = summary["gws"]
gw = summary["next_event"]["id"]
deadline = pd.Timestamp(summary["next_event"]["deadline"])
names = proj["web_name"].to_dict()
plans = summary["plans"]
main_label = "recommended" if "recommended" in plans else ("h8" if "h8" in plans else next(iter(plans)))
main = plans[main_label]
g0 = main["gw_plans"][0]
baseline = summary["baseline_no_transfer"]
squad_ids = [p["element"] for p in state["picks"]]
generated = pd.Timestamp(summary["generated_at"])
age_h = (pd.Timestamp(datetime.now(UTC)) - generated).total_seconds() / 3600


def fmt_m(x):
    return f"£{x:.1f}m"


def player_label(pid):
    return f"{names.get(pid, pid)} ({proj.at[pid, 'team_short']})" if pid in proj.index else str(pid)


# ----------------------------------------------------------------------------- header
left, right = st.columns([3, 1])
with left:
    st.title(f"Elite FPL · {state['team_name']}")
    st.caption(f"Manager {state['manager_name']} · entry {state['entry_id']} · model run "
               f"{generated.strftime('%d %b %H:%M')} UTC ({age_h:.1f} h ago)")
with right:
    if st.button("🔄 Refresh data & re-optimise", use_container_width=True, disabled=RF.is_running()):
        run_pipeline()
    if age_h > 6:
        st.warning("The older tabs below use a model run that is over 6 hours old. The decision banner at the top (one-click analysis) is judged separately by its own state and age; refresh these tabs only if you use them.")
refresh_panel()

tabs = st.tabs(["Overview", "Optimal XI", "Transfers", "Player rankings", "Captaincy", "5-GW planner",
                "Backtesting", "Data quality", "Challenger & solver"])

# ----------------------------------------------------------------------------- overview
with tabs[0]:
    hrs = (deadline - pd.Timestamp(datetime.now(UTC))).total_seconds() / 3600
    c = st.columns(6)
    c[0].metric("Next gameweek", f"GW{gw}")
    c[1].metric("Deadline (UTC)", deadline.strftime("%a %d %b %H:%M"))
    c[1].caption(f"⏱ {hrs:.1f} h left" if hrs > 0 else "Deadline passed")
    c[2].metric("Overall points", f"{state['overall_points']:,}")
    c[3].metric("Overall rank", f"{state['overall_rank']:,}" if state["overall_rank"] else "-")
    c[4].metric("Bank", fmt_m(state["bank"] / 10))
    c[5].metric("Free transfers", f"{state['free_transfers']}")
    c[5].caption("derived from public transfer history")
    chips = [ch for ch in state["chips"] if ch["available_now"]]
    st.markdown("**Chips available now:** " + " ".join(
        f"<span class='badge'>{ch['label']} (until GW{ch['stop_event']})</span>" for ch in chips), unsafe_allow_html=True)

    st.subheader(f"Recommended action for GW{gw}")
    xp_before = baseline[str(gw)]["xp"]
    xp_after = g0["xp_lineup"]
    a, b, cc, d = st.columns(4)
    a.metric(f"GW{gw} xP without transfers", f"{xp_before:.1f}")
    b.metric(f"GW{gw} xP with plan", f"{xp_after:.1f}", f"{xp_after - xp_before:+.1f}")
    h8_base = sum(baseline[str(g)]["xp"] for g in main["gws"])
    h8_plan = sum(p["xp_lineup"] for p in main["gw_plans"])
    cc.metric(f"{main['horizon']}-GW xP (no transfers ever)", f"{h8_base:.1f}")
    d.metric(f"{main['horizon']}-GW xP (optimal plan)", f"{h8_plan:.1f}", f"{h8_plan - h8_base:+.1f}")
    if g0["transfers_in"]:
        rows = []
        for o, i in pair_transfers(g0["transfers_out"], g0["transfers_in"], proj):
            rows.append({"Sell": player_label(o), "Sell price": fmt_m(next(p["selling_price"] for p in state["picks"] if p["element"] == o) / 10),
                         "Buy": player_label(i), "Buy price": fmt_m(proj.at[i, "price"]),
                         f"Δ xP GW{gw}": proj.at[i, f"{gw}_Pts"] - proj.at[o, f"{gw}_Pts"],
                         f"Δ xP {main['horizon']} GW": sum(proj.at[i, f"{g}_Pts"] - proj.at[o, f"{g}_Pts"] for g in main["gws"])})
        st.dataframe(pd.DataFrame(rows).style.format({f"Δ xP GW{gw}": "{:+.2f}", f"Δ xP {main['horizon']} GW": "{:+.2f}"}),
                     hide_index=True, use_container_width=True)
    else:
        st.info("Recommendation: no transfers this week (roll the free transfer).")
    st.markdown(f"**Captain:** {player_label(g0['captain'])} · **Vice:** {player_label(g0['vice_captain'])} · "
                f"**Chip:** {g0['chip'] or 'none'} · **Hits:** {g0['hits']} · **Bank after:** {fmt_m(g0['itb_after'])}")

    hist = pd.DataFrame(state["history"])
    if not hist.empty:
        h1, h2 = st.columns(2)
        fig = go.Figure(go.Bar(x=hist["event"], y=hist["points"], marker_color=C["blue"], name="GW points",
                               hovertemplate="GW%{x}: %{y} pts<extra></extra>"))
        fig.update_layout(title="Points per gameweek", height=300, margin=dict(l=10, r=10, t=40, b=10),
                          xaxis_title="Gameweek", yaxis_title="Points", bargap=0.35)
        h1.plotly_chart(fig, use_container_width=True)
        fig = go.Figure(go.Scatter(x=hist["event"], y=hist["overall_rank"], mode="lines+markers",
                                   line=dict(color=C["orange"], width=2), marker=dict(size=8), name="Overall rank",
                                   hovertemplate="GW%{x}: rank %{y:,}<extra></extra>"))
        fig.update_layout(title="Overall rank (lower is better)", height=300, margin=dict(l=10, r=10, t=40, b=10),
                          xaxis_title="Gameweek", yaxis_autorange="reversed", yaxis_tickformat=",")
        h2.plotly_chart(fig, use_container_width=True)

# ----------------------------------------------------------------------------- pitch
def pitch_figure(lineup, bench, captain, vice, gwk, title):
    fig = go.Figure()
    W, H = 100, 110
    line = dict(color="rgba(255,255,255,0.45)", width=2)
    fig.add_shape(type="rect", x0=0, y0=0, x1=W, y1=H, fillcolor="#2f6b3a", line=line, layer="below")
    for y0, y1 in ((0, 14), (H - 12, H)):
        fig.add_shape(type="rect", x0=25, y0=y0, x1=75, y1=y1, line=line, layer="below")
    fig.add_shape(type="line", x0=0, y0=H / 2, x1=W, y1=H / 2, line=line, layer="below")
    fig.add_shape(type="circle", x0=43, y0=H / 2 - 6, x1=57, y1=H / 2 + 6, line=line, layer="below")
    rows_y = {1: 9, 2: 34, 3: 72, 4: 90}
    xs, ys, texts, hovers, colors = [], [], [], [], []
    for et in (1, 2, 3, 4):
        group = sorted([p for p in lineup if proj.at[p, "element_type"] == et], key=lambda p: -proj.at[p, f"{gwk}_Pts"])
        n = len(group)
        for k, p in enumerate(group):
            xs.append((k + 1) * W / (n + 1))
            ys.append(rows_y[et])
            tag = " (C)" if p == captain else " (V)" if p == vice else ""
            mult = 2 if p == captain else 1
            texts.append(f"<b>{names[p]}{tag}</b><br>{proj.at[p, 'team_short']} · {proj.at[p, f'{gwk}_Pts'] * mult:.1f}")
            hovers.append(f"{names[p]} ({proj.at[p, 'team_short']}, {POS[int(proj.at[p, 'element_type'])]})<br>"
                          f"xP {proj.at[p, f'{gwk}_Pts']:.2f} · xMins {proj.at[p, f'{gwk}_xMins']:.0f}<br>"
                          f"£{proj.at[p, 'price']:.1f}m")
            colors.append(C["yellow"] if p == captain else C["blue"])
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="markers+text", text=texts, textposition="bottom center",
                             textfont=dict(color="white", size=12), hovertext=hovers, hoverinfo="text",
                             marker=dict(size=26, color=colors, line=dict(color="white", width=2))))
    fig.update_layout(title=title, height=660, margin=dict(l=0, r=0, t=40, b=0), showlegend=False,
                      xaxis=dict(visible=False, range=[0, W]), yaxis=dict(visible=False, range=[-2, H + 6]),
                      plot_bgcolor="#2f6b3a")
    return fig


with tabs[1]:
    mode = st.radio("Squad", ["Recommended (after transfers)", "Current squad, no transfers"], horizontal=True)
    if mode.startswith("Recommended"):
        lu, be, cap, vc = g0["lineup"], g0["bench"], g0["captain"], g0["vice_captain"]
        total = g0["xp_lineup"]
    else:
        bl = baseline[str(gw)]
        lu, be, cap, vc, total = bl["lineup"], bl["bench"], bl["captain"], bl["vice_captain"], bl["xp"]
    p1, p2 = st.columns([3, 1])
    nd = sum(proj.at[p, "element_type"] == 2 for p in lu)
    nm = sum(proj.at[p, "element_type"] == 3 for p in lu)
    nf = sum(proj.at[p, "element_type"] == 4 for p in lu)
    p1.plotly_chart(pitch_figure(lu, be, cap, vc, gw, f"GW{gw} · {nd}-{nm}-{nf} · expected {total:.1f} pts (captain doubled)"),
                    use_container_width=True)
    with p2:
        st.markdown("**Bench order**")
        for k, p in enumerate(be):
            st.markdown(f"{'GK' if k == 0 else k}. {player_label(p)} - {proj.at[p, f'{gw}_Pts']:.2f} xP")
        st.markdown("---")
        st.markdown(f"**Captain:** {player_label(cap)}  \n**Vice-captain:** {player_label(vc)}")
        st.caption("Formation and bench order are solved exactly by the MILP (legal formations only). "
                   "The bench is ordered by expected auto-sub value.")

# ----------------------------------------------------------------------------- transfers
with tabs[2]:
    st.subheader("Strategy by planning horizon")
    rows = []
    for lbl, p in plans.items():
        f0 = p["gw_plans"][0]
        chips_used = ", ".join(f"{x['chip']} GW{x['gw']}" for x in p["gw_plans"] if x["chip"]) or "-"
        rows.append({"Plan": lbl, "Horizon (GW)": p["horizon"],
                     f"GW{gw} sells": ", ".join(f0["transfers_out_names"]) or "-",
                     f"GW{gw} buys": ", ".join(f0["transfers_in_names"]) or "-",
                     "Hits": f0["hits"], "Captain": f0["captain_name"], "Chips": chips_used,
                     f"GW{gw} xP": f0["xp_lineup"], "Horizon xP": sum(x["xp_lineup"] for x in p["gw_plans"]),
                     "Objective": p["objective"], "Solve s": p["solve_seconds"],
                     "Legal": "✅" if summary["validation"][lbl]["ok"] else "❌"})
    st.dataframe(pd.DataFrame(rows).style.format({f"GW{gw} xP": "{:.1f}", "Horizon xP": "{:.1f}", "Objective": "{:.1f}",
                                                  "Solve s": "{:.0f}"}), hide_index=True, use_container_width=True)
    st.caption("Objective = decayed expected points (decay 0.9/GW) minus hits plus the value of banked free transfers "
               "and money in the bank (open-fpl-solver formulation). The chips_* plans may use WC/FH/BB/TC up to GW19 (undiscounted); "
               "its edge is shown for information - compare it with the no-chip plans before activating any chip.")
    if sens:
        st.subheader("Robustness: how often each move appears when projections are perturbed")
        s1, s2 = st.columns(2)
        fin = pd.Series(sens["in_freq"]).head(12)
        fig = go.Figure(go.Bar(x=fin.values, y=fin.index, orientation="h", marker_color=C["blue"],
                               hovertemplate="%{y}: bought in %{x:.0%} of re-solves<extra></extra>"))
        fig.update_layout(title=f"Buys (n={sens['n']} re-solves)", height=380, xaxis_tickformat=".0%",
                          yaxis_autorange="reversed", margin=dict(l=10, r=10, t=40, b=10))
        s1.plotly_chart(fig, use_container_width=True)
        fout = pd.Series(sens["out_freq"]).head(12)
        fig = go.Figure(go.Bar(x=fout.values, y=fout.index, orientation="h", marker_color=C["orange"],
                               hovertemplate="%{y}: sold in %{x:.0%} of re-solves<extra></extra>"))
        fig.update_layout(title="Sells", height=380, xaxis_tickformat=".0%", yaxis_autorange="reversed",
                          margin=dict(l=10, r=10, t=40, b=10))
        s2.plotly_chart(fig, use_container_width=True)
    st.subheader("Best replacements for each squad player")
    bank = state["bank"] / 10
    pick_sell = {p["element"]: p["selling_price"] / 10 for p in state["picks"]}
    horizon_sel = st.select_slider("Horizon for comparison", options=[1, 3, 5, 8], value=5)
    cols = [f"{g}_Pts" for g in gws[:horizon_sel]]
    proj["_h"] = proj[cols].sum(axis=1)
    out_rows = []
    for pid in squad_ids:
        budget = pick_sell[pid] + bank
        et = proj.at[pid, "element_type"]
        cand = proj[(proj["element_type"] == et) & (proj["price"] <= budget + 1e-9) & (~proj.index.isin(squad_ids))]
        top = cand.sort_values("_h", ascending=False).head(3)
        out_rows.append({"Player": player_label(pid), "Sell": fmt_m(pick_sell[pid]), f"xP next {horizon_sel}": proj.at[pid, "_h"],
                         "Best alternatives (xP gain)": ", ".join(f"{names[i]} {fmt_m(proj.at[i, 'price'])} ({proj.at[i, '_h'] - proj.at[pid, '_h']:+.1f})"
                                                                for i in top.index)})
    st.dataframe(pd.DataFrame(out_rows).style.format({f"xP next {horizon_sel}": "{:.1f}"}), hide_index=True,
                 use_container_width=True)
    st.caption("Single-player swaps within budget (selling price + bank). Club limits are not checked here; "
               "the optimiser above enforces every rule.")

# ----------------------------------------------------------------------------- rankings
with tabs[3]:
    f1, f2, f3, f4 = st.columns(4)
    pos_sel = f1.multiselect("Position", ["GKP", "DEF", "MID", "FWD"], default=["GKP", "DEF", "MID", "FWD"])
    max_price = f2.slider("Max price (£m)", 3.5, 16.0, 16.0, 0.5)
    hz = f3.select_slider("Sort by horizon", options=[1, 3, 5, 8], value=5)
    min_start = f4.slider("Min start probability", 0.0, 1.0, 0.3, 0.05)
    t = proj.copy()
    t["Pos"] = t["element_type"].map(POS)
    for h in (1, 3, 5, 8):
        t[f"xP {h}GW"] = t[[f"{g}_Pts" for g in gws[:h]]].sum(axis=1)
    t["xP/£m (5GW)"] = t["xP 5GW"] / t["price"]
    nf = detail[detail["event"].isin(gws[:5])].copy()
    tshort = players.drop_duplicates("team").set_index("team")["team_short"].to_dict()
    nf["fx"] = nf["opp"].map(tshort) + np.where(nf["is_home"] == 1, "(H)", "(a)")
    fx_str = nf.sort_values("kickoff_time").groupby("player_id")["fx"].apply(lambda s: " ".join(s.head(5)))
    t["Next 5"] = fx_str.reindex(t.index).fillna("")
    t = t[t["Pos"].isin(pos_sel) & (t["price"] <= max_price) & (t["p_start"] >= min_start)]
    t = t.sort_values(f"xP {hz}GW", ascending=False)
    show = t[["web_name", "team_short", "Pos", "price", "xP 1GW", "xP 3GW", "xP 5GW", "xP 8GW", "xP/£m (5GW)", "p_start",
              "xg90", "xa90", "dc90", "selected_by_percent", "status", "Next 5"]].rename(columns={
        "web_name": "Player", "team_short": "Club", "price": "£m", "p_start": "P(start)", "xg90": "xG/90",
        "xa90": "xA/90", "dc90": "DefCon/90", "selected_by_percent": "Own %", "status": "Status"})
    show.insert(0, "Rank", range(1, len(show) + 1))
    st.dataframe(show.style.format({"£m": "{:.1f}", "xP 1GW": "{:.2f}", "xP 3GW": "{:.1f}", "xP 5GW": "{:.1f}",
                                    "xP 8GW": "{:.1f}", "xP/£m (5GW)": "{:.2f}", "P(start)": "{:.0%}", "xG/90": "{:.2f}",
                                    "xA/90": "{:.2f}", "DefCon/90": "{:.1f}", "Own %": "{:.1f}"}),
                 hide_index=True, use_container_width=True, height=620)
    st.caption("xG/xA/DefCon per 90 are shrunk estimates (this season, recency-weighted + half-weighted last season + "
               "price/position prior). P(start) is conditional on being available.")

# ----------------------------------------------------------------------------- captaincy
with tabs[4]:
    if captaincy is not None and not captaincy.empty:
        cp = captaincy.copy()
        cp["label"] = cp["web_name"]
        fig = go.Figure()
        fig.add_trace(go.Bar(x=cp["label"], y=cp["xP"], marker_color=C["blue"], name="Expected points",
                             customdata=np.c_[cp["p10"], cp["p90"], cp["p_haul"], cp["p_blank"], cp["p_best"]],
                             hovertemplate="%{x}<br>xP %{y:.2f}<br>10th-90th pct: %{customdata[0]:.0f}-%{customdata[1]:.0f}"
                                           "<br>P(10+ pts) %{customdata[2]:.0%}<br>P(≤2 pts) %{customdata[3]:.0%}"
                                           "<br>P(top scorer of group) %{customdata[4]:.0%}<extra></extra>"))
        fig.add_trace(go.Scatter(x=cp["label"], y=cp["p90"], mode="markers", marker=dict(size=10, color=C["orange"],
                                 symbol="line-ew-open", line=dict(width=3)), name="90th percentile (upside)",
                                 hovertemplate="%{x}: 90th pct %{y:.0f}<extra></extra>"))
        fig.update_layout(title=f"GW{gw} captain candidates (single-player points, before doubling)", height=440,
                          margin=dict(l=10, r=10, t=40, b=10), yaxis_title="Points", bargap=0.4,
                          legend=dict(orientation="h", y=-0.15, x=0))
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(cp[["web_name", "xP", "captain_ev", "sd", "p10", "p90", "p_haul", "p_blank", "p_best"]].rename(columns={
            "web_name": "Player", "captain_ev": "Captain EV (x2)", "sd": "SD", "p10": "P10", "p90": "P90",
            "p_haul": "P(10+)", "p_blank": "P(≤2)", "p_best": "P(best in group)"}).style.format({
                "xP": "{:.2f}", "Captain EV (x2)": "{:.2f}", "SD": "{:.2f}", "P10": "{:.0f}", "P90": "{:.0f}",
                "P(10+)": "{:.0%}", "P(≤2)": "{:.0%}", "P(best in group)": "{:.0%}"}), hide_index=True,
            use_container_width=True)
        st.caption("Monte Carlo (20,000 draws) from the model's own minutes, goal, assist, clean-sheet, DefCon and "
                   "bonus rates; team goals against are shared within a club so clean sheets are correlated.")
    else:
        st.info("Captaincy simulation not available in this run.")

# ----------------------------------------------------------------------------- planner
with tabs[5]:
    def plan_rows(plan, n=5):
        out = []
        for x in plan["gw_plans"][:n]:
            out.append({"GW": x["gw"], "Chip": x["chip"] or "-", "Sell": ", ".join(x["transfers_out_names"]) or "-",
                        "Buy": ", ".join(x["transfers_in_names"]) or "-", "FT available": x["free_transfers"],
                        "Hits": x["hits"], "Captain": x["captain_name"], "Vice": x["vice_captain_name"],
                        "Lineup xP": x["xp_lineup"], "Bank after": x["itb_after"],
                        "No-transfer xP": baseline[str(x["gw"])]["xp"]})
        return pd.DataFrame(out).style.format({"Lineup xP": "{:.1f}", "Bank after": "£{:.1f}m", "No-transfer xP": "{:.1f}"})

    st.subheader("Five-gameweek strategy (recommended path)")
    st.dataframe(plan_rows(main), hide_index=True, use_container_width=True)
    st.caption(f"First five gameweeks of the recommended {main['horizon']}-GW plan. Only GW{gw} is acted on now; "
               "later weeks are re-optimised every run as news and prices change.")
    if "h5" in plans:
        with st.expander("Alternative: pure 5-GW-horizon optimum"):
            st.dataframe(plan_rows(plans["h5"]), hide_index=True, use_container_width=True)
            st.caption(f"Objective {plans['h5']['objective']:.1f} under a 5-GW horizon. Differences from the recommended "
                       "path are near-ties between equivalent players; see the Transfers tab robustness charts.")
    chip_plans = {k: v for k, v in plans.items() if k.startswith("chips")}
    if chip_plans:
        st.subheader("Chip opportunities (first-half chips expire after GW19)")
        rows = []
        for k, cp in chip_plans.items():
            nm = "nochip11_full" if (k == "chips_wc" and "nochip11_full" in plans) else "nochip11"  # like-for-like pool
            base_obj = plans[nm]["objective"] if nm in plans else None
            used = [f"{x['chip']} GW{x['gw']}" for x in cp["gw_plans"] if x["chip"]]
            gain = (cp["objective"] - base_obj) if base_obj is not None else np.nan
            # Not using a chip is always feasible, so a negative gain proves the solve stopped before optimality.
            converged = not (base_obj is not None and gain < -0.5)
            rows.append({"Chip solve": k.replace("chips_", "").upper(),
                         "Best timing": (", ".join(used) or "not worth using") if converged else "not converged - rerun",
                         "Objective": cp["objective"], "Gain vs no chips": gain if converged else np.nan})
        st.dataframe(pd.DataFrame(rows).style.format({"Objective": "{:.1f}", "Gain vs no chips": "{:+.1f}"}),
                     hide_index=True, use_container_width=True)
        st.caption("Undiscounted 11-GW solves to GW19, each compared with the same-horizon no-chip plan. Gains under "
                   "~5 points are within model and solver noise. Chips are never activated automatically.")
        rec_bench = {x["gw"]: x["bench"] for x in main["gw_plans"]}
        rec_cap = {x["gw"]: x["captain"] for x in main["gw_plans"]}
        bb = []
        for g in gws:
            bench = rec_bench.get(g, baseline[str(g)]["bench"])
            cap = rec_cap.get(g, baseline[str(g)]["captain"])
            bb.append({"GW": g, "Bench Boost value (bench xP, recommended squad)": sum(proj.at[p, f"{g}_Pts"] for p in bench),
                       "Triple Captain value (captain xP)": proj.at[cap, f"{g}_Pts"], "Captain": names[cap]})
        st.dataframe(pd.DataFrame(bb).style.format({"Bench Boost value (bench xP, recommended squad)": "{:.1f}",
                                                    "Triple Captain value (captain xP)": "{:.1f}"}),
                     hide_index=True, use_container_width=True)
    st.subheader("Fixture outlook (model expected goals for / against)")
    lens = st.radio("Lens", ["Attack (xG for)", "Defence (xG against)"], horizontal=True)
    tf = detail.drop_duplicates(["fixture", "team"])
    tf = tf[tf["event"].isin(gws[:8])]
    tshort = players.drop_duplicates("team").set_index("team")["team_short"].to_dict()
    val = "lam_for" if lens.startswith("Attack") else "lam_against"
    piv = tf.groupby(["team", "event"])[val].sum().unstack().reindex(columns=gws[:8])
    lab = tf.assign(lbl=tf["opp"].map(tshort) + np.where(tf["is_home"] == 1, " (H)", " (a)")).groupby(["team", "event"])[
        "lbl"].apply(" + ".join).unstack().reindex(columns=gws[:8])
    order = piv.mean(axis=1).sort_values(ascending=not lens.startswith("Attack")).index
    piv, lab = piv.loc[order], lab.loc[order]
    scale = [[0, "#cde2fb"], [0.5, "#5598e7"], [1, "#104281"]] if lens.startswith("Attack") else \
        [[0, "#104281"], [0.5, "#5598e7"], [1, "#cde2fb"]]
    fig = go.Figure(go.Heatmap(z=piv.values, x=[f"GW{g}" for g in piv.columns], y=[tshort[t] for t in piv.index],
                               text=lab.values, texttemplate="%{text}", colorscale=scale,
                               hovertemplate="%{y} %{x}: %{text}<br>" + ("xG for" if val == "lam_for" else "xG against") +
                                             " %{z:.2f}<extra></extra>", xgap=2, ygap=2))
    fig.update_layout(height=640, margin=dict(l=10, r=10, t=10, b=10), yaxis_autorange="reversed")
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Darker = better for that lens (more expected goals scored, or fewer conceded). Sorted by average.")

# ----------------------------------------------------------------------------- backtest
with tabs[6]:
    mpath = BT_DIR / "metrics.json"
    if mpath.exists():
        bt = json.loads(mpath.read_text())
        st.subheader("Out-of-sample forecast accuracy (walk-forward)")
        st.caption(bt.get("description", ""))
        m = pd.DataFrame(bt["overall"])
        st.dataframe(m, hide_index=True, use_container_width=True)
        if (BT_DIR / "by_gw.parquet").exists():
            bg = pd.read_parquet(BT_DIR / "by_gw.parquet")
            fig = go.Figure()
            bg = bg[bg["model"].isin(["ensemble", "structural", "ppg", "last5"])]
            for k, (model, g) in enumerate(bg.groupby("model", sort=False)):
                fig.add_trace(go.Scatter(x=g["key"], y=g["mae"], mode="lines+markers", name=model,
                                         line=dict(width=2, color=list(C.values())[k]), marker=dict(size=8),
                                         hovertemplate=model + " %{x}: MAE %{y:.3f}<extra></extra>"))
            fig.update_layout(title="MAE by gameweek (lower is better)", height=360, margin=dict(l=10, r=10, t=40, b=10),
                              legend=dict(orientation="h", y=1.1))
            st.plotly_chart(fig, use_container_width=True)
        if (BT_DIR / "calibration.parquet").exists():
            cal = pd.read_parquet(BT_DIR / "calibration.parquet")
            fig = go.Figure()
            mx = float(max(cal["pred"].max(), cal["act"].max())) + 0.5
            fig.add_trace(go.Scatter(x=[0, mx], y=[0, mx], mode="lines", line=dict(color=C["muted"], dash="dot", width=2),
                                     name="perfect calibration", hoverinfo="skip"))
            fig.add_trace(go.Scatter(x=cal["pred"], y=cal["act"], mode="markers+lines", marker=dict(size=10, color=C["blue"]),
                                     line=dict(color=C["blue"], width=2), name="model", customdata=cal["n"],
                                     hovertemplate="predicted %{x:.2f} → actual %{y:.2f} (n=%{customdata})<extra></extra>"))
            fig.update_layout(title="Calibration: mean actual vs predicted points (binned)", height=380,
                              xaxis_title="Predicted xP", yaxis_title="Actual points", margin=dict(l=10, r=10, t=40, b=10))
            st.plotly_chart(fig, use_container_width=True)
        pp = bt.get("policy_paired")
        if pp:
            diffs = pp["mean_points_per_gw_difference"]
            st.markdown(f"**Policy simulation, paired over {pp['paths']} season paths:** ensemble minus "
                        + ", ".join(f"{k.replace('ensemble_minus_', '')} = {v:+.2f} pts/GW" for k, v in diffs.items())
                        + ". Paths where the ensemble scored more: "
                        + ", ".join(f"{k}: {v}/{pp['paths']}" for k, v in pp["paths_where_ensemble_scored_more"].items()))
        for extra in ("captaincy", "policy"):
            if extra in bt:
                st.subheader({"captaincy": "Captaincy back-test", "policy": "Simulated season (transfer policy) back-test"}[extra])
                st.dataframe(pd.DataFrame(bt[extra]), hide_index=True, use_container_width=True)
        if bt.get("notes"):
            st.markdown("\n".join(f"- {n}" for n in bt["notes"]))
    else:
        st.info("No back-test results yet. Run `elitefpl backtest`.")

# ----------------------------------------------------------------------------- data quality
with tabs[7]:
    dq = summary["data_quality"]
    a, b, c3, d = st.columns(4)
    a.metric("Players in game", dq["n_players"])
    b.metric("Player-match rows", f"{dq['n_player_gw_rows']:,}")
    c3.metric("Flagged (injury/doubt/left)", dq["flagged_players"])
    d.metric("Latest finished GW", dq["latest_finished_event"])
    d.caption("data checked" if dq["data_checked_latest"] else "provisional data")
    st.subheader("Sources")
    st.dataframe(pd.DataFrame([{"Source": k, **(v if isinstance(v, dict) else {"value": v})}
                               for k, v in dq["sources"].items()]).astype(str), hide_index=True,
                 use_container_width=True)
    if summary.get("solve_failures"):
        st.error("Some optimisation runs did not finish and are omitted: " + "; ".join(summary["solve_failures"]))
    st.subheader("Plan validation (independent legality checker)")
    st.dataframe(pd.DataFrame([{"Plan": k, "Legal": "✅" if v["ok"] else "❌", "Errors": "; ".join(v["errors"]) or "-"}
                               for k, v in summary["validation"].items()]), hide_index=True, use_container_width=True)
    st.subheader("Model limitations")
    st.markdown("\n".join(f"- {x}" for x in dq["limitations"]))
    if dq["warnings"]:
        st.subheader("Warnings")
        st.markdown("\n".join(f"- {x}" for x in dq["warnings"]))
    flagged = players[players["status"] != "a"][["web_name", "team_short", "status", "chance_of_playing_next_round", "news"]]
    st.subheader("Flagged players")
    st.dataframe(flagged.rename(columns={"web_name": "Player", "team_short": "Club", "status": "Status",
                                         "chance_of_playing_next_round": "Chance %", "news": "News"}),
                 hide_index=True, use_container_width=True, height=300)
    st.caption(f"Model parameters: {summary['model_params']}")

# ----------------------------------------------------------------------------- challenger, solver, freshness (Stage 4)
with tabs[8]:
    st.subheader("Freshness")
    rs = RF.read_status()
    f1, f2, f3, f4 = st.columns(4)
    fetched = pd.Timestamp(summary["data_quality"]["fetched_at"])
    f1.metric("Data fetched (UTC)", fetched.strftime("%d %b %H:%M"))
    f2.metric("Model run (UTC)", generated.strftime("%d %b %H:%M"))
    f3.metric("Age of this result", f"{age_h:.1f} h")
    f4.metric("Last refresh", {"ok": "succeeded", "failed": "FAILED", "running": "running", "never": "none yet"}.get(rs.get("state"), "unknown"))
    st.caption("A refresh publishes only after the new run passes validation; if it fails, this page keeps showing the last validated result "
               "(the failure and its reason appear at the top). Projections older than the deadline-minus-hours you care about should be refreshed.")

    st.subheader("Challenger D4 versus the control engine")
    ch = summary.get("challenger")
    if not ch:
        st.info("This result contains no challenger plans. The refresh button runs the D4 challenger; from a terminal use `elitefpl run --challenger D4`.")
    else:
        ci = ch["info"]
        c1, c2, c3b, c4 = st.columns(4)
        c1.metric("Version", ci["version"])
        c1.caption(f"definition hash {ci['definition_hash']}")
        c2.metric("Trained through", f"GW{ci['trained_through_event']}")
        c3b.metric("Latest finished GW", f"GW{ci['latest_finished_event']}")
        c4.metric("Forecasts replaced", f"{ci['values_replaced']:,}")
        if ci.get("stale_by_gameweeks", 0) > 0:
            st.warning(f"The challenger has not learned from the last {ci['stale_by_gameweeks']} finished gameweek(s). Retraining changes the record under "
                       "evaluation, so it is done deliberately, not automatically.")

        def _mv(g):
            return ", ".join(f"{a} → {b}" for a, b in zip(g["transfers_out_names"], g["transfers_in_names"], strict=False)) or "roll"
        rows = []
        for lbl in ("recommended", "h5", "h3", "h1"):
            if lbl in ch["plans"] and lbl in plans:
                cc, pp = ch["plans"][lbl]["gw_plans"][0], plans[lbl]["gw_plans"][0]
                rows.append({"Plan": lbl, "Control move": _mv(pp), "Challenger move": _mv(cc), "Same move": "✅" if _mv(pp) == _mv(cc) else "≠",
                             "Control captain": pp["captain_name"], "Challenger captain": cc["captain_name"],
                             "Control vice": pp["vice_captain_name"], "Challenger vice": cc["vice_captain_name"]})
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
        cr, pr_ = ch["plans"]["recommended"]["gw_plans"][0], plans["recommended"]["gw_plans"][0]
        only_c = sorted(names.get(p, str(p)) for p in set(pr_["lineup"]) - set(cr["lineup"]))
        only_h = sorted(names.get(p, str(p)) for p in set(cr["lineup"]) - set(pr_["lineup"]))
        st.markdown(f"**Starting XI:** {'identical' if not only_c and not only_h else f'only in control: {only_c or chr(8212)}; only in challenger: {only_h or chr(8212)}'}  \n"
                    f"**Bench order:** control {', '.join(names.get(p, str(p)) for p in pr_['bench'])} · challenger {', '.join(names.get(p, str(p)) for p in cr['bench'])}")
        st.caption("The challenger is experimental and is **not** used for the recommendation. A disagreement is not evidence that either model is right; "
                   "they are compared prospectively on realised points (ledger), and a milestone review is not an automatic promotion.")

    st.subheader("Solver diagnostics")
    st.caption(solver_overview(summary))
    srows = []
    for k, p in plans.items():
        d = p.get("solver") or {}
        srows.append({"Plan": k, "Horizon (GW)": p["horizon"], "Seconds": round(p["solve_seconds"], 1), "Objective": round(p["objective"], 2),
                      "What the solver can claim": solver_cell(p),
                      "Relative gap %": (round(100 * d["mip_gap"], 2) if d.get("mip_gap") is not None and d["mip_gap"] < 1e9 else None),
                      "Bound gap (pts)": (round(d["bound_gap_points"], 2) if d.get("bound_gap_points") is not None and d["bound_gap_points"] < 1e9 else None)})
    st.dataframe(pd.DataFrame(srows), hide_index=True, use_container_width=True)
    css = (summary.get("chip_schedule") or {}).get("solver_summary")
    if css:
        st.caption(f"Chip-schedule search: {css['n']} solves - {css['optimal']} proven optimal, {css['within_gap']} within the requested gap, "
                   f"{css['time_limited']} stopped at the time limit.")
    st.caption("'Within gap' means HiGHS stopped because the plan was within the requested relative gap of the best possible objective. "
               "A time-limited plan is the best one found; only its bound gap is guaranteed. Time limits under load can lower the objective of the long chip solves.")
