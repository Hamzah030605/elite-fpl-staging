# Experiment registry (Stage 4)

Permanent registry. Entries are written **before** the experiment is run; results are appended below each entry and never edited
retroactively (corrections are added as dated notes). Production (`~/elite-fpl`, tag `prod-stable-2026-11-28` + hotfix `da4afde`) is the
incumbent champion; D4-ens-v1 (hash `b4e9dda62bbc0ab8`) is the existing challenger. Nothing in Stage 4 changes either of them.

Evidence rules (inherited from `docs/v2/PREREGISTRATION.md`, restated): the 2025-26 GW20+ / 2026-27 GW3-12 "holdout" has been inspected repeatedly and is
**development evidence**; only prospective, ledger-archived forecasts are clean evidence. Walk-forward fitting only; paired comparisons with
gameweek-cluster bootstrap; effect sizes with intervals; negative results are reported; no tuning on a split that is then used for the claim.

Selection of the Stage 4 experiments (from `MATHEMATICAL_AUDIT.md`, ranked by expected points, evidence, cost, bias risk):

| ID | Weakness addressed | Why it should matter for points |
|---|---|---|
| S4.1 | Team-goal model: decay applied to gameweek numbers, constants (xG weight 0.7, alpha 0.02, decay 20) never tuned jointly, Poisson zero-probability drives every clean-sheet term | Team rates enter clean sheets, goals conceded, saves, bonus and every attacking term of every player; the audit measured a 0.010-0.017 log-lik per team-match gap to bookmaker odds |
| S4.2 | Per-90 attacking-rate shrinkage uses hand-set pseudo-minutes (540 for xG/xA), recency half-life 8, previous-season weight 0.5 | Goals and assists are 40-60% of the variance of MID/FWD points; shrinkage strength is the main lever on top-end bias and on who is "hot" |
| S4.3 | Solver status, gap and time-limit hits are not recorded; plans are labelled with no optimality evidence; a time-limited 11-week solve lost 12.1 objective points (644.2 -> 632.1) in this very week | Chip timing and Wildcard plans depend on long solves; a silent time-limit loss changes chip-timing advice |
| S4.4 | Team value / bank is never priced; no price model | Decides whether price modelling deserves any effort: shadow price of budget in points, and an oracle upper bound on timing gains |
| S4.5 | Staging dashboard: refresh button died silently, no challenger panel, no last-good protection, no solver diagnostics | Deadline reliability; shows model disagreement honestly |

Deliberately **not** selected (reasons in the roadmap): hierarchical Bayesian minutes/availability models (D4 already captures most of the measured
minutes gain; availability history is not archived), joint match simulator + calibrated marginals (needs S4.1 first), value-of-waiting analysis
(needs the news ledger to grow), chip dynamic programming (six windows per chip give no power).

---

## S4.1 Team-goal model: tuning, decay, and zero-probability calibration
* **Hypothesis H1.** Walk-forward predictive log-likelihood of team goals improves with a shorter effective memory and a different xG/goal blend than production
  (xG weight 0.7, ridge alpha 0.02, decay half-life 20 *gameweeks*, i.e. weights 1.0 -> 0.66 across a 13-gameweek season: effectively static).
* **Hypothesis H2.** A Dixon-Coles low-score correction (rho) improves the log score of scorelines and the calibration of P(opponent scores 0), which is the
  clean-sheet probability that drives defender/goalkeeper points.
* **Mathematics.** log E[G_ij] = mu + eta*home_ij + a_i + d_j (Poisson regression, L2-penalised, observation weights w = 0.5^((t_now - t_obs)/h), target
  y = x*xG + (1-x)*goals). Dixon-Coles: P(x,y) = tau(x,y) Pois(x; l) Pois(y; m), tau(0,0)=1-l*m*rho, tau(0,1)=1+l*rho, tau(1,0)=1+m*rho, tau(1,1)=1-rho.
* **Data.** Seasons 2023-24, 2024-25, 2025-26 and live 2026-27 (GW<=13), all 380-match tables with xG from player rows; previous season as early-season prior exactly as in
  production (`prior_matches`, taper to zero by GW9). Forecast origin = every gameweek k >= 2 (information strictly before GW k).
