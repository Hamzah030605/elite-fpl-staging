# B1 — Forecast target and loss-function audit (section 2), preliminary, 29 Dec 2026

Scope: do the forecasts optimise / get selected on the quantities that drive FPL decisions? Three-season walk-forward backtest (`data/processed/backtest/forecasts_all.parquet`). Read-only; nothing deployed, nothing tuned to GW17. Wall-clock used: about 20 minutes of the 50-minute box. All code is in this folder (`b1_common.py`, `b1_s1…s5`), re-runnable with `nice -n 15`; each script writes its own `sN_summary.txt` and CSVs.

## 0. Data semantics and sample (verified, not assumed)

* `k` = forecast gameweek (features use only matches with event < k, `backtest/engine.py::rolling_features`); `t` = target gameweek; `lead = t − k` (0 = next GW, 0…4). `price`, `selected` are as listed at k (known pre-deadline). `actual` = realised points (DGW summed).
* Learned models are walk-forward: ridge/hybrid are refitted every 5 forecast GWs on rows whose **target** GW is before the block's first k (`add_learned_models`), need ≥5,000 training rows, so 2023-24 GW3-7 have no ridge/ensemble and are excluded for **all** models (paired sample).
* Evaluation sample = rows with a fixture (`nfix ≥ 1`; in the backtest frame ridge is not zeroed for blank GWs, mean 0.095 on 3,829 blank rows, so those are excluded) and a walk-forward ridge: **177,656 player-GW-lead rows, 37,795 at lead 0, 103 target-GW blocks**. "Realistic candidate" set = structural expected minutes `c_xmins ≥ 45` (a structural filter, identical for every model): 110,811 rows (23,558 at lead 0).
* Control = `ensemble` = 0.5·structural + 0.5·ridge. Others: `structural`, `ridge`, `ensemble_mkt` (market odds, lead 0 only: for lead>0 `structural_mkt == structural`), `hybrid` (structural + LightGBM residual), `ridge_plus`/`ensemble_plus` (fixture-aware ridge), `ensemble_mkt_plus`, naive `ppg` (shrunk season PPG × fixtures) and `last5`.
* Intervals: 95% **gameweek-block bootstrap** (block = season|target GW; 103 blocks; B = 2000; identical resampling weights for all models, so differences are paired). Robustness with 3-GW blocks (37 blocks, `s5_block_robustness.txt`) gives the same conclusions. ~Hundreds of CIs are in the CSVs; only pre-specified comparisons (control vs structural / ridge / market / ppg) are treated as confirmatory. Others are exploratory; where I call something significant I say whether it survives Bonferroni over ~10 models.
* Back-test limitations that bound everything below: availability = 1 for all players (historical injury news is not archived, `engine.py` notes), `selected` is a rescaled proxy (max 75), no club ids (no 3-per-club cap), 'plausible squads' are random, not optimiser-built.

## 1. Executive findings (ranked by expected practical impact on points)

