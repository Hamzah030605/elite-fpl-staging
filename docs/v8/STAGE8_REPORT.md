# Stage 8 report: historical information reconstruction and predictive edge

Written 2026-12-04 22:30 UTC. **Tonight's rule from the brief: deadline reliability first; the substantial Stage 8 experiments begin after GW14.** So this report separates what was done tonight (operations, registrations, interfaces, listing-level audit, one descriptive correction) from what is queued. Nothing is promoted; D4 and D5 are frozen and verified; D6 is not wired in; no FPL account action.

## 1. GW14 deadline protection (status at 21:56 UTC)
* **Power and research cutoff.** On mains (30 W adapter), battery 16%, charging only slowly while the chip study runs (net current about zero under the load). **Cutoff moved to 03:00 UTC** as approved: the replacement queue started at 21:53 adopted the running chip study (it was not interrupted) and will start no step after 03:00 UTC, leaving about 6 hours of charging before the 08:55 UTC pre-deadline run. Safeguards: the battery guard pauses research when unplugged or if the charge falls to 10% (resumes at 20%), and now also covers the chip study, rehearsal, refresh and download processes. **Keep the Mac plugged in, lid open.**
* **Jobs and data.** All launchd agents loaded; pre-deadline ticks "deadline in about 780 minutes"; ledger and capture archive health: no warnings; the capture agent fired by itself at 21:42; squad, free transfer and four chips as in the Stage 7 report; candidate archive 18:47 with D4 and D5. No code on the deadline path has been changed tonight (the D6 patch and every Stage 8 module live outside it).
* **H2 chip study:** running since 21:43 (stage 0 finished in 207 seconds and reproduced the 18:04 baseline, 347.47). When it ends a watcher writes `docs/v7/CHIP_DECISION_GW14.md`: a recommendation, the strongest alternative, a separation table (first action A is separated from B only if A's best feasible objective exceeds B's upper bound over the solved set) and squad trajectories. **If the bounds overlap, the report says the mathematical evidence cannot distinguish the alternatives and the fallback is no chip (a chip is not forced because four remain).** If H2 does not finish, the recommendation stands as in Stage 7 (no chip, Van Hecke to Hill, Haaland captain, Gabriel vice) with its limitation: its chip evidence is inside the solver's 1.76-point resolution and the forecast advantage of a Wildcard realises at 0.3 to 0.7 of its stated value.
* **Submission margin.** The pre-deadline orchestrator keeps the last validated recommendation; the final recommendation is due at least 60 minutes before the deadline, leaving 20 minutes for manual submission. The orchestrator rehearsal after the code changes remains queued (runs after the chip study if power and the 03:00 cutoff allow); if it does not run, the first full exercise is the real pre-deadline run, and the deadline path is unchanged since the last real run except for the Stage 4 and 5 changes already covered by tests.

## 2. Done tonight (no model fitting)
| Item | Result |
|---|---|
| Stage 8 pre-registrations with an **exposure ledger** (`docs/v4/EXPERIMENT_REGISTRY.md`) | W2, snapshot audit, AA to AE registered before any new result; 2024-25 and 2025-26 are declared development data for W2 (they were examined in Stage 7), 2026-27 GW3 to 13 a weak replication sample, prospective gameweeks and reconstructed 2021-22 and 2022-23 the independent replication |
| As-of-deadline interface `data/asof.py` (4 tests) | refuses future snapshots and future news, never fills a gap |
| Listing-level audit (`HISTORICAL_DATA_AUDIT.md`) | 2021-22 to 2025-26: 1,450 to 1,463 snapshots a season, four a day, 100% of deadlines have a snapshot within 6.2 hours; **the current season's third-party capture is degraded (472 of about 570 expected, 29 gaps over 12 hours, only 77% of passed deadlines within 7 hours)**, so 2026-27 relies on our own ledger |
| **Correction of a Stage 7 statement** (`AVAILABILITY_RESEARCH.md`) | the 23% unflagged zero-minute rate is mostly fringe players (46%) and under-1%-owned players (32%); **for players owned by 5% or more it is about 7% (4 of 60), for owned and regular 5.5% [1.9%, 14.9%]**: rotation among unflagged FPL assets is a small problem, which lowers the expected value of the rotation direction (AD) |
| Capture agent | running (verified), monitor and health file in place |
| Commits | Stage 6 pushed (`fb84f16`); Stage 7 and Stage 8 work committed locally, not pushed; production reliability changes uncommitted pending verification |

