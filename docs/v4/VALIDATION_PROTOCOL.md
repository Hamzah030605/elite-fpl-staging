# Validation protocol (Stage 4)

How anything in this project is allowed to be called "better". Written before any GW14+ prospective outcome exists. Inherits `docs/v2/PREREGISTRATION.md`; where they differ this document is stricter.

## 1. Evidence classes
| Class | Definition | May support |
|---|---|---|
| **Prospective** | forecasts / recommendations archived (immutable, checksummed ledger record) *before* the deadline, scored after the gameweek is final (09:00 UK next day) | promotion decisions |
| **Retrospective walk-forward, untouched** | fitted only on information before each deadline, never inspected for tuning | motivation, ranking of candidates |
| **Development evidence** | any split that has been inspected for choices: 2023-24, 2024-25 and **2025-26 / 2026-27 GW3-12 (the "holdout", read repeatedly)** | hypotheses, effect-size estimates, never a promotion claim |
Every number in a report carries its class. Results from a holdout read are registered in `docs/v2/holdout_registry.json` (a repeat read of the same configuration is refused).

## 2. Point-in-time construction
For a forecast origin k: matches strictly before GW k; prices and club as listed for k; previous-season totals as the prior; the final fixture schedule is used (a known limitation: schedule vintage is not archived
historically; the forward ledger archives every fixture vintage from 2026-11-30). **Availability, news and injury flags are not archived historically**, so retrospective results measure the model *without* them; the live system adds them.
Leakage tests: scrambling all outcomes from GW k leaves forecasts bit-identical (`docs/v2/pit_audit.json`); price-change timing audited. Any new feature must pass the same scramble test.

## 3. Splits and fitting
* Models are always **fitted walk-forward** on earlier target gameweeks (blocks of 5), in the holdout as much as in development.
* Hyper-parameters are chosen on selection data only (S4.1/S4.2: 2023-24 + 2024-25) or by nested walk-forward; the final split is read once per frozen configuration.
* A prospective candidate is a frozen (version, definition hash). Changing features, hyper-parameters, training rule or decision rule makes a new version whose prospective status starts at zero. The prospective
  record is never used to tune a frozen candidate.

## 4. Metrics
**Forecast level (large sample, tractable):** RMSE, MAE, bias, Spearman; Poisson log-likelihood / deviance for count targets (goals, assists, team goals); Brier score and reliability for event probabilities (start, 60+, clean sheet); randomised PIT /
interval coverage for distributions; top-N calibration (top 5/10/20/50 and price >= 10); calibration by position, ownership and lead time.
**Decision level (low power, always reported with its power):** captain points (picked from the 20 most-owned and from a wider pool); lineup points from a template squad with exact substitutions; counterfactual transfer branches; season policy
trajectories net of hits; regret against the best feasible alternative. **Forecast accuracy and decision quality are reported separately; improved error does not by itself promote a model.**

## 5. Uncertainty and multiplicity
* Paired differences on identical rows. Resampling respects dependence: **gameweek-cluster bootstrap** for player-level or decision-level observations (players in one gameweek share shocks), **circular block bootstrap** (4-6) along a season path; 4000 resamples; the
  bootstrap's own coverage was verified by simulation (90-99% for nominal 95%).
* Every comparison reports effect size, interval, and the **minimum detectable effect**; "not significant" with MDE above the effect of interest is reported as *unmeasurable*, not "equal". (Stage 1: season paths MDE 3.4-6.7 pts/GW; counterfactual
  decisions 14-26 points sd per 4-week branch; captain MDE about 1.0 pt/GW.)
* Multiplicity: a grid search is a selection procedure. Selection is on one split and the claim is made on another (S4.1 demonstrates why: the best of 144 variants gained +0.0016 log-lik on selection and lost -0.0018 on test). Where several candidate
  claims are made at once, the family and the number of looks are stated, and Bonferroni-Holm is applied to the primary comparisons.
* Practical significance is stated in expected points per gameweek and per season, next to statistical significance.

## 6. Ablation and attribution
Changes are isolated: a bundle is never promoted unless each component has been evaluated alone against the control on the same rows and the interaction is reported.

## 7. Prospective shadow testing
`elitefpl shadow run` freezes the public information once, runs production and staging on private copies, and archives both recommendations, the frozen inputs, configuration, provenance (git commits, dirty flag, model hashes), solver status and chip plans
as an immutable record under `~/elite-fpl-ledger/shadow/GW<n>/<stamp>/` (`ledger --verify` checks the checksums). `candidates run` archives the forecasts of the control, structural, A and D4 models. Scoring: `shadow score`, `candidates score`, `ledger`.
The GW14 pre-experiment state is preserved at `~/elite-fpl-ledger/shadow/GW14/20261204T164905Z` and `~/elite-fpl-backups/gw14-preexperiment-2026-12-04/` (read-only, checksummed).

## 8. Promotion criteria (proposed; to be frozen by the owner *before* further outcomes are observed)
A challenger may be proposed for production only if **all** hold, over at least 10 and preferably 20 prospective gameweeks (10 is the *earliest review*, not a threshold):
1. **Forecast:** paired RMSE (all appearing players) lower than the control with a 95% gameweek-cluster interval excluding 0, effect at least 0.3% of RMSE, and no worse calibration in the top-20 and top-5 groups.
2. **Decision non-inferiority:** lower 95% bound of (challenger minus control) captain points and lineup points per gameweek above -0.5; shadow-run points net of hits not lower by more than the interval allows.
3. **Stability:** the forecast gain is present in at least two thirds of 5-gameweek blocks; no position or price group with a significantly worse result.
4. **Operational:** zero failed legality validations; deadline pipeline completes inside its budget with fallbacks tested; solver diagnostics show no unexplained time-limit losses.
5. **Mechanism:** an ablation explains which component produces the gain.
6. **Approval:** explicit written approval from the owner. No automatic promotion.
Rejections and negative results are archived with their data (`docs/v2/archive/`, `docs/v4/stage4/`).

## 9. Known limitations of this protocol
Power: two to three seasons of paths cannot resolve effects below roughly 110-150 points per season; forecast-level evidence is the only large-sample evidence. Availability history is absent before 2026-11-30. The holdout is development evidence. Bookmaker odds are
not available live. The 2026/27 bonus-point formula is not published (calibration monitored, `docs/v2/BONUS_RULES.md`).
