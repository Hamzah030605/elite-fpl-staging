# Weekly decision orchestrator (`elitefpl decide`)

Read-only with respect to FPL: nothing here logs in, transfers, plays a chip or changes an account; a human applies every move. Staging only: production code, its decision logic and the incumbent forecasting policy are untouched; unvalidated challengers (D4, D5, D6) are sensitivity evidence and are never promoted by this code.

## Two pipelines, kept distinct

| | Standard forecast pipeline | Full decision-selection pipeline |
|---|---|---|
| Commands | `elitefpl run`, `shadow run`, `candidates run`, `predeadline` | `elitefpl decide run / auto / refresh / tick / report / verify / status` |
| Answers | forecasts, one optimised plan per horizon, a fixed-week chip-schedule search | which first action (roll, 1-3 transfers with hits, Triple Captain, Bench Boost, Wildcard, Free Hit when available), which chip schedule, which team sheet, how confident |
| GW14 evidence | none of the three weekly plans played a chip; the Free Hit and squad V came from the steps below | steps 6-22 of `GW14_PIPELINE_INVENTORY.md` |
| Cost | about 10 minutes (shadow) | about 1.5-2.5 hours on this Mac (two H2 chip studies, two first-action enumerations, robustness) |

## Stages (each a subprocess; each result sealed read-only under `ledger/decision/GW<k>/stages/<stage>-<signature>/`)

`frozen` (shadow record, frozen-information hash, archived frozen cache) → `engines` (control, structural, ridge, A1, D4, D5, D6 regenerated on the frozen data and cross-checked against the archived production, staging and candidate outputs) → `chipstudy_control`, `chipstudy_d4` (the GW14 H2 script, unchanged: first actions through chip expiry, bounds, separation rule) → `actions_control`, `actions_d4` (roll, best k transfers, every forced single out, exact swaps incl. those proposed by the standard plans, pair/triple outs, with refinement) → `horizons` (GW k, k..k+2, k..k+4, k..k+9 across every engine; GW k+10..38 as persistence scenarios; solver terms separate) → `robust` (squads re-optimised under every engine, retain-established and exclusion solves, cross-evaluation) → `autosub` (calibrated automatic-substitution model, paired draws, full and half no-play risk) → `latenews` (each important player ruled out in turn) → `decision` (stated rule, team sheet, remaining chip schedule, confidence) → `report` (live official-data verification, `docs/v8/GW<k>_FINAL_RECOMMENDATION.md`, sealed evidence with hashes).

The live official state (`stage_state`) and verification are never cached: they are redone on every report.

## Selection rules (generic; `stage_decision` docstring; the regression audit is `GW14_REGRESSION_AUDIT.md`)

