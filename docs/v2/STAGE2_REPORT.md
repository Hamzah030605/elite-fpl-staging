# Stage 2 report: predictive engine experiments, correctness items, forward testing (2026-11-30)

Scope. Everything below was done in `~/elite-fpl-staging-2` (branch `staging-2`) except the approved production hotfix.
**Nothing was committed, pushed, deployed or promoted; no FPL authentication or account action was used.** Production is
byte-identical to the hotfix record (section 1). The objective throughout is cumulative realised points net of hits, so each
experiment reports decision-level metrics next to forecast error, and a statistically significant forecast gain is not treated as a
decision gain.

## Headline

| Experiment | Forecast accuracy | Decision metrics (captain, lineup, transfers) | Verdict |
|---|---|---|---|
| A fixture-aware ridge | ensemble RMSE -0.17% dev, -0.16% holdout (both CIs just exclude 0) | captain picks differ in 3 of 113 gameweeks (uninformative); lineup +0.59 holdout [-0.07, +1.48]; transfers +0.94 dev, -8.7 holdout (6 decisions) | Tiny; keep as a candidate only |
| B top-end calibration | no calibrator beats the control (RMSE +0.001 to +0.012 worse on dev) | monotone maps cannot change picks; rank-changing ones are noise | **Reject.** The top-end bias is not stable: top-5 +0.49 on dev, -0.52 on holdout |
| C captaincy model | n/a | naive-PPG +0.82 pts/GW on dev [+0.16, +1.53] but **-0.86 on holdout [-1.66, -0.17]**; ranker and LambdaRank no better | **Reject.** The Stage 1 advantage did not persist; keep the ensemble |
| D expected minutes | minutes-class log-loss 1.080 -> 0.855 (dev), 1.050 -> 0.832-0.847 (holdout); stacked ensemble RMSE -0.8% dev, **-0.8% holdout** | captain +0.38 dev / +0.14 holdout, lineup +0.49 / +1.07 (all CIs include 0) | **Strongest candidate**; consistent in every season, position and gameweek type; needs prospective confirmation |
| E Monte Carlo calibration | 50/80/90% intervals cover 43/72/84% in production, 52/82/90% when calibrated (holdout) | -log P(best) improves 0.12 nats; blank-probability calibration worse on holdout | Adopt for *display* of intervals only; not for decisions |
| F bench-aware XI | model-implied +0.31 / +0.39 pts per GW | realised +0.27 dev, **-0.42 holdout** (CIs include 0; minimum detectable 1.5-2.5) | Plausible small gain, unproven; candidate for prospective test |

No finalist meets a bar I would put in front of you for promotion. The recommendation (section 9) is to keep production as is, run
D (and F) prospectively in shadow, and decide on promotion with at least 10 final gameweeks of prospective evidence.

## 1. Production hotfix (approved scope only)

The expired-Wildcard-week scheduling bug (hard-coded `extra_wc_weeks=(12, 13, 14, 16)` included the played GW12) is fixed by two
statements in `pipeline.py` and `optimise/chips.py`. Full record, diff, fingerprints and rollback: `docs/v2/HOTFIX_2026-11-30.md`
(copy in `~/elite-fpl-backups/hotfix-2026-11-30/`).

* Before/after on identical inputs: original 8 failed chip schedules, patched 0.
* Production tests 49 passed; ruff clean on the two files; full production run exit 0, `solve_failures = []`, 54 chip schedules solved, 0 failed, all plan validations ok.
* Fingerprints: pipeline.py `a7bd412f...` -> `3b8b0c0a...`; chips.py `039b3c66...` -> `f440c3fa...`; HEAD unchanged `39cfc77`; no other tracked file changed. **Re-verified at the end of this stage: both hashes equal the "after" record.**
* Rollback: `git checkout -- src/elitefpl/pipeline.py src/elitefpl/optimise/chips.py` (or copy the two files from `before/`).
* Uncommitted by design; the hotfix is not part of any commit until you approve one.

