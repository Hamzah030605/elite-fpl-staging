# Pre-registration: frozen prospective candidates and Stage 3 experiments (2026-11-30)

Written before any GW13 outcome exists and before any Stage 3 result was computed. Committed to the local `staging-2` branch; the commit hash is the
proof of what was fixed when. Production stays the control; no model here is promoted.

## 1. Evidence status
* **The 2025-26 GW20+ / 2026-27 GW3-12 "holdout" has been inspected repeatedly (D, E, F more than once) and is now development evidence.** From here on
  the only clean evidence is prospective: forecasts and recommendations archived before their deadline (`~/elite-fpl-ledger`), scored after the
  gameweek is final (09:00 UK time the next day).
* **Frozen candidate definitions.** A frozen candidate is identified by its version string and definition hash; any change to features, hyper-parameters,
  training rule or decision rule creates a new version whose prospective status starts again at zero (earlier prospective data then count as development
  evidence for the new version). The prospective record is never used to tune a frozen candidate.
* Ten gameweeks is a **review milestone, not a promotion threshold.** At each review the following are examined together: effect size and its
  uncertainty, calibration, practical significance (points per gameweek and per season), and decision performance (captain, lineup, transfers, hits).

| Candidate | Role | Frozen definition | Identifier |
|---|---|---|---|
| Production ensemble | Control | 0.5 structural + 0.5 ridge (production code, tag `prod-stable-2026-11-28` plus the approved hotfix) | `control` |
| D challenger | Challenger, versioned | structural blend with a per-position ridge stacked on the minutes-class probabilities of a boosted classifier; features, hyper-parameters, horizon (5 gameweeks) as in `experiments/challenger.py::definition()` | `D4-ens-v1`, hash `b4e9dda62bbc0ab8` |
| A fixture-aware ridge | Research candidate | 0.5 structural + 0.5 global ridge on production features + fixture features, alpha 100 | `ens_A1_global` (archived in `candidates/`) |
| E interval model | Experimental interval reporting | calibrated empirical marginals tilted to the ensemble mean, absence from D, Gaussian copula with team-mate and opponent correlations | `E-ens-v3` (`experiments/mc_calibration.py`) |
| F bench-aware XI | Prospective test | exact-substitution expected-points optimisation over 550 XIs, 6 bench orders, captain/vice among the top three, 4000 scenarios | `F-v3` (`experiments/xi_opt.py`) |
| B top-end calibration | **Archived: rejected** | eight calibrators; none improved accuracy and the bias changes sign between periods (Stage 2 report, section 5B) | none |
| C captaincy model / naive PPG | **Archived: rejected** | advantage +0.82 on development, -0.86 on holdout; ranker and LambdaRank no better (section 5C) | none |

Prospective comparisons per gameweek (all against `control`, identical deadline-time information): forecast RMSE/MAE/Spearman and top-20 calibration of A and D
forecasts; captain and template-squad lineup points; for shadow runs the recommended XI, captain, bench order, transfers and chip, scored after
substitutions and hits; for E the coverage of 50/80/90% intervals and event calibration; for F realised lineup points against the deterministic rule.

## 2. Stage 3 experiments (staging only; pre-specified)
Common rules: nested walk-forward fitting; paired comparisons on identical gameweeks and states; uncertainty by gameweek-cluster or block bootstrap; effect
sizes with minimum detectable effects; decisions judged by realised points net of hits, never by solver objective alone; both **fixed-state decision
comparisons** (counterfactual, from identical squads) and **independent season-policy trajectories** (each policy plays its own season) are reported
because they answer different questions (value of one decision versus value of a policy including its consequences). All Stage 3 retrospective results
are development evidence; they can motivate a candidate but cannot promote one.

**S3.1 State-dependent free-transfer valuation.** Estimate V(f) = optimal objective with f banked free transfers at the start of a fixed 6-gameweek
horizon (undiscounted, exact hit costs, no heuristic FT terms) on states sampled every third gameweek from the reference paths of three seasons; marginal
value M(f) = V(f+1) - V(f), f = 1..4, as a function of squad quality (expected points of the best XI), number of flagged players, fixture-difficulty index and
budget. Compare with the solver's heuristic (cumulative 1.5, 3.5, 5.1, 6.4, 7.5, i.e. marginal 1.5, 2.0, 1.6, 1.3, 1.1, plus 0.2 per transfer made).
Test in the policy simulation: heuristic vs estimated mean marginal values vs a zero-value control. The 0.2 transfer penalty and the FT state value are
varied separately (and together) to expose double counting. Primary metric: season net points; secondary: hits, transfers made.

