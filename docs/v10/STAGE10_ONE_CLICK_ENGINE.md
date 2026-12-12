# Stage 10: one-click FPL decision engine (implementation report)

Written for the account owner. Built 2026-12-12 after the GW15 deadline, developed on branch `stage-10` and validated on **archived** GW15 inputs. No FPL account action is possible (public endpoints only).

## 0. What you do now

Open the dashboard and press **Run Full Gameweek Analysis**:

```bash
cd ~/elite-fpl-staging-2 && .venv/bin/streamlit run src/elitefpl/app/dashboard.py
```

The team sheet appears at the top in **about 6 minutes from cold, or about 15 seconds when nothing has changed**: transfers, chip, XI on a pitch, captain, vice, bench, bank, points, checklist, the strongest alternative and the case against.
It keeps running if you close the browser. Command line equivalent: `.venv/bin/python -m elitefpl.engine run` (status: `... engine status`).

## 1. Architecture audit (before this stage)

**What existed.** Hourly snapshot and odds capture; the standard `shadow run` (production and staging `elitefpl run`, including horizon solves up to 8 weeks and three 480 s chip searches) and `candidates run` (D5/D6);
the pre-deadline job (heavy run at T-2 h, verification at T-45 min, late-news refresh at T-25 min); the Stage 9 decision pipeline (`elitefpl decide`, 11 stages); a Streamlit dashboard that shows only the standard output.

**Profiling baseline (measured from the sealed GW15 manifests and the solver).**

| Step | Measured |
|---|---|
| Decision pipeline, cold | about 1,900 s: chip study control 908 s, D4 657 s; first actions 136-190 s + 94-153 s; robustness 81-94 s; substitution 32 s |
| Standard + candidate runs before it | about 10 minutes more |
| Forecasting all engines from a frozen cache | about 2 s |
| Live data: bootstrap + fixtures; 679 player histories | 0.2 s; 2.0 s (FPL account pages return 503 for some minutes after a deadline) |
| One fixed-schedule solve, full pool (679 players) | 6-28 s; 85-95% inside HiGHS; thread count makes no difference (the MIP search is effectively single-threaded) |
| HiGHS default threads | all cores **per process**: the pipeline's 3 workers oversubscribed 8 cores |

So the time was almost entirely repeated MILP solves, done with oversubscribed processes and no reuse between runs.

**Manual work from GW14/GW15, and whether it is now automatic.**

| Investigation done by hand | Now automatic? |
|---|---|
| Every legal chip schedule, control and D4 | yes |
| Consensus / retain-established / exclusion squads, eligibility and tie rules, substitution-aware team sheet | yes (same rules as the validated pipeline) |
| Pure net points separated from the solver's utility terms; cross-engine re-evaluation | yes |
| Single-player dependence, funding-only sales, simpler alternative, price knife-edge, optimiser's-curse haircut, value of waiting (fixed schedules), Triple Captain by week | yes (adversarial review) |
| Transfer comparison player by player (forecasts, minutes, start chance, recent xGI, fixtures) | yes |
| News beyond FPL's own flags (press conferences, match reports) | **no**: only the official status, chance-of-playing and news fields are read |
| Archive simulation of Triple Captain value-of-waiting; historical walk-forward; solver break-even scans | **no**: research tools, not part of the weekly run |
| Market-odds versus model comparison | **no** (D6 uses odds inside the cross-engine check) |

## 2. Design

`src/elitefpl/engine/`: `collect` (incremental freeze) → `forecast` (all engines, separate process) → `solver` (cached, parallel, deadline-bounded) → `plan` (enumeration and the incumbent rules) → `evaluate` → `review` → `publish`; `run` orchestrates, `tick` prepares in the background.

* **Every legal chip schedule** (80 in the current window) is solved for control; D4 on the schedules that could matter; transfers 0-3, consensus and alternative squads as candidates.
* **Screen, then confirm.** Screening uses an exact-dominance pool (a player is dropped only when enough players of his position, from enough different clubs, cost no more and are forecast at least as high in **every** week).
  Every schedule whose proven bound comes within 0.5 points of its family's best is re-solved on the **full** pool before anything is decided.
  The screen is not a proof for every conceivable plan, so each run records the largest amount by which a full-pool solve exceeded its screened bound; in all runs so far: **0.0000**.
* **Cache.** Each solve is keyed by exactly what the solver sees (pool table, squad, bank, free transfers, options) plus the solver code; a cached answer is used only if its gap is at least as tight as requested. Price or injury changes alter the key, so affected solves are redone, never re-scored from stale plans.
* **Parallelism.** Six single-threaded processes on the 8-core M3.
* **Chips that outlast the horizon** (second-half chips from GW20) are optional, and using one inside the window is charged the median single-chip value of keeping it (reported). The previous pipeline would have forced them into the window.
* **Gameweek by deadline**, not the API's flag (which lags just after a deadline); while FPL rolls over, the run stops and says so.

## 3. Execution time (measured, this Mac, on mains)

