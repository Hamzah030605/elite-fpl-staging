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


---
# Stage 5 pre-registrations (written 2026-12-04 18:30 UTC, before any Stage 5 result)
Common rules: production control and frozen D4 (`docs/v5/D4_FREEZE.json`) are never changed; chronological validation; selection and test periods/scenarios separate; paired comparisons with common random numbers or
gameweek-cluster bootstrap; **primary metric = cumulative realised (or, in a model world, simulated) points net of transfer deductions across legal sequential decisions**; forecast metrics are supporting only;
minimum practically meaningful improvement (MPMI) = **0.3 points per gameweek (about 11 per season)** unless stated, which is below what the history can detect and therefore decides what is *worth* looking for, not what can be *confirmed*;
negative results are reported. Compute is capped so that nothing runs after 08:00 UTC on 2026-12-05 (GW14 pre-deadline job starts 08:55 UTC).

## G Sequential transfer optimisation (stochastic information world)
* **Question.** Given identical forecasts, does a different decision policy (value of a banked free transfer; heuristic versus pure expected-points objective) earn more net points when future availability news arrives sequentially?
* **Formulation.** Finite-horizon control, T = 5 gameweeks from a historical decision state s0 (squad, selling prices, bank, free transfers). Information at deadline t: availability A_{p,t} in {fit, out} (two-state Markov chain per player, P(fit->out) = h, P(out->out) = rho, calibrated to the ledger and Stage 2 zero-minute rates), and nothing else (forecast means are static: limitation). Realised points | fit ~ calibrated pmf (Experiment E marginals) with mean m_{p,t}; 0 | out. A policy maps the information history to (transfers, XI, captain, vice, bench); non-anticipativity is enforced by construction (the solver at deadline t sees only A_{.,1..t} and forecasts conditioned on them: P(fit_u | A_t) by propagating the chain). Reward = simulated points of the effective XI (exact auto-substitutions) - 4 x hits; a common terminal adjustment (forecast points of the final squad over the next two weeks) is added to every policy so end-of-horizon behaviour is not rewarded.
* **Policies (identical forecasts).** P0 incumbent (horizon 4, decay 0.9, heuristic free-transfer values scaled by c = 1, 0.2 transfer penalty, 0.08 bank value, one hit per week); P0(c) with the free-transfer value scale c in {0, 0.5, 1, 1.5, 2} (the *endogenous* value of a banked free transfer is the c* that maximises simulated points; not assumed to be 2 points); P1 pure expected points (undiscounted, no heuristic terms). A scenario-based first-stage evaluation (Monte Carlo rollout of the incumbent) is run only if P0(c) shows a dependence on c that exceeds the MPMI.
* **Data.** 2025-26 default-policy path states (every third gameweek, 11 states; forecasts_h8 archive); scenarios: 40 (seeds 0-19 for choosing c*, seeds 20-39 for testing). Hazards h, rho calibrated beforehand (below) and fixed.
* **Calibration check (before running).** Share of regulars' zero-minute gameweeks announced before the deadline, from the news ledger (GW13: status at the deadline against minutes); sensitivity {0.3, 0.6, 0.9}.
* **Primary metric.** Mean simulated net points over the 5 weeks, paired by (state, scenario); cluster bootstrap over states x scenarios (4000). **Secondary:** hits, transfers made, churn, banked free transfers at the end, solve time.
* **Success / promotion.** A policy variant is a *candidate* only if its paired improvement over P0 is >= MPMI x 5 = 1.5 points per 5-week path with a 95% interval excluding 0 on the test scenarios AND the same sign on the selection scenarios. **Reject** otherwise.
* **Stopping.** If P0(c) is flat (all |difference| < 0.5 points per path) after 20 scenarios x 6 states, stop and report "the incumbent's free-transfer valuation is not leaving measurable points". Budget: about 45-90 minutes on 3 workers.
* **Value of waiting (G2).** Same world with a within-gameweek information stage: a share q of the gameweek's absences is announced between "early" and the deadline. Policy "early" transfers on pre-news beliefs; policy "late" acts at the deadline. Value of waiting = late - early minus the price cost (0.03 points per 0.1m per gameweek x expected rise). Reported with the ledger-based estimate of q; **no statistical claim from the two archived gameweeks.**