## 2. Remaining correctness items

| Item | Result |
|---|---|
| Consecutive Free Hit (GW19/GW20) | Constraint `use_fh[19] + use_fh[20] <= 1` is now in the solver itself, with 5 regression tests (`tests/test_free_hit_rule.py`) and an independent re-check in `validate.check_chips_and_hits`. |
| Bonus rules | Official 2026/27 text read verbatim: "tweaks ... to reduce overlap with defensive contribution points and improve the bonus-point prospects of goalkeepers, full-backs and attacking players"; no weights published. Exact scoring reconstruction is unaffected (it uses observed bonus); the *predictive* bonus model is separate and was measured (`docs/v2/BONUS_RULES.md`): goalkeeper bias moved from -0.065 (over-predicted, three seasons) to +0.049 (under-predicted, 2026/27, interval [-0.011, +0.122]). Worth about 0.05 points per goalkeeper-gameweek, so no recalibration; re-check at GW20 and GW30. |
| Unrestricted pools for Wildcard/Free Hit rebuilds | `REBUILD_POOL` used by Free Hit scans, every coordinated-schedule solve, and the pipeline's Wildcard plan (with a like-for-like `nochip11_full` baseline). Pruning stays only for ordinary transfer optimisation. Regression test added. Cost: staging's pipeline took 922 s against production's 280 s in the shadow run (partly machine contention). |
| Free-transfer rule wording | Reworded in `validate.py`, `myteam.py`, the solver comment and the tests: "empirically supported by public manager histories (0 of 19 discriminating weeks mispredicted; 5/19 and 14/19 for the alternatives), not officially confirmed". |

## 3. Forward-test ledger and shadow testing

Operations guide: `docs/v2/FORWARD_TEST.md`. Ledger root `~/elite-fpl-ledger/` (outside both repositories).

