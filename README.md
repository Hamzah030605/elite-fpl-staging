# Elite FPL

Data-driven Fantasy Premier League forecasting, optimisation and backtesting for entry **5804101
("Trust the process")**, season 2026/27. It is read-only: it never logs in, never executes transfers
and never activates chips.

## Quick start

```bash
cd ~/elite-fpl
python3.13 -m venv .venv && .venv/bin/pip install -r requirements-lock.txt && .venv/bin/pip install -e ".[dev]"
# requirements-lock.txt pins the exact versions all tests passed with (Python 3.13.0, macOS arm64); 3.12+ works too

.venv/bin/elitefpl run --sensitivity 24   # refresh data, project, optimise, validate, write report (~6 min)
.venv/bin/elitefpl dashboard              # open http://localhost:8501
```

| Command | What it does |
|---|---|
| `elitefpl run [--force] [--sensitivity N]` | Fetch live FPL data, rebuild projections, solve 1/3/5/8-GW and chip plans, validate legality, write `data/reports/latest_report.md` |
| `elitefpl dashboard` | Streamlit app (also has a **Refresh** button that re-runs the pipeline) |
| `elitefpl report` | Rebuild the Markdown report from the latest run |
| `elitefpl alerts` | Injuries/suspensions/price moves/fixture changes since the previous run |
| `elitefpl backtest` | Multi-season walk-forward backtest (writes `data/processed/backtest/`) |
| `pytest -q` | Unit, data, leakage, constraint, end-to-end and dashboard-startup tests |

The manager ID defaults to 5804101 (override with `FPL_MANAGER_ID`).

## Architecture

```
src/elitefpl/
  data/        fpl_client (cached, retrying, polite HTTP) · ingest (tidy tables + SQLite) · myteam (squad state)
  features/    team_strength (ridge-penalised Poisson attack/defence model on xG+goals)
  models/      xp (structural expected points) · learned (ridge form model + production ensemble) · simulate (Monte Carlo)
  optimise/    vendor/open_fpl_solver (MILP, Apache-2.0) · solver_adapter · validate (independent legality checker) · sensitivity
  backtest/    history (point-in-time historical snapshots) · engine (walk-forward evaluation)
  reports/     pre-deadline Markdown report
  app/         Streamlit dashboard
  pipeline.py  end-to-end run -> data/processed/latest/*  ·  alerts.py  change detection  ·  cli.py
```

## How decisions are made

1. **Squad state (public endpoints only).** Picks of the latest locked GW; purchase prices from the transfer
   feed (season-start price for original picks); selling prices with the official 50% sell-on rule; bank
   cross-checked against `last_deadline_bank`; free transfers replayed from history with the 2024-25+ rules
   (WC/FH weeks preserve the bank, cap 5); chip availability per half-season window.
2. **Projections, per player per fixture** (so blank/double GWs are handled naturally):
   * *Minutes:* recency-weighted P(start), P(60+ | start), sub probability. A regular starter's sudden 0-minute
     matches are treated as unavailability, not selection. Availability comes from FPL status/news (dated
     returns parsed; doubts recover geometrically; unknown-return injuries use a 25%/GW return hazard).
   * *Team model:* ridge-penalised Poisson GLM (attack, defence, home advantage) on time-decayed match xG blended
     with goals -> per-fixture expected goals for/against, clean-sheet probability.
   * *Player rates:* xG, xA, bonus, saves, cards and defensive-contribution counts per 90, empirical-Bayes shrunk
     (this season + half-weighted last season + price/position prior) and scaled by fixture multipliers.
   * *Scoring:* every component uses the live `game_config.scoring`; the 2026/27 defensive-contribution
     thresholds (DEF CBIT >= 10, MID/FWD CBIRT >= 12) were verified by reconstructing every player-match total.
   * *Production model:* 50/50 ensemble of this structural engine and a ridge regression on rolling form
     features, chosen on backtest evidence (below).
3. **Optimisation:** open-fpl-solver's multi-period MILP (HiGHS): squad, legal formation, captain/vice, bench
   order, transfers, hits, free-transfer banking value, selling prices, WC/FH/BB/TC. Plans are solved for 1, 3,
   5 and 8 GWs, plus an 11-GW chip-enabled plan (to GW19, when first-half chips expire).
4. **Uncertainty:** perturbed re-solves (persistent per-player projection error) report how often each move
   recurs. A Monte Carlo of the model's own distributions gives captaincy upside (P(10+), P(<=2)). Competing
   move sets are cross-evaluated under each other's horizon objective.
   *Robustness tie-break:* if the optimal plan keeps a player ruled out with no return date, the plan is
   re-solved with him sold. The re-solve is accepted when it costs <= 1.0 objective point, because the
   "unknown return" hazard is an uncalibrated assumption.