| # | Finding | Status | Size |
|---|---|---|---|
| 1 | The control **has no winner's curse** at the selected top end at 1–5-week horizons; the curse exists **in each half alone and in naive forecasts**; the 50/50 blend removes it. Consistent with the curse-adjusted challenger failing. | CONFIRMED (proxy selector) | Lagrangian XI, 5-wk: control +1.3 [−8.9, +11.5] pts per XI per 5 weeks (≈ +0.3/GW); structural +15.5 [4.9, 25.6]; ridge +11.1 [1.4, 20.9]; ppg +58.8 [50.4, 67.3] |
| 2 | RMSE and decision value **agree in sign among engines** but the exchange rate is tiny: −0.01 of lead-0 RMSE (scale 3.04) ≈ +0.21 XI+C pts/GW [0.10, 0.32]; −0.01 of 5-week RMSE (scale 8.2) ≈ +0.05 pts per best transfer [0.01, 0.09]. Remaining RMSE headroom among the ensembles (≤0.006) is worth ≤ ~0.3 pts/GW. | CONFIRMED | slope −20.7 XI pts per +1.0 RMSE [−32, −9.6], 14 models |
| 3 | The control **beats simple baselines on XI and transfers but cannot be shown to beat them on captaincy / top-1 / top-3**. | XI/transfer CONFIRMED; captaincy UNSUPPORTED (underpowered) | XI+C vs ppg +1.03 pts/GW [0.68, 1.41]; best transfer 5 wk +2.27 [1.28, 3.23] over ppg; top-1 pts: ppg is +0.39 [−0.19, +0.96] *better*; captain among control top-5: ppg +0.50 [−0.25, +1.25] |
| 4 | Top-of-ranking precision is low: control top-1 forecast player is the best realistic player in 7.8% [2.9, 13.6] of GWs; pairwise accuracy among realistic alternatives is 58.4% [57.4, 59.3] (n = 115,905 pairs); only gaps ≥ 0.5 pts are reliably > 60%. | CONFIRMED | win rate by forecast gap: <0.25: 51.9%; 0.25–0.5: 55.9%; 0.5–1: 60.6%; 1–2: 66.4%; ≥2: 75.8% |
| 5 | Calibration is **not** a uniform scale problem: among expected starters at lead 0 the control is *compressed* (slope of actual on forecast 1.19 [1.13, 1.26]; top decile under-forecast by 0.29 [0.08, 0.47], bottom decile over-forecast by 0.26 [0.16, 0.35]); optimism then **grows with horizon** (bias f−a per player-GW: −0.03 at lead 0 → +0.18 at lead 4; 5-week sums +0.50 [0.38, 0.63] per player), concentrated in premiums ≥ 10 m (+2.61 [1.06, 4.18] per 5 wk, n = 263) and defenders (+0.87 [0.64, 1.09], n = 7,800). | CONFIRMED in backtest (confounded by "no injury news") | ≈ 0.1 pt per player-GW at 5-wk horizon |
| 6 | Training objectives never see a decision-relevant loss (unweighted L2 on all rows pooled over leads 0-4; blend weight and engine choice set by RMSE/Spearman/top-20). Mismatch is **real but, empirically, nearly harmless**: retraining ridge only on the decision population changes RMSE by −0.002 and pair accuracy by +0.0005 (nothing tuned). | CONFIRMED mismatch, immaterial effect | see §5 |
| 7 | Fixture-aware ridge and market odds give small, *detectable-on-accuracy*, decision-insignificant gains. `ensemble_plus` XI+C +0.22 [+0.06, +0.38] pts/GW fails Bonferroni (m≈10); transfers +0.23 [−0.07, +0.52]; `ensemble_mkt` XI +0.16 [0.02, 0.31], transfers +0.01 [−0.12, +0.15], captain −0.16 [−0.56, +0.09]. | HYPOTHETICAL value | ≤ 0.2 pts/GW if real |
| 8 | A selection-weighted loss defined from the control's own picks (RMSE on its top-2 per position×price band) is a *worse* predictor of decision value than plain RMSE (rank agreement with XI+C 0.64 vs 0.94; with pair accuracy 0.44 vs 0.95). Using it would have preferred structural-alone (3.805 vs control 3.827) although the decision metrics prefer the blend. | CONFIRMED (selection on one model's picks contaminates the loss) | n/a |

## 2. Sample sizes for each analysis

| Analysis | Units | n |
|---|---|---|
| Error / calibration (§3.1) | player-GW rows, 103 blocks | 37,795 (lead 0); 177,656 all leads; realistic 110,811 |
| Rank metrics (§3.2) | GW×position cells, 103 blocks | 103 GWs (all), 102–103 per position |
| Pairwise (§3.3) | pairs same position, price ≤ 1.0 m apart, both ≥ 2% owned (proxy) and ≥ 45 expected min | 115,905 pairs (lead 0); GK 9,860, DEF 73,929, MID 27,682, FWD 4,434 |
| Top-k (§3.4) | GW cells | 103 (positions 102–103) |
| 5-week decision table (§3.5, §4) | player-decisions at k ≤ 34, ≥ 4 of 5 GWs with fixtures | 33,223, 91 decision GWs (20,692 realistic) |
| Simulated decisions (§3.6) | random plausible 15-man squads (60/decision GW, seed 2026) | 4,800 XI decisions, 4,800 single-transfer decisions, 80 captain decisions, 81 blocks (k = 8…34) |

## 3. Loss vs decision metrics

### 3.1 MAE / RMSE / calibration (lead 0, pool = all with fixture; realistic = expected ≥ 45 min)
(`s1_summary.txt`, `s1_error_calibration.csv`.)