| Run | Wall clock | Notes |
|---|---|---|
| First attempt, cold | 453 s | **skipped 25 solves** to fit: the reason D4 moved to last and the screen pool was tightened |
| Cold, final design | **359 s** | collect 0.2 (replay; about 3 s live), forecast 2, screen 72, confirm 119, candidates 78, D4 78, evaluation 8, review 2; 0 skipped |
| Warm (nothing changed) | **15 s** | 163 of 163 solves cached; identical result |
| Changed inputs (price, injury, chips) | 107-441 s | the affected solves are redone |
| One price change anywhere in the pool | about a cold run | the key includes every pooled player's price, so **overnight price changes mean the next run is cold** |

Completed solving runs: **median 359 s, worst 441 s** (n = 5; with a sample this small the 95th percentile is the worst observed). Warm: 15 s. A live run adds about 5 s of data fetching.

Median, 95th percentile and worst over the measured runs are in section 4. The sample is small (single runs per scenario), so the "95th percentile" is simply the worst observed.

## 4. Scenario tests (archived GW15 inputs, scratch ledger)

| Scenario | Outcome | Time |
|---|---|---|
| Cold, 12 Dec 11:25 freeze | Wildcard by the rule (close call); same squad and values as the exhaustive investigation | 359 s |
| Warm, same inputs | identical; 163/163 solves cached | 15 s |
| Cold, 11 Dec 17:12 freeze | **Triple Captain, roll, Haaland: the sealed decision**, chip values 313.070 / 312.791 / 312.384 / 311.648 exactly (one non-leading Wildcard schedule hit its 120 s limit, gap 0.85) | 441 s |
| Price change: Groß +£0.2m | the old Wildcard squad became unaffordable: **re-optimised** (different defence), Wildcard 313.151 v Triple Captain 312.846, a 0.305 lead | 436 s |
| Late injury: Haaland ruled out | captain moves to B.Fernandes | 236 s |
| No chips left | roll, captain Haaland | 107 s |
| Deadline moved into the past (rollover) | refused with "FPL is still rolling over"; nothing published | 1 s |
| Free Hit available, four chips, four free transfers | **failed twice** (260 schedules solved one by one; then one screen solve timing out). Fixed: additive screen, one retry, carry on unless a whole first action is missing. **Re-run pending** (needs mains) | 446 s, 403 s |
| Second button press during a run | refused ("already running"); the first run unaffected | - |
| Run killed mid-way | published recommendation unchanged; a later fix makes workers exit with their parent | - |

Two defects found by these scenarios and fixed: the squad tie rule crashed (`n_in` missing) on non-rebuild decisions, and the replay applied test changes after choosing the gameweek. Cache hit rates: cold 0%, warm 100%.
Network failure, the post-deadline account outage (observed live: HTTP 503), low battery, cancellation, stale locks and failed publication are covered by tests. **All 274 tests pass.**

Handled by unit tests (`tests/test_engine.py`, `tests/test_decision.py`): dominance rules and ties, the 80-schedule enumeration, the incumbent chip rule reproducing both GW15 outcomes, cache reuse rules, no job after the deadline, one run at a time and stale locks, failed or illegal results never replacing the published one, next event by deadline, review flags, scheduling rules, test isolation of the engine folder, unknown engine names refused, the verification defect.

## 5. Decision quality against the previous full pipeline