* **Protocol.** Variants: one-at-a-time grids around production (half-life {4,8,12,20,40,inf}, xG weight {0.3,0.5,0.7,0.9,1.0}, alpha {0.005,0.02,0.08}) then the joint
  optimum. **Selection on 2023-24 + 2024-25 only**; test on 2025-26 and 2026-27 (labelled development evidence). rho by maximum likelihood on the selection seasons.
* **Primary metric.** Mean Poisson log-likelihood of goals per team-match; paired differences vs production by gameweek-cluster bootstrap (4000 resamples).
  Secondary: P(clean sheet) Brier score and reliability, RMSE of lambda vs goals and vs xG.
* **Success criteria (fixed now).** Adopt as a *candidate* if the test-period paired improvement has a 95% interval excluding 0 AND the clean-sheet Brier does not worsen.
  Practical significance is stated in expected points (defender clean-sheet term = 4 x P(60+) x delta P(CS)). Otherwise: record "current setting not improvable" and archive.
* **Cost.** About 13-25 variants x 4 seasons x 37 fits, minutes on 4 cores.

## S4.2 Attacking-rate shrinkage (goals, assists)
* **Hypothesis.** The rate estimator rate90 = 90 (cur_stat + 0.5 prev_stat + k/90 prior90)/(cur_min + 0.5 prev_min + k) with k = 540, recency half-life 8, prev weight 0.5 and a price
  prior is not at the out-of-sample optimum; empirical-Bayes strength differs by position.
* **Mathematics.** Gamma-Poisson: lambda_i ~ Gamma(k*mu_pos/90... ) so the posterior mean is the formula above with k the prior strength in minutes; the marginal likelihood of
  observed counts identifies k per position. Evaluate by out-of-sample Poisson deviance of goals (and assists) given predicted rate x actual minutes/90.
* **Protocol.** Walk-forward over 2023-24..2025-26 (+2026-27 test), GW k uses data before k. Grid: k in {180,360,540,900,1500,3000} x half-life {4,8,16,inf} x prev weight {0,0.5,1.0},
  by position. Selection on 2023-24 + 2024-25; test on 2025-26 + 2026-27.
* **Success criteria.** Candidate if the test paired deviance improvement CI excludes 0 and the selected constants are stable across the two selection seasons.
* **Downstream check (only if a candidate emerges).** Replace the constants in the structural model and compare ensemble RMSE and top-end calibration.

## S4.3 Solver diagnostics and time-limit audit
* **Hypothesis.** Long chip-planning solves are time-limited under load and return incumbents several objective points below the best bound; this is invisible in
  the report today (it prints objective only).
* **Method.** Capture HiGHS status, primal objective, dual bound and relative gap for every solve; store in the plan result and summary; flag time-limited solves.
  Re-solve the live GW14 11-week chip problems at time limits {30, 60, 120, 240, 480} s on a quiet machine; report objective, bound and gap versus time, and the
  load effect observed on 2026-12-04 (632.1 under load vs 644.2 quiet).
* **Success criteria.** Every plan carries status and gap; time-limited plans are labelled in report and dashboard; a recommended time limit per problem class with
  objective loss < 0.1% (the Stage 3 shortcut standard) or an explicit "unproven optimal" label.

## S4.4 Value of budget and an upper bound on price-timing gains
* **Hypothesis.** The shadow price of budget (extra expected points per extra 0.1m in the bank, from the decision problem) multiplied by a realistic price-gain opportunity
  is small compared with forecast error, so price modelling is low priority.
* **Method.** (a) For historical states (every third GW of 2025-26 and the live GW14 state) solve the 8-week problem at bank + {0, 0.1, 0.5, 1.0}m; derive points per 0.1m.
  (b) From archived prices (2023-24..2025-26) compute the oracle gain: if a manager bought each transferred-in player one gameweek before his rise, how many 0.1m units per season
  does that yield, and what is the equivalent in points.
* **Success criteria.** A defensible dimensioned number (points per season) with its uncertainty; recommendation to build or not build a price model.

## S4.5 Staging dashboard reliability (engineering, not a model experiment)
Acceptance: the refresh button runs the staging pipeline (with D4 and the configured robustness test) in an isolated work directory, publishes atomically only when all plans validate,
keeps the last validated result on failure and shows the failure; challenger/solver/freshness/limitations panels; regression tests.

