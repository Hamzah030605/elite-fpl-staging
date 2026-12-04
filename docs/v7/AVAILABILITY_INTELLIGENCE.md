# Availability intelligence (Stage 7, Experiment U)

Pre-registered in `docs/v4/EXPERIMENT_REGISTRY.md` (Stage 7, U and the fplcache addendum). Code `src/elitefpl/experiments/availability.py` (`tests/test_availability.py`, 3 pass), `scripts/v7/u_gw13_flags.py`. Status: **framework built and tested; historical calibration queued (data acquisition needs AC power); no model deployed; nothing overrides a numerical forecast.**

## 1. Rules of the framework (enforced in code)
Every item carries source, source class (official flag, club statement, press conference, named journalist, aggregator, rumour), publication time, collection time, verified or not, the claim as published, an explicit interpretation and a confidence label. `admissible()` accepts only verified facts from the updating classes (official flag, club statement) with publication not after collection; **reports from other classes may act only through a reliability weight measured from their own track record (not implemented: no such record exists), rumours never.** A language model may extract structure from text but cannot supply a probability or write to a forecast; the only path by which a probability moves is `apply(prior, level, beta)` with beta fitted by `fit` on archived items and realised minutes, trained chronologically.
**Conversion method.** logit P(minutes >= 60 | flag state) = logit(prior from the minutes model) + beta[state], state in {available, doubt_25/50/75, out}; beta is ridge-penalised toward 0 (0 = trust the minutes model; penalty 5, so a few observations cannot move it). Verified on simulated data: it recovers the true shifts (+/-0.15 for the doubt level and 0.6 for the rare "out" level at 20,000 rows) and shrinks to the prior with 40 rows.

## 2. What the data say now (descriptive; one gameweek: far below the pre-registered claim threshold of 30 flagged players per level over three gameweeks)
GW13, official flag at the last pre-deadline snapshot (18:10 UTC) against realised minutes (462 players with minutes this season):
| Flag state | n | zero minutes | 60+ minutes |
|---|---|---|---|
| available | 388 | 23% [19%, 27%] | 53% |
| doubt 75 | 10 | 50% [24%, 76%] | 10% |
| doubt 25 / 50 | 1 / 1 | 1 / 1 | 0 |
| out (injured, suspended, unavailable, 0%) | 62 | **98%** [91%, 100%] | 0% |
* The official "out" flag is reliable (61 of 62 played nothing). A 75% flag is a coin flip. **Most zero-minute risk sits among players with no flag at all** (23% of unflagged players with minutes this season did not play): that is rotation, benching and unannounced absence, which no injury feed reveals. Availability intelligence therefore has two parts of very different value: confirming injuries (the feed already does) and anticipating selection (press conferences, predicted line-ups, congestion), where the information is soft and no free timestamped source was found.
* Experiment S puts the ceiling for perfect minutes knowledge at +4.5 points per gameweek and for availability alone +2.1; D5's minutes improvement captures about 0.3% of the available information.

## 3. Historical calibration (U2, queued)
`scripts/v7/fplcache_fetch.py` stores, for every gameweek of 2023-24 to 2025-26, the last snapshots 48, 24, 12, 6, 2 and 0.5 hours before the deadline (third-party, four a day, capture time in the path). U2 then (a) tabulates realised minute classes by flag state with Wilson intervals (thresholds now satisfiable), (b) fits `availability.fit` chronologically (train 2023-24, test 2024-25; train both, test 2025-26), (c) measures whether replacing the minutes model's probability for flagged players by the calibrated one changes realised captain and transfer-candidate points (Experiment P sets). **Whether earlier information changes decisions** is Y2's question and uses the same snapshots.
**Estimated points improvement:** not estimable yet; ceiling +2.1 to +4.5 points per gameweek, of which the flag-related share is the smaller one (rotation dominates). **Limitations:** one gameweek of own data; flags are the only verified class; no timestamped source for press conferences, predicted line-ups or cup minutes was identified (they are listed as candidates, not captured). **Recommendation:** continue; run U2 on power; do not build text-extraction models until the calibration shows that flags leave measurable value on the table.
