# D5 model specification (Stage 5, Experiment I)

Identity: **D5-layoff-v1**, definition hash `65a29029316f1621`, bundle `data/processed/models/challenger_D5-layoff-v1.pkl` (SHA-256 in `docs/v5/D5_FREEZE.json`), read-only, loadable only if its hash matches its manifest.
Frozen on 2026-12-04, before any GW14 outcome, and trained on exactly the data of D4 (205,908 rows, through GW12), so that the comparison isolates the new features. **D4-ens-v1 is untouched** (hash `b4e9dda62bbc0ab8`, bundle read-only, `docs/v5/D4_FREEZE.json`). Neither is retrained in place; a changed definition is a new version.

## 1. Motivation (measured, Stage 4 S4.6)
For players who had just returned after a layoff of at least three matches the control predicted a start probability of 0.50 against 0.68 realised (bias +0.18 [+0.12, +0.24]); D4 halves the minutes error. D4's history features contain only the *current* zero-minute run (`h_zero_run`), so a player who has played one match after a layoff looks like a long-time regular with a depressed season average: the layoff is invisible.

## 2. Mathematical specification
Minutes class of one fixture: Y in {0 (absent), 1 (1-59 minutes), 2 (60+)}. D4: `P(Y = c | x) = softmax_c(f_c(x))` with a gradient-boosted classifier (250 trees, 15 leaves, learning rate 0.05, 100 rows per leaf, row and column subsampling 0.8, L2 5.0) on x_D4 = 25 features (recent and season minutes, price, structural expected minutes and P(60+), shrunk start / 60+ / appearance rates `eb_*`, last minutes, current zero run, suspension tracking).
**D5 adds seven features** x_layoff, all computed from matches strictly before the origin gameweek, for the player's sequence of team matches (minutes m_i, starts s_i), prefix of length n:
* `r_block_len` b = length of the trailing run of appearances (matches since returning; 0 if the last match was a zero-minute one);
* `r_gap_before` g = length of the zero-minute run immediately before that block (the layoff just ended);
* `r_start_pre_gap` = mean of s over the four matches before the layoff (was he a starter before it?);
* `r_last_start` = s_n; `r_min_last2` = mean of the last two minutes; `r_sub_streak` = trailing consecutive substitute appearances; `r_recent5_start` = mean of s over the last five matches.
Then, as D4: expected minutes `E[min] = P1 * c1 + P2 * c2` (class means from earlier data); stack input vector (P0, P1, P2, E[min]) joins the fixture-aware features and the structural forecast in a per-position ridge (alpha 100); the forecast is `0.5 * structural + 0.5 * stacked`. The stack is trained on **out-of-sample** minutes probabilities from the walk-forward fit (as D4's was).
Hierarchical shrinkage: the player-level rates inside `eb_*` are empirical-Bayes (partial pooling to the position mean with six pseudo-matches), unchanged from D4; the layoff features are raw descriptors whose effect the boosted trees pool across players.
Not included (tested and rejected in the ablation): manager-rotation index (`r_team_rot3`), rest days (`r_rest`), competition for the place (`r_comp_ahead`). Not included by design: the assist-rate blend (tested separately in Stage 4, S4.2b; not combined without its own ablation).

## 3. Evaluation (walk-forward by blocks of five gameweeks; development = 2023-24 to 2025-26 GW19, holdout = 2025-26 GW20+ and 2026-27; the holdout minutes results were read for the whole ablation, so this is development evidence)
Overall minutes-class log-loss (rows with one fixture and a known outcome; D4 reproduced exactly: 0.8556 development, 0.8317 holdout, matching the stored D4 predictions):
| Variant | development (n = 144,273) | holdout (n = 44,772) |
|---|---|---|
| D4 features (baseline) | 0.8556 | 0.8317 |
| + layoff (**D5**) | 0.8530, change -0.0026 [-0.0034, -0.0018] | 0.8299, change -0.0018 [-0.0032, -0.0006] |
| + layoff + rotation + rest | 0.8521, -0.0035 [-0.0043, -0.0026] | 0.8299, -0.0018 [-0.0031, -0.0005] |
| + layoff + competition | 0.8526, -0.0030 [-0.0038, -0.0022] | 0.8300, -0.0017 [-0.0029, -0.0005] |
| + all | 0.8519, -0.0037 [-0.0044, -0.0029] | 0.8299, -0.0017 [-0.0030, -0.0005] |
**Returners at lead 0** (played last gameweek after at least three missed matches, started three of the four before; 498 rows, development 351, holdout 147): realised P(60+) 0.586, P(appear) 0.809, minutes 54.5.
| | predicted P(60+) | P(60+) bias | minutes bias | log-loss |
|---|---|---|---|---|
| D4 features | 0.498 | +0.089 | +5.8 | 0.8789 |
| **D5 (+ layoff)** | 0.513 | +0.073 | +4.7 | **0.8592** |
| + rotation + rest | 0.508 | +0.079 | +5.1 | 0.8598 |
| + competition | 0.512 | +0.075 | +4.7 | 0.8693 |
| + all | 0.510 | +0.077 | +4.9 | 0.8686 |
Returners at all leads (target gameweeks 0-4, n = 1,666 development / 616 holdout): D5 log-loss -0.0139 [-0.0236, -0.0037] on development and -0.0048 [-0.0148, +0.0061] on the holdout; the richer variants are not better. Regular starters: unchanged to slightly better (development -0.0026 [-0.0038, -0.0014]; holdout +0.0004 [-0.0016, +0.0026]).
**Downstream (development, 84 gameweeks):** ensemble RMSE control 2.705, D4 2.698, **D5 2.696**; captain points 7.131 (control), 7.512 (D4), 7.512 (D5); template-lineup points 61.99, 62.48, 62.48 (D4 and D5 identical; both within the minimum detectable effect). Top-5 calibration bias +0.541 / +0.220 / +0.317. A registered holdout read of the stacked ensemble was *not* taken: the holdout minutes results had already been read during variant selection.

## 4. Pre-registered decision
* Minimum practically meaningful improvement: returner start-probability bias reduced by at least half without worsening overall log-loss. **Not met**: the lead-0 returner P(60+) bias falls from +0.089 to +0.073 (18%), minutes bias from +5.8 to +4.7 (19%), and about a third on the all-lead cohort; overall log-loss improves slightly (-0.002).
* Rejection criterion (no improvement of returner calibration, or worse overall log-loss): **not triggered**.
* Decision: **D5 is archived prospectively as an independent challenger (alongside the frozen control and D4), not proposed for promotion.** D5 and D4 forecasts are almost the same object: at lead 0 on GW14 their correlation is 0.9997 (standard deviation of the difference 0.03 points, largest single difference 0.16), so the prospective comparison will not separate them in points and a decision-level difference is not expected.
* Computational cost: feature construction 4 s, walk-forward fit of five variants 540 s on 2 threads, final fit 10 s.
* Limitations: the returner cohort is small (351 + 147 at lead 0), the layoff information is purely historical (the live availability flag is a separate input), 2026-27 contributes only twelve gameweeks, and the holdout is development evidence.

## 5. Where it is archived
`elitefpl candidates run` (and therefore the pre-deadline orchestrator) now archives D5's forecasts (`ens_D5`, minutes probabilities `d5_p0..2`, `d5_emin`) next to control, structural, A, D4 and the baselines, in the same immutable record. If D5 fails for any reason the control and D4 archive is still written (tested). First prospective record: `~/elite-fpl-ledger/candidates/GW14/20261204T184740Z` (before the GW14 deadline).