## H Joint chip optimisation (GW14-19, all four first-half chips available)
* **Questions.** (1) Do the chip schedules the incumbent chooses maximise forecast expected cumulative points? (2) How large are chip interactions (joint gain minus the sum of single-chip gains)? (3) What is the opportunity cost of playing each chip now? (4) Does an adaptive (threshold) policy beat a fixed schedule on historical windows? (5) Are the current-season rules as implemented?
* **Formulation.** For chips C = {WC, FH, BB, TC} and weeks W = {14..19}, pinned-week joint MILP solves (one chip per week, windows to the GW19 deadline); gain g(c,w) = J(chip c in week w) - J(no chips); interaction I(S) = J(S) - sum g; opportunity cost of playing c now = max_{w' > now} g(c,w') (best remaining, at the same solver gap) - g(c, now). Adaptive rule: play c in week w if g(c,w) >= theta x E[max_{w'>w} g(c,w')], theta fitted on earlier seasons.
* **Data.** The 18:04 UTC chip-schedule search of the live state (60 solved schedules); fixtures to GW19 (blank/double check); historical windows 2023-24..2025-26 (overlapping 6-gameweek windows) for BB and TC on template squads (forecast archive), WC/FH not historically testable.
* **Primary metric.** (Live) joint expected gain with solver gap; (historical) realised chip points of fixed vs adaptive vs independent policy, paired by window, block bootstrap; MPMI 3 points per chip per half-season.
* **Success / promotion.** A policy is a candidate only if its paired improvement has an interval excluding 0; otherwise the incumbent stays. **No chip is activated** and nothing is promoted by this experiment.
* **Stopping.** Historical comparison stops after the overlapping-window analysis (no power to separate policies is expected; MDE reported). Budget: minutes (reuses solves).
* **Rules.** Re-read the official current-season chip rules (Stage 1 read them on 2026-11-30); report any difference.

## I D5 expected-minutes challenger (separate version; D4 frozen)
* **Hypothesis.** Features describing a return from a layoff (matches since the last appearance, length of the layoff, starting status before it, minutes in the last match, substitute-appearance streak, team rest days, shrunk player start rate) reduce the returner bias (start 0.50 predicted vs 0.68 realised) and improve minutes calibration without hurting other players.
* **Formulation.** Multi-class (absent / 1-59 / 60+) boosted classifier as in D4 with the added features; hierarchical shrinkage for the player-level start rate by an empirical-Bayes beta prior per position; stacked into the same ridge as D4 so that only the minutes model differs. Ablation: D4; D4 + layoff features; + congestion; + shrunk player rate; each against frozen D4 and the control. The assist blend is tested separately (already S4.2b) and **not** included.
* **Data / protocol.** The Stage 2 frame (205,908 rows), walk-forward by blocks of 5 gameweeks, development 2023-24 to 2025-26 GW19, holdout 2025-26 GW20+ / 2026-27 (a registered read once per frozen configuration; development evidence by now). D5 definition and hash frozen before the holdout read.
* **Primary metric.** Multi-class log-loss and calibration of P(start), P(60+), expected minutes on (a) the returner cohort and (b) all players; downstream ensemble RMSE, captain and lineup points (supporting). MPMI: returner start-probability bias reduced by at least half with no worsening of overall log-loss (paired cluster interval excludes 0 on the improvement or at least non-inferior).
* **Promotion / rejection.** D5 is archived prospectively next to D4 as an independent identifiable model; it is *not* a promotion candidate before 10 prospective gameweeks. Reject D5 if it does not improve returner calibration or worsens overall log-loss.
* **Budget.** About 30-60 minutes of CPU.

## K Double-gameweek forecasting (decomposition, no blanket correction)
* **Question.** Why are two-fixture players under-forecast by 0.46 points (+11%)?
* **Method.** Rebuild each player-gameweek's realised points by scoring component (appearance, goals, assists, clean sheets, goals conceded, saves, bonus, cards, defensive contribution) from the archive and compare with the stored component forecasts for single- versus two-fixture rows; stratify by season, position, expected minutes, number of the double gameweek in the season (first vs later), team strength; test the minutes assumptions (second-match start probability 0.93, total minutes), fixture aggregation (is the sum of two single-fixture forecasts biased?), selection (starters), and small-sample randomness (permutation of the double/single label over gameweeks, 4000 draws).
* **Primary metric.** Share of the +0.46 attributable to each component with intervals; **success** = a component or stratum that explains most of the excess and is stable across seasons; otherwise "not established". **A correction is proposed only if** it is walk-forward estimable, stable in all seasons, and survives the permutation test. No correction is applied in Stage 5 either way.

