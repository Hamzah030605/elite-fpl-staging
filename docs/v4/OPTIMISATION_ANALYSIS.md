# Optimisation analysis (Stage 4)

All problems below are the live GW14 state of entry 5804101 on the frozen information set of the archived shadow run `~/elite-fpl-ledger/shadow/GW14/20261204T164905Z` (public FPL data, 2026-12-04 16:49 UTC), solved with HiGHS on the 8-core, 8 GB Mac.
Experiments: S4.3 / S4.3b / S4.3c (solver status, limits, load), S4.8 (why the horizons disagree), S4.4 (value of budget). Raw rows: `docs/v4/stage4/`.

## 1. What is being optimised
See `MODEL_SPECIFICATION.md` section 5. In short: the MILP maximises J = discounted expected points of XI + captain + weighted bench and vice, minus 4 per hit, plus heuristic terms (value of banked transfers, 0.2 per transfer made, 0.08 per million banked).
**J is not expected points.** The report's "Objective" column mixes decayed 8-week and undiscounted 11-week values; each row now states which (`reports/report.py::objective_tag`).

## 2. Solver status, gaps and time limits (S4.3)
New in Stage 4: every solve records HiGHS status, primal objective, dual bound, relative gap and run time; each plan carries one of `optimal`, `within_gap`, `time_limited`, `unknown`, and the report, the summary JSON and the dashboard show it. No plan is called optimal without proof (tests: `tests/test_solver_diagnostics.py`, `tests/test_report_solver.py`).

**Time limit versus result, quiet machine** (requested gap in brackets; "bound gap" = how many objective points could still be gained):

| Problem | limit | wall | objective | dual bound | gap | status |
|---|---|---|---|---|---|---|
| 8-week recommended (0.5%) | 30 s | 7.8 s | 328.22 | 329.34 | 0.34% | within gap (1.1 pts left) |
| 11-week no chips (0.5%) | 30 s | 30.4 s | 624.28 | 628.40 | 0.66% | time-limited |
| | 60 s | 60.5 s | 624.28 | 627.74 | 0.55% | time-limited |
| | 120 s | 62.1 s | 624.28 | 627.37 | 0.50% | within gap (the first incumbent was already the answer) |
| 11-week Bench Boost + Triple Captain (1%) | 30 s | 30.5 s | 632.09 | 648.71 | 2.63% | time-limited (16.6 pts left) |
| | 60 s | 60.8 s | 632.09 | 648.30 | 2.57% | time-limited |
| | 120 s | 120.6 s | 642.83 | 647.36 | 0.71% | stopped by the clock inside the 1% gap |
| | **240 s** | **125.5 s** | **644.19** | 647.36 | 0.49% | within gap |
| 11-week Wildcard (1%, pruned pool) | 30 s | 15.9 s | 627.18 | 630.86 | 0.59% | within gap |

So the pipeline's 240 s limit is enough *only if the Bench Boost/Triple Captain solve has the machine nearly to itself*: it needs about 125 s on 8 free cores. The first incumbent (632.09) is found within 30 s; the next 12 points need branch-and-bound work.

**Load and concurrency (S4.3b, S4.3c).** (a) Eight busy CPU processes alongside one solve: still 644.19, in 137 s. (b) Four copies of the solve at once (240 s): all four returned 632.09, time-limited. (c) Four copies at a 480 s limit: all four reached 644.19 within the gap in 233 s each.
Runs with 3 and 8 concurrent copies were **invalidated**: the Mac went to *idle sleep* during them (`pmset` log: 17:23:04-17:31:43 and 17:33:39-17:49:08 UTC), and HiGHS's clock is wall-clock, so the limit expired while the machine was asleep. These rows are kept in the data file marked invalid and are not used. (An earlier note in this stage that time limits "overshoot by 2.4x under oversubscription" was wrong and is withdrawn: the overshoot was sleep.)
The loss seen in the 2026-12-04 16:15 DEV report (BB/TC chip gain +7.8 instead of +19.9; objective 632.09 instead of 644.19) is reproduced by four simultaneous solves and is therefore a consequence of two pipelines running at once (both dashboard refresh buttons were pressed), not of the data or the model. The first move of every plan was unchanged.

**Policy adopted in staging.** The three 11-week solves use 480 s (`pipeline.LONG_SOLVE_SECS`); they still stop at their requested gap, so a quiet run takes the same time. The refresh path in the dashboard takes a lock, so two refreshes cannot overlap (`app/refresh.py`). **Not changed in production:** production's solves still use 240 s; the equivalent one-line change (and its test) is recommended below and needs your approval.
Residual risks that no limit fixes: sleep (wall-clock limits), and a second pipeline started by hand. The pre-deadline orchestrator already serialises production and staging and kills process groups on timeout.

## 3. Why do the 1-, 3-, 5- and 8-week plans disagree? (S4.8)
Each candidate GW14 move was forced and the problem re-solved at each horizon (production settings). J difference from the best move at that horizon (objective points; solver bound gap in brackets):

| Move | H=1 | H=3 | H=5 | H=8 |
|---|---|---|---|---|
| Van Hecke -> Hill | **0.000** | 0.448 | 0.082 | **0.000** |
| Thomas -> Hill | 0.011 | 0.368 | **0.000** | 0.526 |
| roll (no transfer) | 0.452 | **0.000** | 0.238 | 0.016 |
| Gomez -> Gross | 0.646 | 0.867 | 0.671 | 0.318 |
| Van Hecke -> Muharemovic | 0.192 | 1.080 | 1.075 | 0.820 |
| (bound gap) | (0.00) | (0.00) | (0.13) | (0.63) |