## 3. Queued for after GW14 (substantial experiments; in this order)
1. Download the historical snapshots (about 70 MB) and run the content-level audit; apply the D6 wiring patch (after the deadline) so D6 is archived from GW15 (archiving is independent of the other work).
2. **W2** (A, B, C alone, then combined only if each survives; replication ladder R1, R2, R3) and, if justified, D7. See `W2_EXPERIMENT_REPORT.md`.
3. **AA** historical `ep_next` benchmark and the same-optimiser comparison (`HISTORICAL_BENCHMARK.md`); **AB/AD** availability and rotation (`AVAILABILITY_RESEARCH.md`); **AC** deadline timing (`DEADLINE_TIMING_ANALYSIS.md`); **AE** integrated comparison with ablations (`CHALLENGER_COMPARISON.md`).
4. The remaining Stage 5/6 items: orchestrator rehearsal, DEV real-data refresh (then commit the two production reliability changes separately), policy ladder, partial-information runs, value of waiting.

## 4. Where the research stands (credible remaining improvements vs cost)
| Direction | Credible remaining (points per gameweek) | Cost / maintenance | Decision |
|---|---|---|---|
| Optimiser variants, ensemble weights, transfer valuations, chip timing policies | about 0 | none | stopped (as instructed) |
| W2 momentum, returners, new starters | 0.1 to 0.4 (uncertain) | seconds; one additive correction | proceed after GW14 with the replication ladder |
| Historical availability (AB) | 0.1 to 0.3 | minutes; a calibrated lookup | proceed after GW14 |
| Rotation (AD) | **lower than assumed**: about 5 to 7% absence among credible unflagged assets | moderate | proceed only on the credible-candidate subset |
| Deadline timing (AC) | under 0.4 | minutes | proceed; schedule unchanged meanwhile |
| Market blend (D6) | 0 to 0.2 | already built | archive from GW15; do not promote |
| External benchmark (AA) | none directly; locates forecast gaps | minutes | proceed |
**The honest position today:** the incumbent is retained; the system is competitive within its own family of tests, but **no evidence yet shows that Elite FPL is superior to FPL's own expected points or to commercial systems, and none will be claimed until the historical and prospective benchmarks exist.**

## 5. Decisions needed
1. Keep the Mac on mains with the lid open; nothing else is required from you tonight.
2. After the GW14 deadline (11:00 UTC): apply the D6 patch, download the snapshots, and start the Stage 8 experiments; tell me when you are back and I will start with the audit.

## Addendum, 2026-12-04 22:30 UTC (GW14 deadline preparation)
* **Orchestrator rehearsal passed** (throwaway ledger, real pipelines, current code): heavy phase 881 s (production 213 s, staging 663 s), refresh "no material change", no fallback; the quiet-machine timing for tomorrow's 08:55 UTC start, not a guarantee.
* **DEV refresh on real data passed**: state ok, return code 0, 240 s, event 14, validated output published, previous output preserved. **The two production reliability changes are committed separately and locally** in `~/elite-fpl` (`e6d3897` 480 s limits; `204dcff` detached validated refresh, with the refresh runtime files added to `.gitignore`); 58 production tests pass, lint clean; **not pushed**. Rollback records in `~/elite-fpl-backups/`.
* **Tomorrow's final report** (read-only, outside the deadline path) now states the two methodological qualifications (the GW14 probability is a normal approximation from the ensemble's gap and the structural simulation's spread, not a calibrated ensemble probability; the paired simulation covers GW14 only, ignores automatic substitutions and cannot establish the superiority of the complete GW14-19 strategy), flags the 07:20 UTC comparison as **stale** if the pipeline's later forecasts move the studied lineups' GW14 expected points by more than 0.5, flip the sign of the gap, flag a studied player, or the final refresh reports a material change, and then bases the chip choice on the pipeline's own frozen chip-schedule search. The smoke-test files are renamed `SMOKE_TEST_NOT_DECISION_EVIDENCE_*` and are never read by the report.
* The overnight queue was stopped after the DEV refresh so the Mac can charge; the snapshot download, policy ladder, partial-information runs and value-of-waiting run move to after the deadline.