| model | RMSE pool | ΔRMSE vs control [95%] | RMSE realistic | slope (pool) | slope (realistic) |
|---|---|---|---|---|---|
| ensemble (control) | 2.7334 | — | 3.0311 | 1.045 [1.006, 1.085] | 1.194 [1.125, 1.264] |
| structural | 2.7539 | +0.0205 [+0.0161, +0.0248] | 3.0504 | 0.899 | 1.034 |
| ridge | 2.7437 | +0.0104 [+0.0055, +0.0157] | 3.0459 | 1.085 | 1.107 |
| ensemble_mkt | 2.7300 | −0.0034 [−0.0053, −0.0016] | 3.0265 | 1.037 | 1.170 |
| ensemble_plus | 2.7305 | −0.0029 [−0.0048, −0.0009] | 3.0280 | 1.034 | 1.163 |
| ensemble_mkt_plus | 2.7276 | −0.0058 [−0.0087, −0.0030] | 3.0240 | 1.024 | 1.138 |
| hybrid | 2.7439 | +0.0105 [+0.0015, +0.0195] | 3.0466 | 0.887 | 0.834 |
| ppg | 2.7986 | +0.0652 [+0.0567, +0.0736] | 3.1072 | 0.771 | 0.691 |
| last5 | 2.9417 | +0.2083 [+0.1915, +0.2244] | 3.2819 | 0.518 | 0.434 |

Horizon: control RMSE 2.733 → 2.766 (lead 0 → 4); bias (f−a, pool) −0.089 → +0.051; slope 1.045 → 0.920. Realistic set: bias −0.034 → +0.183; slope 1.194 → 1.085. By position at lead 0 (slope, realistic): GK 1.20, DEF 1.30 [1.18, 1.42], MID 1.20, FWD 0.96 [0.80, 1.11]. By price band at lead 0 slopes 1.42 (<4.5 m), 1.33, 1.41, 1.24, 1.21, 1.12 (≥10 m, CI [0.57, 1.71]). 5-week sums: slope 1.07; bias by price band +0.96 (<4.5 m), +0.58 (4.5–5.4), +0.02, 0.00, +0.27, **+2.61 (≥10 m)**. Reliability deciles (control, lead 0, f→a): 1.58→1.33, 1.95→1.77, 2.17→2.03, 2.36→2.30, 2.55→2.53, 2.73→2.84, 2.92→3.09, 3.15→3.43, 3.50→3.64, 4.62→4.91 (n ≈ 2,356 per decile). All in `s2_summary.txt`.

Reading: the forecast is slightly *under-dispersed* for expected starters at lead 0 (a monotone stretch would not change within-horizon ranks), and optimistic at longer leads. The backtest runs with availability = 1, so part of the long-lead optimism is the absence of injury information (cannot be separated here).

### 3.2 Rank correlation by gameweek (averaged over GWs; 103 GWs)
Spearman, lead 0: all-pool control 0.443 [0.430, 0.455] (structural 0.416, ridge 0.449, ppg 0.397, last5 0.389); realistic set control 0.323 [0.306, 0.339] (structural 0.277, ridge 0.326, ensemble_mkt 0.326, ppg 0.261, last5 0.252). By position (realistic): GK 0.251, DEF 0.300, MID 0.312, FWD 0.251. Kendall τ-b (`s4_kendall.csv`): control 0.237 (structural 0.203, ridge 0.240, ppg 0.190, last5 0.187). Spearman by lead (control, realistic): 0.323, 0.311, 0.297, 0.291, 0.286 — about 88% of the first-week rank information survives to lead 4.

### 3.3 Pairwise accuracy among realistic alternatives (lead 0, n = 115,905 pairs)
Control 0.5837 [0.5743, 0.5929]; structural 0.5675 (−0.0162 [−0.0207, −0.0113]); ridge 0.5766 (−0.0071 [−0.0134, −0.0014]); ensemble_mkt 0.5868 (+0.0031 [+0.0004, +0.0057]); ensemble_plus +0.0006 [−0.0019, +0.0031]; hybrid +0.0003; ppg 0.5519 (−0.0318 [−0.0388, −0.0247]); last5 0.5522. In points: choosing the higher-forecast of two realistic alternatives earns +0.87 [0.75, 0.99] per pair (ppg +0.51; the control−ppg difference +0.36 [0.28, 0.44]). By lead: 0.584, 0.582, 0.575, 0.568, 0.572. By position: GK 0.555, DEF 0.589, MID 0.582, FWD 0.575 (control; FWD n = 4,434 pairs).

