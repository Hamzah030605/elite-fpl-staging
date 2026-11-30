# Stage 1 report: correctness and evaluation infrastructure (2026-11-30)

Scope: `~/elite-fpl-staging-2` only (branch `staging-2`, **nothing committed, pushed or deployed**). Production
`~/elite-fpl` was fingerprinted before and after: all hashes identical. No FPL authentication, no account actions.
Tests: **95 passed** (49 inherited + 46 new); `ruff check src tests scripts/v2` clean.

## 1. Files changed
Modified (tracked): `src/elitefpl/cli.py` (+`snapshot`, `ledger` commands), `optimise/validate.py` (+chip/hit/free-transfer audit),
`optimise/vendor/open_fpl_solver/solver.py` (removed the contradictory `wc_gains_ft` option), `optimise/chips.py` and
`pipeline.py` (chip-week bug fix, ledger hook), `.gitignore` (+`data/ledger/`).
New: `src/elitefpl/evaluation/{bootstrap,nested,baselines,counterfactual}.py`, `src/elitefpl/forward/ledger.py`,
`tests/test_{rules_v2,ledger,evaluation_bootstrap,counterfactual,chips_v2}.py`, `scripts/v2/*` (9 scripts), `docs/v2/*`.

## 2. Official rules and the free-transfer question
Official Premier League pages (read verbatim) state: two chip sets; first set must be played before the GW19 deadline
(13:30 GMT Sat 2 Jan); one chip per gameweek; Free Hit cannot be played in GW1 and a GW19 Free Hit blocks a GW20 Free
Hit; "You will still be able to roll up to five free transfers". They are **silent** on banked transfers after a
Wildcard/Free Hit. The FPL help page is JavaScript-rendered and could not be read.
**Empirical verification** (public histories, 50 managers who played WC/FH this season, 464 ordinary manager-weeks;
19 weeks discriminate between rules): rule A (chip week leaves the banked count unchanged, no +1) mispredicted **0/19**;
rule B (+1 still added) 5/19; rule C (reset to 1) 14/19. Limits: top-of-league sample, GW2-12 only.
`wc_gains_ft` (rule B) was removed from the staging solver; `validate.check_chips_and_hits` independently audits chip
legality (one per week, window, availability, FH rules), hit counts and the free-transfer state for every plan.

## 3. Scoring, substitutions, captaincy vs reality
600 manager-weeks (50 managers, GW1-12): official gameweek score reproduced **exactly in 600/600**, including Bench Boost
49/49, Triple Captain 47/47, Free Hit 37, Wildcard 49. Automatic substitutions: the picks endpoint shows the squad *after*
substitutions, so the official swaps were reversed first (an earlier version of this check skipped that and was invalid).
Result: **122/122** non-Bench-Boost substitution weeks matched FPL's pairs exactly; 0 invented substitutions in 477 weeks
without any; one Bench Boost week lists substitutions that do not affect the score. Fuzz test: XI slot order never changes
realised points (0 of 20,000). Historical scoring reconstructs exactly for 2022-23..2025-26 (113,270 player-matches) and
for this season (7,236) with zero mismatches.

## 4. Point-in-time audit (docs/v2/pit_audit.json)
* Outcome invariance: scrambling every outcome from GW k onwards left forecasts and features **bit-identical** (GW8/20/33, 667-779 players).
* Prices: controlling for last round's points and demand, round-k points do not predict the price change into round k
  (-0.004+-0.016, +0.003+-0.016, -0.001+-0.015 in three seasons) while the next change responds (+0.20): archived prices are pre-deadline.