* On the 2026-12-12 11:25 frozen inputs the engine reproduced the exhaustive results exactly: control Wildcard 313.557, Triple Captain 312.865, no chip 312.458, Bench Boost 311.843; D4 Wildcard 310.967, Triple Captain 310.843; and the same eight-transfer Wildcard squad that the manual investigation produced.
* Largest proven gap among the deciding solves: 0.15 objective points (the pipeline's own refinement standard).
* Missed superior alternatives found: none so far (no full-pool solve beat its screened bound). The full audit of **every** schedule on the full pool (`engine precompute`) is queued for mains power; its result will be added here.
* Not covered relative to the long pipeline: structural/ridge/D5/D6 squads and forced-out tests are not re-solved (they were never eligible to win), and no immutable 25-step coverage record is produced; `elitefpl decide run` still exists for that.

## 6. The 0.3-point threshold

The rule was tested against a **pre-registered** alternative (`PREREG_POLICY_BACKTEST.md`, committed before any result): rebuild only if the optimiser's-curse-adjusted margin is also positive.

**Pre-registered test** (seasons 2024-25 and 2025-26, 56 decision weeks, squads drifting under a simulated one-transfer manager; realised points of weeks k..k+4):

| | |
|---|---|
| Decisions where the rules disagree | **0** (every forecast rebuild margin exceeded 1 point, so the sample contains no close calls) |
| Promotion criterion | not met (empty disagreement set) |
| Forecast margin versus realised, all 56 | mean forecast pure margin about +5.9 points; mean realised **-0.9** (standard error about 4); slope of realised on forecast margin **0.03** |
| By season | 2024-25 realised +5.2 (forecast 6.9); 2025-26 realised -7.0 (forecast 4.9) |

The sample could not answer the threshold question. Its descriptive finding is still a warning: forecast rebuild margins of this size were not reliably realised.

An exploratory variant with fresh squads (small margins; no decision attached) is queued to run on mains power; its result will be added here.


**Outcome: the incumbent rule is retained.** What changed instead, without touching the rule:

* Every run is challenged by the automated review; a lead under 1.0 point over the window (economically negligible) or any failed core check is published as a **close call**, with the alternative team beside it and the confidence lowered.
* Policy v2 runs in **shadow** and is recorded for prospective evaluation.
* GW15 is recorded as three separate items in `ledger/prospective/GW15/DECISION_RECORD_20261212.json` (read-only, hashed): the pre-registered Triple Captain, the deadline-day mechanical Wildcard, and the manual override; you played Triple Captain with no transfer.

**Read this before trusting a Wildcard from the button:** on the GW15 data the engine, like the old pipeline, recommends the Wildcard (the rule is unchanged), and its own review then says the lead rests on one player, three sales only fund others, £0.1m is a price knife-edge and Triple Captain is within 0.69 with no transfers. It is shown as a close call with the Triple Captain team beside it. That choice stays yours; no rule was tuned to reproduce what we did by hand.

## 7. Deadline-day reliability

**Root cause of the GW15 verification failure.** After a "stale plans" run (solver stages borrowed from an older run), the next reassessment compared live data with that stale run, found no change and took the "reuse everything" path; the stale run had sealed no solver stages under its own data, so every heavy stage was recomputed and killed by the timeout. Fixed in `orchestrator.auto` (compare with the last run that computed its own stages) with a regression test.

* The pre-deadline verification now runs the engine inside its time budget, falling back to the fixed legacy reassessment if it fails or time is short.
* The hourly decision agent now calls `engine tick`: it prepares a recommendation from 30 h to 45 min before a deadline, when none exists, data are older than 6 h (2 h in the last 3 h) or a price/status change hits a player in the published squads. No launchd configuration changed.
* One run at a time; progress and failures in `ledger/engine/status.json`; atomic publication; a failed or partial run never replaces the last good recommendation; stale recommendations are labelled in the dashboard; past-deadline results are refused as current.
* Battery: unplugged at 15% or less, no heavy run starts; unplugged otherwise, three workers; the keep-awake agent now also holds the Mac while the engine runs. Workers exit if their parent dies (killed runs had left orphans).
* If the budget runs out, the deciding control solves come first; D4 is last and its absence is stated; if control itself cannot finish, nothing is published.

## 8. Safeguards, rollback, limitations

* Test processes cannot write the live ledger, shadow area or the engine folder (`elitefpl/safety.py`); the engine's scratch and cache live in `~/elite-fpl-engine`, records in `~/elite-fpl-ledger/engine/`.
* Rollback: `git -C ~/elite-fpl-staging-2 reset --hard pre-stage10-2026-12-12` restores the previous code (the scheduled jobs run from that checkout). Ledger records are untouched by a rollback.
* Production (`~/elite-fpl`) is unchanged.

**Limitations.**
* Validation used one gameweek's archived inputs; no prospective evidence exists for any part of this engine yet.
* The optimiser's-curse ratio (0.83, 95% interval 0.54-1.12, 0.60 in 2025-26) is a fixed archive estimate, not updated each week.
* News is only what FPL publishes; a press-conference rumour is invisible.
* The value of waiting is judged on fixed schedules (the solver gives the later plan today's information), so waiting is under-valued.
* Timings are from this 8-core M3 on mains; a cold run on battery with three workers is slower and was not benchmarked.

## 9. Acceptance criteria

| # | Criterion | Status |
|---|---|---|
| 1 | Open the dashboard and press one button | Met: **Run Full Gameweek Analysis** at the top of the dashboard |
| 2 | Recommendation within 10 minutes, complete or explicitly qualified | Met on archived inputs (cold 359-441 s, warm 15 s), except Free Hit weeks, pending re-test. If time runs out, deciding solves come first and gaps are stated; nothing incomplete replaces a good result |
| 3 | All relevant chip and transfer strategies | Met (Free Hit path fixed, re-run pending): every legal chip schedule (additive screen when four chips are available), transfers 0-3 with hits, consensus and alternative squads |
| 4 | Automated adversarial review challenges the leader | Met: sets confidence and the close-call label; counterargument published |
| 5 | Live prices, legality, chip eligibility verified | Met: squad, bank, chips from the public account pages; legality computed; live prices/status re-checked before publishing |
| 6 | Actionable team sheet | Met: transfers, chip, pitch, captain, vice, bench, checklist |
| 7 | Late changes invalidate the right cache entries | Met: keys are the solver's exact inputs (price scenario re-solved; unchanged run reused all 163) |
| 8 | Failures never corrupt historical evidence | Met: per-run read-only records, atomic `LATEST`, failed runs never publish; tests |
| 9 | No manual Claude interaction | Met: plain Python and launchd |
| 10 | Benchmarked against the previous full pipeline | Met on one gameweek's archived inputs: identical chip values and squad |
| 11 | Relevant tests pass | Met: 274 of 274 |
| 12 | Documented, committed, pushed, versioned checkpoint, rollback | Met: tags `stage10-oneclick-2026-12-12` and `pre-stage10-2026-12-12` |