5. **Chip timing** uses an *undiscounted* 11-GW solve to GW19 (when first-half chips expire), compared with
   an undiscounted no-chip solve over the same weeks. The usual 0.9/GW decay is right for transfers, but it
   pushes every chip to the earliest week: on 2026-10-31 it put Triple Captain in GW9; without decay it moved
   to GW17 (Bench Boost GW12).
6. **Every plan** passes an independent legality checker (squad composition, 3-per-club, formation,
   captaincy, budget, transfer consistency) before it is shown.

## Phase 1 - foundation selection (evidence, inspected 2026-10-31)

| Repository | Licence | Activity | What it offers | Verdict |
|---|---|---|---|---|
| solioanalytics/open-fpl-solver | Apache-2.0 | 453 commits, ~10 contributors, 192 stars / 64 forks, updated Sep 2026 for 26/27 | Mature multi-period MILP (HiGHS): FT banking, hits, WC/FH/BB/TC, sell prices, bench weights, decay; widely used successor of Sertalp Bilal's tools. No projections; tests cover option parsing only | **Chosen optimiser** (vendored, unmodified formulation) |
| bjarkiSigur7/fpl-ai-assistant (PITCHSIDE) | MIT | 24 commits, single author, very active (Oct 2026), 2026/27-aware | Best-documented full stack (minutes x rates x team model x bonus; MILP; Monte Carlo chips; 900 tests) | Design reference. Not adopted: Python <3.13 pin, 10-season backfill and Next.js stack too heavy to stand up before the GW9 deadline |
| rishabhchitlangia/fpl-optimizer | **none** | 16 commits, Oct 2026 | Dixon-Coles + PuLP, 2026/27 rules notes | Rejected: no licence = all rights reserved |
| jotohow/lionel | MIT | last substantive change Jan 2025 | PyMC hierarchical model + PuLP selectors | Rejected: 2023-25 data, not current-rules aware |
| jaksticks/fpl-optimization | Apache-2.0 | personal fork, last change Jan 2025 | Sertalp tutorials (sasoptpy + CBC) | Rejected: stale fork superseded by open-fpl-solver |

## Backtest evidence (walk-forward, 2023/24-2025/26)

See the dashboard's *Backtesting* tab or `data/processed/backtest/metrics.json`. Each forecast uses only data
before that GW's deadline; learned models are retrained every 5 GWs on outcomes already known; all models are
scored on the same player pool (38,556 player-GWs where every model is defined).

| 1-GW horizon | MAE | RMSE | Spearman | Top-20 picks' actual pts |
|---|---|---|---|---|
| **Ensemble (deployed)** | **1.805** | **2.707** | 0.457 | **4.89** |
| Structural engine | 1.822 | 2.727 | 0.433 | 4.72 |
| Ridge form model | 1.810 | 2.720 | **0.461** | 4.73 |
| LightGBM residual hybrid | 1.840 | 2.717 | 0.459 | 4.76 |
| Shrunk PPG | 1.807 | 2.771 | 0.415 | 4.50 |
| Last-5 average | 1.957 | 2.912 | 0.408 | 4.28 |

**Decision outcomes: season policy simulation.** The real MILP manages a £100m squad week by week with each
model's point-in-time projections (3-GW horizon, no chips; realised points with auto-subs, vice-captain fallback
and hits). There are 8 paths (2024/25 and 2025/26, starting at GW3/10/17/24):

| Ensemble vs ... | Mean points/GW difference | Paths where ensemble scored more |
|---|---|---|
| Set-and-forget (no transfers) | +6.95 | 7 / 8 |
| Structural engine alone | +3.20 | 6 / 8 |
| Shrunk PPG projections | +0.19 | 5 / 8 |

Honest caveats:
* The ensemble is the best *forecaster*. In realised points it clearly beats the structural engine and passive
  management, but it **ties** a naive PPG policy: single seasons swing either way (PPG +226 pts in 2025/26 from
  GW3; ensemble +130 in 2024/25).
* For captaincy, a simple PPG rule scored 7.21 pts/GW against the ensemble's 6.88 over 103 GWs (about one
  standard error).
* Historical injury news is not archived, so backtests run without it (the live model uses it).
* The archive's own `xP` column was excluded as a baseline because it shows signs of post-kick-off capture.