## S4.6 Minutes model after a long absence (added 2026-12-04, before any result)
* **Weakness.** `models.xp.minutes_model` removes only the first two zero-minute matches of a run from the start-probability estimate (`_likely_absences(max_run=2)`); the rest of a
  long layoff counts as "not selected" with recency weights 0.7^age and 0.5^(age/8). A regular who returns after >= 3 missed matches therefore gets a deflated p_start even though he
  is fit (status 'a'), so expected points of returning stars are understated until the history has been rewritten. The live availability flag does not fix this: it multiplies a
  p_start that already contains the layoff.
* **Hypothesis H.** Among players who played last gameweek after >= 3 consecutive zero-minute team matches (observable before the deadline; status would be 'a'),
  the realised start rate in the next gameweek exceeds the model's mean p_start.
* **Method.** Walk-forward over 2023-24..2025-26 and 2026-27 (GW<=13), origin k >= 6: cohort R = {played in match k-1, at least three consecutive zero-minute matches immediately
  before it, started >= 3 of the 4 matches before that layoff}; control cohort S = ordinary regulars (started >= 3 of last 4 and played all of them). Compare mean production p_start x
  s60 (P(60+)) and realised start/60+ rates by cohort; 95% interval by gameweek-cluster bootstrap. Convert the bias into expected points: ~ (realised - predicted P(app)) x ~2.5 points.
* **Success criteria.** If the cohort bias interval excludes 0 and the implied points error exceeds 0.25 per player-gameweek, record as a confirmed weakness with a proposed fix (a separate
  returner state in the minutes model, to be tested on its own); otherwise record "no measurable bias". No production or D4 change in Stage 4 either way.
* **Limit.** The historical archive has no availability news, so this isolates the *history* effect, not the live flag; a still-injured player cannot be separated from a fit one, but the
  cohort is conditioned on having played last week (so he was fit then).

## S4.7 Double-gameweek calibration (exploratory audit measurement; **registered after it was run**, on 2026-12-04)
Run during the audit, before registration, with no tuning: for forecast lead 0 and every walk-forward row of the Stage 2 frame, mean realised points minus ensemble forecast for single-fixture players, two-fixture players and
likely starters, gameweek-cluster bootstrap. Treated as a hypothesis-generating audit result (12 double gameweeks), not as evidence for a change; any DGW correction must be pre-registered as S5.1 and tested walk-forward.