* **Scheduling (installed, approved):** hourly snapshot (minute 5) and, as an addition you did not explicitly approve, a deadline watcher every 5 minutes that touches the network only within 20 minutes of a deadline (hourly cannot reliably hit the last minutes). Remove either with `launchctl bootout gui/$(id -u)/<label>`.
* **Defect found and fixed:** the first plists used interval triggers; launchd counts awake time only, and the Mac apparently slept for about 1.5 hours, so the hourly job did not fire for 2.5 hours (gap in the archive, 19:55 to 22:22 UTC). Replaced with wall-clock triggers (run on wake). **The Mac must be awake near the deadline (Tue 1 Dec 18:30 UTC) for an immutable deadline snapshot to exist.**
* Guarantees implemented and tested: idempotent writes (content hashes), exclusive lock (no overlap), at most about 7 requests per run, 3 retries with back-off and a failure log, health and storage monitoring, read-only checksummed deadline snapshots, `ledger --verify`, no authentication, no retrospective modification.
* **Shadow run for GW13** (`shadow/GW13/20261130T195744Z/`, immutable): production code and staging code each ran on one frozen copy of the public data; `identical_information: true` (no frozen page changed, no extra page fetched). **Both recommend the same GW13 plan**: Rice out, Barnes in, Haaland captain, Wirtz vice, same XI and bench, no hit. They differ only in the best coordinated chip schedule (production WC14/FH13/TC15/BB16; staging WC13/FH14/TC15/BB17; staging solved 35 schedules to production's 62 under the unrestricted pool and the Free Hit rule). Provenance bug found in review (first uncommitted file not hashed) was corrected by an addendum, not by editing the record.
* **Candidate forecasts for GW13** archived 22:26 UTC (`candidates/GW13/20261130T222633Z/`, 20 hours before the deadline): control ensemble identical to production's own projection (0.0 difference), structural, Experiment A and D ensembles. A closing archive and shadow run should be taken tomorrow before 18:30 UTC (`elitefpl shadow run`, `elitefpl candidates run`); an opt-in job for this exists but is not installed (it costs 20-40 minutes of CPU per gameweek).
* Prospective intervals are not produced by either engine yet (recorded as null, not invented).

## 4. Method

* **Data:** enriched point-in-time frame, four seasons (205,908 player-gameweek-horizon rows; 2026/27 rebuilt from the live feed through GW12; two format defects in that rebuild were found and fixed: boolean columns written as 0/1).
* **Controls:** production ensemble rebuilt from the same walk-forward recipe; **identical to the Stage 1 archive to 0.0 on 190,685 rows** (actual, structural, ridge, ensemble and all four baselines).
* **Splits by forecast gameweek:** development = 2023/24 and 2024/25 in full plus 2025/26 up to GW19 (89 gameweeks, 84 with a control forecast); **holdout = 2025/26 from GW20 plus 2026/27 GW3-12 (29 gameweeks)**. Models are always fitted on earlier target gameweeks only; hyper-parameters and finalists were chosen on development data.
* **Metrics:** accuracy at one gameweek and for 3-gameweek sums; top-5/10/20/50 and price >= 10 calibration; captain among the 20 most-owned (and a shortlist pool) with regret, hit rates and rank correlation; lineup from a template squad with exact substitution rules; transfer decisions by paired counterfactual; effect sizes with gameweek-cluster or circular-block bootstrap intervals; effective sample size and minimum detectable effect.
* **Leakage and overfitting evidence:** invariance tests (features and walk-forward predictions do not change when later outcomes are scrambled), randomised-PIT diagnostics, and the holdout registry. The registry refuses a second read of an identical configuration; reads are listed here in full because several were repeated:

| Experiment | Holdout reads | Why |
|---|---|---|
| A, B | 1 each | as designed |
| C | 1 (per pool) | as designed |
| D | 2 | v1 used crude suspension flags; I tightened the suspension rule after seeing diagnostics on both splits (v2). Classification and stacking numbers differ in the 4th decimal; **v1 figures are primary, v2 exploratory** (both saved) |
| E | 3 | binned marginals (v1); redesign to tilted marginals after seeing v1 holdout results (v2); re-run after fixing a tilt bug found by a unit test (v3). **The holdout is no longer a clean test for E** |
| F | 2 | before and after the same tilt bug fix |
| Transfer counterfactual | 1 | 6 holdout decisions |

36 registry entries, 2 flagged repeats (docs/v2/holdout_registry.json). The clean test for D, E and F from here on is the prospective record.

## 5. Experiment results

### A. Fixture-aware ridge
Added the structural model's fixture quantities (home, expected goals for/against, clean-sheet probability, own/opponent strength)
to the ridge: global (A1), per position (A2), per position stacked on the structural forecast (A3); alpha 100 chosen on dev.
* Standalone A1 is not better than the production ridge (dev +0.002, holdout -0.004; intervals include 0). The gain appears only in the 50/50 ensemble: **-0.0046 [-0.007, -0.001] dev, -0.0044 [-0.008, -0.000] holdout** (about 0.17%). A2/A3 add nothing, which says the structural half of the blend already carries the fixture information.
* Captain: ens_A1 picks differ from the control in 2 of 84 (dev) and 1 of 29 (holdout) gameweeks, so the narrow intervals are artefacts of a mostly-zero difference series. Lineup: -0.06 dev, +0.59 [-0.07, +1.48] holdout.
* Transfers (paired counterfactual, 4-week horizon): +0.94 [-0.06, +2.45] on 18 dev decisions (sd 3.0 per decision), -8.67 [-22.3, 0.0] on 6 holdout decisions (sd 16).
* Cost: 26 s for all variants. Limitation: effect is at the noise floor of what these samples can resolve.

### B. Top-end calibration
Eight calibrators (linear, per position, isotonic, tail stretch, tail plus premium indicator) fitted walk-forward on earlier out-of-sample forecasts.
* None improves RMSE (dev +0.001 to +0.012, most intervals exclude 0 on the wrong side).
* The premise does not hold up. Ensemble bias in the top-N by forecast: top-5 **+0.49 [0.00, +1.01] dev but -0.52 [-0.99, -0.04] holdout**; top-10 +0.33 / -0.46; top-20 +0.31 / +0.11; top-50 +0.23 / +0.26. The under-prediction Stage 1 reported (0.44-0.64) is of the order of its own noise and reverses in the holdout, so a calibrator fitted on earlier data inherits the wrong sign (B1 holdout top-5 bias still -0.44).
* Global monotone maps cannot change a captain or lineup pick (verified: identical picks). Rank-changing variants moved captain points by -0.19 to +0.20 on dev (intervals include 0). Transfer counterfactual for B1: -0.11 dev, -0.17 holdout (negligible, since solver choices barely change).
* Recommendation: no top-end calibration.

### C. Dedicated captaincy model and the naive-PPG advantage
Candidates: naive/shrunk PPG, structural, ensemble (control), calibrated ensemble, a blend (weight chosen on dev), a ridge ranker and a LightGBM LambdaRank trained on candidate-pool rows only.
* **naive_ppg minus ensemble: +0.82 pts/GW on dev [+0.16, +1.53] (74 gameweeks), -0.86 on holdout [-1.66, -0.17] (29 gameweeks); pooled about +0.35.** Both periods exclude zero in opposite directions, which is non-stationarity (or a selection effect from having picked the best of several baselines after the fact), not an edge to rely on.
* Anatomy: picks coincide in 74% of dev gameweeks; when they differ, naive PPG wins 12-7 on dev (sign test p = 0.36, +3.2 points per disagreement) and loses 4-8 on holdout (-2.1). Disagreements are systematic: naive PPG picks cheaper, more often away players (mean price 10.4 vs 14.1; home 29% vs 67%); the ensemble leans on premium home fixtures.
* shrunk_ppg: +0.51 [-0.16, +1.19] dev, +0.03 [-0.90, +0.79] holdout. Ranker: +0.22 dev, -0.24 holdout. LambdaRank: -1.38 dev, -1.10 holdout (worse). Blend weight on the ensemble chosen on dev was 0.0 (pure naive), which is exactly the choice that failed on holdout: a demonstration of why the holdout exists.
* Power: minimum detectable effect 1.0-1.7 points per gameweek with 29-84 gameweeks. Differences below that cannot be separated from zero in any season-level test; the prospective archive now records naive and shrunk PPG so this is tested forward rather than assumed.

### D. Expected minutes (full distribution)
Classes: absent / 1-59 / 60+ minutes on single-fixture rows. Models: multinomial logit (D1), boosted trees (D2), boosted trees with exact suspension tracking and empirical-Bayes availability (D3).
* **The structural model's minutes distribution is badly calibrated** (it understates absence: 25% of pool rows do not play). Log-loss 1.080 -> 0.855-0.857 dev and 1.050 -> 0.832-0.847 holdout; ranked probability score 0.198 -> 0.177 and 0.194 -> 0.169; calibration error of P(60+) 0.102 -> 0.015 and 0.095 -> 0.013; of P(absent) 0.090 -> 0.018 and 0.086 -> 0.009 (best model, D3).
* Suspensions: the yellow-card ban rule is near deterministic (113 flagged dev rows, 99% absent; the structural model gave them 7.6%). The red-card rule flags 618 dev rows with 49% absent (base 28%; structural gave 16%); it cannot be sharper because the archive does not distinguish a straight red (3 matches) from a second yellow (1).
* Expected-minutes MAE is *worse* (28.2 vs 27.1) because it is a mean of a bimodal variable; the probabilities, not E[minutes], are the useful output. Injury news and hierarchical availability by news cannot be tested historically (no archived news); the forward ledger is collecting it.
* **Downstream** (D outputs stacked into the per-position ridge): ensemble RMSE **-0.0077 [-0.012, -0.003] dev, -0.0208 [-0.026, -0.016] holdout** (0.8%); 3-gameweek sums -0.007 / -0.037 [-0.045, -0.029]; standalone Spearman 0.451 -> 0.502 holdout. The gain has the same sign in every season block (5 of 5), every position (4 of 4, both splits), and for blank and double gameweeks (`expD_decomposition.json`).
* Decisions: captain +0.38 [-0.10, +0.93] dev and +0.14 [-0.48, +0.76] holdout (picks differ in 18/84 and 7/29 gameweeks; wins 9-8 and 2-3); lineup +0.49 [-0.26, +1.23] and +1.07 [-0.59, +2.90]; transfers +1.22 [-1.83, +4.33] on 18 decisions, -1.67 [-13.7, +9.3] on 6 holdout decisions. All decision intervals include zero.
* Cost: classification fits 117 s for all three models; one-off history features about 30 s; live inference about a minute. Limitation: single-fixture rows only; the solver still consumes the structural expected minutes.

### E. Monte Carlo calibration
Production simulator (structural rates, independent players, 20,000 draws) versus calibrated empirical marginals (zero mass from D, integer-valued, exponentially tilted so the mean equals the ensemble forecast) with independent (E1) or copula-linked (E2) players.
* Means: production simulator mean differs from the ensemble by RMSE 0.42 (dev) / 0.37 (holdout) points (goalkeepers +0.24, defenders +0.27 above); calibrated marginals match the ensemble to 1e-15 by construction.
* Intervals (randomised PIT, gameweek-cluster CIs): nominal 50/80/90% -> production 44.0/72.1/83.2% dev and 42.8/71.9/83.5% holdout; calibrated 54.8/82.0/91.4% and 52.4/81.6/90.1% (slightly wide on dev). Production intervals cover 6 to 9 percentage points less than nominal.
* Not uniformly better: the KS distance of the PIT is larger for the calibrated marginals (0.065 vs 0.057 dev, 0.081 vs 0.050 holdout) because realised points run above the forecast on average (PIT skewed upwards); P(haul >= 10) calibration improves on dev (ECE 0.027 -> 0.013) but not holdout (0.038 -> 0.036); P(points <= 2) is **worse on holdout** (0.045 -> 0.085) because the calibrated model over-predicts blanks (0.56 vs 0.49 observed).
* Joint behaviour: team-mate dependence is real (mean pairwise correlation of normal scores 0.112 dev, 0.192 holdout) and the copula estimates 0.117 and 0.121; production has none. It does not change P(best): -log P(best of winner) is 2.648 vs 2.649 (E1 vs E2), against 2.761 for production (dev) and 3.130/3.131 vs 3.253 (holdout), so the improvement comes from the calibrated marginals.
* Choosing the captain by P(best) instead of by mean is worse (dev 6.37 vs 6.53; holdout 3.93 vs 4.76), as expected under a doubling payoff.
* Event-consistent match simulation (team goals allocated to scorers) was not built; the copula captures dependence statistically but not scoreline logic. Recommendation: use calibrated intervals in reports; do not feed them to the optimiser. Cost: 80-90 s for 118 gameweeks.

### F. Bench-aware lineup optimisation
Exact substitution rules in a vectorised evaluator (verified equal to the scalar reference on random scenarios), all 550 legal XIs enumerated, 30-XI shortlist, all 6 bench orders, captain and vice among the top three. Scenarios: calibrated, copula-linked, with absence from D.
* Realised on template squads (double-fixture gameweeks skipped: 12 per split): **+0.27 [-0.77, +1.32] dev (8 better / 11 worse / 37 equal), -0.42 [-1.46, +0.62] holdout (6 / 7 / 13)**, pooled about +0.05. The model's own expectation of the gain is **+0.31 and +0.39** points per gameweek (about 12-15 points over a season if the model is right). Minimum detectable effect 1.5-2.5, so neither confirms nor excludes it.
* The decision changes often (bench order in 73-88% of gameweeks, XI in 61-77%, captain in 7-12%), mostly among near-ties. Independent versus correlated scenarios give nearly the same decisions. Cost 1.0-1.3 s per squad against effectively zero for the deterministic rule.
* Limitation: template squads, not the manager's own squads, and no Bench Boost interaction. A full-season replay with transfers would add noise without adding power.

## 6. Transfer-decision performance (finalists, paired counterfactual)
Reference path = control from a from-scratch squad at GW3; every second gameweek the first week is decided by a candidate and the next three by the control; realised net points including hits (docs/v2/stage2/counterfactual_stage2.json; 301 s).
Dev: A1-ensemble +0.94 [-0.06, +2.45], D4-ensemble +1.22 [-1.83, +4.33], B1 -0.11 (n = 18 decisions each). Holdout: A1 -8.67 [-22.3, 0.0], D4 -1.67 [-13.7, +9.3], B1 -0.17 (n = 6). Standard deviations per decision are 3 to 16 points, so 18 decisions can detect about 2-4 points and 6 decisions about 14-17 points. This test is nearly powerless; it shows no harm that could be resolved and no benefit.

## 7. Compute cost
Frame build 4 seasons about 70 s each (31 s in parallel); controls 6 s; A 26 s; B 9 s; C 4 s; D about 2 min; E 80-90 s (+15 s for the production Monte Carlo on history); F 80 s; transfer counterfactual 301 s; shadow run: production 280 s, staging 922 s; live candidate archive about 2 minutes.

## 8. Tests and verification
132 tests pass (49 inherited, 83 new across Stage 1 and 2); ruff clean on `src`, `tests`, `scripts/v2`. New in this stage: Free Hit constraint, rebuild-pool, snapshot job (idempotence, retries, lock, immutability, deadline logic, storage), shadow (frozen information, deviation detection, scoring, cumulative comparison, provenance), pre-deadline window, minutes features (point-in-time invariance), calibrated marginals (tilt exactness, absence mass, mean alignment), randomised PIT, copula correlation, walk-forward leakage guard, holdout registry, 550-XI enumeration against brute force, vectorised substitutions against the scalar rule, live features equal historical features, candidate scoring. Two real defects were found by tests or review (tilt clipped negative shifts; provenance missed the first changed file) and fixed, and one operational defect (interval triggers) was fixed.

## 9. Limitations and recommendations
**Limitations.** (1) All season-level evidence is underpowered for effects below about 1 point per gameweek; "not significant" is not "no effect", and I have not treated it so. (2) D, E and F holdouts were read more than once; only the prospective record is clean from here. (3) 2026/27 history is 10 gameweeks from a rebuilt archive. (4) No historical injury news exists, so availability models cannot use it yet. (5) Template squads stand in for real squads in C and F. (6) Chips are not exercised in the counterfactual. (7) The staging engine runs the unrestricted pool, which costs 3x the compute.

**Recommendations (for your decision; nothing has been promoted).**
1. Keep production as it is, with the approved hotfix. No evidence here justifies changing captaincy, calibration or the blend.
2. Treat **D (minutes distribution stacked into the ridge)** as the lead candidate and **F (bench-aware XI)** as a secondary one. Run both prospectively. Suggested promotion bar for D: at least 10 final gameweeks with the stacked ensemble's RMSE below the control's (interval excluding zero) and no worse captain or lineup totals; for F: realised lineup totals not below the deterministic rule over 15 gameweeks.
3. Decisions I need from you: (a) whether to install the opt-in pre-deadline job (shadow run plus candidate archive every gameweek); (b) whether I may integrate D into the staging pipeline's projections (staging only) so shadow recommendations include it; (c) whether to commit the staging branch (nothing is committed); (d) whether to keep the 5-minute deadline watcher.
4. Today: keep the Mac awake from about 18:00 UTC on Tuesday; I can run the closing shadow run and candidate archive on request before the 18:30 deadline.
