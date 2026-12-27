# Stage 10 remediation: results (2026-12-27, staging only)

Authority: the owner authorised committing the fixes, repairing staging-2, restarting the staging dashboard and scheduler, and a complete backup (27 Dec). Not done and not allowed: production deployment, any FPL account change, promotion of any model. Everything below ran read-only against official public data, scratch ledgers or frozen archives; the live ledger verifies clean (225 files, 0 problems) and nothing in it changed except routine snapshots and the scheduler's own housekeeping.

**Stage 10 is NOT declared complete.** Section 11 lists each acceptance criterion with its evidence and what is still open.

## 1. Phase 1: preserved, backed up, restored

| Item | Result |
|---|---|
| Pre-deadline evidence | `~/elite-fpl-evidence/gw17/`: 5,809 files, SHA-256 per file, kept apart from post-deadline outcome data (read-only) |
| Complete backup | `~/elite-fpl-backups/stage10-20261227T211838Z/` (1.4 GB; 13 archives + 2 git bundles + scheduler/battery guard + notes). Contains: both repositories as git bundles with full history, the three working trees **including uncommitted work**, the live ledger, engine directory (without HTTP cache), both `data` folders (models, forecasts, raw histories, SQLite), shadow-work, rehearsal and older ledgers, evidence, scheduler plists and battery guard, project notes. A patch of the uncommitted work and the porcelain status sit beside it. |
| Secrets | Name and content scan of every staged file: 0 hits; `~/.config`, `~/.ssh`, tokens, virtual environments and re-fetchable caches are never copied |
| Stage 9 `forecasts-staging.tar.gz` | **Recovered in content: 931 of 931 files byte-identical** to the Stage 9 manifest hashes (930 at their original paths, one odds file found in the ledger under another name). The original tar container cannot be reproduced bit for bit. Nothing is unrecoverable. Rebuilt as `stage9-forecasts-staging-RECOVERED.tar.gz` |
| Restoration test | `restore_verify_stage10.py` into an isolated directory: SHA256SUMS all match; 15,511 files restored and hash-verified; directory and file modes re-applied (a first run found that tar's safe-extraction filter silently made sealed evidence writable; the backup now records directory modes and the restore re-seals); both git bundles clone and pass `fsck`; the Stage 9 set verifies against its manifest; the uncommitted files are present (17/17); no credential patterns; `ledger --verify` passes on the restored ledger (225 files); the restored code passes its engine tests. **ALL CHECKS PASSED** |
| Git checkpoint | tags `checkpoint/staging-2-pre-remediation-20261227` (9c3b976) and `checkpoint/stage-10-pre-remediation-20261227` (57903c4), pushed to the staging remote |

**Rollback.** (a) Code: `cd ~/elite-fpl-staging-2 && git reset --hard checkpoint/staging-2-pre-remediation-20261227`, then restart the staging dashboard (`~/elite-fpl-apps/apps.sh` launch line for STAGING only; do not use `apps.sh restart`, which also restarts production). (b) The scheduler needs no change: the launchd jobs execute whatever is checked out. (c) Data: `restore_verify_stage10.py <backup dir> --keep` extracts and verifies a restored copy under `~/elite-fpl-backups/stage10_restore_*`; copy the wanted component back by hand, then `ledger --verify`. (d) The 64 stale scratch folders the scheduler pruned are inside the backup's `engine-dir` archive. Production (`~/elite-fpl`) was never touched.

## 2. Phase 2: engineering, root cause of the 55 failures, fixes, tests

**Why 55 identical failures went unnoticed.** Each run copied the previous run's frozen files, which had been sealed read-only, **together with their read-only mode**, and then tried to overwrite them → `PermissionError`. Because the failing run never published, the previous published run stayed the same, so *every* later run failed identically (a deterministic loop, not bad luck). The tick caught the exception, **returned `{"error": ...}` and exited 0**, so launchd saw success; nothing counted repeats, nothing changed strategy, nothing notified, and the dashboard kept showing the last good recommendation as if it were current.

| Defect | Fix (commit) | Regression tests |
|---|---|---|
| Sealed-file copy → PermissionError (ENG-01) | reuse writes new files; `copyfile` for account pages (809ad6a) | `test_a_later_run_can_borrow_from_a_sealed_earlier_run` |
| No escalation, no memory of repeats, silent exit 0 (new ENG-08) | `engine/health.py`: signature ledger, streak, cold retry after any failure, warning at 2, critical at 3, backoff far from the deadline but never near it, macOS notification, success closes alerts (cc735b4) | 8 tests in `test_engine_health_state.py` |
| Stale or failed recommendation displayed as current (ENG-09) | `engine/state.py`: verified / provisional / stale / failed / incomplete / none; dashboard banner, "NOT CURRENT" expander, open alerts (cc735b4, e3fab96) | `test_every_state_is_reachable...`, `test_a_failed_run_newer...` |
| Hung / interrupted runs, abandoned scratch (ENG-10) | tick cancels a run alive past 3x budget, prunes scratch of dead runs, reports an interrupted run as failed (cc735b4) | `test_a_hung_run...`, `test_interrupted_runs...` |
| Unplugged and low battery silent near the deadline (ENG-11) | waiting-for-power alert once per episode inside 12 h | `test_waiting_for_power...` |
| `-inf` objective published (ENG-02) | non-comparable candidates keep a finite own-scale objective; reviews compare on pure points; `finite()` guarantees no non-finite number reaches a file or page (cc735b4) | `test_nothing_non_finite...`, `test_review_never_subtracts...` |
| Nine engines counted as nine pieces of evidence (ENG-06) | four independent units over **natively forecast weeks only** (`EngineSet.native_weeks`, `unit_diffs`) | `test_only_natively_forecast_weeks_count_as_evidence` |
| Sleep, battery, Free Hit budget (reviewed uncommitted fixes) | caffeinate for the run, repeat a solve frozen by sleep, Free Hit buy-back below current price (809ad6a) | 7 tests |
| Duplicate runs, atomic publication, ledger isolation | already present and re-verified: one run at a time with stale-lock takeover, `LATEST` moves only to a complete legal record, replays refused against the live ledger, tests refuse live paths | existing 8 tests + `test_a_failed_publication...` |
| Dashboard printing ±inf from older records | `_signed()` | live page check |

Tests: **322 pass** (303 before, +19). Commits on `stage-10`/`staging-2`: 809ad6a, d07c798, 5f83997, cc735b4, fb846c1, e3fab96 (the last equals `staging-2` HEAD, pushed to the staging remote only).

**Verified, not just unit-tested:**
- *Dashboard button*: the real page driven with Streamlit's test harness against **live FPL data** on a scratch ledger, three presses (GW18): cold 94.8 s / 89.7 s, warm 13.4 s / 13.5 s; button disabled while running; status verified; legal; publication recorded; page shows FULLY VERIFIED; zero page exceptions.
- *Scheduled path* (real clock, live data, scratch ledger): an injected `PermissionError` was counted (page: FAILED); the next tick ran **cold** and published a verified recommendation in 86 s; health cleared; the following tick went idle ("recommendation is current"); the page showed VERIFIED.
- *Real launchd job*: restarted with `launchctl kickstart`; it ran the repaired code and exited 0 (`idle: deadline in 44.0 h`; pruned 64 stale scratch folders).
- *Live staging page* (read-only render against the real live ledger): **FAILED ANALYSIS · do not act on the recommendation below**, with the real PermissionError, the old GW17 record behind "NOT CURRENT". It stays that way until the next successful run (the scheduler's first due tick is Mon 28 Dec about 12:17 UTC, or press the button).
- Staging dashboard restarted on port 8502 only (new pid 38451, HTTP 200); production on 8501 untouched (pid 91481, HTTP 200).

**Not fixed / open (non-critical):** the legacy tabs still print "Projections are over 6 hours old", a second, older freshness message that can sit beside the new banner; `deadline-watch` logged "another snapshot job is running" 151 times (PLS-03: unexplained, last capture succeeded); the first live scheduled run after the repair has not happened yet.

## 3. Phase 3: stronger evidence on avoidable points

Method: three seasons of walk-forward forecasts (2023-24 to 2025-26, 190,685 rows, each made with data before its deadline) joined to realised outcomes; **fitted only on earlier data and scored on 2025-26**.

| Question | Evidence |
|---|---|
| Player-level accuracy beyond the total | 2025-26 RMSE: control-type ensemble 2.760, structural 2.786, ridge 2.764, points-per-game 2.825; Spearman 0.441 / 0.413 / 0.450 / 0.399 |
| Pairwise ranking (same position and gameweek) | higher forecast scores more in 57.6% of goalkeeper pairs, 59.1% defenders, 60.0% midfielders, 59.2% forwards; by gap: <0.25: 52.0%, 0.25-0.5: 56.1%, 0.5-1.0: 59.2%, 1.0-1.5: 64.0%, 1.5-2.5: 66.7%, >2.5: 74.5% |
| Goalkeeper and defender selection | as accurate as midfield and attack (above); gap <0.5: GK 52.6%, DEF 53.3%, MID 53.7%, FWD 55.2% |
| Does the optimiser pick the wrong players from strong squads? (16,050 squad-weeks, random plausible squads) | mean XI points: ensemble 51.07; structural 51.06 (tie); ridge 50.68 (-0.39 [-0.58,-0.22]); points per game 50.59 (-0.48); last-5 points 50.13 (-0.94); minutes only 49.50 (-1.57); random 49.31 (-1.76 [-2.02,-1.52]). Forecast selection beats every simple rule |
| Starter vs bench bias | starters +0.15 above forecast per player, bench 0.00: no winner's-curse penalty on the XI |
| Hindsight regret is normal | a typical 15-player squad carries a large oracle gap; S9's 28 points was in the upper 5% of simulation (P=0.048) |

Conclusion: the claim "0-1 avoidable points" **is better supported than before**: near-tied selections are 52-56% calls with no better rule, and the XI chooser is not systematically wrong. What remains unproven is the Wildcard/chip decision (not an XI problem; one week of data, all z < 2).

## 4. Phase 4: starting probability and minutes

| Item | Result |
|---|---|
| Sample | 34,144 player-gameweeks (three seasons, model start probability > 0.05; 12,753 regulars); this season 3,991 (GW6-16) |
| Regular starter definition | model start probability >= 0.90 (as-of); alternative: started at least 4 of the previous 5 (n=1,921: predicted 0.904, actual 0.827) |
| Size | regulars predicted 0.945, started 0.829; minutes 80.4 expected vs 72.0 actual; 60+ minutes 0.795 vs model 0.881 |
| Persistence | by season 0.819 / 0.836 / 0.832; DEF 0.824, MID 0.816, FWD 0.825, **GK 0.887**; price brackets 0.812-0.855; every stage of the season; this season 16 of 20 clubs at least 5 points low (mean -11.7, sd 6.8) |
| Explanations tested | *Congestion*: no (gap -13.1 with at most one match in 14 days, -8.0 with three or more). *Injury/rotation*: partly: regulars who missed the previous match start only 34% of the time (n=155 of 1,511) and account for about half of the aggregate gap; the other half is ordinary rotation (-5.8 points) |
| Live pipeline | frozen pre-deadline records GW13-16 (availability matrix on): regulars predicted 0.946, actual 0.841, expected minutes 74.8 vs 72.6 (so the minutes forecast that drives points is much closer than the as-of 80.4) |
| Effect on expected points | calibrated probability for regulars is 0.875 x the model's (a 4.5 forecast becomes ~4.0), for 0.3-0.7 players 1.01 x, premium captain candidates 0.771 model vs 0.751 calibrated vs 0.711 actual: relative values move toward rotation-prone players; autosub-relevant players are fine (0.511 vs 0.538 actual) |
| Challengers, forward on 2025-26 (n=9,964) | Brier / log loss / ECE / AUC: current 0.2015 / 0.6143 / 0.092 / 0.741; **subtract 10.5 pp 0.2040 / 0.6204 / 0.076 / 0.741 (worse)**; isotonic 0.1924 / 0.5696 / 0.019 / 0.738; Platt 0.1924 / 0.5696 / 0.015 / 0.740; **logistic + as-of features 0.1700 / 0.5132 / 0.023 / 0.808**; **gradient boosting 0.1679 / 0.5078 / 0.008 / 0.812**. Paired Brier improvement vs current: logistic -0.0316, boosting -0.0336, better in **31 of 31 gameweeks** |
| Status | shadow only. No production forecast changed. Needs >= 10 prospective gameweeks with a pre-registered gate (remediation plan item 12) |

## 5. Phase 5: clean sheets and the ridge

- **The premise I gave you (clean-sheet probabilities too dispersed) is retracted.** My GW3-16 slope of 0.37 came from 280 team-matches and from a comparison that ignored the 60-minute rule. Over three seasons: 2,076 team-matches, slope **0.949**, AUC 0.646 (0.674 / 0.644 / 0.618); the **mean is 2.4 points high** (0.251 vs 0.227; home 0.279 vs 0.243); player level 0.201 vs 0.169, slope 0.967.
- Challengers (forward on 2025-26, 600 team-matches): current Brier 0.1807; shrink 0.1806; Platt 0.1805; logistic on λ, opponent attack and home 0.1794 (better in 17 of 31 blocks); base rate only 0.1874. **No challenger is demonstrably better: statistically indistinguishable.** Home advantage, rest days, recent clean-sheet rate and recent goals against add nothing measurable beyond λ.
- **Why the ridge is fixture-blind:** by design. Its features are rolling form and the number of fixtures (documented in `learned.py` and Experiment A). A fixture-aware variant was built and tested (A1 / `ridge_plus`): out of sample it improves ensemble RMSE by about 0.2% (2.7585 vs 2.7638), prospectively A1 is slightly **worse** than control (paired squared-error +0.085, interval +0.043 to +0.126). The fixture signal is carried by the structural half.
- Requested challengers, rolling forward on 2025-26 (RMSE; Spearman): structural 2.7855; 0.413 · ridge 2.7638; 0.450 · current control 2.7602; 0.441 · fixture-aware ridge 2.7585; 0.444 · hybrid 2.7560; 0.446 · calibrated structural (isotonic) 2.8019 (not better than structural 2.8064 by more than noise; worse than ensemble) · **historically validated blend weight 0.50** (fitted on 2023-25, all positions: 0.50; GK 0.50, DEF 0.50, MID 0.50, FWD 0.60 with no test gain). Differences among the ensembles are under 0.005 RMSE: **statistically indistinguishable**; nothing was chosen with GW17.

## 6. Phase 6: engine audit

| Engine | Independent information | Training cut-off | Native horizon / copied | Accuracy and ranking (prospective GW13-16, n=1,487; 2025-26) | Incremental value | Cost |
|---|---|---|---|---|---|---|
| structural | yes (team model + player rates) | as-of each run | all weeks | RMSE 2.731, bias +0.196; 2025-26 2.786, ρ 0.413; slope 0.89 | in control | ~2 s |
| ridge | yes (rolling form; fixture-blind) | 2023-24..2025-26, frozen 30 Nov | all weeks, identical per week | GW16 3.138, GW17 3.127 (full pools, least accurate); 2025-26 2.764, ρ 0.450 | in control | ~0 |
| control (0.5/0.5) | blend of the two | n/a | all | 2.723; 2025-26 2.760; beats points-per-game by ΔSE +0.74 [0.50, 0.98] | reference | ~0 |
| A1 (fixture-aware ridge ensemble) | partly (shares inputs) | Stage 2 | GW17-21 only, 373 players | 2.739; ΔSE vs control +0.085 [+0.043, +0.126] (worse) | −0.006 | solves |
| D4 (stacked) | yes, one design | trained through GW12 | GW17-21; equals control after GW21 | 2.720; ΔSE −0.018 [−0.076, +0.041] (tie); minutes (60+) well calibrated | +0.011, inconsistent | ~11 s of 93 s |
| D5 (layoff) | same design as D4 (deviation correlation 0.99) | through GW12 | GW17-21 | tie with control (2.782/2.897/2.765 vs 2.771/2.899/2.783) | none beyond D4 | forecast only |
| D6 (odds) | market information | per run | first week only; equals control after | not scored (no prospective outcomes yet) | unknown | odds fetch |
| avg, cons3 | blends of the above | n/a | derived | not evidence | n/a | n/a |
| points-per-game baselines | none | n/a | n/a | RMSE 2.856 / 2.832: worse than control | n/a | 0 |

Leave-one-gameweek-out stacking of any engine's deviations onto control gives no consistent gain. Removing D5 and D6 from the *evidence panel* loses no information (copies/duplicates); the saving is small (D4 corroboration is about 12% of a run). **Do not promote any challenger.** Copied forecasts and blends are no longer counted as corroboration in the published check.

## 7. Phase 7: near-tie policy (historically tested)

41,366 near-tied pairs (forecast gap < 0.5, same position and gameweek, both expected to play 45+ minutes), rules fitted on 2023-25 and confirmed once on 2025-26. Win rate of the pick (development / confirmation): **following the forecast 54.6% / 53.5%** (chance 50%); expected minutes 50.9 / 50.9; start probability 49.3 / 49.0; chance of 60+ minutes 50.7 / 51.2; recent minutes 53.3 / 54.3; recent points 51.9 / 52.1; season points per game 50.9 / 50.3; ownership 51.1 / 50.2; price 49.3 / 48.8 (cheaper 50.7 / 51.2); structural-ridge agreement 54.4 / 53.4. **No rule beats the forecast pick with an interval excluding zero on both periods**, so none is validated. Policy adopted for the engine's labels (not an arbitrary tolerance; from the measured win-rate curve): gaps under 0.25 points are reported as **statistically indistinguishable** (a 52% call); 0.25-0.5 as a weak call (56%); the forecast pick stands otherwise, and the human prior is not a validated tie-break. Chip and Wildcard ties follow the same principle (report as indistinguishable; the paired-noise stop rule is implementation item 6; **not yet in the engine**).

## 8. Phase 8: Bench Boost policy (three seasons, 20,400 squad-weeks)

Design confound found and removed: static squads decay (injuries, rotation), which made "play immediately" look 3-4 points better; the final test renews the squad every gameweek (a manager who maintains the squad). Net Bench Boost value (all fifteen minus the same squad's normal XI with automatic substitutions): mean 7.6, sd 5.6. **Forecast bench totals barely predict which week is best** (within-squad correlation 0.04; week level 0.15; slope 0.37, 95% interval -0.21 to 1.07). Mean realised net points by policy, window GW4-GW19: play immediately 8.46 · first week above the window's median forecast 8.50 (+0.03, [-0.34, +0.43]) · wait for the highest forecast week (all weeks known, which flatters waiting) 8.08 (-0.38, [-0.81, +0.05]) · minutes-aware wait 8.01 (-0.45) · adaptive stopping 7.01 (-1.45, [-1.84, -1.09]) · last eligible week (GW19) 5.90 (-2.57, [-2.97, -2.16]) · oracle 19.2 (unavailable). Window starting GW8: wait -0.78 [-1.15, -0.41]. **Does the current policy systematically overvalue future opportunities? Yes at the margin:** gaps of 1-2 forecast points between weeks are worth about a third of that and statistically unproven; "last eligible week" is dominated. Not tested (unsupported): waiting for a **double** gameweek (excluded), Bench Boost after a Wildcard, squad funding and transfer costs, injury-risk models beyond the start-probability screen. The review now prints this evidence next to every Bench Boost timing comparison.

## 9. Phase 9: mini-league probabilities

Calibration against this season's league (8 managers, GW3-16, 392 pairwise manager-weeks, forecasts as-of each deadline, squads and captains as played): Brier 0.2259 vs 0.2468 for a coin flip, log loss 0.649 vs 0.693; the spread of the standardised score difference is **1.07** (1 = right) and **1.07 / 0.99 / 0.92** over 1, 3 and 5 gameweek windows: the **variance side is validated** (weekly outcomes within a gameweek are correlated; the model's stated spread is about right for differences between managers). Single-manager forecasts are 5.3 points a week low (actual 56.2 vs 50.9), which cancels in differences. **What is not validated:** whether our squad's *edge* over Steve's (the forecast says about +30 points over GW18-22 including the Bench Boost) is real: the optimiser's-curse ratio (0.83 of forecast advantage realised historically, interval 0.54-1.12) and a calibration slope of 0.89 argue for shrinkage; future transfers, rivals' chips (Steve, Louis, Cliff, Mason keep a Free Hit; Mark and Daniel more), injuries and shared-player correlation are not modelled. Re-stated honestly: **P(ahead of Steve after GW22) is about 0.74 if 83% of the forecast edge is real, about 0.63 at half, and about 0.44 if none of it is: illustrative, assumption-dependent, NOT a calibrated real-world probability.** The earlier "55-75% to lead the league" should be read as that range and no more. The dashboard does not show a league probability.

## 10. Phase 10: inventory of manual investigations, GW14-GW17

Machine-readable in `investigate.COVERAGE` and shown on the dashboard. GW16-17 additions: automatic: net Bench Boost value, native-coverage model panel, Bench Boost timing with evidence, overnight price/flag/news watch, independent exhaustive XI check (post-mortem tool) · partial: retrospective scoring of every archived candidate, squad variants (keep Gabriel/Hill etc.), player verification cards, suspension scenarios (exposure computed; the ban-response transfer tree is not) · redundant: repeated identical overnight runs · **not validated, therefore not automated:** minimax regret across scenarios, single-player forecast haircuts, mini-league probabilities.

The 14 steps requested for the button: (1) fresh official data ✔ (2) integrity and freshness checks ✔ (collect, state classifier, finite guard; fixture/scoring-rule replication is a post-mortem tool, not yet in the run) (3) forecasts ✔; calibration ✘ (shadow only) (4) legal optimisation ✔ (5) all applicable chip schedules ✔ (6) independent XI verification: the engine's own team-sheet search; the independent enumeration is a script, **not yet in the run** (7) captain and bench order ✔ (8) autosub-aware scoring ✔ (9) near-tie robustness: partial (single-player dependence, minutes stress; the indistinguishable-label is **not yet in the run**) (10) adversarial review ✔ (11) injury, suspension, rotation stress: minutes stress ✔, suspension exposure ✔ **new**, ban-response tree ✘ (12) budget and account state ✔ (bank and squad checked against the public picks; the free-transfer count is derived) (13) clear recommendation ✔ with explicit state (14) prospective recording ✔.

## 11. Phase 11: acceptance

| Criterion | Evidence | Status |
|---|---|---|
| Working scheduled runs | scratch end-to-end with injected failure and recovery; real launchd tick exits 0 on repaired code | **met on scratch; first live scheduled run pending (Mon ~12:17 UTC)** |
| Working dashboard button | live data, 3 presses, real page | **met** |
| Complete backup, successful restoration | 15,511 files, all checks | **met** |
| No live-ledger contamination | live `ledger --verify` clean; every test and benchmark used scratch homes | **met** |
| No known critical engineering defects | the 55-failure defect fixed and tested; open non-critical: PLS-03, legacy staleness message | **met for critical; 2 non-critical open** |
| Historical scenario regression tests | GW17 replays (see benchmark): 46 plans, 0 rule violations, recommendation reproduced | **partly met** (earlier Stage 10 scenario families not re-run today) |
| Cold, warm, prepared benchmarks; median, p95, worst; prepared runs within 600 s | table below | **met for measured cases; sample small** |
| Late injury and price changes | `material_changes`, the 'partial' benchmark phase (price change) and existing tests | **met** |
| Honest disclosure of incomplete analysis | five-state classifier, tests, live page | **met** |
| No quality loss from runtime optimisation | no solver budget or gap was changed; no runtime shortcut introduced | **met by construction** |
| Challengers in shadow | nothing promoted | **met** |

**Runtime benchmark** (all on mains power, 6 workers, repaired code, live or archived GW17/GW18 data; the Mac was charging at 25-34%, above the 20% threshold that cuts workers):

| Case | Phase | n | seconds | Result |
|---|---|---|---|---|
| GW18 live data, button (2 chip schedules, 20 solves) | cold | 2 | 94.8, 89.7 | verified, legal |
| same | warm (cache hit) | 2 | 13.4, 13.5 | verified |
| same, scheduled cold retry after a failure | cold | 1 | 86.1 | verified |
| GW17 pre-deadline data replay (Wildcard + Bench Boost, 28 schedules, 46 solves) | cold | 1 | 174.8 | 46 plans, 0 rule violations; recommendation reproduced |
| same | warm | 1 | 16.4 | identical |
| same, price change on a squad player / on a fringe player | partial (re-solve) | 2 | 173.2, 195.2 | 46 / 45 plans, 0 violations |

Summary over today's runs: **cold** median 94.8 s, worst 174.8 s (n=4); **prepared/warm** median 13.5 s, worst 16.4 s (n=3); **partial re-solve** median 184 s, worst 195 s (n=2). Every measured run is far inside 600 s, and no solver time limit or gap was changed to get there (the speed comes from today's search space: the Wildcard, Free Hit and Triple Captain are spent, and from mains power). Earlier Stage 10 measurements of heavier four-chip scenarios (before the repair, n=5): median 359 s, worst 441 s cold, 15 s warm: **those cases were not re-run today**, and p95 with so few runs is the worst observed. A second GW17 freeze (09:31 data) was still running when this was written; if it finishes, its rows are in `docs/v10/gw17_postmortem/results/scenarios_gw17.json`. On battery the engine deliberately uses 3 workers; that path is unit-tested but not benchmarked.

## 12. Phase 12: GW18 readiness

Official check: **GW18 deadline Tue 29 Dec 2026 18:00 UTC** (API `deadline_time`); GW19 deadline Fri 1 Jan 2027 18:30 UTC; the first-half Bench Boost (and Wildcard, Free Hit, Triple Captain) window ends with the GW19 deadline, a fresh set opens for GW20. Chips left for us: Bench Boost only. Bank £0.1m (official, matches the engine). Free transfers 2 (derived; unverifiable from public data: confirm on the transfers page).

Pipeline status: staging-2 repaired and deployed; the full pipeline ran on live data today (21:50 UTC, GW18, before GW17 was data-checked and before the overnight price change). It is **a preview, not the decision**: the decision run should be made after GW17 is final, after the Monday-night price change, on mains power (the scheduler will also make runs from Mon ~12:17 UTC).

Preview comparison (control pure expected points; objective margin is the engine's own utility; engines ahead/behind out of nine, with copies noted):

| Plan | GW18 | GW18-19 | GW18-22 | squad held to GW27 | free transfers GW18..GW22 | engines ahead/behind |
|---|---|---|---|---|---|---|
| Roll, Bench Boost GW19 (recommended) | 55.7 | 126.5 | 293.1 | 573.8 | 2,3,4,5,5 | - |
| One transfer (Wirtz → Tavernier), BB19 | 56.0 | 126.6 | 293.0 | 574.2 | 2,2,3,4,5 | 4 / 5 |
| Two transfers (Muharemović → Gabriel, Wirtz → Janelt), BB19 | 56.2 | 126.8 | 294.5 | 577.2 | 2,1,2,3,4 | 9 / 0 |
| Three transfers, BB19 (−4) | 52.2 | 123.0 | 290.7 | 573.5 | | 0 / 9 |
| Roll, **Bench Boost now (GW18)** | 68.6 | 126.2 | 294.0 | 576.6 | 2,3,2,3,4 | 6 / 3 |

All of these are within about 1.4 points over GW18-22 and about 3.4 over the held horizon: **statistically indistinguishable** on expected points. The engine labels the recommendation low confidence and a close call; its optimiser's-curse check fails (pure lead −0.89) and its pure-points ranking favours using the transfers. Bench Boost chip-week objectives: GW18 308.51 vs GW19 309.42 (gap 0.9, solver bound 0.12); net Bench Boost value by week 6.49 / 6.36 / 5.95 / 6.63 for GW18-21. By the Phase 8 evidence a 0.9 gap is worth about 0.3 realised points and is unproven.

**Suspensions (the Bench Boost question).** Five squad players are one booking from a one-match ban (five cautions up to the club's 19th league match): Hume (21% a match), Fernandes (20%), De Cuyper, Groß and Silva (19% each); the chance at least one is booked in GW18 is **67%**, which would put a ban into GW19. Playing the Bench Boost in **GW19** therefore needs a free transfer for a replacement in about two cases in three (bank £0.1m limits who); the **roll keeps 3 free transfers at the GW19 deadline, the two-transfer plan only 1**. Playing it in **GW18** has no suspension exposure (nobody is suspended for GW18) and removes the risk of reaching the chip's expiry with fewer than 15 available players. This is a risk argument, not an expected-points argument; the points are indistinguishable.

What I would do, pending the final run (your decision, not an instruction): do not decide before GW17 is final and the overnight prices are in; between the near-equal plans prefer the ones that keep free transfers and avoid depending on GW19 availability (roll with Bench Boost GW18 or roll with Bench Boost GW19 and two free transfers kept); avoid the two-transfer plan unless its extra 3.4 points is believed (it uses the Bench Boost-week flexibility and sells Wirtz and Muharemović on thin evidence).

## 13. What this does not show, and what is next

- The first live scheduled run after the repair (Mon ~12:17 UTC), and the final GW18 run after GW17 is data-checked, have not happened. The post-mortem numbers for GW17 remain provisional until the watcher's final re-score.
- Not implemented (remediation plan, in order): the decision-sufficiency/stop rule and "statistically indistinguishable" labels inside the run; the independent XI enumeration and fixture/scoring replication inside the run; the ban-response transfer tree; confidence-gated chips; shadow versions of the start-probability model (logistic/boosting on as-of features) with a prospective log; replaying every historical scenario family against the repaired engine.
- Limits of the evidence: Bench Boost and tie tests use random plausible squads, not our actual transfers; the start-probability challengers use as-of walk-forward data (no news matrix); the league check covers one league and 14 weeks; one gameweek (GW17) of outcome data is still provisional.