1. **Chip**: a chip is recommended only if its best feasible objective under control exceeds the upper bound of no chip (the GW14 separation rule); chips tied with the best within 0.3 points are interchangeable for the objective, so the one that restructures the squad least is preferred (Triple Captain, Bench Boost, Free Hit, Wildcard); D4 corroborates and sets the confidence.
2. **Candidates** of the chosen family come from every generator: control-optimal plans, plans re-optimised on consensus engines (control+D4; control+D4+ridge), retain-established and exclusion variants, the Triple Captain family (transfers evaluated with the chip played), and the independently optimised D4, structural, ridge, D5 and D6 squads.
3. **Eligibility (optimiser's curse)**: only squads generated on control, or on a consensus including it, may win; single-challenger and single-component optima are scored and shown as sensitivity evidence.
4. **Score** = mean over control, D4, average and consensus of the forecast-backed window net, + the solver's terminal valuation of end-of-window free transfers and bank (an assumption inside the production objective, reported separately), with the first gameweek replaced by its substitution-aware value at **half** the archive no-play rate (the archive rate is documented as likely overstated).
5. **Ties** within 0.5 score points are statistically indistinguishable; broken by fewer hits, fewer transfers (transfer families), the broadest consensus of generating engines, more established players retained, then the score.
6. **Reported with every pick**: the sensitivity of the pick to the reference (archive rate; forecast-backed only; plain forecasts), the statistical status of every comparison (within solver uncertainty / marginal / meaningful) and the late-news reversals.

## Why results are not recomputed unnecessarily

A stage's signature is the hash of: pipeline version, stage name, **frozen-information hash**, its parameters, the signatures of its upstream stages, the hash of the forecasting/optimisation/data code (`models/`, `optimise/`, `data/`, `experiments/`, `pipeline.py`), the frozen-model hashes (D4, D5) and the source of the stage's own functions. Editing a later stage or committing code never invalidates earlier results; a new frozen set or changed model code does.

* `decide refresh` / `decide auto` (called by the pre-deadline job through an optional, failure-isolated hook): (1) a complete baseline run exists and the watched players (squad, every plan's transfers and captains, top projections) show no material change in status, chance of playing, price or deadline → every stage is reused and only the live state, verification and report are redone (about a minute); (2) something changed and there is not time for the solvers → the baseline's sealed plans are **re-scored under the new frozen information** by the light stages and the result is flagged `stale_plans`; (3) no baseline and at least 110 minutes before the cut-off → the full pipeline; (4) otherwise nothing, and the standard recommendation stands alone. The hook runs after the standard result is stored, in its own process group with a hard timeout, and its failure changes nothing.
* `decide tick`: idempotent scheduler entry (launchd, every 30 minutes). Starts the full pipeline when the **official** deadline is 3-30 hours away, a fresh standard run exists (or is made), no complete decision run exists for it, and the Mac is on mains power. Heavy stages never start later than 150 minutes before the deadline. A file lock makes every path mutually exclusive (one decision run at a time).

## Safeguards

* Power: heavy stages wait for mains power unless `--no-wait-ac` is given (the owner may override it); the existing battery guard still pauses research patterns when unplugged. The scheduled pre-deadline job is unchanged apart from the optional hook.
* Immutability: sealed stage directories, the evidence directory and the frozen cache archive (tar.gz + SHA-256; the shadow work area is pruned after three days) are read-only; the report's SHA-256 and every stage file hash are in `evidence/<run>/evidence_index.json`.
* Rollback: `~/elite-fpl-backups/d6-wire-2026-12-11/ROLLBACK.txt`. The decision package is new files only; the two edits to existing files are a `decide` subcommand in `cli.py` and the optional `run_decision` hook in `forward/predeadline.py` (`git checkout` of either restores the previous behaviour; the hook is a no-op when absent).
* Tests: `tests/test_decision.py` (synthetic), `tests/test_predeadline.py` (hook isolation). Regression: on the saved GW14 H2 plans the pipeline reproduces the GW14 decision (Free Hit, schedule WC16/TC15/BB19, captain B.Fernandes, vice Haaland, bench Dubravka, Thomas, Ahoka, Hughes) and the documented auto-substitution figures to two decimals (V 60.20 / 63.36; half-risk 58.40 / 61.22).

**Operational caveat.** A stage's code hash is computed from the function source as found by Python in the running process. Do not edit pipeline source files while a run is in progress: a long-lived orchestrator process would hash shifted lines. Fresh processes (the scheduled hook, `tick`, a restarted run) are exact, so the worst case is a recomputation, never a wrong reuse.

## Integrity

`elitefpl decide verify` re-hashes every sealed stage file and the report against `evidence/<run>/evidence_index.json`; `elitefpl ledger --verify` continues to cover the standard archives. The frozen cache is archived with the evidence (tar.gz + SHA-256).

## Typical week

1. Friday or the day before the deadline: `elitefpl shadow run` and `elitefpl candidates run` (or let `decide tick` do it), then `elitefpl decide run` (waits for mains power) → `elitefpl decide report`.
2. Deadline day: the scheduled pre-deadline job runs its heavy phase 125-60 minutes before the deadline and its final refresh 25-6 minutes before; the optional hook reassesses the decision evidence (reuse, or re-score stale plans) and writes the result under `ledger/decision/`.
3. Apply the recommended moves yourself in the app.



## Test safety

`tests/conftest.py` removes `ELITEFPL_LEDGER_DIR` and `ELITEFPL_SHADOW_WORK` for every test, so an exported variable can never direct the suite at the real ledger. (On 2026-12-11 the suite was run once with the variable exported and wrote synthetic archives into the live ledger; the artefacts were removed, `health.json` and the hash pointers were rebuilt by the real snapshot job, `ledger --verify` passes, and a trap-directory run proved the isolation.) Never export those variables in a shell that runs the tests.

## Operations (installed 2026-12-11)

| Agent | What it does | When |
|---|---|---|
| `com.elitefpl.decision.tick` (`ops/com.elitefpl.decision.tick.plist`) | day-ahead full decision run (`decide tick`) | every 30 min at :17/:47; acts only when the **official** deadline is 3-30 h away, no complete run exists, and the Mac is on mains power |
| `com.elitefpl.keepawake.dynamic` (`ops/com.elitefpl.keepawake.dynamic.plist`) | holds the Mac awake (`caffeinate`) | 150 min before to 10 min after the official deadline; 30 h to 3 h before it while no complete run exists; while a decision/pre-deadline job runs; never at or below 15% on battery, on battery only above 25% |
| `com.elitefpl.ledger.predeadline` (existing, +hook) | standard heavy phase, **decision reassessment**, **decision verification (T-45 to T-30)**, final refresh (T-25 to T-6) | every 5 minutes, clock-driven from the deadline |

The deadline is read from the ledger's health file (written hourly from the official API) and from the live API when that copy is older than 2.5 hours, so a moved deadline moves every time above. `elitefpl decide schedule` prints them. The recommendation is delivered by the decision verification phase at T-30 and at the latest T-20; `LATEST_RECOMMENDATION.md` (standard) now carries a "Decision layer" section, `decision/GW<k>/LATEST_DECISION.md` and `.json` hold the full report and summary, and a desktop notification is posted when it is ready. If a material change appears at the final refresh (after T-25) the pipeline re-scores and notifies, flagged as a late alert.

Commands: `elitefpl decide run|auto|refresh|tick|report|verify|coverage|schedule|keepawake|status`. `decide coverage` reads the sealed results of a run and fails if any applicable GW14 methodology step (chip studies under control and D4 with bounds, first-action enumeration, consensus candidates, cross-model evaluation, auto-substitution analysis, late news with the Triple Captain timing test, selection rules, live verification) did not execute.

Rollback of the scheduling: `launchctl bootout gui/$(id -u)/com.elitefpl.decision.tick; launchctl bootout gui/$(id -u)/com.elitefpl.keepawake.dynamic; rm ~/Library/LaunchAgents/com.elitefpl.{decision.tick,keepawake.dynamic}.plist`. The pre-deadline hook is a no-op if `run_decision` is None and is isolated from the standard recommendation.

