# Stage 10 remediation plan (2026-12-27)

Basis: `GW17_POSTMORTEM.md` and `ROOT_CAUSE_REGISTER.md`. **Status 2026-12-27 (after the owner's authorisation): P0 items 1-5 and the escalation/state/finite-number work are implemented, tested and deployed to staging-2 only; results, evidence and open items are in `STAGE10_REMEDIATION_RESULTS.md`.** Original text follows; items marked DONE below. Production stays untouched; every change is developed in staging; models change only as **new versions** (never retrained in place); nothing is tuned to GW17.

## 1. Why Stage 10 still needed hours of manual work

The target was a one-click, ten-minute decision. In practice, for GW17:

1. **The click path was broken.** 55 scheduled engine runs failed on the same sealed-file `PermissionError` from 18 to 26 Dec (15 on deadline day) and the dashboard run at 10:50 UTC failed in `collect` (ENG-01). Every usable run was started by hand in an isolated ledger using worktree fixes that are still uncommitted (ENG-04): nine full runs at ~9 minutes each plus ~740 separately solved plans.
2. **The engine's honest uncertainty had no consequence.** All nine runs said `confidence: low`, `close_call: true`; nothing turned that into a stop rule or tie-break (PRC-01, 02, 03), so each unanswered "what if" became more analysis.
3. **Useful investigations were manual one-offs.** Bench Boost net value, the native-coverage model panel, squad variants (keep Gabriel/Hill, seven transfers, Fernandes haircuts), player verification (Jackson, O'Nien), the suspension rule and tree, GW18-vs-19 timing, minimax regret, retrospective scoring — each was scripted by hand during the week.
4. **Results were not comparable across tools** (ENG-06/07): pure vs substitution-aware points, nine "engines" vs four information units, `-inf` margins (ENG-02).
5. **Measured value of the extra hours in GW17: zero.** Eight identical engine recommendations; S1→S9 left the XI unchanged. Whether S9's bench/future-week edge (+0.5 to +1.7 expected) materialises is open.

## 2. Principles for the remediation

- A decision pack must be produced **automatically** and finish in ≤10 minutes on mains power; a human should need ≤15 minutes to review it.
- Every recommendation carries an **edge-to-noise ratio** (expected edge ÷ paired sd). Below a pre-registered threshold it is a declared tie and a pre-registered tie rule applies; the pack says "stop here".
- One valuation basis in every report (net of calibrated autosubstitutions); other bases are sensitivities.
- Native-coverage windows only; never zero-fill a missing horizon; independence counted in information units.
- Retrospective scoring is a **scheduled job** on the pre-deadline archive, never a manual exercise.

## 3. Prioritised work

### P0 — restore the one-click path and the safety net (engineering; needs approval to deploy)

| # | Work | Acceptance test | Registers |
|---|---|---|---|
| 1 | Review and commit the nine worktree files and `live_button_run.py`; merge to staging-2 after the full test suite | `pytest` green; `git status` clean; new tests for sealed inputs, tick recovery, Free-Hit rule | ENG-01, 04 |
| 2 | Replay every scheduled tick since 18 Dec against the fixed code in an isolated ledger | 0 failures; outputs match the manual runs' recommendation | ENG-01 |
| 3 | Make the engine's checks finite and native (no `-inf`, no ±inf margins) | golden-file check outputs; the curse check is kept and its real warning is surfaced in the recommendation header | ENG-02, PRC-03 |
| 4 | Fresh, complete backup with a restore test (second copy) | restore into scratch dir, diff against ledger hashes | ENG-03 |
| 5 | Dashboard button end-to-end test on mains and on battery | button completes ≤10 min on mains; on battery returns a *qualified, non-chip-changing* result with a clear banner | ENG-01, 05 |

**Approvals:** given on 27 Dec for staging-2 deployment, restarting the staging dashboard and scheduler, and the backup; DONE. Production deployment and any model promotion still require explicit approval.

P0 status: item 1 DONE (809ad6a..e3fab96), item 2 DONE on a scratch ledger and with the real launchd tick (full replay of every scheduled tick since 18 Dec not run: the original failing runs are in the backup), item 3 DONE (non-finite guard; curse check kept), item 4 DONE (restore-verified), item 5 DONE for the button (live data) and the scheduled path; battery path covered by unit tests only.

### P1 — make decisions stop when more analysis cannot help (process; staging only)

| # | Work | Design | Acceptance test |
|---|---|---|---|
| 6 | **Decision-sufficiency report** | Compute the paired sd of every top-K difference from walk-forward residuals (single-player-week sd ≈ 2.7-3.0 from GW3-16; XI sd ≈ 5). If the best-vs-next edge < 0.25 × paired sd, declare a tie and stop | `test_sufficiency_stops_analysis`; replay GW14-17: list which analyses changed the action |
| 7 | **Tie rules** (pre-registered) for XI and squad ties | ordered rules, e.g. user prior; lower variance; hedge against the closest rival; record the rule used | `test_tie_declared_when_gap_below_noise` |
| 8 | **Confidence-gated chips** | If confidence is low and a reversible alternative exists within the same noise band, prefer the reversible action unless `value_of_waiting` is negative; evaluate prospectively, never tuned on GW17 | `test_low_confidence_prefers_reversible`; prospective log |
| 9 | **Automatic retrospective scorer** | `refresh_postmortem.sh` becomes a post-deadline job: scores every archived candidate with official rules, produces paired z-scores and hindsight bounds, never overwrites provisional outputs | file hashes unchanged between runs; GW16 and GW17 reproduce |
| 10 | **Single valuation basis and independence units** | net Bench Boost; four information units; native windows | `test_bb_net_value_basis`; `test_agreement_counts_units` |
| 11 | **Free-transfer confirmation field** | user-entered override surfaced at the top of the pack (PLS-06) | field present; mismatch warning |

### P1 — calibrate the inputs the weakest decisions rely on (new model versions only)

| # | Work | Evidence | Gate |
|---|---|---|---|
| 12 | Start-probability recalibration (or adopt D4's minutes head as a new version) | MOD-01: 0.946 → 0.841 for regulars | calibration within ±3 pp per bin on walk-forward GW6-16 **and** ≥10 prospective gameweeks |
| 13 | Clean-sheet probability calibration map (keep the mean, shrink the spread) | MOD-02: 0.37 → 0.20 | slope 0.9-1.1, decile errors ≤3 pp |
| 14 | Discount distant-week value by measured skill | MOD-04: lead 2-3 edge over naive is 0.03-0.08 RMSE | horizon-specific calibration reported with every plan |

### P2 — improve the models and the scenario set

| # | Work | Evidence |
|---|---|---|
| 15 | Ridge with fixture features (new version), compared paired against control | MOD-03 |
| 16 | Outcome-shock scenarios (league-wide clean-sheet rate, minutes, goals) calibrated on walk-forward residuals added to minimax regret | PRC-04 |
| 17 | Simulation calibration test (variance coverage on GW3-16) | PRC-05 |
| 18 | Bench Boost policy test: "use now" vs "best week" replayed on every past week, then prospectively | PRC-07 |
| 19 | Chip option-value term (spend order of FH/TC/WC/BB) | PLS-05 |
| 20 | Scheduler lock diagnostics (age, owner, skip alerts) | PLS-03 |
| 21 | Live availability-matrix residual analysis by flag status | PLS-02 |

### P3 — watchlist

GK save potential at £5.0-5.5m (PLS-01); D4/D5 staleness (PLS-04); cheap-defender shrinkage (MOD-05).

## 4. Automating the investigations done by hand in GW14-GW17

| Week | Manual investigation | Automated module (target) | Output in the decision pack |
|---|---|---|---|
| GW14 | Free Hit robustness review | existing Free Hit scan + robustness retries | one table, finite checks |
| GW15 | "Challenge the recommendation" (23 questions) | **Challenge pack**: for each of the top rejected alternatives show expected edge, paired sd, z, and why rejected | automatic "why not X" for X in top-10 alternatives |
| GW16 | Bench Boost vs roll, net vs gross, retrospective scoring of 26 plans | single-basis net Bench Boost; automatic retrospective scorer | one basis, weekly retro report |
| GW17 | Squad variants (keep Gabriel/Hill, seven transfers, haircut grid) | **Variant explorer** with the sufficiency stop | ties declared automatically |
| GW17 | N.Jackson / O'Nien verification | **Player card**: starts, minutes, competition, underlying vs actual, fixtures, model range | one card per marginal player |
| GW17 | Suspension rule and ban tree | **Availability and suspension module** (rule table from the Premier League handbook; scenarios by ban count) | ban probabilities per Bench Boost week, response plan |
| GW17 | Bench Boost timing, minimax regret | calibrated scenarios incl. outcome shocks | regret table |
| GW17 | Overnight watch and re-runs | one scheduled deadline-eve run + a "material change" alert (price, flag, news) | alert only when something changed |

## 5. How we will verify the fixes improve future decisions

- **Frozen before the deadline:** forecasts, candidates, picks and the decision pack are archived with hashes before each deadline (as done for GW17 in `~/elite-fpl-evidence/gw17/`).
- **Pre-registered metrics (set now, before any change):**
  1. Forecast quality: RMSE, bias and Spearman by position; calibration slope (target 0.9-1.1); start-probability error per bin (< 3 pp); clean-sheet calibration per decile (< 3 pp).
  2. Decision quality: realised XI+captain points of the new rule vs the old rule on the *same* squads (paired), cumulated over ≥10 gameweeks, with a bootstrap CI over player-weeks and a sign count over gameweeks.
  3. Process quality: time to pack ≤10 minutes on mains; human review ≤15 minutes; number of analyses that changed the action (target: ≈0 after the stop rule).
- **Gates:** walk-forward evidence is necessary but never sufficient; a model version or rule is promoted only after ≥10 new prospective gameweeks with a paired CI that excludes harm and an explicit user approval. Nothing is promoted automatically. Staging must pass the complete acceptance process before production is touched.
- **Baseline to beat:** the walk-forward GW3-16 and prospective GW13-17 numbers in the post-mortem.
- **Do not judge the Wildcard on one week:** track S9 held vs the original squad held, and the GW19 Bench Boost net value, each gameweek to GW22 against the pre-deadline expectation (+2.70 over GW17-19; +5.45 over GW17-21, control).

## 6. Order of work after approval

Week 1: P0 items 1-5 (needs the two approvals above). Week 2: P1 items 6-11 in staging with replay on GW14-17. Weeks 3-4: P1 calibration versions 12-14 (walk-forward first, then silent prospective logging). Then P2 as evidence accrues. Throughout: no live-ledger writes, no FPL account access, no production deployment.