### 3.4 Top-k (realistic set, realised points of the forecast's top-k per GW, 103 GWs)
| k | control pts | structural | ridge | ensemble_mkt | ppg | last5 | control precision* |
|---|---|---|---|---|---|---|---|
| 1 | 6.89 [5.87, 8.06] | 6.56 | 6.80 | 6.87 | **7.28** | 6.17 | 7.8% |
| 3 | 6.26 [5.66, 6.87] | 5.92 | 6.17 | 6.32 | 5.92 (−0.34 [−0.70, +0.03]) | 5.47 | 13.9% |
| 5 | 6.05 [5.60, 6.55] | 5.87 | 5.64 (−0.41 [−0.65, −0.18]) | 6.13 | 5.62 (−0.43 [−0.76, −0.10]) | 4.96 | 16.9% |
| 10 | 5.33 [5.00, 5.67] | 5.41 | 5.29 | 5.39 | 5.13 | 4.64 | 19.1% |

\*overlap with the realised top-k set (ties in actual points included, so inflated). Paired differences vs the control at k = 1 and 3 are all inside ±1 point CIs: with SD(top-1 pts) ≈ 5 and 103 weeks the minimum detectable paired difference is about 1 point/GW; **captaincy-relevant model differences are not resolvable with this data**. Position-level top-3 is in `s1_summary.txt` (e.g. DEF: control 4.38 vs ppg 3.70, difference −0.68 [−1.10, −0.30]).

### 3.5 Selection-weighted error
Population vs control's top-2 per position×price-band group (lead 0 RMSE): control 3.040 vs 3.827; structural 3.058 vs 3.805; ridge 3.054 vs 3.894; ppg 3.113 vs 3.893. 5-week: control 8.176 / 9.333, structural 8.368 / 9.386, ridge 8.182 / 9.483. Ordering by selection-weighted RMSE flips structural vs ridge relative to population RMSE (§1 item 8). The selection weights come from a proxy (top-N within position × 1-m price band, N = 1, 2, 3; and a Lagrangian-relaxed XI selector, §4); the true optimiser's selection probabilities are unavailable (§7).

### 3.6 Realised decision regret (random plausible squads; no hindsight in any choice; hindsight shown only as a ceiling)
(`s3_summary.txt`, `s3_decision_regret.csv`; 81 blocks; no autosubs; captain = highest model forecast in the chosen XI.)

| model | XI+C pts / GW [95%] | Δ vs control | best single transfer realised 5-wk gain [95%] | Δ vs control | forecast gain of that transfer | captain pts among control top-5 |
|---|---|---|---|---|---|---|
| ensemble (control) | 45.59 [44.10, 47.11] | — | +6.04 [+4.47, +7.59] | — | +6.20 | 7.03 [5.76, 8.36] |
| ensemble_mkt | 45.74 | +0.16 [+0.02, +0.31] | +6.06 | +0.01 [−0.12, +0.15] | +6.17 | 6.86 (−0.16 [−0.56, +0.09]) |
| ensemble_plus | 45.81 | +0.22 [+0.06, +0.38] | +6.27 | +0.23 [−0.07, +0.52] | +6.38 | 7.19 |
| ensemble_mkt_plus | 45.86 | +0.27 [+0.06, +0.48] | +6.31 | +0.27 [−0.05, +0.59] | +6.35 | 6.96 |
| structural | 45.28 | −0.31 [−0.58, −0.02] | +4.87 | −1.18 [−2.16, −0.21] | +7.14 | 6.75 |
| ridge | 45.26 | −0.33 [−0.62, −0.02] | +4.66 | −1.38 [−2.23, −0.63] | +6.93 | 6.50 (−0.53 [−1.31, +0.20]) |
| hybrid | 45.61 | +0.02 | +3.83 | −2.21 [−3.36, −1.02] | +11.99 | 7.15 |
| ppg | 44.56 | −1.03 [−1.41, −0.68] | +3.78 | −2.27 [−3.23, −1.28] | +12.53 | 7.53 (+0.50 [−0.25, +1.25]) |
| last5 | 43.43 | −2.16 [−2.61, −1.68] | +1.58 | −4.47 [−5.95, −3.06] | +29.80 | 6.64 |
| random legal XI / random affordable swap | 40.42 | −5.17 | −4.18 | −10.23 | — | — |
| hindsight (NOT an alternative) | 58.90 | | +34.81 (best of ~10³ swaps) | | | 12.86 (best of control top-5) |