* Fixtures: archive holds the final schedule (every fixture's gameweek equals its played round). 13/11/7/5 non-standard
  gameweeks per season; ensemble RMSE 2.706 (standard) vs 2.713 (non-standard, 7,899 rows): no evidence of inflated accuracy,
  but schedule look-ahead cannot be proven absent. The ledger now archives every fixture vintage.
* Team membership: 25-31 mid-season club changes per season, all in transfer windows; snapshots list the club of the row.
* Availability/news: not archived historically (unfixable retroactively); the ledger starts the data set now.

## 5. Forward-test ledger
`forward/ledger.py`: every pipeline run archives forecasts, news, fixtures, squad state, recommendation and provenance
(git commit, dirty flag, model-file hashes, parameters) with per-file checksums, never overwriting; `elitefpl snapshot`
captures news/prices/fixtures cheaply (de-duplicated, schedulable); `elitefpl ledger --event N` scores archived forecasts
against realised points. First snapshot (675 players, 380 fixtures) and a full run archive exist in staging data.
Scheduling is not installed (needs your decision).

## 6. Pool-pruning audit (docs/v2/pool_pruning_audit.json)
Today's squad: pruned (161-168 players) and unrestricted (675) solves gave **identical objectives and identical decisions at
horizons 1/3/5/8** (pruned 3-4x faster). From-scratch squad builds (3 historical problems): pruning lost 0.77 (0.5%), 0.22 and
0.00 objective points and changed the squad in 2 of 3. Chip-search check (GW13 best all-chips schedule): identical objective
at cutoffs 60/30/0. Conclusion: safe for weekly transfers; use the unrestricted pool for Wildcard-style rebuilds.

## 7. Evaluation infrastructure
`evaluation/bootstrap.py` (circular-block and cluster bootstrap, effective sample size, MDE, power, sample-size), `nested.py`
(nested walk-forward selection), `baselines.py` (naive, shrunk, recent, fixture-adjusted PPG), `counterfactual.py`
(paired decision branches with common continuation and re-planning). Interval coverage verified by simulation (90-99% for nominal 95%).

## 8. Measured baselines (3 seasons, 103 gameweeks, 38,556 player-weeks; reproduces the README's documented table)
| model | RMSE | Spearman | top-20 pts | captain pts | MSE minus ensemble (95% CI) | captain minus ensemble (95% CI) |
|---|---|---|---|---|---|---|
| ensemble (control) | 2.707 | 0.457 | 4.887 | 6.88 | - | - |
| structural | 2.727 | 0.433 | 4.722 | 6.61 | +0.105 [+0.081, +0.129] | -0.27 [-0.88, +0.31] |
| ridge | 2.720 | 0.461 | 4.734 | 6.73 | +0.071 [+0.042, +0.101] | -0.16 [-0.94, +0.63] |
| shrunk PPG | 2.771 | 0.415 | 4.501 | 7.21 | +0.349 [+0.300, +0.398] | +0.33 [-0.19, +0.89] |
| fixture-adjusted PPG | 2.757 | 0.421 | 4.709 | 6.66 | +0.270 [+0.216, +0.322] | -0.22 [-0.99, +0.57] |
| naive PPG | 2.804 | 0.416 | 4.445 | **7.52** | +0.533 [+0.452, +0.622] | **+0.63 [+0.07, +1.24]** |
| recent PPG (last 5) | 2.912 | 0.408 | 4.283 | 6.18 | +1.154 [+1.066, +1.248] | -0.71 [-1.64, +0.30] |
Nested blend weight vs fixed 50/50: MSE difference +0.0011 [-0.0013, +0.0038]; weight 0.5 chosen in 19 of 22 blocks: no gain.
Season simulations (same MILP, no chips, 2 seasons x starts GW3/17): ensemble 56.9, shrunk PPG 57.8, fixture PPG 57.6, naive PPG 56.1,
structural 55.1, recent PPG 51.3 (0.88 hits/GW), ensemble without transfers 49.8 pts/GW. Ensemble minus: shrunk PPG -0.89 [-3.77, +2.38],
fixture PPG -0.69 [-3.42, +2.30], naive PPG +0.80 [-2.26, +3.92], structural +1.84 [-0.68, +4.19], recent PPG +5.61 [+0.95, +10.13],
no transfers +7.14 [+3.78, +10.55].

## 9. Power: what can and cannot be learned from real data
* Season paths (116 gameweek-observations): minimum detectable effect 3.4-6.7 pts/GW; about 1,400-2,500 independent gameweeks needed to detect +1 pt/GW.
* Counterfactual pilot (16 decisions, 4-week branches): spread **14-26 points per decision** (transfer-only and full-decision modes
  alike); MDE 10-18 points; roughly 475-1,370 decisions needed to detect +2. **This corrects the audit, which assumed about 4.**
* Weekly captain comparison: SE 0.35, MDE 0.98 pts/GW; 394 gameweeks needed for +0.5.
Implication: small decision-level improvements cannot be confirmed from real seasons. Stage 2 should rest on large-sample forecast-level evidence
(calibration, proper scores), calibrated simulation for stress tests, and effect sizes with intervals - as you specified.

## 10. Bugs found
1. (**Also present in production**) `pipeline.run` hard-coded Wildcard weeks `(12, 13, 14, 16)`. Since GW12 passed, forcing a Wildcard there raises
   `KeyError`: in the staging end-to-end run 18 of 64 chip schedules failed. Fixed in staging (weeks derived from the live horizon and filtered to the
   chip window; regression test); live recheck: 54 solved, 0 failed. Production will lose schedules until patched.
2. Validator did not check chip rules, hit accounting or free-transfer state (added).
3. Contradictory `wc_gains_ft` option (removed).
Checked and found sound: substitution logic, XI-order dependence, captain/vice fallback, selling price rule, point-in-time construction, scoring reconstruction.

## 11. Unresolved
* Solver does not enforce "GW19 Free Hit blocks GW20 Free Hit" (only the validator flags it); matters only for plans spanning GW19-20.
* 2026/27 "tweaks to the bonus points system" (official note, no detail read): scoring still reconstructs exactly, but the bonus *model* is unvalidated.
* Availability history unrecoverable; ledger needs scheduling to accumulate it.
* Stage 1 ran on the ensemble-vs-baseline contrast; Stage 2 experiments not started (as instructed).

## 12. Proposed next steps
1. Approve a minimal production hotfix for finding 10.1 (two-line change) - or keep production as is and accept degraded chip search.
2. Schedule `elitefpl snapshot` hourly (launchd/cron) to build the availability data set.
3. Stage 2, in order: fixture-aware ridge; top-end calibration of the ensemble (bias +0.44-0.64 at high predictions; naive PPG captaincy +0.63);
   minutes distribution with exact yellow-card suspension; Monte Carlo calibration; then the rest of your list - each against the 50/50 control with nested walk-forward.
4. Decide whether a calibrated simulator ("digital twin") should be built for decision-level stress tests, given the power results above.
