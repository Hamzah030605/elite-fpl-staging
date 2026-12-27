# Pre-registration: minutes challenger M1-minutes-v1 (written 2026-12-27, before any prospective result)

**Status: SHADOW ONLY from GW18. It changes no forecast, XI, captain, chip or ledger. Promotion needs every criterion below AND the owner's explicit approval.**

## The model (frozen)
`challenger_M1-minutes-v1.pkl` (sha256 `83dc396731bd13a864102a8f2d7f5ba1e7af994d524f21bc2102f1b2603fd314`, manifest beside it, read-only; `src/elitefpl/models/minutes_challenger.py`). Standardised logistic regression for P(player starts) on: logit of the structural model's start probability; minutes in the last 5 and last 3 matches, this season's and last season's minutes per match; a recent-absence flag (under 30 minutes in the last three); a few-matches flag (under 6); position; price; ownership. Trained once on the 34,144 single-fixture player-gameweeks of the 2023-24..2025-26 walk-forward backtest (every feature known before the deadline). A retrain is a new version, never in place.

## What was verified before registering (`scripts/v10/minutes_challenger_study.py`, results in `docs/v10/gw17_postmortem/results/`)
Evaluation 2025-26 GW8-38 in 11 blocks of three gameweeks, n=9,964, each block predicted by a model fitted ONLY on earlier rows (24,180-33,799 training rows; strict time separation asserted in code; no 2026-27 data). Brier 0.2015 -> 0.1682 (paired -0.0333, 95% interval -0.0391 to -0.0272, better in 31 of 31 gameweeks); log loss 0.6143 -> 0.5085 (31/31); ECE 0.092 -> 0.015; AUC 0.741 -> 0.812. Calibrated in each position (predicted/actual: DEF 0.648/0.649, MID 0.598/0.597, FWD 0.578/0.580, GK 0.833/0.843) and for regulars (0.837 vs 0.829; the current model says 0.945); closer to the actual start rate in 19 of 20 clubs (mean absolute gap 0.038 -> 0.010); correct under congestion (short rest 0.651 vs 0.643). Premium players (price 9+) remain optimistic (0.727 vs 0.688, n=154). **Promoted clubs and new signings cannot be assessed**: only 85 rows have fewer than six matches of data.
**Decisions did NOT improve measurably:** over 6,200 random plausible squad-weeks, XI + captain realised points with minutes scaled by the challenger were +0.10 (95% interval -0.22 to +0.43) versus the existing model. What it improves is risk estimation: the chance that at least one XI player does not start was forecast at 0.763 (model) and 0.894 (challenger) against 0.889 actual (Brier 0.120 -> 0.094); the forecast-bench/realised-bench correlation rose from 0.08 to 0.21.

## What is recorded, automatically, every run from GW18 (`engine/shadow.py`)
The model's and the challenger's start probabilities for every player (parquet beside each run and in the prospective record), the effect on the recommended team (XI, captain, bench total, probability every XI player starts), and, once the gameweek is data-checked, a write-once score (`shadow_minutes_M1_score.json`: Brier, log loss, regulars' calibration) using the last run made before the deadline.

## Promotion criteria (all required; fixed now)
1. At least 10 scored gameweeks and at least 3,000 scored player-gameweeks.
2. Pooled Brier improvement of at least 0.010, with a 95% bootstrap interval over gameweeks that excludes zero, and a better Brier in at least 7 of 10 gameweeks.
3. Calibration: ECE below 0.03 and, for regulars (model start probability at least 0.9), |predicted - actual| below 0.05.
4. No decision harm: on the squads actually fielded, the paired difference in XI + captain realised points (challenger-scaled minus current) has a 95% lower bound above -0.5 per gameweek.
5. The owner's explicit approval. A promoted version enters as a new engine version with its own regression tests; nothing is retrofitted into recorded history.

## What would change on promotion (not done now)
Expected points scale with the calibrated start probability (about 0.875 x for regulars, about 1.0 x for fringe players), which moves value toward rotation-prone players and lowers every regular by about 12%; the autosubstitution and Bench Boost "all fifteen play" estimates use it directly.