Skill vs random on the hindsight range: control (45.59 − 40.42)/(58.90 − 40.42) = 28%; ppg 22%; structural 26%; last5 16%. Regret of the control against the hindsight XI is 13.3 pts per GW — almost all of it irreducible outcome variance, not forecast error that a better model could remove (no model gets above ~29%). Captain regret vs best of top-5: 5.84 pts/GW (control), 5.34 (ppg): dominated by outcome noise. Realisation of the control's chosen transfer gain: realised/forecast = 0.97 [0.74, 1.20] (structural 0.68 [0.44, 0.91], ridge 0.67 [0.47, 0.88], hybrid 0.32, ppg 0.30, last5 0.05) — the winner's curse at the *decision* level is present for the components and absent for the control. Squad draws are Monte-Carlo (60/decision GW); changing the random stream moved control XI+C by ±0.2 and transfer gain by ±0.15, i.e. much smaller than the block CIs but comparable to the ±0.2–0.3 model differences, so the ensemble-variant differences are not reliable at that resolution.

## 4. Winner's curse: forecast error conditional on selection (the core measurement)
(`s2_summary.txt`, `s2_selection_bias.csv`.) e = forecast − actual; positive = selected players disappoint. "Selected" definitions: (a) top-N by forecast within position × price band (bands <4.5, 4.5–5.4, 5.5–6.4, 6.5–7.9, 8–9.9, ≥10 m) among realistic candidates, N = 1/2/3, bands with ≥6 players; "just below cut" = ranks N+1…2N; (b) members of a Lagrangian-relaxed XI selector (best legal formation maximising Σ(f − λ·price), smallest λ meeting an XI budget of 82.5 m = 100 − bench 17.5; no club cap; captain not modelled), "near-miss" = the next n_pos players in each position by the same score. Population = all realistic candidates.

Control (`ensemble`), points per player:
| set | lead 0 (per player-GW) | 5-week (per player per 5 weeks) |
|---|---|---|
| population | −0.034 [−0.071, +0.003] | +0.505 [+0.375, +0.628] |
| top-1 per pos×band | −0.546 [−0.803, −0.294] | +0.038 [−0.571, +0.640] |
| top-2 | −0.376 [−0.547, −0.209] | −0.067 [−0.629, +0.457] |
| just below the cut (3–4) | −0.343 [−0.517, −0.187] | −0.155 [−0.554, +0.248] |
| Lagrangian XI | −0.249 [−0.545, +0.035] → **−2.74 [−5.99, +0.39] per XI per GW** | +0.122 [−0.804, +1.042] → **+1.34 [−8.85, +11.46] per XI per 5 wk** |
| calibration slope among selected | 1.19–1.22 | 1.08–1.09 |

At lead 0 selected players *out*-score their forecast (negative e): top-2 and the just-below group are indistinguishable (−0.38 vs −0.34), so selection itself adds no bias; the shortfall is the population compression of §3.1. At the 5-week decision horizon the selected set is calibrated (population optimism of +0.5 per player is removed from the selected set: selected − population −0.47…−0.57).

Components and naive forecasts (5-week, Lagrangian XI, per XI per 5 weeks): structural +15.5 [4.9, 25.6]; ridge +11.1 [1.4, 20.9]; ppg +58.8 [50.4, 67.3]; at lead 0 (per XI per GW): structural +2.09 [−1.23, +5.39]; ridge −2.48 [−5.52, +0.37]; ppg +11.06 [+8.16, +13.71]. Conclusion: the optimiser's curse on the **forecast** is real for forecasts built from one noisy signal and is removed by blending two signals with different noise, so a global "curse adjustment" of the control double-counts shrinkage that the blend already provides. What remains un-adjusted is (i) the multiple-comparison inflation from searching many transfer *plans* (previous study: 0.91/0.88/0.78 realisation for N = 5/20/100; not re-estimated here), (ii) horizon optimism, (iii) premium (≥ 10 m) and defender over-forecasting at 5 weeks. Per squad per week the control's selection-conditional bias is < 3 pts and its sign is not distinguishable from zero over 5 weeks.