**S3.2 Horizon and discount.** Policy simulation over horizons {1, 3, 5, 8} x decay {0.8, 0.9, 1.0} (undiscounted included); seasons 2023-24, 2024-25,
2025-26 from GW3 (H = 8 only on 2024-25 and 2025-26 because of cost); 15 s solver limit, gap 1%. Primary metric: season net points; weekly paired differences
with block bootstrap; the heuristic default (decay 0.9) is the reference.

**S3.3 Terminal squad valuation.** Add to the objective lambda x sum over the final-week squad of the player's expected points in the next m weeks x 0.75 (the
share of a squad's points that count). With H = 3 and m = 2 (forecasts exist for five weeks) and lambda in {0, 0.5, 1.0}, test whether H = 3 plus terminal value
approaches H = 5 at lower cost, and whether it reduces transfers reversed within three weeks ("churn") and plan instability (first-move change when the horizon is
extended).

**S3.4 Joint match-event simulation.** Per fixture: team goals from Poisson (rates from the structural model), goals allocated to on-pitch players in
proportion to expected-goal rates times minutes, assists allocated among the other on-pitch team-mates, clean sheets and goals conceded taken from the
*opposing* team's simulated goals, minutes from the full class distribution of Experiment D (absent / 1-59 with substitution timing / 60+), cards, saves,
defensive contribution and bonus as in the production simulator. Validation on 2023-24 to 2025-26 candidate pools against the production simulator and
the copula model: marginal coverage and randomised-PIT uniformity, teammate and opponent correlation of normal scores, P(best) log score, event
reliability; coherence checks (a team's players' goals never exceed the team's goals; opposing clean sheet and goals are exclusive).

**S3.5 Chips under uncertainty.** Fixed schedule (best week by the forecasts available at the start of the half) versus adaptive policies (decide each
week: play now if the forecast gain exceeds a threshold relative to the expected best remaining week, with the threshold chosen on earlier seasons) for Bench
Boost and Triple Captain on template squads, seasons 2023-24 to 2025-26, both halves; only information available at each week is used; legality constraints
(one chip per week, windows, GW19 expiry) are enforced. Reported with the caveat that six windows per chip give almost no power.

**S3.6 Optimisation-induced selection bias.** Out-of-fold forecast optimism for sets chosen by optimisation (top-N per position, template XI, captain
picks) measured as realised minus forecast. Remedies compared: hierarchical (empirical-Bayes) shrinkage towards position means with reliability estimated
out of fold; bootstrap re-estimation of the forecast model (shrink to the bootstrap mean of the selected players' forecasts); posterior-predictive ranking by
the calibrated predictive distribution of Experiment E. No universal haircut is considered. Metrics: selected-set bias, forecast RMSE, captain and lineup
points.

**S3.7 Decision confidence.** Output per recommendation: expected advantage over the best alternative, uncertainty of that advantage, realised outcome
variance, expected regret, recommendation stability over input perturbations, and an explanation of changes since the previous run. Statistical tie =
the 95% interval of the advantage contains zero and the expected advantage is below 0.5 points; material = otherwise. Validation: reliability of the stated
probability that the top captain pick outscores the runner-up, over all historical gameweeks.

**S3.8 Runtime.** Profile the unrestricted rebuild solves (time by pool size, by horizon, by gap, by thread count); candidate pruning (top-N by expected value
and by value per price) with the objective loss against the full pool; caching; parallel execution; the deadline fallback behaviour (already implemented and
tested in `forward/predeadline.py`). Objective loss is reported for every shortcut; a shortcut is acceptable only if the loss is under 0.1% of the objective on
all tested states.

## 3. Reporting
Stage 3 report: mathematical specifications, results with intervals, computational cost, tests, unresolved limitations and recommendations; negative
results are reported in full.