## Season agent: the full system playing whole seasons (`python -c "from elitefpl.backtest.agent import main; main(('2025-26',))"`)

An independent manager starts at "GW0" with £100m and only pre-season information, then decides
transfers, XI, captain, bench and chips before every deadline. It uses data from before that deadline only,
plus a form model trained on earlier seasons only. Each week is scored with real FPL points (auto-subs,
vice cover, Bench Boost, Triple Captain, hits, selling prices, free-transfer banking; 2025/26 included the
AFCON free-transfer top-up at GW16).

| Season | With chips | Without chips | Benchmark |
|---|---|---|---|
| 2025/26 (GW1-38) | **2,087** (54.9/GW, 13 weeks of 60+) | 2,047 | no official average available offline |
| 2026/27 (GW1-8) | **486** | 466 | FPL average manager 461; this entry 487 (no chips used) |

**Caveats:**
* Historical injury news is not archived, so the agent cannot see pre-deadline injury flags.
* Model settings were designed with knowledge of these seasons, so this is not a perfectly clean test.
* The chip rules were corrected twice, both times after inspecting traces rather than outcomes:
  1. after a GW1-3 smoke test showed Bench Boost/Triple Captain firing immediately on flat projections;
  2. after first-half Bench Boost and Triple Captain expired unused because every chip's last chance fell in
     GW19.
* One Free Hit evaluation (2025/26 GW23) was infeasible; the agent safely skipped the chip that week.

## Experiment: bookmaker odds and explicit team form (2026-10-31, not deployed)

**What was tested:**
* *Odds:* pre-match market-average odds from football-data.co.uk, turned into implied expected goals by
  fitting a Poisson model to margin-free 1X2 and over/under 2.5 prices. Closing odds were excluded as leakage.
* *Team form:* last-5 xG for/against, goals for/against and points, plus league position, for the player's
  club and the opponent. These were added to the form model.

| Evidence | Result |
|---|---|
| Team goals, 1,081 fixtures | Market beats the model in every season (+0.010 to +0.017 log-lik per team-match); best blend is 75% market |
| Player points, 38,556 player-GWs | Odds + form: 1-GW RMSE 2.701 vs 2.707, better in 3/3 seasons; bootstrap MSE CI [-0.047, -0.015]. Top-20 picks and captaincy: no significant change |
| Season policy simulation, 8 paths | Odds only +0.32 pts/GW (2/8 paths better); form only +0.23 (3/8); both -1.49 (1/8) |
| Form-weighting half-lives (4/6 to 16/40 matches) | No difference (RMSE 2.724-2.728); results-based team strength is worse than xG-based |

**Conclusion:** the gains in forecast accuracy did not turn into better decisions, so production keeps the
validated ensemble. The code stays available for re-testing as more seasons accumulate:
`ModelParams.market_weight` and `learned.FORM_FEATURES`.

**Learned form weights**, for reference: the opponent's league position is the strongest form signal. Recent
xG conceded (own club) and xG created (opponent) matter. A club's recent *results* add nothing beyond xG.

## Limitations

* Free transfers are derived (the authoritative value needs the authenticated `/my-team/` endpoint, which is
  never called). Check the number in the app.
* No bookmaker odds, confirmed line-ups or penalty-order changes until they show up in FPL data.
* **Not implemented:**
  * Explicit penalty / set-piece role modelling. Penalty xG is inside each taker's xG, so a change of taker is
    only picked up as data accrues.
  * European-competition rotation. Fixture congestion is modelled only for double gameweeks.
  * An effective-ownership / rank-risk term (the objective is expected points).
  * Second-half chip planning (GW20-38).
* Chip timing uses projections only up to GW19; chip-solve gains below the solver's optimality gap are reported
  but not recommended.
* The LightGBM residual model was built and backtested but is **not deployed**: it did not beat the simpler
  ensemble out of sample.
* The GitHub Actions schedule only runs once this repository is pushed to GitHub (no remote is configured).
  `scripts/schedule_local.sh install` is the local alternative.

## Attribution

* MILP solver: [open-fpl-solver](https://github.com/solioanalytics/open-fpl-solver), Apache-2.0
  (Sertalp B. Cay, Chris Musson and contributors). Vendored in `src/elitefpl/optimise/vendor/open_fpl_solver/`
  with its licence. Its notice states it is free for personal, educational and non-commercial use.
* Historical data: [vaastav/Fantasy-Premier-League](https://github.com/vaastav/Fantasy-Premier-League), MIT.
* Live data: the official Fantasy Premier League API. This is an unofficial personal tool.