## 5. Does the fitting loss match the decision loss? (code audit, `models/learned.py`, `backtest/engine.py`, `models/xp.py`, docs)

* Ridge: `Ridge(alpha=10)` on 10 features (`RIDGE_FEATURES`), target = single-GW realised points, unweighted L2, all rows pooled over leads 0-4 (no `lead` feature; only `nfix` varies across t), including blank-GW rows (actual = 0), 100% of the pool equally weighted; alpha fixed, not cross-validated. Hybrid: LightGBM L2 on residual (actual − structural), 300 trees, fixed hyper-parameters. Structural: hand-set `ModelParams` (half-lives 8/20 matches, p_start cap 0.95…), the market weight 0.75 chosen by team-level MSE (comment in `xp.py`). Blend weight 0.5: chosen by RMSE / Spearman / top-20 realised on pooled 2023-25 (docs `ROOT_CAUSE_REGISTER` MOD-03; by position GK/DEF/MID 0.50, FWD 0.60). Production ridge is refitted on all 3 seasons (`train_ridge(df)`), which is correct for the future but means the deployed weights have never been validated out-of-sample as deployed.
* Decision-relevant loss would be: (1) a 5-week *sum* (transfers are 5-GW decisions), (2) ranking among affordable alternatives (same position, ≈ price), (3) weight on the upper tail (captain is doubled; XI picks come from the top ~25%), (4) squad-level correlated error. None enters any training or selection criterion. Metrics used for model choice (`backtest.metrics`): MAE, RMSE, bias, Spearman on the whole pool, mean actual of top-20 — Spearman over the whole pool is dominated by the non-candidates (pool Spearman 0.443 vs realistic 0.323).
* Empirical consequences (this audit): (a) RMSE-ordering vs decision-ordering across 10 engines/baselines, lead 0: ρ = +0.94 [0.68, 0.99] (XI+C), +0.95 [0.62, 0.98] (pair accuracy), +0.95 [0.48, 0.98] (top-3), but captain only +0.24 [−0.52, +0.55]; 5-week RMSE vs transfer gain +0.87 [0.55, 0.99]. Excluding the two naive baselines (6 engines), per-lead agreement with pair accuracy is +0.60 … +0.83 and with top-3 points −0.14 … +1.00, wide CIs (`s4_rank_agreement_by_lead.csv`); per season (8 engines) ρ(RMSE, XI+C) = 0.95 / 0.55 / 0.90 (2023-24 / 2024-25 / 2025-26), ρ(5-wk RMSE, transfer gain) = 0.40 / 0.67 / 0.81. Agreement is mostly driven by large accuracy gaps (naive vs engines); among near-tied engines it is noisy. (b) Along the structural/ridge blend family the RMSE-minimising weight (w_struct 0.5) coincides with the best XI (0.6), transfer (0.5), pair accuracy (0.4), top-3 (0.5), captain 0.3 (noisy) — the curves are flat (XI+C 45.48 … 45.83 across w ∈ [0, 1]); no evidence the 0.5 weight is mis-set (descriptive, in-sample curve; not a tuning step). (c) Pre-specified decision-population retraining (`s4_summary.txt`, walk-forward, replica check max |Δ| = 0): ridge RMSE (realistic, lead 0) 3.0513 → 3.0494 (realpop) / 3.0486 (owned ≥ 2%); ensemble RMSE −0.0022 [−0.0032, −0.0013], pair accuracy +0.0014 [+0.0005, +0.0023] (realpop) / +0.0030 [+0.0012, +0.0049] (owned ≥ 2%); top-3/top-5 points no change (CIs straddle 0); lead 2 and 4 effects ≈ 0. → mismatch confirmed, practical value ≤ 0.003 pair accuracy — not worth shipping on this evidence.

## 6. Weakness register (required fields)

