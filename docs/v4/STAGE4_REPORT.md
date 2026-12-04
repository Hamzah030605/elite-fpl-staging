# Stage 4 report: mathematical audit, targeted experiments, staging reliability (2026-12-04)

Scope and constraints honoured: all work in `~/elite-fpl-staging-2` (working tree, **uncommitted**), `~/elite-fpl-apps` and `~/elite-fpl-ledger`. Production `~/elite-fpl` is untouched (clean tree at `da4afde`; `pipeline.py` / `chips.py` hashes equal the hotfix record). No commit, push, merge or deploy; no FPL authentication or account action; no archived prediction overwritten; the optimisation objective is unchanged.
Evidence class of every retrospective number below: **development evidence** (the 2025-26 GW20+ / 2026-27 holdout has been read repeatedly). Documents: `MATHEMATICAL_AUDIT.md`, `MODEL_SPECIFICATION.md`, `RESEARCH_ROADMAP.md`, `EXPERIMENT_REGISTRY.md`, `VALIDATION_PROTOCOL.md`, `OPTIMISATION_ANALYSIS.md` (this directory); data in `stage4/`; scripts in `scripts/v4/`.

## 1. Headline
1. **GW14 pre-deadline predictions were preserved before any experiment**: read-only checksummed copy `~/elite-fpl-backups/gw14-preexperiment-2026-12-04/`; immutable shadow record `~/elite-fpl-ledger/shadow/GW14/20261204T164905Z` (both pipelines, identical information, both valid, `ledger --verify` ok); candidate archive `candidates/GW14/20261204T164858Z`.
2. **The GW14 recommendation did not change across five runs** (15:30, 16:15, 16:27, 16:49, 18:04 UTC): Van Hecke -> Hill, Haaland captain, no chip. The experiments are about the quality of the machinery, not about a different answer.
3. **The audit found no flaw that changes a recommendation, and no measurable decision-level gain available from retuning.** It found three measured systematic biases (double gameweeks, returning players' minutes, assist rates), one operational weakness with a measured loss (long solves under shared load) and several heuristics that cannot be resolved with the available data.
4. **Delivered engineering:** solver status/gap recorded and labelled everywhere; a detached, locked, validated, atomically published dashboard refresh that keeps the last validated result; a challenger / solver / freshness tab; objective labels in the report; 25 new tests (173 pass, ruff clean).
5. **Honesty about power:** nothing here is shown to change realised points; the effects are forecast-level or bounds. The largest lumps (chip timing under uncertainty, free-transfer/horizon design) cannot be resolved with two or three seasons of paths.

## 2. Current architecture (exact)
Public FPL API (no authentication) -> cache with TTLs (bootstrap 30 min, fixtures 60 min, player histories 6 h, entry 15 min) -> point-in-time snapshot -> structural model (team Poisson, EB rates, minutes, defensive contribution) -> ridge -> 50/50 ensemble (production control) [staging also: D4-ens-v1 challenger from the minutes-class classifier] -> player pool (pruned, or unrestricted up to 8 weeks) -> HiGHS MILP, one solve per plan (h1, h3, h5, h8, 11-week no-chip / BB+TC / WC) in a 4-worker process pool -> robust-recommendation tie-break (undated injuries) -> independent legality validator -> chip-schedule search (pinned weeks, 4 workers) + Free Hit scan -> report, summary JSON, run archive.
Around it: hourly snapshot and 5-minute deadline watcher (launchd), pre-deadline orchestrator (heavy phase T-125..T-60 min, refresh T-25..T-6, last-good retention), ledger (append-only, checksummed), shadow runs, candidate archives, decision-confidence report; two labelled local dashboards (`~/elite-fpl-apps/apps.sh`, DEV :8501, STAGING :8502). Specification: `MODEL_SPECIFICATION.md`.

## 3. Weaknesses identified, ranked by points at stake (full table in `MATHEMATICAL_AUDIT.md`)
| # | Weakness | Measured | Points at stake / season |
|---|---|---|---|
| 1 | DGW players under-forecast | +0.46 [+0.14, +0.74] per two-fixture player-GW (+11%); starters +0.86 (+15.6%); 12 DGWs, 3 seasons, all positions | order 2-10, unproven |
| 2 | Long chip solves return a first incumbent under shared load | BB+TC 632.09 vs 644.19 (-12.1, -1.9%); chip gain +7.8 vs +19.9 | misleads about 20 pts/season of chip advice; fixed in staging |
| 3 | Returning players' minutes understated | start rate 0.50 vs 0.68 (+0.18 [+0.12, +0.24]); +0.45 pts per returner-GW | order 1-5 |
| 4 | Objective is not expected points; plan objectives not comparable | read; S3.1-S3.3 | unavailable (not resolvable) |
| 5 | Hand-set bench / vice weights | F model-implied +0.31-0.39 pts/GW; realised unproven | order 10-15 if real |
| 6 | Assist rate ignores persistent skill | +0.0033 log-lik on test, every season | order 0-3 |
| 7 | Ridge x availability double counts injury risk | analytical bound about 5% of xP for flagged players | unavailable (no availability history) |
| 8 | Mac idle sleep during jobs; DEV dashboard's fragile refresh button | observed | operational |

## 4. Experiments completed (pre-registered in `EXPERIMENT_REGISTRY.md`; results appended there)
| ID | Question | Result | Verdict |
|---|---|---|---|
| S4.1 | Can the team-goal model be improved by tuning decay, xG weight, penalty, or a Dixon-Coles correction? | best of 144 variants +0.0016 on selection, **-0.0018 [-0.0053, +0.0016] on test**; rho = 0.000; clean-sheet Brier unchanged | **Rejected: current settings at a flat optimum** |
| S4.2 | Are rate-shrinkage constants and a finishing blend better? | goals: all within +-0.0013, finishing blend no gain; **assists: phi 0.5 +0.0033 on test, positive in all four seasons (forwards +0.016)** | goals closed; assist blend kept as research candidate |
| S4.2b | Does the assist blend change forecasts and decisions? | dev RMSE 2.730 -> 2.728 (-0.001 [-0.0017, -0.0006]); top-5 bias +0.541 -> +0.407; captain -0.036, lineup -0.048 (CIs include 0); holdout RMSE unchanged, captain +0.10 [0, +0.31], lineup +0.48 [-0.38, +1.52] | **small, consistent, decision effect unmeasurable; not promoted** |
| S4.3 / 3b / 3c | What do solver time limits and shared load cost? | quiet: BB+TC 644.19 in 125 s; 4 concurrent at 240 s: 632.09 (time-limited); at 480 s: 644.19; 8 CPU burners alone: no loss; k=3, k=8 runs invalid (sleep) | **Confirmed; 480 s adopted in staging, proposed for production** |
| S4.4 | What is budget worth; is a price model worthwhile? | +0.13-0.16 pts per 0.1m over five weeks (+1.0m -> +1.63); perfect price-timing oracle saves about 0.7m/season = about 3-5 pts/season | **Price model low priority; bench-goalkeeper premium not justified** |
| S4.6 | Are returning players' minutes biased? | p_start 0.499 vs 0.680; P(60+) 0.442 vs 0.660; D4 halves the minutes bias | **Confirmed; proposed fix S5.2** |
| S4.7 | DGW calibration (exploratory, registered after the run) | as in section 3 | hypothesis for S5.1 |
| S4.8 | Why do 1/3/5/8-week plans disagree? | first moves within 0.53 objective points at every horizon; bound gap 0.63 at 8 weeks | **A tie, not a strategic disagreement** |
| S4.5 | Dashboard reliability (engineering) | end-to-end detached refresh: ok in 520 s, atomic publish, last result kept as `latest.prev`; 12 unit tests cover failure, timeout, overlap, stale lock, wrong gameweek, missing challenger | **Delivered** |

First prospective evidence (GW13, one gameweek: no inference possible): production and staging recommended the same plan and both scored 64.0 net; forecast RMSE control 2.417, D4 2.411, structural 2.432, fixture-aware ridge 2.434, naive PPG 2.669; captain points control 8, D4 2; template-squad points identical (45).

## 5. Rejected or closed approaches
Team-model retuning and Dixon-Coles (S4.1); goal-rate finishing blend and rate-constant retuning (S4.2); time-limit explanation by CPU load alone (S4.3b) and by oversubscription overshoot (an earlier claim, withdrawn after the power log showed idle sleep); horizon disagreement as a strategic difference (S4.8); a price model for now (S4.4). Earlier stages: top-end calibration (B), captaincy model (C), terminal value as specified (S3.3), haircut (S3.6).

## 6. Remaining uncertainty
Everything retrospective is development evidence; the double-gameweek bias rests on 12 DGWs; the returner effect on 197 player-gameweeks (consistent in all four seasons); S4.4's shadow price is noisy (13 of 44 solves time-limited at 25 s); availability and news were not archived before 2026-11-30, so injury/availability handling cannot be backtested; free-transfer and bank values, horizon and decay cannot be resolved with the data; chip timing under uncertainty rests on six windows per chip.

## 7. Estimated contribution to FPL decision quality
Not measurable at decision level. Bounds from measured quantities: DGW calibration order 2-10 points a season, returner minutes order 1-5, assist blend order 0-3, price timing at most 3-5 even for an oracle, exact bench-aware XI order 10-15 *if* the model-implied gain were real. These are upper-order guesses, not forecasts, and they overlap. The reliability work protects about 20 points of chip advice from silent degradation and removes a failure mode on deadline day.

## 8. Final comparison
| | Production control (50/50 ensemble) | D4-ens-v1 (frozen challenger, trained through GW12) | Assist-blend ensemble (phi 0.5; new, research candidate) |
|---|---|---|---|
| Role | incumbent | challenger (prospective test) | not archived prospectively yet |
| 1-gameweek RMSE, development (84 GWs) | 2.730 | -0.8% vs control (Stage 2) | 2.728 (-0.04%) |
| 1-gameweek RMSE, holdout (29 GWs) | 2.739 | -0.8% (Stage 2) | 2.739 (0.00%) |
| Minutes-class log-loss, development | 1.080 | 0.855 | unchanged (control minutes) |
| Returning players: expected-minutes bias (min; 95% interval) | +10.9 to +20.2 | +2.6 to +11.9 | unchanged |
| Top-5 calibration bias, development | +0.541 | not re-measured in Stage 4 | +0.407 |
| Captain points, development / holdout | 7.131 / 5.586 | +0.38 / +0.14 vs control (CIs include 0) | -0.036 / +0.103 (CIs include 0) |
| Template lineup points, development / holdout | 63.179 / 60.724 | +0.49 / +1.07 (CIs include 0) | -0.048 / +0.483 (CIs include 0) |
| GW13 prospective RMSE / captain points | 2.417 / 8 | 2.411 / 2 | unavailable |
| GW14 first move | Van Hecke -> Hill | Thomas -> Hill (same XI, vice Calvert-Lewin) | unavailable |
| Status | champion | not promoted; earliest review at 10 prospective gameweeks | not promoted; to be folded into the next challenger version (D5) |

## 9. Recommended next experiments (`RESEARCH_ROADMAP.md`)
S5.3 (scheduled scoring and challenger refresh after each gameweek: the evidence machinery); S5.1 (walk-forward double-gameweek calibration, then Bench Boost / Triple Captain replay); S5.2 + assist blend as one new frozen challenger version D5 (returner state, assist blend), archived next to D4; a combined calibrated-marginals + event-dependence simulator; chip timing under uncertainty (design only); value of waiting once the news ledger has about six gameweeks.

## 10. Production promotion criteria
`VALIDATION_PROTOCOL.md` section 8 (proposed; to be frozen by you before more outcomes are seen): at least 10, preferably 20, prospective gameweeks; paired RMSE gain with interval excluding 0 and at least 0.3%; non-inferiority on captain and lineup points (lower bound above -0.5 per gameweek); stability across 5-gameweek blocks; clean operational record; an ablation explaining the gain; explicit approval. Nothing meets it today.

## 11. Changed files (staging working tree, uncommitted)
Modified: `.gitignore`, `docs/v2/holdout_registry.json` (one registered read, S4.2b), `src/elitefpl/app/dashboard.py`, `optimise/chips.py`, `optimise/solver_adapter.py`, `optimise/vendor/open_fpl_solver/solver.py`, `pipeline.py`, `reports/report.py`.
New: `src/elitefpl/app/refresh.py`, `tests/test_{refresh,report_solver,solver_diagnostics}.py`, `scripts/v4/*`, `docs/v4/*`.
Runtime change in staging only: the three 11-week solves use 480 s (`pipeline.LONG_SOLVE_SECS`). The orchestrator will run this working tree tomorrow; the full pipeline was run end to end with it (the 18:04 refresh) and all tests pass.

## 12. Decisions needed from you
1. Apply the 480 s limit (and the diagnostics) to **production**? One line plus a test; no change to any recommendation on a quiet machine.
2. **Commit** the staging changes locally (and push them to `elite-fpl-staging`)? Nothing has been committed.
3. Keep the Mac **awake through the GW14 window** (deadline 11:00 UTC on 5 Dec; the pre-deadline job starts about 08:55 UTC): the keep-awake agent expired on 2026-12-01 and idle sleep was observed twice today while jobs were running.
4. Retrain the challenger through GW13 as a **new version** (changes the record under evaluation), or leave D4 frozen and put the fixes into D5?
