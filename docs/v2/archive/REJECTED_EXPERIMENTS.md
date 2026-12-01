# Archived experiments: B (top-end calibration) and C (dedicated captaincy model)

Status: **rejected, kept for the record.** Reproduce with `scripts/v2/exp_b_topend_calibration.py` and `scripts/v2/exp_c_captaincy.py`; raw results in
`docs/v2/stage2/expB_*.json`, `expC.json`. The 2025-26 GW20+ / 2026-27 GW3-12 period is now development evidence (it was inspected repeatedly), so
"dev" and "holdout" below are historical labels for two periods, not an untouched test.

## B. Top-end calibration of the ensemble
Hypothesis (Stage 1): the ensemble under-predicts premium players by 0.44-0.64 points per gameweek, so a calibrator fitted on earlier forecasts should help.
Eight calibrators fitted walk-forward on earlier out-of-sample forecasts: global linear, linear by position, isotonic, isotonic by position, tail stretch above
3 or 4 points, tail stretch plus a price >= 10 indicator.

| Measure | Result |
|---|---|
| Forecast RMSE against control (dev) | every calibrator worse: +0.001 to +0.012 (the best, B5 tail q3: +0.001, interval [-0.0005, +0.003]) |
| Top-5 bias (actual minus forecast), ensemble | dev **+0.49** [0.00, +1.01]; holdout **-0.52** [-0.99, -0.04] |
| Top-10 / top-20 / top-50 | dev +0.33 / +0.31 / +0.23; holdout -0.46 / +0.11 / +0.26 |
| Fitted calibrator B1 (finalist) on holdout | top-5 bias still -0.44, top-10 -0.39: it learned a bias that changed sign |
| Captain / lineup | global monotone maps cannot change a pick (verified identical picks); rank-changing ones: captain -0.19 to +0.20, lineup -0.42 to +0.33 on dev (all intervals include 0) |
| Transfer counterfactual (B1) | -0.11 dev, -0.17 holdout (negligible) |

Why it failed: the top-end bias is not stationary and its sampling noise (interval half-width about 0.5) equals the claimed effect. A calibrator can only
import last period's sign.

## C. Dedicated captaincy model; the naive points-per-game advantage
Candidates: naive PPG, shrunk PPG, structural, ensemble (control), calibrated ensemble, blend (weight chosen on development), ridge ranker and LightGBM
LambdaRank trained on candidate-pool rows only.

| Comparison with the ensemble (captain points per gameweek) | dev (74 gameweeks) | holdout (29) |
|---|---|---|
| naive PPG | **+0.82** [+0.16, +1.53] | **-0.86** [-1.66, -0.17] |
| shrunk PPG | +0.51 [-0.16, +1.19] | +0.03 [-0.90, +0.79] |
| ridge ranker | +0.22 [-0.45, +0.86] | -0.24 [-0.76, +0.28] |
| LambdaRank | -1.38 | -1.10 |
| calibrated ensemble | +0.18 [-0.19, +0.65] | 0.00 [-0.72, +0.79] |

The naive-PPG edge came from 19 of 74 gameweeks in which the picks differed (naive PPG won 12, lost 7, sign test p = 0.36) and reversed in the next 29
(won 4, lost 8). Disagreements are systematic: naive PPG picks cheaper, more often away players (mean price 10.4 vs 14.1; home 29% vs 67%). The blend
weight chosen on development data was 0.0 on the ensemble, i.e. pure naive PPG, which is exactly the choice that failed on the later period. Pooled over the
103 gameweeks the difference is about +0.35 and not distinguishable from zero. Minimum detectable effect: 1.0-1.7 points per gameweek.

Lesson recorded in the registry: a baseline's advantage found after the fact among several baselines is a selection effect until it survives prospectively.
