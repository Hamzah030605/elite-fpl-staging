"""Structural expected-points model ("baseline" engine).

xP(player, fixture) = sum over scoring components of E[points], where every
component is driven by an explicit, inspectable quantity:

* minutes model  -> P(start), P(60+), E[minutes]; availability from FPL status/news
* attacking      -> shrunk per-90 xG / xA rates x fixture multiplier from the team model
* defensive      -> clean-sheet and goals-conceded probabilities from the team model
* goalkeeping    -> saves per 90 x opponent shot-volume multiplier
* defensive contributions -> P(CBIT >= 10 | DEF) / P(CBIRT >= 12 | MID/FWD) via a
  negative-binomial count model fitted on this season's data
* bonus          -> shrunk bonus-per-90 x fixture multiplier
* discipline     -> yellow/red card rates

Per-90 rates are empirical-Bayes shrunk: (this season, recency-weighted) +
(last season, half weight) + (pseudo-minutes at a price/position prior).
All scoring constants come from the live ``game_config.scoring``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime

import numpy as np
import pandas as pd
from scipy import stats

from elitefpl.features.team_strength import TeamModel, fit_team_model, match_table

POS = {1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"}
DC_THRESHOLD = {1: 10**6, 2: 10, 3: 12, 4: 12}  # verified empirically against 2026/27 points
SEASON_PREV = "2025/26"

# Pseudo-minutes for shrinkage (how many minutes of "prior" each rate gets).
PSEUDO_MIN = {"xg": 540, "xa": 540, "bonus": 900, "saves": 360, "yc": 1500, "rc": 6000, "dc": 360, "bps": 900}
RATE_STATS = {
    "xg": "expected_goals", "xa": "expected_assists", "bonus": "bonus", "saves": "saves",
    "yc": "yellow_cards", "rc": "red_cards", "dc": "defensive_contribution",
}


@dataclass
class ModelParams:
    recency_half_life: float = 8.0  # matches
    prev_season_weight: float = 0.5
    start_recent_weight: float = 0.65
    unknown_injury_return_rate: float = 0.25  # per-GW hazard of returning when no date given
    doubt_recovery: float = 0.5  # remaining doubt halves each GW
    xg_weight_team: float = 0.7
    team_half_life: float = 20.0  # matches; weight of team form in the attack/defence model
    # Bookmaker-implied goals weight where odds exist. 0.75 is the best team-level weight (2023/24-2025/26) and gives a
    # small, significant MSE gain, but season policy simulations did not improve (see README) -> off in production.
    market_weight: float = 0.0
    team_alpha: float = 0.02
    max_fixture_mult: float = 2.2
    p_start_cap: float = 0.95  # empirical P(start | started previous 3) = 0.86 before news is applied


@dataclass
class Projection:
    gws: list[int]
    players: pd.DataFrame  # one row per player with {gw}_Pts / {gw}_xMins and metadata
    detail: pd.DataFrame  # one row per (player, fixture) with component breakdown
    team_model: TeamModel
    params: ModelParams
    generated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def pts_cols(self) -> list[str]:
        return [f"{g}_Pts" for g in self.gws]


# ----------------------------------------------------------------------------- helpers

def _expected_floor_div(lam: np.ndarray, k: int, max_n: int = 40) -> np.ndarray:
    """E[floor(X / k)] for X ~ Poisson(lam), vectorised."""
    lam = np.asarray(lam, dtype=float)
    n = np.arange(max_n)[:, None]
    pmf = stats.poisson.pmf(n, lam[None, :])
    return (np.floor(n / k) * pmf).sum(axis=0)


def _nb_tail(mean: np.ndarray, r: float, threshold: np.ndarray) -> np.ndarray:
    """P(X >= threshold) for X ~ NegBin(mean, dispersion r)."""
    mean = np.clip(np.asarray(mean, dtype=float), 1e-6, None)
    p = r / (r + mean)
    return stats.nbinom.sf(np.asarray(threshold) - 1, r, p)


def _parse_return_date(news: str, now: datetime) -> datetime | None:
    if not news:
        return None
    m = re.search(r"(?:Expected back|until|back)\s+(\d{1,2})\s+([A-Z][a-z]{2})", news)
    if not m:
        return None
    try:
        d = datetime.strptime(f"{m.group(1)} {m.group(2)} {now.year}", "%d %b %Y").replace(tzinfo=UTC)
    except ValueError:
        return None
    if d < now - pd.Timedelta(days=180):
        d = d.replace(year=now.year + 1)
    return d


def availability_matrix(players: pd.DataFrame, events: pd.DataFrame, gws: list[int], params: ModelParams,
                        now: datetime | None = None) -> pd.DataFrame:
    """P(available) for each player x GW, from status / chance_of_playing / news text."""
    now = now or datetime.now(UTC)
    deadlines = events.set_index("id")["deadline_time"].to_dict()
    out = {}
    for row in players.itertuples():
        status = row.status
        chance = row.chance_of_playing_next_round
        chance = np.nan if chance is None else chance
        news = row.news or ""
        ret = _parse_return_date(news, now)
        probs = []
        for k, gw in enumerate(gws):
            if not row.can_select or status in ("u", "n"):
                p = 0.0
            elif status == "a":
                p = 1.0 if np.isnan(chance) else chance / 100.0
            elif ret is not None:
                dl = deadlines.get(gw)
                p = 0.0 if (dl is not None and dl < ret) else 0.75 if (dl is not None and dl < ret + pd.Timedelta(days=7)) else 0.95
            elif status == "s":
                p = 0.0 if k == 0 else 1.0
            elif status == "d":
                c = 0.5 if np.isnan(chance) else chance / 100.0
                p = 1 - (1 - c) * (params.doubt_recovery ** k)
            elif status == "i":
                c = 0.0 if np.isnan(chance) else chance / 100.0
                if c > 0:
                    p = 1 - (1 - c) * (params.doubt_recovery ** k)
                else:  # injured, unknown return: geometric return hazard
                    p = 0.0 if k == 0 else 1 - (1 - params.unknown_injury_return_rate) ** k
            else:
                p = 1.0 if np.isnan(chance) else chance / 100.0
            probs.append(min(max(p, 0.0), 1.0))
        out[row.id] = probs
    return pd.DataFrame.from_dict(out, orient="index", columns=gws)


# ----------------------------------------------------------------------------- minutes

def _likely_absences(starts: np.ndarray, mins: np.ndarray, max_run: int = 2) -> np.ndarray:
    """Flag zero-minute matches that look like unavailability rather than selection.

    A regular starter (>= 3 of the previous 4 available matches started) who then
    records 0 minutes - not even a substitute appearance - was far more often
    injured, ill or suspended than dropped. Only the first ``max_run`` matches of
    such a run are excluded; longer runs are treated as genuine loss of place
    (a long injury would be visible in the live status/news instead).
    """
    n = len(starts)
    absent = np.zeros(n, dtype=bool)
    run = 0
    for i in range(n):
        if mins[i] > 0:
            run = 0
            continue
        prior = [j for j in range(i - 1, -1, -1) if not absent[j]][:4]
        regular = len(prior) >= 3 and starts[prior].sum() >= 3
        if regular and run < max_run:
            absent[i] = True
        run += 1  # consecutive zero-minute matches
    return absent


def minutes_model(player_gw: pd.DataFrame, players: pd.DataFrame, past: pd.DataFrame, params: ModelParams,
                  as_of_event: int | None = None, prev_season: str = SEASON_PREV) -> pd.DataFrame:
    """Per-player P(start), P(60+ | start), E[min | start], P(sub-app | no start), E[min | sub]."""
    pg = player_gw if as_of_event is None else player_gw[player_gw["event"] < as_of_event]
    pg = pg.sort_values(["player_id", "kickoff_time"])
    res = []
    prev = past[past["season_name"] == prev_season].set_index("player_id") if not past.empty else pd.DataFrame()
    for pid, g in pg.groupby("player_id"):
        n = len(g)
        age = np.arange(n)[::-1]
        w = 0.5 ** (age / params.recency_half_life)
        starts = (g["starts"].to_numpy() > 0).astype(float)
        mins = g["minutes"].to_numpy(dtype=float)
        sub = ((mins > 0) & (starts == 0)).astype(float)
        absent = _likely_absences(starts, mins)
        avail_w = np.where(absent, 0.0, 1.0)
        recent_w = 0.7 ** age * avail_w
        w_av = w * avail_w
        p_recent = (recent_w * starts).sum() / recent_w.sum() if recent_w.sum() > 0 else 0.0
        p_season = (w_av * starts).sum() / w_av.sum() if w_av.sum() > 0 else 0.0
        p_start = params.start_recent_weight * p_recent + (1 - params.start_recent_weight) * p_season
        if pid in prev.index and n < 6:
            ps = prev.loc[pid]
            prev_rate = min(float(ps.get("starts", 0) or 0) / 38.0, 1.0)
            k = (6 - n) / 6
            p_start = (1 - 0.5 * k) * p_start + 0.5 * k * prev_rate
        st_mins = mins[starts == 1]
        st_w = w[starts == 1]
        m_start = (np.sum(st_w * st_mins) + 3 * 82) / (np.sum(st_w) + 3)
        s60 = (np.sum(st_w * (st_mins >= 60)) + 3 * 0.85) / (np.sum(st_w) + 3)
        nst_w = w[starts == 0]
        q_sub = (np.sum(nst_w * sub[starts == 0]) + 1 * 0.3) / (np.sum(nst_w) + 1)
        sb_mins = mins[sub == 1]
        m_sub = (np.sum(w[sub == 1] * sb_mins) + 2 * 20) / (np.sum(w[sub == 1]) + 2)
        p_start = min(p_start, params.p_start_cap)
        res.append({"player_id": pid, "p_start": p_start, "s60": s60, "m_start": m_start,
                    "q_sub": q_sub, "m_sub": m_sub, "n_team_matches": n,
                    "season_minutes": mins.sum(), "season_starts": starts.sum()})
    mm = pd.DataFrame(res).set_index("player_id") if res else pd.DataFrame()
    # Players with no rows this season (new signings / never registered): conservative prior.
    missing = players.loc[~players["id"].isin(mm.index), "id"]
    if len(missing):
        fill = pd.DataFrame({"p_start": 0.10, "s60": 0.85, "m_start": 80.0, "q_sub": 0.2, "m_sub": 20.0,
                             "n_team_matches": 0, "season_minutes": 0.0, "season_starts": 0.0}, index=missing.values)
        for pid in missing:
            if pid in prev.index:
                fill.loc[pid, "p_start"] = min(float(prev.loc[pid].get("starts", 0) or 0) / 38.0, 0.9) * 0.6
        mm = pd.concat([mm, fill])
    return mm


# ----------------------------------------------------------------------------- rates

def _price_prior(df: pd.DataFrame, stat: str, min_minutes: float = 450) -> dict[int, tuple[float, float]]:
    """Per-position linear prior rate90 = a + b * price, fitted on players with enough minutes."""
    out = {}
    for et in (1, 2, 3, 4):
        s = df[(df["element_type"] == et) & (df["tot_min"] >= min_minutes)]
        if len(s) < 8:
            out[et] = (float((df.loc[df["element_type"] == et, f"tot_{stat}"].sum() * 90) /
                             max(df.loc[df["element_type"] == et, "tot_min"].sum(), 1)), 0.0)
            continue
        y = 90 * s[f"tot_{stat}"] / s["tot_min"]
        X = np.c_[np.ones(len(s)), s["price"]]
        wts = np.sqrt(s["tot_min"])
        coef, *_ = np.linalg.lstsq(X * wts.to_numpy()[:, None], y.to_numpy() * wts.to_numpy(), rcond=None)
        out[et] = (float(coef[0]), float(coef[1]))
    return out


def player_rates(player_gw: pd.DataFrame, players: pd.DataFrame, past: pd.DataFrame, params: ModelParams,
                 as_of_event: int | None = None, prev_season: str = SEASON_PREV) -> pd.DataFrame:
    pg = player_gw if as_of_event is None else player_gw[player_gw["event"] < as_of_event]
    pg = pg.sort_values(["player_id", "kickoff_time"]).copy()
    pg["age"] = pg.groupby("player_id").cumcount(ascending=False)
    pg["w"] = 0.5 ** (pg["age"] / params.recency_half_life)
    agg = {"cur_min": ("wmin", "sum")}
    pg["wmin"] = pg["w"] * pg["minutes"]
    for key, col in RATE_STATS.items():
        pg[f"w_{key}"] = pg["w"] * pg[col].fillna(0)
        agg[f"cur_{key}"] = (f"w_{key}", "sum")
    cur = pg.groupby("player_id").agg(**agg)

    base = players[["id", "element_type", "price"]].set_index("id")
    df = base.join(cur, how="left").fillna(0.0)
    prev = past[past["season_name"] == prev_season].set_index("player_id") if not past.empty else pd.DataFrame()
    pw = params.prev_season_weight
    df["prev_min"] = prev["minutes"].reindex(df.index).fillna(0.0) if not prev.empty else 0.0
    for key, col in RATE_STATS.items():
        prev_vals = prev[col].reindex(df.index).fillna(0.0) if (not prev.empty and col in prev) else 0.0
        df[f"prev_{key}"] = prev_vals
        df[f"tot_{key}"] = df[f"cur_{key}"] + pw * df[f"prev_{key}"]
    df["tot_min"] = df["cur_min"] + pw * df["prev_min"]
    df = df.rename_axis("player_id")
    for key in RATE_STATS:
        prior = _price_prior(df.reset_index().rename(columns={"player_id": "id"}), key)
        a = df["element_type"].map(lambda et: prior[et][0])  # noqa: B023
        b = df["element_type"].map(lambda et: prior[et][1])  # noqa: B023
        prior90 = np.clip(a + b * df["price"], 0.0, None)
        k = PSEUDO_MIN[key]
        df[f"{key}90"] = 90 * (df[f"tot_{key}"] + k / 90 * prior90) / (df["tot_min"] + k)
        df[f"{key}90_prior"] = prior90
    return df


# ----------------------------------------------------------------------------- main projection

def project(snapshot, gws: list[int] | None = None, horizon: int = 8, params: ModelParams | None = None,
            as_of_event: int | None = None, now: datetime | None = None, market: pd.DataFrame | None = None) -> Projection:
    """Project expected points for every player for each GW in ``gws``.

    ``as_of_event`` restricts every input to information available before that
    gameweek's deadline (used by the walk-forward backtest).
    """
    params = params or ModelParams()
    players = snapshot.players
    fixtures = snapshot.fixtures
    events = snapshot.events
    scoring = snapshot.scoring
    first_gw = as_of_event or int(snapshot.next_event["id"])
    gws = gws or [g for g in range(first_gw, first_gw + horizon) if g <= 38]

    player_gw = snapshot.player_gw
    if as_of_event is not None:
        player_gw = player_gw[player_gw["event"] < as_of_event]
        fixtures = fixtures.copy()
        played_mask = fixtures["event"] < as_of_event
        fixtures.loc[~played_mask, ["finished"]] = False

    teams = sorted(snapshot.teams["id"].astype(int).tolist())
    matches = match_table(player_gw, fixtures)
    prior = getattr(snapshot, "prior_matches", None)
    if prior is not None and len(prior):
        # Early-season bootstrap: last season's matches, placed before GW1 and faded out by GW9.
        k = as_of_event or first_gw
        taper = max(0.0, 1 - (k - 1) / 8)
        if taper > 0 or matches.empty:
            pm = prior.copy()
            pm["w_extra"] = max(taper, 0.05)
            matches = pd.concat([pm, matches.assign(w_extra=1.0)], ignore_index=True)
    tm = fit_team_model(matches, teams, xg_weight=params.xg_weight_team, alpha=params.team_alpha,
                        half_life_matches=params.team_half_life, as_of_event=as_of_event)

    # Baseline environment each team's players were measured in (avg modelled rate over played matches).
    base_for, base_against = {}, {}
    for t in teams:
        mt = matches[(matches["team"] == t)]
        if mt.empty:
            base_for[t] = tm.rate(t, -1, True) ** 0.5 * tm.rate(t, -1, False) ** 0.5
            base_against[t] = np.exp(tm.intercept + tm.defence[t] + 0.5 * tm.home)
            continue
        base_for[t] = float(np.mean([tm.rate(t, o, h) for o, h in zip(mt["opp"], mt["is_home"], strict=True)]))
        base_against[t] = float(np.mean([tm.rate(o, t, 1 - h) for o, h in zip(mt["opp"], mt["is_home"], strict=True)]))

    prev = getattr(snapshot, "prev_season", SEASON_PREV)
    rates = player_rates(player_gw, players, snapshot.player_past, params, as_of_event, prev)
    mins = minutes_model(player_gw, players, snapshot.player_past, params, as_of_event, prev)
    avail = availability_matrix(players, events, gws, params, now=now) if as_of_event is None else None

    # DC dispersion fitted on full matches this season (method of moments, per position).
    dc_r = _fit_dc_dispersion(player_gw, players)

    # ---- player x fixture table
    fx = fixtures[fixtures["event"].isin(gws)]
    rows = []
    for f in fx.itertuples():
        rows.append({"fixture": f.id, "event": int(f.event), "team": f.team_h, "opp": f.team_a, "is_home": 1,
                     "kickoff_time": f.kickoff_time})
        rows.append({"fixture": f.id, "event": int(f.event), "team": f.team_a, "opp": f.team_h, "is_home": 0,
                     "kickoff_time": f.kickoff_time})
    tf = pd.DataFrame(rows)
    tf["lam_for"] = [tm.rate(t, o, h) for t, o, h in zip(tf["team"], tf["opp"], tf["is_home"], strict=True)]
    tf["lam_against"] = [tm.rate(o, t, 1 - h) for t, o, h in zip(tf["team"], tf["opp"], tf["is_home"], strict=True)]
    tf["market"] = False
    if market is not None and len(market) and params.market_weight > 0:
        mk = market.drop_duplicates("fixture").set_index("fixture")
        has = tf["fixture"].isin(mk.index)
        home = tf.loc[has, "is_home"] == 1
        lam_h = tf.loc[has, "fixture"].map(mk["lam_home"])
        lam_a = tf.loc[has, "fixture"].map(mk["lam_away"])
        w = params.market_weight
        tf.loc[has, "lam_for"] = w * np.where(home, lam_h, lam_a) + (1 - w) * tf.loc[has, "lam_for"]
        tf.loc[has, "lam_against"] = w * np.where(home, lam_a, lam_h) + (1 - w) * tf.loc[has, "lam_against"]
        tf.loc[has, "market"] = True
    tf["att_mult"] = np.clip(tf["lam_for"] / tf["team"].map(base_for), 0.3, params.max_fixture_mult)
    tf["def_mult"] = np.clip(tf["lam_against"] / tf["team"].map(base_against), 0.3, params.max_fixture_mult)

    pl = players[["id", "web_name", "element_type", "team", "price", "status", "news", "selected_by_percent",
                  "chance_of_playing_next_round"]].rename(columns={"id": "player_id"})
    d = pl.merge(tf, on="team", how="inner")
    d = d.join(rates[[c for c in rates.columns if c.endswith("90")]], on="player_id")
    d = d.join(mins, on="player_id")
    # Fixture congestion: second match of a double gameweek gets slightly lower start odds.
    d = d.sort_values(["player_id", "event", "kickoff_time"])
    d["fx_in_gw"] = d.groupby(["player_id", "event"]).cumcount()
    d["p_start_fx"] = np.where(d["fx_in_gw"] > 0, d["p_start"] * 0.93, d["p_start"])

    if avail is not None:
        d["avail"] = [avail.at[p, e] if p in avail.index else 0.0 for p, e in zip(d["player_id"], d["event"], strict=True)]
    else:
        d["avail"] = 1.0  # backtest: availability is reflected through the minutes history only
    et = d["element_type"]
    a = d["p_start_fx"] * d["avail"]
    q = (1 - d["p_start_fx"]) * d["q_sub"] * d["avail"]
    d["p60"] = a * d["s60"]
    d["p_app"] = a + q
    d["p_1_59"] = d["p_app"] - d["p60"]
    d["xmins"] = a * d["m_start"] + q * d["m_sub"]
    mfrac = d["xmins"] / 90.0

    goal_pts = et.map({k: scoring["goals_scored"][v] for k, v in POS.items()})
    cs_pts = et.map({k: scoring["clean_sheets"][v] for k, v in POS.items()})
    gc_pts = et.map({k: scoring["goals_conceded"][v] for k, v in POS.items()})
    dc_pts = et.map({k: scoring["defensive_contribution"][v] for k, v in POS.items()})

    d["xg"] = d["xg90"] * d["att_mult"] * mfrac
    d["xa"] = d["xa90"] * d["att_mult"] * mfrac
    d["pts_app"] = scoring["long_play"] * d["p60"] + scoring["short_play"] * d["p_1_59"]
    d["pts_goals"] = goal_pts * d["xg"]
    d["pts_assists"] = scoring["assists"] * d["xa"]
    d["p_cs"] = np.exp(-d["lam_against"] * np.clip(d["m_start"] / 90, 0.67, 1.0))
    d["pts_cs"] = cs_pts * d["p60"] * d["p_cs"]
    # goals conceded: -1 per 2 while on the pitch (GK/DEF); approximate minutes on pitch given appearance
    m_app = np.where(d["p_app"] > 0, d["xmins"] / d["p_app"].clip(lower=1e-9), 0)
    lam_gc = d["lam_against"].to_numpy() * np.clip(m_app / 90, 0, 1)
    d["pts_gc"] = gc_pts * d["p_app"] * _expected_floor_div(lam_gc, 2)
    lam_sv = d["saves90"].to_numpy() * d["def_mult"].to_numpy() * np.clip(m_app / 90, 0, 1)
    d["pts_saves"] = np.where(et == 1, scoring["saves"] * d["p_app"] * _expected_floor_div(lam_sv, 3), 0.0)
    bonus_mult = np.where(et >= 3, d["att_mult"] ** 0.5, (d["p_cs"] / np.exp(-d["team"].map(base_against))) ** 0.5)
    d["pts_bonus"] = scoring["bonus"] * d["bonus90"] * bonus_mult * mfrac
    thr = et.map(DC_THRESHOLD).to_numpy()
    r = et.map(dc_r).to_numpy()
    p_dc_full = _nb_tail_vec(d["dc90"].to_numpy() * d["m_start"].to_numpy() / 90, r, thr)
    p_dc_sub = _nb_tail_vec(d["dc90"].to_numpy() * d["m_sub"].to_numpy() / 90, r, thr)
    d["p_dc"] = np.where(et == 1, 0.0, (a * p_dc_full + q * p_dc_sub) / d["p_app"].clip(lower=1e-9))
    d["pts_dc"] = dc_pts * d["p_app"] * d["p_dc"]
    d["pts_cards"] = scoring["yellow_cards"] * d["yc90"] * mfrac + scoring["red_cards"] * d["rc90"] * mfrac
    comps = ["pts_app", "pts_goals", "pts_assists", "pts_cs", "pts_gc", "pts_saves", "pts_bonus", "pts_dc", "pts_cards"]
    d["xp"] = d[comps].sum(axis=1)
    # Approximate variance (independent components) for uncertainty bands
    d["xp_var"] = (goal_pts**2 * d["xg"] + 9 * d["xa"] + (cs_pts**2) * d["p60"] * d["p_cs"] * (1 - d["p60"] * d["p_cs"])
                   + 4 * d["p_app"] * d["p_dc"] * (1 - d["p_app"] * d["p_dc"]) + d["pts_bonus"] * 2.0
                   + 4 * d["p60"] * (1 - d["p60"]))

    # ---- wide table for the optimiser
    wide = pl.set_index("player_id").copy()
    for gw in gws:
        g = d[d["event"] == gw].groupby("player_id")
        wide[f"{gw}_Pts"] = g["xp"].sum().reindex(wide.index).fillna(0.0)
        wide[f"{gw}_xMins"] = g["xmins"].sum().reindex(wide.index).fillna(0.0)
        wide[f"{gw}_SD"] = np.sqrt(g["xp_var"].sum()).reindex(wide.index).fillna(0.0)
        wide[f"{gw}_nfix"] = g.size().reindex(wide.index).fillna(0).astype(int)
    wide = wide.join(rates[["xg90", "xa90", "bonus90", "dc90", "saves90", "tot_min"]])
    wide = wide.join(mins[["p_start", "m_start", "season_minutes", "season_starts"]])
    if avail is not None:
        wide["avail_next"] = avail[gws[0]].reindex(wide.index).fillna(0.0)
    wide["total_Pts"] = wide[[f"{g}_Pts" for g in gws]].sum(axis=1)
    return Projection(gws=gws, players=wide, detail=d, team_model=tm, params=params)


def _nb_tail_vec(mean: np.ndarray, r: np.ndarray, thr: np.ndarray) -> np.ndarray:
    mean = np.clip(mean, 1e-6, None)
    p = r / (r + mean)
    return stats.nbinom.sf(thr - 1, r, p)


def _fit_dc_dispersion(player_gw: pd.DataFrame, players: pd.DataFrame) -> dict[int, float]:
    pg = player_gw[player_gw["minutes"] >= 85].drop(columns=["element_type", "id"], errors="ignore").merge(
        players[["id", "element_type"]], left_on="player_id", right_on="id")
    out = {1: 10.0}
    for et in (2, 3, 4):
        s = pg[pg["element_type"] == et]
        if len(s) < 50:
            out[et] = 8.0
            continue
        # within-player variance pooled vs pooled within-player mean
        g = s.groupby("player_id")["defensive_contribution"]
        mu = g.transform("mean")
        resid_var = ((s["defensive_contribution"] - mu) ** 2).sum() / max(len(s) - g.ngroups, 1)
        mbar = s["defensive_contribution"].mean()
        excess = resid_var - mbar
        out[et] = float(np.clip(mbar**2 / excess, 2.0, 50.0)) if excess > 0 else 50.0
    return out
