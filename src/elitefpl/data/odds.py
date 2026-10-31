"""Bookmaker odds -> market-implied expected goals per fixture.

Source: football-data.co.uk (free CSVs). Only the *pre-match* market-average
columns are used (AvgH/AvgD/AvgA, Avg>2.5/Avg<2.5). They are collected on Friday
afternoons for weekend games and Tuesday afternoons for midweek games, i.e.
around FPL deadlines. Closing odds (the ``...C...`` columns) are deliberately
ignored: they are set after the deadline and would leak information into
backtests.

The bookmaker margin is removed by normalisation. A Poisson score model is then
fitted per match so that its home/draw/away and over-2.5 probabilities match the
market, giving (lambda_home, lambda_away).
"""

from __future__ import annotations

import difflib
import io
import logging
import re

import numpy as np
import pandas as pd
import requests
from scipy.optimize import minimize
from scipy.stats import poisson

from elitefpl import config

log = logging.getLogger(__name__)
FD_DIR = config.RAW_DIR / "football_data"
SEASON_URL = "https://www.football-data.co.uk/mmz4281/{code}/E0.csv"
UPCOMING_URL = "https://www.football-data.co.uk/fixtures.csv"

ALIASES = {  # football-data name -> FPL name, where they differ
    "man united": "man utd", "tottenham": "spurs", "nott'm forest": "nott'm forest", "sheffield united": "sheffield utd",
    "wolves": "wolves", "west ham": "west ham", "newcastle": "newcastle", "leicester": "leicester", "ipswich": "ipswich",
}


def season_code(season: str) -> str:
    """'2024-25' -> '2425'."""
    return season[2:4] + season[5:7]


def _read(text: str) -> pd.DataFrame:
    df = pd.read_csv(io.StringIO(text.lstrip("﻿")))
    df.columns = [c.lstrip("﻿") for c in df.columns]
    return df


def load_season(season: str, refresh: bool = False) -> pd.DataFrame:
    FD_DIR.mkdir(parents=True, exist_ok=True)
    path = FD_DIR / f"E0_{season_code(season)}.csv"
    if refresh or not path.exists():
        r = requests.get(SEASON_URL.format(code=season_code(season)), timeout=60)
        r.raise_for_status()
        path.write_bytes(r.content)
    df = _read(path.read_text(encoding="utf-8-sig", errors="replace"))
    df = df[df["Div"] == "E0"].copy()  # guard: football-data has served other divisions at this URL before
    return df


def load_upcoming(refresh: bool = True) -> pd.DataFrame:
    path = FD_DIR / "fixtures_upcoming.csv"
    if refresh or not path.exists():
        r = requests.get(UPCOMING_URL, timeout=60)
        r.raise_for_status()
        FD_DIR.mkdir(parents=True, exist_ok=True)
        path.write_bytes(r.content)
    df = _read(path.read_text(encoding="utf-8-sig", errors="replace"))
    return df[df["Div"] == "E0"].copy()


def _score_probs(lh: float, la: float, max_goals: int = 12) -> tuple[float, float, float, float]:
    n = np.arange(max_goals)
    m = np.outer(poisson.pmf(n, lh), poisson.pmf(n, la))  # rows = home goals
    home = np.tril(m, -1).sum()
    draw = np.trace(m)
    away = np.triu(m, 1).sum()
    over = m[np.add.outer(n, n) >= 3].sum()
    return home, draw, away, over


def implied_lambdas(p_home: float, p_draw: float, p_away: float, p_over: float | None) -> tuple[float, float]:
    target = np.array([p_home, p_draw, p_away] + ([p_over] if p_over is not None else []))

    def loss(x):
        lh, la = np.exp(x)
        pr = np.array(_score_probs(lh, la))[: len(target)]
        return float(((pr - target) ** 2).sum())

    res = minimize(loss, x0=np.log([1.45, 1.15]), method="Nelder-Mead", options={"xatol": 1e-4, "fatol": 1e-10})
    lh, la = np.exp(res.x)
    return float(lh), float(la)


def add_implied_goals(df: pd.DataFrame) -> pd.DataFrame:
    """Margin-free probabilities and Poisson-implied expected goals from pre-match average odds."""
    out = df.copy()
    inv = 1 / out[["AvgH", "AvgD", "AvgA"]].astype(float)
    probs = inv.div(inv.sum(axis=1), axis=0)
    out["p_home"], out["p_draw"], out["p_away"] = probs["AvgH"], probs["AvgD"], probs["AvgA"]
    if {"Avg>2.5", "Avg<2.5"} <= set(out.columns):
        ou = 1 / out[["Avg>2.5", "Avg<2.5"]].astype(float)
        out["p_over"] = ou["Avg>2.5"] / ou.sum(axis=1)
    else:
        out["p_over"] = np.nan
    lams = [implied_lambdas(h, d, a, None if pd.isna(o) else o) if not np.isnan([h, d, a]).any() else (np.nan, np.nan)
            for h, d, a, o in zip(out["p_home"], out["p_draw"], out["p_away"], out["p_over"], strict=True)]
    out["lam_home"] = [x[0] for x in lams]
    out["lam_away"] = [x[1] for x in lams]
    return out


def _norm(name: str) -> str:
    return re.sub(r"\s+", " ", str(name).strip().lower())


def team_mapping(fd_names: list[str], teams: pd.DataFrame) -> dict[str, int]:
    """Map football-data team names to FPL team ids; every name must map, one-to-one."""
    fpl = {_norm(n): int(i) for n, i in zip(teams["name"], teams["id"], strict=True)}
    short = {_norm(n): int(i) for n, i in zip(teams.get("short_name", teams["name"]), teams["id"], strict=True)}
    out = {}
    for raw in fd_names:
        n = ALIASES.get(_norm(raw), _norm(raw))
        if n in fpl:
            out[raw] = fpl[n]
            continue
        if n in short:
            out[raw] = short[n]
            continue
        cand = difflib.get_close_matches(n, list(fpl), n=1, cutoff=0.6)
        if not cand:
            raise ValueError(f"cannot map football-data team {raw!r} to an FPL team")
        out[raw] = fpl[cand[0]]
    if len(set(out.values())) != len(out):
        raise ValueError(f"ambiguous team mapping: {out}")
    return out


def fixture_odds(odds: pd.DataFrame, teams: pd.DataFrame, fixtures: pd.DataFrame) -> pd.DataFrame:
    """Join implied goals to FPL fixtures by (home team, away team) - unique within a season."""
    o = add_implied_goals(odds)
    mapping = team_mapping(sorted(set(o["HomeTeam"]) | set(o["AwayTeam"])), teams)
    o["team_h"] = o["HomeTeam"].map(mapping)
    o["team_a"] = o["AwayTeam"].map(mapping)
    fx = fixtures[["id", "event", "team_h", "team_a"]].rename(columns={"id": "fixture"})
    m = o.merge(fx, on=["team_h", "team_a"], how="inner")
    return m[["fixture", "event", "team_h", "team_a", "lam_home", "lam_away", "p_home", "p_draw", "p_away", "p_over"]]
