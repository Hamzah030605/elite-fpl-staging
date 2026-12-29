# B2 - Expected minutes, joint distributions and the player-point distribution (sections 5 and 6)

Independent model-risk audit, workstream B2, 29 Dec 2026 (preliminary, timeboxed). Read-only on production, ledger, evidence, `src`, `tests`, `data`; everything here is new files in this folder. Scratch arrays in the session scratchpad `audit2/B2/`. No model was tuned; nothing was chosen on GW17.

## 0. Data, method, limits (read first)

* **Data**: `forecasts_all.parquet` at `lead == 0` (forecast made before the deadline of the gameweek it predicts), joined to `data/raw/vaastav/<season>/merged_gw.csv` (minutes, starts, goals, clean sheets, points, fixture id, team). 3 seasons, 108 gameweek blocks. **Single-fixture, matched rows only: n = 38,810** (761 forecast rows have no outcome row; 825 double-fixture rows excluded: double gameweeks are NOT analysed). `forecasts_all` holds ~360 players per gameweek (97% of realised starting slots).
* **Forecasts**: `structural` (components `c_*`) and `control = ensemble` (0.5 structural + 0.5 ridge; ridge exists on 86% of 2023-24 rows, 100% after). Model-implied minutes states are derived from the stored components: P(appear) = `c_pts_app - c_p60` (appearance points are 2 x p60 + 1 x (p_app - p60)); P(start) = `c_p_start_fx`; P(60+) = `c_p60`.
* **Uncertainty**: every interval is a 95% gameweek-block bootstrap (resampling the 108 gameweeks, not rows). Multiple comparisons: tables report many cells; only differences whose interval excludes zero by a wide margin are called CONFIRMED.
* **Backtest availability caveat (HYPOTHETICAL effect)**: in the walk-forward backtest `avail = 1.0` (`models/xp.py`: "availability is reflected through the minutes history only"), so FPL status/news flags that the live engine uses are absent. The live GW17 post-mortem measured the same optimism on the live pool (0.946 predicted vs 0.841 actual, n=498), so flags do not explain it, but the backtest cannot say how much unflagged absence the live news removes.
* **Simulators audited**: (a) the GW18 Bench-Boost draw (`scripts/v10/gw18_bb_study.py::draw`): P(play) from the AutoSub archive map of `c_xmins`; points|play ~ N(mu/P, sd_c) floored at -2; independent players; sd from `xp_var`. I replicated it exactly (my reconstruction of the engine sd from `c_*` components matches the live GW17 `engines.parquet` sd: 0.88/0.87, 1.46/1.44, 1.84/1.85, 2.14/2.17, 2.57/2.58, 3.30/3.20 by forecast bin). (b) `evalx.AutoSub` (independent appearance; points|play = forecast / P, no point variance). (c) `engine/sufficiency.py` + `evalx.squad_diff_sd` (independent partial `xp_var` x 1.07). (d) saved outputs of the production MC `models/simulate.py` and the event simulator `models/simulate_events.py` (from `data/processed/v2/expE_oldmc.parquet`, `s34_events.parquet`: candidate pools only; I did not re-run them on the full population).

Scripts (run in order, `nice -n 15`): `build_base.py`, `s5_states.py`, `s5b_cal_captain_bb.py`, `s5c_recal_points.py`, `s56c_states5_simfix.py`, `s6_dist.py`, `s6b_joint.py`. Logs: `s5_log_{a,b,c}.txt`, `s56c_log.txt`, `s6_log_{a,b}.txt`; tables: the `s5_*.csv`, `s6_*.csv`.

## 1. Headline answers