**W1. Weak, unquantified captaincy / top-end skill (`captain`, top-1/3).** Formulation: E[a_i* ] − E[a_j*] between control and baseline captain pick, i* = argmax f. Evidence: top-1 pts control 6.89 vs ppg 7.28 (+0.39 [−0.19, +0.96] for ppg); captain among control top-5: ppg +0.50 [−0.25, +1.25]; top-1 precision 7.8%; n = 80–103 GWs. Severity: medium (captain doubles points; a 0.5 pt/GW difference is ≈ 19 pts/season). Effect: unknown sign, |effect| ≤ ~1 pt/GW. Status: UNSUPPORTED either way (underpowered). Historical validation: 3 seasons, no model separable. Correction: pre-register a captain-specific loss (e.g. P(top-3 of the week), or expected doubled points with a heavy-tail model) and evaluate on ≥ 6 seasons or prospectively over ≥ 60 GWs (minimum detectable paired difference ≈ 1 pt at ≈ 100 GWs). Overfitting risk: high (small n, many candidate rules). Cost: low. Promotion: ≥ +0.5 pt/GW with lower CI > 0 prospectively over 60 GWs.

**W2. Winner's curse (selection effect on the forecast).** Formulation: E[a − f | i ∈ S_f] with S_f the optimiser's selected set. Evidence §4. Status: CONFIRMED for components/naive forecasts; REFUTED for the control at 1-5-week horizon (proxy selector). Severity: low for the control (≤ 0.3 pts/GW, CI includes 0), high for any single-signal model. Correction: none for the control; keep ensembling (do not ship single-engine selection); measure with the *actual* engine selections prospectively (ledger has frozen runs). Overfitting risk: low for 'do nothing'. Cost: nil. Promotion for any curse adjustment: must improve realised net points out-of-sample with CI > 0 (the earlier test: −1.13/decision).

**W3. Horizon optimism and slice miscalibration (premiums, defenders, long leads).** Formulation: b(l) = E[f_{l} − a]. Evidence §3.1/§4: +0.18 per player-GW at lead 4; 5-week +0.5 per player, +2.61 [1.06, 4.18] for ≥ 10 m (n = 263), DEF +0.87 [0.64, 1.09]. Severity: low-medium for multi-week plans/chips that lean on premiums at weeks 3-5 (it inflates the value of long-horizon premium holds by up to ~0.5 pt/GW for a premium). Status: CONFIRMED in backtest, confounded by the absence of injury news (availability = 1) → HYPOTHETICAL for production. Historical validation: 3 seasons, 91 decision GWs. Correction: horizon-and-price-band discount estimated leave-one-season-out, evaluated on realised net points; the earlier 'curse-adjusted' policy failed, so promotion needs paired CI > 0. Overfitting risk: medium. Cost: low. Promotion: ≥ +0.3 pts/decision with lower CI > 0 on the nested design and on ≥ 10 prospective GWs.

**W4. Forecast compression at lead 0 among expected starters.** Formulation: a = α + βf, β = 1.19 [1.13, 1.26] (DEF 1.30, FWD 0.96). Evidence §3.1. Severity: low: a monotone map leaves within-horizon ranking unchanged; matters only for hit-vs-gain trade-offs at lead 0 (e.g. transfer realisation ratio for the control is 0.97 [0.74, 1.20], i.e. no detectable miscalibration of gains). Status: CONFIRMED, decision effect HYPOTHETICAL/negligible. Correction: none now.

**W5. Loss/decision mismatch in training and model selection.** Evidence §5. Severity: low (empirical). Effect ≤ 0.003 pair accuracy, ≤ 0.0022 RMSE in the one pre-specified test. Status: CONFIRMED mismatch, effect NOT demonstrated. Correction candidates (all HYPOTHETICAL): pairwise/LambdaRank loss grouped by position×price band, 5-week sum targets, quantile/tail-weighted loss. Overfitting risk: high if tuned on the same 3 seasons; requires nested walk-forward and ≥ 1 prospective season. Cost: moderate (retraining only). Promotion: pair accuracy +0.01 and XI+C +0.3 pts/GW with CI > 0 in nested walk-forward and no loss on top-3.

**W6. Weak evidence base for choosing among ensemble variants.** Differences (XI+C ±0.2, transfer ±0.25) are comparable to Monte-Carlo noise in the squad draw and to the CI half-width (±0.15) and do not survive Bonferroni. Status: HYPOTHETICAL value for market blend and fixture-aware ridge; CONFIRMED accuracy gain (RMSE −0.003 to −0.006). Correction: no change before a prospective test; use the 10 models only as a family (report the best-of-family penalty). Overfitting risk: high.