## S4.8 Why the 1-, 3-, 5-, 8-gameweek optimisers disagree (registered before the run)
* **Question.** On the frozen GW14 information set the plans choose different first moves (h1 and h8: Van Hecke -> Hill; h3: roll; h5: Thomas -> Hill; 11-week no-chip: Gomez -> Gros; challenger h1: Van Hecke -> Muharemovic). Is this a
  *strategic* disagreement (large objective differences under a common yardstick) or a *tie* (differences below the solver's own bound gap)?
* **Method.** For each candidate first move m, force it at GW14 (`booked_transfers` + `only_booked_transfers`) and solve horizons 1, 3, 5 and 8 with the production settings; compare objective values J_H(m) with the best first move at that
  horizon. The yardstick for "tie" is the solver bound gap at the same horizon (S4.3), and for "material" the stated tie threshold 0.5 expected points (`optimise/confidence.TIE_POINTS`).
* **Success criteria.** Report, for every pair of horizons, the regret of one plan's first move under the other's objective; classify tie/material; state which of {terminal-state bias, discounting, free-transfer valuation, solver tolerance, pool pruning, projection
  uncertainty} can explain the difference (the objective terms are separated by re-solving with the heuristic terms switched off).
* **Cost.** About 20-30 solves of <= 30 s.

---
## Results
Data files: `docs/v4/stage4/*.json`; scripts: `scripts/v4/`. All retrospective results are development evidence.

### S4.1 result (run 2026-12-04, 144 variants x 4 seasons x up to 37 forecast origins; selection 2023-24 + 2024-25, test 2025-26 + 2026-27)
**Verdict: current team model not improvable by tuning; Dixon-Coles correction not needed. Archived.**
* Production (xG weight 0.7, alpha 0.02, decay 20): log-lik per team-match -1.5124 (selection), -1.4570 (test).
* Best on selection: xG weight 0.9, alpha 0.02, decay 12 gameweeks: +0.0016 [-0.0011, +0.0044] on selection, **-0.0018 [-0.0053, +0.0016] on test** (2025-26 -0.0019, 2026-27 -0.0014). The top five variants by selection all lose on test (-0.0018 to -0.0085): selection-season gains did not generalise.
* One axis at a time (test): half-life 4/8/12/40/inf: -0.0103/-0.0033/-0.0013/+0.0007/+0.0011 (flat from 12 to infinity); xG weight 0/0.3/0.5/0.9/1.0: -0.0153/-0.0054/-0.0016/-0.0005/-0.0016 (xG matters: goals-only costs 0.015); ridge alpha 0.005/0.08/0.3: -0.0048/-0.0018/-0.0142.
* Dixon-Coles rho maximum-likelihood on selection = 0.00 (log-lik curve flat and symmetric: -7290.5 at 0, -7292.2 at -0.05, -7292.0 at +0.05): the independent-Poisson low-score structure is adequate; clean-sheet Brier unchanged (0.1661 / 0.1789).
* Clean-sheet calibration: mean predicted 0.246 vs frequency 0.228 (selection), 0.256 vs 0.244 (test); the lowest quintile was over-predicted by 3.5 pp in selection seasons (0.119 vs 0.084) but not in the test seasons (0.142 vs 0.149): unstable, no recalibration justified.

### S4.2 result (123 forecast origins, 8 phi values x 72 constant settings; selection 2023-24 + 2024-25, test 2025-26 + 2026-27)
**Verdict: goal-rate constants at a flat optimum; assist rate improves with a finishing blend. Research candidate: assist blend (phi = 0.5), not promoted.**
* Goals: production log-lik -0.2902 / -0.2647 (selection/test); best constants (kmin 900, no recency decay, prev weight 0.5) +0.0010 / +0.0001; all one-axis alternatives within +-0.0013; blending actual goals (phi 0.1-0.5) +0.0005..0.0009 on selection, 0 to -0.0009 on test, and phi >= 0.65 hurts: **no finishing signal beyond xG.**
* Assists: production -0.2988 / -0.2756; **phi = 0.35 / 0.5 / 0.65 / 0.8: +0.0031 / +0.0033 / +0.0030 / +0.0022 on test (+0.0070 / +0.0081 / +0.0084 / +0.0081 on selection)**; every season positive (2023-24 +0.0125, 2024-25 +0.0038, 2025-26 +0.0031, 2026-27 +0.0039 at phi 0.5); forwards +0.016, midfielders +0.002, defenders +0.0007, goalkeepers +0.0005 (test, phi 0.5). Joint best (kmin 1500, phi 0.8): +0.0040, paired test interval [+0.0018, +0.0064].
* The selection-season optimum phi was 0.65; the pre-declared downstream value 0.5 lies within 0.0003 log-lik.

### S4.2b downstream (structural assist points recomputed exactly; ridge unchanged; ensemble = 0.5 structural' + 0.5 ridge)
* Development (84 gameweeks): ensemble RMSE 2.730 -> 2.728 (-0.001 [-0.0017, -0.0006]) at phi 0.5; top-5 bias +0.541 -> +0.407, top-20 +0.311 -> +0.214 (interval now includes 0); captain points 7.131 -> 7.095 (-0.036, 3 of 84 weeks differ); lineup points 63.179 -> 63.131 (-0.048 [-0.15, +0.02]).
* Holdout (29 gameweeks, one registered read): RMSE 2.739 -> 2.739 (-0.000 [-0.001, +0.0005]); top-10 bias -0.463 -> -0.395; captain +0.103 [0, +0.31]; lineup +0.483 [-0.38, +1.52] (minimum detectable captain effect 0.29).
**Verdict: calibration and likelihood improve slightly and consistently, decision effect unmeasurable. Keep as a research candidate for the next challenger version.**

### S4.3 / S4.3b / S4.3c results (frozen GW14 information set; details in `OPTIMISATION_ANALYSIS.md`)
**Verdict: hypothesis confirmed in a different form. The 240 s limit is adequate only for an otherwise idle machine; a limit of 480 s removes the loss at four-way concurrency. Implemented in staging; proposed for production (approval needed).**
* Quiet machine: 8-week plan 328.22, 0.34% gap in 7.8 s; 11-week no-chip 624.28 within 0.50% in 62 s; Wildcard 627.18 within 0.59% in 16 s; **Bench Boost + Triple Captain 644.19 within 0.49% in 125.5 s** (first incumbent 632.09 at 30 s; 642.83 at 120 s).
* Eight CPU burners + one solve: 644.19 in 137 s (no loss). **Four concurrent copies at 240 s: all 632.09, time-limited (-12.1, -1.9%); at 480 s: all 644.19 in 233 s.**
* Runs with 3 and 8 concurrent copies are **invalid** (Mac idle sleep during the runs, pmset 17:23-17:31 and 17:33-17:49 UTC; wall-clock limit expired while asleep). The statement that limits "overshoot by 2.4x under oversubscription" was an artefact and is withdrawn.
* Success criteria met: every plan carries status/gap (tests); time-limited plans are labelled in report, summary and dashboard; recommended limit given.

### S4.4 result (11 states of the 2025-26 default path, five-week undiscounted problem; 13 of 44 solves hit the 25 s limit so single increments are noisy)
**Verdict: a price model is low priority; goalkeeper insurance premium not justified.**
* Shadow price of budget: +0.1m -> +0.12 points (median 0), +0.5m -> +0.65, +1.0m -> +1.63 over five weeks (about 0.13-0.16 points per 0.1m, about 0.03 per gameweek per 0.1m).
* Oracle price timing (three seasons): 17.6-19.8% of the 15 best value targets rise in the next gameweek (mean 0.18-0.20 x 0.1m); a one-week-ahead oracle saves 6.7-7.7 x 0.1m per season; valued at the shadow price and held about half a season: about 3-5 points per season (0.8-1.2 inside a single five-week window). Realistic capture is a fraction of this.

### S4.8 result (five candidate first moves x horizons 1/3/5/8, production settings and a no-heuristic undiscounted variant)
**Verdict: the horizon disagreement is a tie.** Van Hecke -> Hill, Thomas -> Hill and rolling are within 0.53 objective points of each other at every horizon (bound gap 0.00 / 0.00 / 0.13 / 0.63 at H = 1/3/5/8; project tie threshold 0.5). Winners by horizon: H1 Van Hecke -> Hill (Thomas -> Hill 0.011 behind), H3 roll (Thomas 0.37, Van Hecke 0.45 behind), H5 Thomas -> Hill (Van Hecke 0.08, roll 0.24 behind), H8 Van Hecke -> Hill (roll 0.016, Thomas 0.53 behind). Gomez -> Gross is 0.3-0.9 behind and Van Hecke -> Muharemovic 0.2-1.1 behind at every horizon. Switching off the heuristic terms leaves H1-H5 as ties (regrets <= 0.6) and changes which move is nominally best; the 8-week no-heuristic problem did not converge in 40 s (bound gap 73.5), so that row is not interpretable.

### S4.6 result (returners 197 single-fixture player-gameweeks; regulars 14,146; origins GW6+ of four seasons)
**Verdict: hypothesis confirmed. Weakness recorded; fix proposed as S5.2 (a version D5), none applied.**
* Returners (played last gameweek after >= 3 missed matches): predicted p_start 0.499 vs realised 0.680, bias **+0.181 [+0.118, +0.242]**; predicted P(60+) 0.442 vs 0.660, bias **+0.218 [+0.156, +0.279]**; by season predicted/realised 0.497/0.716, 0.484/0.655, 0.518/0.661, 0.488/0.692; implied +0.45 points per returner-gameweek.
* Expected minutes: actual 59.2; structural 43.5 (bias +10.9 to +20.2 min); D4 51.8 (bias +2.6 to +11.9 min): D4 removes about half.
* Regulars: p_start 0.869 vs 0.832 (bias -0.038 [-0.045, -0.030]); expected minutes structural 74.3 vs actual 72.0 (-2.3 min), D4 69.9 (+2.1 min).

### S4.7 result (exploratory)
Two-fixture player-gameweeks (779, 12 double gameweeks): forecast 4.19, actual 4.65, ensemble bias **+0.46 [+0.14, +0.74]** (+11.0%); structural +0.51 [+0.19, +0.78]; ridge +0.41 [+0.08, +0.70]. Likely starters (278): +0.86 [+0.03, +1.55] (+15.6%). Single-fixture: +0.08 [+0.06, +0.11] (+4.0%); single-fixture likely starters +0.03 [-0.02, +0.09] (+1.1%).
By season +0.41 / +0.63 / +0.40; by position GK +1.08 (46), DEF +0.20 (268), MID +0.58 (372), FWD +0.40 (93). Expected minutes in DGWs are unbiased (100.5 vs 100.5), so the under-forecast is in points per minute, not minutes.