1. The point model **does** integrate a minutes *distribution* (appearance points via p60 / p_1_59, clean-sheet points via p60, goals/assists/bonus linear in expected minutes). The "expected minutes treated as equivalent" hypothesis is **not supported for the structural model**. The *distribution it integrates* is wrong: start probability is over-extreme at both ends (logit slope **0.478**, intercept +0.13; 0.471/0.486/0.477 by season).
2. The over-optimism is **offset inside the points forecast** by an equal and opposite scoring-intensity error: for regulars (p_start >= 0.9, n=12,753) the minutes-state error contributes **+0.311 pts per player-week**, the conditional-on-state scoring error **-0.180**, net structural **+0.131 [+0.067,+0.197]**, deployed control **+0.001 [-0.063,+0.063]**. Correcting minutes alone, walk-forward out of sample (2024-25, 2025-26), **worsens** the control forecast for regulars (bias +0.21 under-forecast) and the best-eleven-by-forecast actual points by **-0.63 [-1.45,+0.05] per gameweek**. Do not promote a minutes fix on its own (consistent with M1's null result, and now explained).
3. The marginal point distribution used by the Bench-Boost simulation is **materially wrong in shape and spread**: pooled sd 2.26 vs 2.89 empirical, skew 0.92 vs 2.16, P(haul >= 10) **0.5% vs 3.3%**, P(<0) 3.6% vs 0.8%; CRPS **+0.069 [+0.066,+0.074] worse than a naive empirical-cell baseline**. Expected values are fine (mean 2.10 vs 2.18), so ranking-by-expectation decisions are not directly harmed; spread-based outputs (P10, expected regret, P(best), z-intervals) are.
4. Squad-total sd under independence is **understated by 30% [1.27,1.34]** (empirical sd of actual - forecast for a 15-man squad week 13.46 [13.12,13.82] vs 10.33 from the engine variances and from the BB simulator). With correct empirical marginal variances, independence reproduces the empirical sd (ratio 1.01 [0.98,1.04]): in random squads the shortfall is **marginal variance, not dependence**.
5. `P(pick better)` is **calibrated** for random one-gameweek one-for-one swaps (stated 0.595, realised 0.595, n=15,987; Brier vs constant 0.5 = -0.0132 [-0.0155,-0.0112]) even though the standardised difference has sd 1.27 (z-intervals too narrow). It was **not** tested on optimiser-selected pairs (S3.7 earlier found the stated advantage 1.63 vs 0.51 realised for chosen pairs).

## 2. Section 5 - expected minutes and joint distributions

### 5.1 Minutes-state distribution, model-implied vs realised (CONFIRMED miscalibration)
`s5_state_distribution.csv`, `s5_five_states.csv`. Model / actual:

| group (n) | none | sub appearance | start < 60 | start 60+ | P(60+ given start) |
|---|---|---|---|---|---|
| ALL (38,810) | .231/.245 | .175/.183 | .055/.039 | .539/.533 | .908/.932 |
| regular p>=.9 (12,753) | **.039/.127** | .016/.043 | .064/.035 | **.881/.795** | .932/.958 |
| likely .7-.9 (6,708) | .111/.172 | .083/.117 | .080/.047 | .727/.664 | .901/.935 |
| rotation .3-.7 (8,829) | .262/.233 | .231/.231 | .067/.051 | .440/.486 | .869/.906 |
| fringe <.3 (10,520) | .516/.444 | .380/.355 | .017/.029 | .087/.173 | .840/.856 |

Start probability by bin (model -> actual): <0.1: 0.021 -> 0.137; 0.1-0.3: 0.205 -> 0.282; 0.3-0.5: 0.398 -> 0.459; 0.7-0.9: 0.807 -> 0.711; >=0.9: **0.945 -> 0.829** (all three seasons). Gameweek-block 95% intervals: regulars d_P(60+) +0.085 [+0.076,+0.094], d_P(none) -0.089 [-0.095,-0.081], d_xmins +8.4 [+7.7,+9.0]; p_start<0.5 d_P(60+) -0.087 [-0.095,-0.079]. The error is a regression-to-the-mean (over-dispersion) pattern, not just "regulars are over-estimated": **fringe players start 2-4 times more often than the model says**. Conditional on starting, 60+ minutes is *under*-estimated (0.908 vs 0.932; GK 0.946 vs 0.990), which partly offsets. Team level: sum of model start probabilities 11.09 vs 10.69 realised starters in the universe = **+0.40 [+0.34,+0.45] per team-week** (3.7%).

### 5.2 Propagation through the points model (code audit + data)
* `models/xp.py`: `pts_app = 2*p60 + 1*(p_app - p60)`, `pts_cs = cs_pts * p60 * p_cs`, goals/assists/bonus/cards x `xmins/90`, goals-conceded and saves use the floor-expectation at the conditional mean minutes (small Jensen error), DC uses p_start/sub mixture. The non-linearity at 60 minutes **is** modelled. Error comes from the probabilities, not the functional form.
* Naive "2 pts x E[min]/90" appearance proxy is worse (RMSE 0.771 vs 0.745) overall, but better for regulars (0.687 vs 0.701) because the model's regular-state mass is wrong; for p_start<0.5 the state model is better (0.758 vs 0.832).
* **Clean sheets**: realised P(CS point) DEF 0.140 vs model p60*p_cs 0.160; the minutes (p60) share of that gap is only +0.007 of the +0.079 pts per DEF-week gap; the rest is the team clean-sheet probability (p_cs 0.275 vs realised team clean-sheet rate 0.225 on those rows), consistent with ROOT_CAUSE_REGISTER MOD-02's mean shift. GK: 0.203 vs 0.182.

### 5.3 Bias decomposition (CONFIRMED; sign convention here: forecast - actual)
`s5_bias_decomposition_groupmeans.csv`. State part = sum_s (pi_model - pi_actual) x mu_s with mu_s the realised mean points in state s within the same group x position (player quality held fixed); remainder = scoring intensity given state:

| group | structural | control | state part | intensity part |
|---|---|---|---|---|
| ALL | -0.063 [-0.092,-0.044] | -0.085 [-0.109,-0.069] | +0.017 | -0.081 [-0.112,-0.058] |
| regular >=.9 | **+0.131 [+0.067,+0.197]** | +0.001 [-0.063,+0.063] | **+0.311 [+0.272,+0.342]** | **-0.180 [-0.241,-0.116]** |
| .7-.9 | +0.149 | +0.025 | +0.212 | -0.063 |
| .5-.7 | -0.103 | -0.138 | -0.062 | -0.041 |
| .3-.5 | -0.303 | -0.248 | -0.236 | -0.067 |
| <.3 | -0.323 [-0.371,-0.280] | -0.172 [-0.220,-0.131] | -0.297 | -0.026 |

By position (regulars; first-pass decomposition with position-average state means): DEF structural +0.205, MID +0.020, FWD +0.154, GK +0.208; MID regulars have state part +0.354 but intensity -0.334. Control forecast by decile of its own xP (actual - forecast): +0.08, +0.14, +0.17, +0.06, -0.07, -0.08, +0.01, +0.11, +0.25, +0.17: the control under-forecasts the lowest three and highest two deciles and over-forecasts the middle (n=3,881 each), mean -0.085.

Counterfactual (out of sample, `s5c_recal_points.py`; fitted on earlier seasons only; M1 itself is trained on all three seasons so it cannot be scored out of sample on this backtest): correcting start/60+/appearance probabilities by the logistic recalibration changes structural xP by -0.079 on average and gives: MSE(control') - MSE(control) **+0.0074 [-0.0037,+0.0196]** (no gain); actual points of the top-11 by forecast **-0.63 [-1.45,+0.05] per GW**; top-15 +0.64 [-0.06,+1.30]; captain -0.06 [-0.17,0.00]. Bias (actual - forecast) for regulars goes from +0.022 to +0.208. **Net practical effect of the start-probability optimism on control points: not demonstrable (UNSUPPORTED as a point-losing weakness); on the structural engine alone: CONFIRMED bias +0.13 (regulars) / -0.32 (fringe)**, which feeds the `struct` and D4-family engines.

### 5.4 Teammate start dependence (CONFIRMED, moderate)
`s5_teammate_start_pairs.csv`; residual r = started - p_start; pairs within club x gameweek. E[r_a r_b] with block-bootstrap 95%:
* same club, same position, both p in (.15,.85) (competing): **-0.034 [-0.036,-0.032]**, corr -0.143, n=26,675 pairs;
* incumbent (>=.9) + backup (<.5), same club and position: -0.041 [-0.045,-0.037], corr -0.229, n=29,828;
* two regulars of one club: +0.017 [+0.013,+0.021], corr 0.006 (a shared rest shock exists but is tiny);
* same club, different position, both regulars: +0.017, corr 0.029; any: -0.002.
Team-week counts of same-position starters have variance **below** the independent model for GK/DEF/MID (ratio 0.47/0.61/0.66; actual 0.05/0.47/0.73 vs 0.11/0.76/1.11) and above for FWD (1.18). Two goalkeepers of one club: model start probabilities sum to 1.23 vs exactly one starting (0.98). Consequence: independence **overstates** the chance that several same-position players of one club all miss out, and it mis-values competing pairs; effect on a typical 15-man squad is small (see 5.6).

### 5.5 Captaincy and vice-captaincy
* Armband holder = top-1 control forecast (108 gameweeks): absent **7.4% (8 events)** vs structural 1-p_app 4.6% vs AutoSub's 1-P 11.3%; actual start rate 0.889 vs model 0.935. Top-10 by forecast: absent 8.3% (90/1080) vs AutoSub 12.6% vs model 4.7%. AutoSub's P(play) is unconditionally calibrated (mean -0.001 [-0.006,+0.003]) but **pessimistic for forecast-selected players** because it uses `c_xmins` only.
* Joint absence of two top-10 players: observed 0.0072 [0.0038,0.0108] (35 events) vs independent product of the observed marginal 0.0069; same-club 0.0076 (3 events) - **independence between captain and vice is not falsified once the marginal is right**. (An earlier ratio of 0.45 vs AutoSub-marginal independence is a marginal artefact.)
* "Vice takes over" gain: +0.68 pts/week in-sample over 108 weeks from 8 events (vice absent given captain absent 2/8): **UNSUPPORTED as a precise number** (no usable interval).

### 5.6 Autosubs and Bench Boost joint appearance (indicative: random plausible squads, 6,480 squad-weeks, 60 per GW)
Generator = `bench_boost_policy_history.py` rules (legal 2/5/5/3, budget <= 100, top-60% by forecast, c_xmins >= 30); GK2 drawn from the same pool, so P(all 15) is **not** realistic for a real squad with a non-playing GK2 and is reported only for the dependence structure.
* Players with zero minutes: actual XI 1.067 vs AutoSub-independent 1.525; bench 0.529 vs 0.591; all 15: 1.596 vs 2.116. **AutoSub over-states XI absence by ~0.46 players per week for forecast-chosen XIs** (selection on information the P(play) map ignores). P(all 11 XI appear) 0.331 actual vs 0.194 independent (0.202 after pool re-calibration).
* Dispersion: Var(#absent of 15) actual 1.49 vs independent 1.79 (ratio 0.83; 0.87 after re-calibration). Correlation of XI absence count with bench absence count: **+0.030 [-0.003,+0.060]** (negligible): no evidence that bench and XI absences are positively correlated beyond the independence model.
* Direction of effect on the Bench-Boost net value (HYPOTHETICAL magnitude): over-stated XI absence inflates the autosub baseline and so *understates* net BB value; size not estimated (needs the full AutoSub run on recalibrated P; see section 6).

## 3. Section 6 - does the simulation reproduce actual FPL points?

### 6.1 Pooled marginal, simulator vs empirical (CONFIRMED; `s6_marginals_by_group.csv`)
| | empirical | BB-study draw |
|---|---|---|
| mean | 2.178 | 2.099 |
| sd | **2.886** | **2.264** |
| skewness | **2.16** | **0.92** |
| P(0) | 0.286 | 0.306 |
| P(<0) | **0.008** | **0.036** |
| P(>=10) | **0.033** | **0.005** |
| P(>=13) | 0.013 | 0.001 |

By position the sd shortfall is 0.57-0.73; by price band 0.50 (<=4.5m) to 1.01 (>9m); by forecast decile 0.47-0.93; by role 0.63-0.75. P(>=10) by decile: 0.004..0.105 empirical vs 0.000..0.040 simulated (top decile: 0.105 vs 0.040). The negative-points mass is overstated 4.5x (normal floor -2), double-digit hauls understated 6x. Zero-point frequency is about right overall but mis-sized by group (DEF -0.047, FWD +0.084, MID +0.055, price >=7: +0.066).

### 6.2 Proper scores vs an empirical-cell baseline (34,001 out-of-sample rows: cell = position x decile of control xP, built only from strictly earlier gameweeks, >=12 earlier GWs)
* CRPS: simulator **1.2927** vs baseline **1.2233**; paired difference **+0.0694 [+0.0658,+0.0736]** (positive = simulator worse); GK +0.074, DEF +0.072, MID +0.059, FWD +0.105. The simulator carries no distributional skill beyond what a plain empirical distribution of points given the forecast decile gives.
* Central-interval coverage (nominal 50/80/90): simulator 57.0/80.8/87.3; baseline 49.8/80.0/90.4. PIT deciles of the simulator are strongly non-uniform (0.060 0.100 0.149 0.167 0.140 0.095 0.061 0.049 0.045 **0.133**): too much mass in the middle, too little in both tails, upper tail heavily under-covered.
* Binary events (paired Brier / log loss, simulator minus baseline; positive = simulator worse): haul >= 10 +0.0010 [+0.0007,+0.0012] / +0.047 [+0.043,+0.052]; zero +0.0042 [+0.0035,+0.0052] / +0.011; negative +0.0015 / +0.019; blank <= 2 +0.0255 [+0.0230,+0.0276] / +0.057. Reliability of simulated P(haul): 28,490 rows with simulated probability ~0.0003 realised 0.022; 2,234 rows at 0.008 realised 0.061; top group 0.046 realised 0.103.
* Saved earlier simulators (candidate pools, k>=8, n=5,144, pool mean points 4.20, sd 4.05): production MC coverage 43.3/71.4/82.5, pooled sd 3.54, P(haul) 0.076 vs 0.106 actual; event simulator with the Experiment-D minutes model and rate sd 0.35: 46.5/75.8/86.9, sd 3.78, P(haul) 0.086. Brier haul 0.0909-0.0921 vs 0.0950 for the pool base rate; blank 0.236-0.239 vs 0.2498. So the **older simulators are closer but still under-dispersed (pooled sd 3.54-3.78 vs 4.05 actual: 7-13% short) and under-state hauls by 19-28%**.

### 6.3 The engine's own sd (xp_var) is a partial variance (CONFIRMED)
Reconstructed `xp_var` (validated against live engines, see section 0) vs empirical sd of actual points by forecast bin: 0.24 vs 1.47 (<0.25), 0.88 vs 1.67 (0.5-1), 1.84 vs 2.48 (1.5-2), 2.14 vs 2.82 (2-3), 2.57 vs 3.45 (3-4), 3.30 vs 4.53 (>4). It omits goals-conceded, saves, cards, bonus-rank noise, overdispersion of goals (Poisson variance), and the appearance mixture. `sufficiency.plan_difference`, `squad_diff_sd` and the paired BB simulation all build on it.

### 6.4 Joint outcomes (CONFIRMED where the interval excludes 0; `s6_joint_correlations.csv`)
Standardised residual products (~correlations; residual = points - control, scaled by position x decile sd), 95% block-bootstrap:
* same club, both GK/DEF (shared clean sheet / goals conceded): **+0.218 [+0.198,+0.240]** (54,120 pairs);
* same club, defender x attacker: +0.041 [+0.032,+0.051]; same club, both MID/FWD: +0.015 [+0.010,+0.021];
* opponents, attacker vs defender: **-0.111 [-0.119,-0.102]**; defender vs defender -0.069 [-0.089,-0.049]; attacker vs attacker -0.027 [-0.033,-0.020].
The independent draw assumes 0 for all of these; production `simulate_players` shares the opposing-goals draw within a club (captures the GK/DEF part, not the opposing structure); `simulate_events` shares team goals (S3.4 measured simulated +0.14 teammates, -0.13 opponents vs realised 0.11-0.19). Bonus competition, rotation and congestion are **not isolated** here (UNSUPPORTED: no covariates joined; the generic same-club regular pair correlation is only +0.017).

### 6.5 Squad totals and the independence assumption (CONFIRMED; `s6_squad_totals.csv`)
6,480 random squad-weeks, XI and captain by control forecast, no autosubs/vice (same rule in reality and simulation):
* empirical sd of actual - forecast **13.46 [13.12,13.82]** (12.76 [12.43,13.08] after removing each gameweek's mean error, so the week-common component is small);
* engine independent sd **10.33 [10.24,10.42]**; BB-study simulator **10.31 [10.20,10.41]**; sum of correct empirical marginal variances **13.31 [13.27,13.36]**;
* ratio empirical/engine **1.30 [1.27,1.34]**; empirical/correct-marginal-independent **1.01 [0.98,1.04]**; sd of z = (A-F)/engine sd = **1.31**, P(|z|>1.96) = **13.1%** (nominal 5%); simulated 50/80/90% bands cover the realised totals 39.8/67.8/79.5%; mean error +1.93 [+1.13,+2.70] per squad-week (random squads from a forecast-selected pool, under-forecast).
* The owner's GW18 recommended XI: engine independent sd 12.22 -> 12.40 with the measured within-club correlations (3 Leeds, 2 Brighton players: a +1.5% effect); x1.30 on marginals gives about 16. For a block of three same-club defensive players the within-block sd is +20% (arithmetic: sqrt(1+2x0.218)). Dependence matters only for squads that stack a club's GK/defence.
Implication (HYPOTHETICAL until re-run): paired Bench-Boost expected regret, P10 downsides and P(best) scale roughly with the spread of differences, so they are probably understated by ~30% and carry the wrong tail shape; the paired mean differences and the choice of strategy by expected value are not affected by spread.

### 6.6 P(pick better) / statistical resolution (calibration CONFIRMED for random swaps; selection untested)
15,987 random same-position one-for-one swaps per gameweek (pick = higher control, stated P = Phi(gap / (1.07 sd))): stated mean 0.595, realised win rate 0.595; bins stated->realised 0.525->0.530, 0.574->0.565, 0.624->0.637, 0.673->0.675, 0.736->0.715, 0.825->0.746 (n=136); realised difference on forecast gap slope **1.03**; standardised (act - gap)/(1.07 sd): sd **1.27** (1.0 = calibrated; 1.009 with empirical marginal sd). So the probabilities are usable but the sd-based intervals and the 'indistinguishable' cut are too tight by ~27%; winner's-curse effects on optimiser-picked transfers (curse study: forecast gain realisation ~0.9, search amplification 0.91/0.88/0.78 for N=5/20/100) are not part of this test.

### 6.7 Untuned repair illustration (not a validated fix)
Same draw with sd x 1.30 (the factor measured on the same data) and a shifted-gamma shape: CRPS gap to baseline +0.0347 [+0.0323,+0.0374] (from +0.069), P(>=10) 0.020, skew 1.73, coverage 61.9/84.1/91.2. Sd correction alone (normal): +0.067: **shape matters more than scale**. Even repaired it does not beat the empirical-cell baseline.

## 4. Weakness register (ranked by expected practical impact on the owner's points)

| # | Weakness / formulation | Evidence | Severity; est. effect | Status | Historical validation | Correction | Overfit risk | Cost | Prospective promotion criterion |
|---|---|---|---|---|---|---|---|---|---|
| 1 | **Compensating minutes and intensity errors**: E[pts]=sum_s pi_s mu_s with pi mis-calibrated (slope 0.48) and mu_s under-forecast conditionally; control bias ~0 only through the ridge half | 5.1-5.3 | Medium risk of harm if "fixed" in isolation: -0.63 [-1.45,+0.05] pts/GW top-11; 0 net today | CONFIRMED (structure); point loss UNSUPPORTED | 3 seasons, walk-forward | Joint refit of intensity given calibrated states (never state-only); keep M1 shadow | Medium | Hours (offline) | Prospective MSE and top-11/captain points not worse across >=12 GWs, bias for regulars and fringe within +/-0.1 |
| 2 | **Uncertainty understated ~30%** (xp_var partial; shape normal): z sd 1.31-1.27, squad sd ratio 1.30 | 6.3, 6.5, 6.6 | Medium for risk statements (P10, regret, close-call thresholds, 'confidence'); ~0 on expected-value choice | CONFIRMED (spread); regret/BB-MC effect HYPOTHETICAL | 3 seasons, 108 GWs | Replace xp_var sd by empirical-cell residual sd (position x xP decile) and skewed shape; re-derive sufficiency cuts | Low | Minutes | Coverage 50/80/90 within +/-3 pts and CRPS <= empirical-cell baseline prospectively |
| 3 | **AutoSub P(play) = f(c_xmins) ignores other forecast information**: over-states absence of forecast-selected XI (1.53 vs 1.07 per XI; captain 11.3% vs 7.4%) | 5.5, 5.6 | Small-medium: autosub gains and net BB value mis-stated; magnitude not measured | CONFIRMED (miscalibration); BB-value effect HYPOTHETICAL | 3 seasons (4.0 events/yr for captains: thin) | Recalibrate P(play) on (c_xmins, forecast, position) with nested folds | Medium | Minutes | Reliability within +/-2 pts on top-forecast quintile; re-run BB net values with recalibrated P |
| 4 | **Simulated hauls 6x too rare, negative mass 4.5x too large** (normal with floor -2) | 6.1, 6.2 | Matters for captaincy/TC/BB tail statements; none on means | CONFIRMED | 34,001 OOS rows | Empirical-residual or shifted-gamma/zero-inflated draw with event-consistent minutes | Low-medium | Low | PIT uniformity KS<0.02, haul Brier <= baseline |
| 5 | **Independence of teammates/opponents** (GK/DEF +0.22, opposing A-D -0.11) | 6.4, 6.5 | Small for typical squads (+1.5% sd for GW18 XI); up to +20% for a stacked defence | CONFIRMED (pairs); squad effect small | 3 seasons | Use event-consistent simulator for squads with same-club GK/DEF stacks | Low | Moderate | Squad-total coverage within +/-3 pts |
| 6 | **Same-club same-position competition ignored** in start probabilities | 5.4 | Small | CONFIRMED (corr -0.14 / -0.23) | 3 seasons | Normalise start probabilities within club-position to the expected number of slots | Medium | Low | Count-variance ratio 0.9-1.1 |
| 7 | **Armband/vice**: independence assumed; fine once marginals correct | 5.5 | Negligible | Dependence NOT supported; vice value UNSUPPORTED (8 events) | thin | none; collect prospective events | - | - | >=30 captain-absent events |
| 8 | **Team clean-sheet mean 0.05 too high for defenders** (not a minutes effect) | 5.2 | ~0.08 pts per DEF-week | CONFIRMED mean shift (consistent with MOD-02) | 3 seasons | Mean shift after re-measure | Low | Minutes | Mean error within +/-0.02 |

## 5. Answers to the questions this workstream bears on
* Largest weakness inside B2: item 1 (the two compensating errors) for *model risk*, item 2 for *decision-statement risk*; neither shows a measurable points loss in expected-value decisions.
* False confidence created: spread-based statements (P10, expected regret, P(best), z-intervals) are ~30% too narrow; BB-study paired probabilities rest on a simulator that lost to an empirical baseline on CRPS.
* Remove/ignore: do not quote simulated P(haul)/P(<0) from the normal draw; do not read M1 or any minutes fix as free points.
* Improve first: replace the point-variance model by an empirical-residual (cell) distribution and recalibrate AutoSub P(play) on forecast-selected players; then re-derive the BB regret quantities.

## 6. Unavailable evidence and unsupported conclusions
* News/availability flags are absent in the backtest (avail=1): the share of regular non-appearance (12.7%) removable by live flags is unknown (live GW17 shows the same optimism).
* Double-fixture rows, horizons > 0, plan-level (3-5 gameweek) sums were not analysed; multi-week variance independence is untested.
* The production and event simulators were not re-run on the whole population (only saved candidate-pool artefacts, and the BB-study draw replicated).
* Optimiser-selected transfers: P(pick better) and expected-advantage calibration after selection untested here (see curse study).
* Rotation/congestion/injury/bonus-competition mechanisms are not separately identified; fixture congestion was reported not to explain the optimism earlier.
* The owner-specific BB regret (GW18/19) was not recomputed with corrected P(play) and spread; claims about its size are HYPOTHETICAL.
* The x1.30 in 6.7 comes from the same data it is evaluated on: direction only.
* Random-squad statistics (5.6, 6.5) are stylised; real squads concentrate on certain clubs and high-ownership players.

## 7. After the deadline (concrete plan)
1. Re-run `simulate_players` and `simulate_events` over all 108 gameweeks via `project(as_of_event=k)` (2 workers, ~2-3 h) and score full-population CRPS/PIT, replacing the saved candidate-pool artefacts.
2. Fit the empirical-cell residual-bootstrap simulator with event-consistent minutes and club-position start normalisation on 2023-24 and 2024-25, score on 2025-26 (nested), compare CRPS, haul/zero Brier, squad-total coverage.
3. Re-run `gw18_bb_study.py` paired BB MC with recalibrated P(play) and the repaired draw to restate expected regret and P(best); compare with the existing numbers.
4. Extend to leads 1-4 and double gameweeks; test plan-level z for `sufficiency` on 3-5 gameweek plan differences; test calibration on optimiser-selected pairs.