* **Verdict: a tie, not a strategic disagreement.** The three moves the plans actually choose among (Van Hecke -> Hill, Thomas -> Hill, rolling) are within 0.53 objective points of each other at every horizon; the project's tie threshold is 0.5 expected points and the 8-week solver bound gap is 0.63. Each horizon crowns a different winner because the differences are below the resolution of the model, not because the horizons value different things.
* In GW14 itself the transfer adds 0.70 expected points (XI plus captain: 54.51 vs 53.81); the roll gives it back through the value of the banked transfer and later weeks, which is consistent with the 3-week plan (short horizon, heuristic free-transfer value) rolling.
* The 11-week no-chip plan's move (Gomez -> Gross) is 0.3-0.9 points behind at every horizon: inside the noise of the 8-week problem, below it at the shorter horizons.
* **Causes tested.** *Discounting / heuristic terms:* with the free-transfer, per-transfer and bank terms switched off and no discount, H=1, 3 and 5 are still ties (regrets <= 0.6); the ordering changes (Van Hecke -> Hill now wins at H=3 and H=5), which shows the heuristic terms decide ties. *Terminal-state bias:* not separable from the above at these differences. *Solver tolerance:* explains the 8-week ordering (gap 0.63 > regrets). *Pool pruning:* the first moves are identical to the unrestricted pool (Stage 1/3). *Projection uncertainty:* the standard deviation of a four-week decision outcome is 14-26 points (Stage 1), 30-50 times the differences here.
* **Limitation.** The 8-week no-heuristic undiscounted problem did not converge in 40 s (bound gap 73.5, incumbents 62-71 points apart); those rows are not interpretable. Notably, the heuristic terms make the long problem *much easier to solve*; removing them is not a free simplification.

## 4. Value of budget and of price timing (S4.4)
**Shadow price of budget.** On 11 states of the default 2025-26 policy path (every third gameweek), the five-gameweek undiscounted optimum with the bank raised by 0.1 / 0.5 / 1.0 million:
mean gain 0.12 / 0.65 / 1.63 points (per 0.1m: 0.124 / 0.129 / 0.163; median 0.00 / 0.126 / 0.147). So **about 0.13-0.16 expected points per 0.1m over five weeks, i.e. about 0.03 points per gameweek per 0.1m**, with 45% / 91% / 100% of states showing any gain. Noise: 13 of the 44 solves hit the 25 s limit and individual solves vary by about +-0.3, so the smallest step is not resolved; the 1.0m figure is the reliable one.
**Price-timing oracle.** For the 15 best forecast-points-per-million players each gameweek (a proxy for transfer targets), 17.6-19.8% rose in the next gameweek (mean rise 0.18-0.20 of 0.1m per target, three seasons). An oracle that buys one transfer a week exactly one gameweek before its rise saves 6.7-7.7 units of 0.1m per season (about 0.7m). Valued at the shadow price and held on average half the season, that is **about 3-5 expected points per season for a perfect oracle** (0.8-1.2 if the benefit is counted only inside one five-week window).
Consequences: (1) price movements are worth at most a few points a season even with perfect foresight; realistic capture is a fraction; a price model is **low priority** and early "beat the rise" transfers are not justified when they cost any expected points (a 0.1m rise is worth about 0.03 points a week).
(2) **Goalkeeper insurance.** A 0.5m premium for a bench goalkeeper costs about 0.13 points a week at the shadow price; the bench-goalkeeper weight (0.03 x about 3.3 expected points) values the slot at about 0.1. The premium is not justified by the model; the optimiser's choice of a cheap backup is consistent.
(3) Team value should not be accumulated for its own sake; it matters only through the budget.

## 5. Earlier optimisation evidence still in force (Stage 3, inherited)
Free-transfer values 2.63 / 1.34 / 0.82 (estimated) vs 2.0 / 1.6 / 1.3 (heuristic): no measurable difference in realised points; removing all free-transfer terms doubled reversed transfers and added hits. Horizon and discount: no setting beat 8 weeks / 0.9 (all intervals include 0; H1 worst). Terminal value as specified: not supported. Unrestricted pool: used up to 8 weeks; an 11-week rebuild over 675 players does not converge in 600 s. Default HiGHS threads are fastest for one solve (50 s vs 165-360 s at 4/2/1 threads).

## 6. Recommendations
1. **Staging** (done): record solver status/gap everywhere; 480 s for the three 11-week solves; refresh lock. 
2. **Production** (needs approval, one line plus test): raise the same three limits from 240 to 480 s, and add the diagnostics. This changes no recommendation on a quiet machine and protects the chip-timing numbers when anything else is running.
3. **Never run two pipelines at once**; keep the Mac awake through deadline windows (idle sleep was observed on 2026-12-04 while jobs were running; the keep-awake agent from GW13 expired on 2026-12-01).
4. Treat first-move disagreements between horizons as ties unless the regret exceeds the bound gap and 0.5 points; the report should say "tie" explicitly (the decision-confidence module already does for captaincy and transfers).
5. Do not build a price model now; do not buy goalkeeper insurance with budget.
6. Open: scenario-based or value-function treatment of future information remains unimplemented; free-transfer and bank values remain heuristic because they cannot be resolved with two or three seasons of paths.