**W7. External validity of the backtest for decisions.** No injury news (availability = 1), proxy ownership, no club cap, random (not optimiser-built) squads, no autosubs, ridge not blank-zeroed in the frame. Status: CONFIRMED limitations; the absolute point sizes above must not be read as production effects, only as relative orderings.

## 7. Unavailable evidence and unsupported conclusions

Unavailable: (1) the optimiser's true selection probabilities per player-GW (no historical solver replays in the 3-season frame; only 2026-27 ledger runs GW10-18 exist, too few for conditional calibration); (2) historical injury / news and true availability inputs; (3) true ownership (the `selected` column is a rescaled proxy with max 75, so the '≥ 2% owned' filter is approximate); (4) club identifiers for the 3-per-club cap; (5) historical chip, bank and free-transfer states; (6) forecasts for 2023-24 GW3-7 (ridge needs 5,000 training rows); (7) the production engine's autosub-aware / vice-captain heuristic scoring; (8) 2022-23 and earlier seasons were not used (no archived forecasts).
Unsupported: any claim that the control beats simple baselines at captaincy; any claim that market odds or fixture-aware ridge add decision value; any statement that the curse is zero for search across many *plans* (not re-estimated here); the absolute size (in points) of the decision effects in production; the cause of horizon optimism (injuries vs structural bias).

## 8. Answers to the required questions within section 2's scope

* Do models optimise what matters? No decision-relevant loss is used anywhere; but RMSE-ordering predicts XI/transfer/pairwise ordering well among engines, and decision-population retraining adds ≤ 0.003 pair accuracy.
* Does lower RMSE improve selection among affordable alternatives? Yes, weakly: 0.01 RMSE ≈ +0.21 XI pts/GW and +0.05 per best transfer; the achievable headroom among current variants is ≲ 0.3 pts/GW.
* Forecast error conditional on selection: negative bias (under-forecast) at lead 0 for the control, ≈ 0 at 5 weeks; positive for single components; selection adds no detectable bias beyond population miscalibration.
* Largest weakness in this section: inability to show any decision advantage at the very top (captain/top-1/3) and the weak evidential basis for ensemble variants; not a curse.
* Remove: nothing on this evidence. Improve first: prospective logging of the engine's own selected-player errors (selection-conditional calibration with the true optimiser), horizon/price-band calibration check, and a captain-specific power-sized test.

## 9. Remaining work after the GW18 deadline (concrete)

1. Replay the real optimiser: run the HiGHS squad solver (multi-week, 5 GW horizon, 2 workers) on the 3-season forecast frame for decision GWs 8–34 (≈ 81 solves × a few minutes) to get true selected sets → recompute §4 on those (needs club ids from `data/raw/vaastav/*/players_raw.csv`). ~2–3 h of compute.
2. Score the ledger's frozen runs (`~/elite-fpl-ledger/engine/GW1x`) against realised 2026-27 points for the engine-selected players (prospective n ≈ 8 GWs × 15 players); extend each week.
3. Nested walk-forward test of a pairwise-ranking ridge/LightGBM with a 5-week target (groups = GW×position×price band) against the control, pre-registered, same blocks, tail-weighting variant; promotion rules in W5.
4. Captain power study on ≥ 6 seasons (needs 2019-20…2022-23 archived forecasts rebuilt through `backtest.engine`, ~1–2 h).
5. Horizon-optimism decomposition: rebuild the backtest with archived injury flags where `players_raw`/news history exists; otherwise log prospectively.

## 10. Files
`REPORT.md`; scripts `b1_common.py`, `b1_s1_accuracy_vs_decision.py`, `b1_s2_winners_curse.py`, `b1_s3_decision_regret.py`, `b1_s4_horizon_kendall_trainloss.py`, `b1_s5_block_robustness.py`; results `s1_summary.txt`, `s1_error_calibration.csv`, `s1_rank_pair_topk.csv`, `s2_summary.txt`, `s2_calibration_groups.csv`, `s2_selection_bias.csv`, `s3_summary.txt`, `s3_decision_regret.csv`, `s3_rank_agreement.csv`, `s4_summary.txt`, `s4_rank_agreement_by_lead.csv`, `s4_kendall.csv`, `s5_block_robustness.txt`. Run order s1 → s2 → s3 → s4 → s5 (s3/s4/s5 read `s1_acc.pkl` from the scratchpad).