## L Optimisation quality and regret
* **Method.** (a) *Heuristic-term regret on identical forecasts:* for the same 36 states of each of three seasons (every gameweek of the default policy's path) solve the 5-week problem with the incumbent objective and with the pure expected-points objective (undiscounted, exact -4 hits, no heuristic terms) from the same forecasts and pool; regret of the incumbent's first move = pure-objective value of the pure-optimal first move minus that of the incumbent's first move (noise-free, forecast-expected points). (b) Pool effects: unrestricted vs pruned vs top-60 on the same states (Stage 3 numbers recomputed on these states). (c) Solver gap: share of states where regret < bound gap. (d) Realised points of both first moves (low power, reported). (e) Hindsight-optimal first moves *only* as a diagnostic upper bound.
* **Tie threshold (principled).** Two recommendations are effectively tied when their expected-point difference is below max(solver bound gap, 0.5) points, where 0.5 is the tie threshold of the confidence module (stated advantages are realised at about 0.3-0.7 of face value, S3.7).
* **Success.** A quantified regret distribution (mean, quantiles) per horizon; if mean heuristic-term regret per decision is below 0.1 expected points, record "no recoverable gain from re-weighting the objective" and stop.

## J Coherent match-level simulation (audit and targeted test)
* **Claim to test.** Under a mean-maximising objective, dependence between players does not change the optimal XI/captain/transfer because expected points are linear in each player's points; it matters only where the rules are nonlinear (automatic substitutions, vice-captain inheritance, Bench Boost) through *correlated absences*.
* **Method.** Mathematical argument plus a numerical check on the GW14 squad: expected bench value and bench ordering under independent absences vs team-correlated absences (the event simulator and E's copula) with common random numbers; report whether any ordering or captain changes. Promote nothing unless a decision changes by >= 0.3 expected points.
* **Stopping.** Done only if time remains after G, H, I, K, L.

---
# Stage 5 results (appended 2026-12-04; development evidence unless stated)

### K result: double-gameweek under-forecast (`scripts/v5/k_dgw.py`, `docs/v5/stage5/k_dgw.json`)
**Verdict: real but unstable in magnitude; mechanism localised to attacking returns, not minutes; no correction is warranted.**
* The structural forecast decomposes exactly by scoring component (the rebuild from archived stats equals the archived totals in 99.55% of 41,591 rows). Two-fixture players (779 rows, 12 double gameweeks): structural bias +0.513 [+0.199, +0.779]; **goals +0.192 [+0.081, +0.306], assists +0.204 [+0.139, +0.279], defensive contribution +0.068 [0.000, +0.146]**; appearance +0.049 [-0.005, +0.093], clean sheets +0.027 [-0.173, +0.199], goals conceded -0.031, bonus +0.003, cards +0.009; **expected minutes 100.6 vs 100.8 actual: minutes assumptions are not the cause.** Single-fixture players: goals -0.003, assists +0.060, defensive contribution +0.058 (the general assist/DC under-forecast of S4.2), so the double-gameweek-specific excess is goals +0.19, assists +0.14, DC about +0.01.
* Not small-sample luck: a permutation over gameweeks (4000 draws, random sets of 12 gameweeks) gives mean bias 0.090 (sd 0.034) against 0.460 observed, p < 0.00025; dropping any one double gameweek leaves the bias in [0.357, 0.538]; 9 of 12 double gameweeks are positive.
* Team selection explains little: starters of clubs that have a DGW this season are under-forecast by +0.064 [+0.007, +0.118] in their *single* weeks (other clubs -0.004), against +0.433 [+0.078, +0.782] in double weeks. At team level, goals scored in double gameweeks were 3.707 against a modelled 3.183 (+0.524 [+0.140, +1.007], 41 club-double-gameweeks); in single weeks +0.043 / -0.014.
* **Instability:** the ratio of actual to modelled team goals in double gameweeks is 1.083 (2023-24, 21 club-weeks), **1.441 (2024-25, 10)**, 1.065 (2025-26, 10). A walk-forward multiplier fitted on earlier seasons helped once (2024-25: MSE 5.94 -> 5.33, bias still +1.12) and hurt once (2025-26: bias +0.19 -> -0.38, MSE 2.52 -> 2.57). **A blanket correction would not have worked out of sample; none is introduced.** Open: whether double-gameweek fixtures systematically involve more open matches (unmodelled) needs more double gameweeks than three seasons provide.
* Points per 90 of likely starters: single 3.75 actual vs 3.36 forecast; DGW 3.95 vs 3.21.

### H result: chip policy (`CHIP_POLICY_ANALYSIS.md`)
**Verdict: incumbent retained; no alternative improves on it.** Live GW14-19: Bench Boost +12.0-12.6 in every week (spread 0.51), Triple Captain 5.8-6.5 (0.67), Wildcard 3.35 now falling to <=1.6, Free Hit <=1.0; ten best joint schedules within 1.6 points (21.94 to 20.38; solver bound gap 1.76); no blank or double gameweek in GW14-24. Historical sliding windows (88 per chip): Triple Captain, incumbent +9.80 vs adaptive +7.40 (incumbent better by +2.40 [0.20, 4.61]) and vs arbitrary week +7.13 (+2.67 [0.92, 4.28]); Bench Boost: all policies equal an arbitrary week (12.28 / 12.89 / 12.93 / 12.74; differences vs incumbent +0.60 [-0.99, +2.49] and +0.65 [-2.03, +2.97]). No chip activated. Rules: official page confirms windows, one chip per week, GW19 Free Hit blocks GW20 Free Hit; **banked-free-transfer retention after a Wildcard / Free Hit is not stated officially (empirical rule retained).**

### I result: D5 (`D5_MODEL_SPECIFICATION.md`)
**Verdict: modest, consistent minutes improvement; pre-registered improvement bar (halve the returner bias) not met; archived prospectively as an independent challenger, not a promotion candidate.** Overall minutes log-loss -0.0026 development, -0.0018 holdout (intervals exclude 0); lead-0 returner P(60+) bias +0.089 -> +0.073, minutes bias +5.8 -> +4.7, returner log-loss 0.879 -> 0.859; rotation, rest and competition features add nothing for returners; downstream ensemble RMSE 2.698 (D4) -> 2.696 (D5), captain and lineup points identical to D4. D4 and D5 lead-0 forecasts correlate 0.9997. D5-layoff-v1 hash `65a29029316f1621`, frozen before GW14 outcomes.

### J result (`scripts/v5/j_dependence.py`, `docs/v5/stage5/j_dependence.json`)
**Verdict: dependence between players has no decision value for a mean-maximising policy; prototype not promoted; stopped.** Theory: expected points are linear in each player's points, so correlation of points cannot change a mean-maximising choice; only the nonlinear substitution rules can respond, through correlated *absences*, which no existing model produces. Stress test on the GW14 recommended squad (6,000 scenarios, exact-substitution optimiser of Experiment F, absences clumped by club with weight lam in {0, 0.3, 0.6, 1.0}, identical marginals; P(three or more absent) rises from 0.111 to 0.175 at lam = 1): XI and bench order never change; captain Haaland throughout; the vice-captain changes (Calvert-Lewin to Gabriel) only at lam = 1. **Regret of ignoring dependence: 0.0000 expected points at lam 0.3 and 0.6, 0.0003 at lam = 1.**

### G result (complete, 864 of 864 paths; `STOCHASTIC_CONTROL.md` section 5)
Earlier partial figures (doubling at -0.53 per gameweek; pure objective +0.06) were computed on an incomplete run and are withdrawn. Complete result, per five-week path against the incumbent: c0 (no free-transfer value) selection +1.48 [-0.59, +3.32] (+0.30 per gameweek) but **test -0.13 [-1.38, +1.01] (n = 144)**: the selection gain did not replicate; c2 (double) all pairs -1.00 [-1.88, -0.36] (percentile bootstrap) or [-2.15, +0.14] (t-interval over six states); pure objective all pairs -0.69 [-2.97, +1.24]. No candidate by the pre-registered rule; incumbent stays. Six clusters: intervals are optimistic. Value of waiting: not simulated yet (queued); ledger evidence for GW13 shows almost no availability news in the last 18 hours (2 of 677 players newly flagged).

### L result (complete, 30 states; `DECISION_REGRET_ANALYSIS.md` section 4)
Horizon 3: mean regret 0.257 pure-objective points per decision [0.133, 0.398], 20% of states above max(gap, 0.5), same first move in 50%; horizon 5: solver-limited (mean bound gap 0.78, negative mean regret), not interpretable. Pre-registered stop rule (< 0.1) not met at horizon 3, but Experiment G shows no realised gain from the pure objective, so no change. Realised next-gameweek difference +1.13 [-1.90, +4.50] (one gameweek, underpowered).

---
# Stage 6 pre-registrations (written 2026-12-04 21:15 UTC, before any Stage 6 result was computed)
Order of work (fixed): (0) finish Stage 5 (done except items needing AC power, listed in `docs/v6/STAGE6_REPORT.md`); (1) M and S (information-value upper bounds); (2) P, Q, N from the archive; (3) R reuses S's machinery; (4) O is a framework plus data capture only (one gameweek of availability history exists). Evidence classes are labelled **simulation / historical / prospective** in every result. The archive is the walk-forward forecast archive of three seasons (2023-24 to 2025-26); the holdout registry applies (a holdout is development evidence once read). Multiple-testing control: within an experiment the confirmatory family is declared below; anything else is descriptive and labelled so.

## M. External forecasting benchmarks
* **Hypothesis:** our projections are competitive with independent forecasts. **Data actually accessible and legitimate:** (a) FPL's own `ep_this`/`ep_next` from the public bootstrap endpoint, **prospectively only** (timestamped by our capture, `scripts/v6/external_capture.py`); the historical `xP` column in the archive is excluded as already established (Stage 2 audit: correlation 0.69 with realised points, maxima above 23: captured after kick-off); (b) bookmaker pre-match odds, football-data.co.uk (used in N). Bookmaker anytime-scorer and clean-sheet markets, third-party projection sites and predicted-lineup sites: **not accessed** (no free, terms-compliant, timestamped source established; no paywall or access control is bypassed).
* **Baseline:** incumbent ensemble, frozen D4, D5, FPL `ep_next`. **Metric (prospective):** per gameweek, RMSE and Spearman of each forecast against official realised points on the common player set, top-20 and captain-pick realised points; scored only when the gameweek is complete. **Claim rule:** no statement of external superiority or inferiority from fewer than ten scored gameweeks; one-gameweek results are reported as descriptive. **Historical check available now:** a leakage diagnostic of the archive `xP` (share of zero-`xP` rows among players with zero minutes) to document why it is not a benchmark.

## S. Value of perfect information (diagnostic upper bounds)
* **Hypothesis:** the expected-points gain from perfect knowledge of a forecast component ranks the components by research value. **Design:** the incumbent policy (H = 3, decay 0.9, 15 s solves; `experiments/policy_sim.py`) re-run on the archive with oracle forecasts, seasons 2024-25 and 2025-26 (2023-24 lacks walk-forward ridge for early gameweeks), three start points per season (gameweeks 3, 14, 25; each path from a freshly optimised common start squad built from the baseline forecast), identical solver settings, same realised outcomes and rules.
* **Oracle ladder (conditional-mean oracles, not outcome copies, except the last):** `A` availability (played at least once), `M` minutes class (0 / under 60 per fixture / 60 or more), `T` team result (clean sheet, goals scored 0/1/2/3+), `M+T`, `M+T+P` (plus the player's goals 0/1/2+ and assists 0/1+), `ALL` (realised points). Oracle forecast = E[points | information, ensemble forecast, position], fitted by least squares on lead-0 rows (in-sample: these are diagnostics, not forecasts) and applied to every lead. Not constructible from the archive: injuries beyond the minutes class (contained in A and M), price changes (the simulator uses actual prices), fixture rearrangements (the archive holds the realised fixtures): **reported as not measured.**
* **Metric:** realised points net of hits per gameweek, paired differences against the baseline path from the same start squad; circular block bootstrap over gameweeks (block 4) within path, paths treated as exchangeable. **Decision rule:** a component whose perfect-information gain is under 1 point per gameweek (about 38 per season, comparable to the path-to-path noise) is declared not worth development effort; components are ranked by the gain of the nested step they add. **Stopping:** run once; no tuning.
* **Limitations stated in advance:** the oracle is conditioned on realised events in the forecast horizon only; the ranking is for *this* decision system and horizon; a component can be valuable but unreachable (football randomness); the ladder is order-dependent, so the step values are reported with the reverse order for `T` and `M` alone.

## P. Decision-weighted forecasting and winner's curse
* **Hypothesis:** among the players an FPL manager actually considers (the top of each ranking), the forecast is optimistic (winner's curse) and a shrinkage that depends on forecast uncertainty improves the realised value of decisions. **Sets (fixed):** captaincy candidates = top 10 by forecast per gameweek; transfer candidates = top 10 per position per gameweek among players priced within 1.0 of the position median of the top 20; Wildcard candidates = top 30 by three-week summed forecast; the optimiser's own picks are examined in S/R paths (descriptive). **Statistics:** mean forecast minus realised (selection bias) and calibration slope of realised on forecast within each set, against the all-player value; gameweek-cluster bootstrap.
* **Challengers (each fitted only on earlier seasons: train 2023-24 to test 2024-25, train 2023-24 and 2024-25 to test 2025-26; no tuning on the test seasons):** (C1) position-wise linear recalibration of the ensemble; (C2) uncertainty-aware shrinkage: realised ~ forecast + forecast x (uncertainty proxies: expected-minutes risk 1 - P(60+) proxy from `c_xmins`, matches played, nfix, price), ridge-regularised; (C3) the top-set-weighted version of C2 (weights proportional to the player's chance of being in the top set). **Primary decision metric:** realised points of the top-1 / top-3 captain candidates and of the top-5 transfer candidates under raw versus recalibrated ranking (paired by gameweek, block bootstrap). **Secondary:** top-set bias and slope. **Rule:** a challenger is a candidate only if the primary metric improves in both test seasons with the pooled interval excluding 0; otherwise rejected. No risk penalty is added to the primary objective; the aim is unbiased expected returns.

## Q. Adaptive ensemble audit
* **Hypothesis:** the fixed 50/50 structural/ridge blend is near-optimal and context-dependent weights do not improve decisions. **Compared:** fixed 0.5; global optimal weight; per-position; per-context (rotation risk tertiles of `c_xmins`, matches played, returners from `returner.py` layoff features, horizon 0/1/2+); hierarchical shrinkage of context weights toward the global weight (empirical-Bayes, variance of weights across contexts estimated chronologically); an expanding-window regularised stack. All weights are estimated on earlier seasons only (same two train/test splits as P). **Metric:** squared error, plus decision-weighted error on the P sets; **rule:** promotion needs a downstream decision improvement (P's primary metric) in both test seasons, a forecast-level gain alone is not sufficient; subgroups smaller than 500 player-gameweeks in the training seasons are merged into the global weight.

## N. Market-implied probabilities
* **Hypothesis:** de-margined bookmaker probabilities carry incremental information about team goals beyond the team-strength model, and a chronologically estimated blend improves player forecasts. **Existing evidence (not re-litigated):** Stage 2/4 audit: odds beat the team model by 0.010-0.017 log-likelihood per team-match; archive `structural_mkt` (weight 0.75, lead 0 only): player RMSE 2.7039 against 2.7072 for the ensemble, better in 3/3 seasons; season simulations underpowered; production uses weight 0.0. **Tested here:** (1) de-margining method on match 1X2 and over/under 2.5: proportional normalisation (incumbent) against the power method and Shin's method, by log-loss and ranked probability score on 1X2 and by log-loss on over 2.5, football-data.co.uk pre-match average columns only (closing columns excluded as leakage); (2) market-implied lambdas versus the team model's `lam_for`/`lam_against` for realised team goals, and blend weight w in lambda_blend = (1-w) x model + w x market estimated by expanding-window maximum likelihood (train earlier seasons, test the next); (3) player-level: `structural_mkt` recomputed at the chronological w, lead 0, RMSE and the P decision metrics. **Not tested (data not accessible):** anytime-scorer, clean-sheet and team-goal markets; no new odds source is scraped. **Rule:** any blend is a prospective-challenger candidate only; production's weight stays 0.0 without explicit approval.

## R. Full-season policy benchmark
* Same machinery and paths as S. **Policies (identical information):** the incumbent (H3, decay 0.9); greedy one-week (H1); rolling H5; the incumbent on `structural`-only and `ridge`-only forecasts; the incumbent on a simple fixture-based forecast (shrunk points per game, from the archive); hindsight-optimal (the S `ALL` path) as a diagnostic upper bound only. Frozen D4 and D5 have no multi-week historical forecasts (their archives are lead 0), so they are **not** in R. **Reported per path:** realised points after hits, hits, transfers, free-transfer utilisation, captaincy returns, solver seconds. **Power statement (from the validation protocol):** three seasons cannot resolve a difference under roughly 110-150 points per season; R is a gross-failure check and a benchmark ladder, not a basis for promotion.

## O. Team news and tactical information
* A framework and a measurement only. The hourly news ledger (since 2026-11-30) holds official availability flags, news text, set-piece order fields and their timestamps; reliability of an official flag is measured as the realised share of absent players by flag level at the deadline (GW13 onward, thresholds for a claim: at least 30 flagged players per level and three gameweeks). Press-conference, predicted-lineup and cup-participation sources are not integrated (no timestamped history, terms of service not reviewed); nothing overrides a numerical projection.

---
# Stage 6 results (2026-12-04; each experiment run once as pre-registered; details in `docs/v6/`)
* **M (external benchmarks): no valid historical benchmark exists; prospective capture started.** Archive `xP` is excluded (consistent with post-kick-off capture: zero for 75.5% of zero-minute player-gameweeks against 28.3% of played; correlation 0.57 with realised points yet RMSE 2.89 against 2.73). FPL `ep_next` captured 2026-12-04 21:04 UTC for GW14 (correlation with our ensemble 0.78; Wirtz 11.0 against 4.6, Barnes 8.2 against 4.6 are the large disagreements); **descriptive until scored; no superiority claim before ten scored gameweeks.** Bookmaker scorer/clean-sheet markets and third-party projections not accessed. The capture agent is proposed, not installed.
* **N (market-implied probabilities): team-level information is real, the player-level gain is small.** De-margining method irrelevant (differences at most 0.0003 log-loss). Market minus team model per team-match Poisson log-likelihood +0.0150 [+0.0047, +0.0263] (proportional), Shin +0.0138, power +0.0103; chronological blend (w = 0.80 to 0.85) +0.0116 [+0.0012, +0.0226] (split A) and +0.0167 [+0.0071, +0.0274] (split B). Player level (lead 0): RMSE 2.6119 to 2.6089 and 2.7602 to 2.7568, MSE difference intervals include 0; captain top-3 +0.06 / +0.27 points per gameweek. **Candidate for a prospective challenger only; production weight stays 0.0.**
* **P (decision-weighted forecasting): no consistent winner's curse at lead 0; all three challengers rejected.** Captain-set bias -0.43 then +0.35, transfer sets under-forecast in both seasons (slope 1.15 to 1.17), Wildcard sets mildly optimistic (+0.35, +0.15). No challenger improves captain or transfer decisions in both seasons; forecast RMSE worse for all.
* **Q (adaptive ensemble): fixed 50/50 retained.** Context weights differ (starters 0.64, rotation 0.35 to 0.50, newcomers 0.40, forwards 0.69) but the best variant gains at most 0.12% MSE in one split and loses 0.15% in the other; no downstream improvement.
* **S (value of perfect information, S-oracle ladder on 54 season paths):** points per gameweek over the incumbent (58.9) with perfect knowledge of availability +2.1 [+0.2, +4.1], minutes class +4.5 [+2.4, +6.5], team result +11.7 [+9.6, +13.8], minutes plus team +19.1, plus player goals and assists +39.5, realised points +44.8 [+41.7, +48.1]. Everything found so far (market information, D5 minutes) closes about 0.3 to 1% of the relevant gap: at most about 0.1 to 0.2 points per gameweek. Partial-information (slope) runs queued.
* **R (policy benchmark, partial):** structural-only forecasts -3.19 points per gameweek [-5.13, -1.25] against the ensemble, ridge-only -0.01 [-2.18, +2.14]. Horizon and simple-forecast policies queued; D4/D5 not in R (no multi-week archives).
* **O (team news): not executed beyond data capture.** The pre-registered threshold (at least 30 flagged players per flag level over at least three gameweeks) is not met: one gameweek of availability history exists.
