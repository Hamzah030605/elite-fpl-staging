# Model specification (Stage 4)

What the system is, mathematically, as implemented on 2026-12-04 (production `da4afde` = control; staging `staging-2` = control engine + D4 challenger).
Where the implementation departs from the ideal problem, the departure is stated. Code references are to `src/elitefpl/`.

## 1. The decision problem

**Horizon and objective.** Gameweeks t = t0..38. The primary objective is the expected cumulative realised FPL points of the manager's team, net of transfer deductions:
`max over non-anticipative policies pi  E[ sum_t r_t ]`. A rank objective (maximise E[u(rank)] or P(top-k)) is a *different* problem that adds a risk preference; it is not
used and is not silently approximated by any component.

**State** `s_t` at the deadline of gameweek t: the 15-player squad X_t (2 GK, 5 DEF, 5 MID, 3 FWD, at most 3 per club); purchase price pi_p for each owned player (selling price =
pi_p + half of any rise rounded down to 0.1m; a fall is taken in full); bank b_t; banked free transfers f_t in {1..5}; the set of unused chips with their
windows (first set expires at the GW19 deadline: Wildcard, Free Hit, Bench Boost, Triple Captain; second set from GW20); and the information I_t: current prices, availability flags and
news, fixtures F_t (including blanks and doubles), the full match history H_t. Future prices, news and results are random and unknown at t.

**Action** `a_t`: the transfers (in-set A_t, out-set O_t); an optional chip c_t in {none, WC, FH, BB, TC} (one per gameweek); the starting XI L_t (one of the 550 legal XIs of the 15),
the ordered bench (goalkeeper first), captain k_t and vice-captain v_t.

**Reward.** r_t = sum over the effective XI of m_{p,t} Y_{p,t} - 4 max(0, |A_t| - f_t) 1[c_t not in {WC, FH}], where Y_{p,t} is the player's FPL points summed over his fixtures that
gameweek, m = 2 for the captain (3 with Triple Captain, 1 otherwise), and the *effective* XI is the chosen XI after the official automatic substitutions (the first bench
goalkeeper replaces an absent goalkeeper; outfield bench players in order replace absent outfield players while the formation stays legal; the vice-captain inherits the armband if the
captain does not play). Bench Boost counts all 15. Reconstruction of official scores from this rule is exact in 600/600 manager-weeks (`docs/v2/scoring_reconciliation.json`).

**Transitions.** Squad and prices update by the transfers and market moves; `b_{t+1} = b_t + sum of selling prices of O_t - sum of purchase prices of A_t`; free transfers `f_{t+1} = min(5, f_t - |A_t| + 1)` in an ordinary week; in a Wildcard or
Free Hit week the bank is left unchanged and no +1 is added (empirically supported by public histories: 0 of 19 discriminating weeks mispredicted; not officially confirmed;
`docs/v2/STAGE1_REPORT.md` section 2); a Free Hit squad reverts afterwards. Chips are consumed; a GW19 Free Hit blocks a GW20 Free Hit.

**What can be solved exactly, and what is approximated.**

| Piece | Status in this system |
|---|---|
| One-gameweek choice of XI, captain, vice for a fixed squad and fixed *expected* points | exact (linear selection over 550 XIs); with exact automatic substitutions and the distribution of absences it needs scenarios (Experiment F, prospective) |
| Transfers, chips and squad over a horizon H given a fixed point forecast for every player-week ("deterministic equivalent") | an exact MILP (HiGHS, branch and bound); reported optimal only within the requested relative gap, and not at all when the time limit is reached (S4.3) |
| The sequential stochastic problem (future injuries, news, price moves, prices of replacements, value of information) | **approximated** by rolling-horizon re-optimisation with a certainty-equivalent forecast and three heuristic terms (section 5); no scenario tree, no value-function approximation |
| Joint chip timing over the whole season under uncertainty | approximated by fixed-week pinned schedules and an undiscounted deterministic horizon of 11 weeks |
| Expected points of a captain/XI choice including dependence between players | calibrated simulation for *display* (Experiment E); decisions use means |

Because the policy re-plans every week, only the **first** gameweek of each plan is acted on; later weeks of a plan are forecasts of future actions, not commitments.

## 2. Player forecast: structural model (`models/xp.py`)

For player i in fixture f (team T against opponent U, home indicator h):

* **Minutes.** From the player's match history g (recency weights w_a = 0.5^(a/8), age a in matches): `p_start` = 0.65 * (recent: 0.7^a weights) + 0.35 * (season: w_a weights), start-weighted over
  matches in which he was not "likely absent" (`_likely_absences`: a regular with 0 minutes, first two matches of a run only); capped at 0.95; blended with last season's start rate when fewer than six
  matches exist; `s60` = P(60+ | start) with a Beta-like prior of 3 matches at 0.85; `m_start` = E[minutes | start] with 3 prior matches at 82; `q_sub` = P(appear | not start) with 1 prior match at 0.3;
  `m_sub` = E[minutes | sub] with 2 prior matches at 20. Double-gameweek second match: `p_start x 0.93`. Availability `A` (status, chance of playing, news text, parsed return dates, hand-set
  recovery hazards 0.5/GW for doubts and 0.25/GW for unknown injuries) multiplies appearances:
  `P(start) = p_start * A`, `P(sub) = (1 - p_start) q_sub A`, `P(60+) = P(start) s60`, `E[min] = P(start) m_start + P(sub) m_sub`.
* **Team goal model.** `log E[goals_for(T vs U, h)] = mu + eta h + a_T + d_U`, Poisson regression with L2 penalty alpha = 0.02, target `y = 0.7 xG + 0.3 goals`, observation weights `0.5^((t_now - t_obs)/20)`
  where `t` is the **gameweek number** (so a match 12 gameweeks old keeps weight 0.66; the model is effectively static within a season), previous-season matches added before GW1 with a taper to zero by GW9.
  Fixture multipliers `att = lambda_for / mean_modelled_rate_over_matches_played`, `def = lambda_against / ...`, clipped to [0.3, 2.2]. (S4.1: settings are at a flat optimum.)
* **Attacking.** `xG90, xA90` = empirical-Bayes rates `90 (S_cur + 0.5 S_prev + k/90 prior90) / (M_cur + 0.5 M_prev + k)`, `S_cur` recency-weighted (half-life 8 matches), `k = 540` pseudo-minutes
  for xG and xA, `prior90` = per-position linear function of price. Expected goals `= xG90 * att * E[min]/90`; points `= goal_points(pos) * xG + 3 * xA`. (S4.2: goals optimal;
  adding the actual-assist rate improves assists.)
* **Defence.** `P(CS) = exp(-lambda_against * clip(m_start/90, 0.67, 1))`, points `cs_pts(pos) * P(60+) * P(CS)`; goals conceded `-1` per two, `E[floor(X/2)]` with `X ~ Poisson(lambda_against * min_on_pitch/90)`;
  saves `E[floor(Poisson(saves90 * def * m/90)/3)]` (1 point per 3); defensive contribution `P(NegBin count >= threshold)` with thresholds 10 (DEF), 12 (MID/FWD), dispersion by method of moments per position.
  The independence of minutes and clean sheet is assumed.
* **Bonus and cards.** `bonus90`-based with `att^0.5` or `(P(CS)/P(CS_base))^0.5` multipliers (hand-set exponents, not competitive within a match); yellow/red card rates per 90.
* **Scoring constants** are read from the live game configuration; historical seasons use `season_scoring` (defensive contribution only from 2025-26).

`xP(i,t) = sum of the components`; for a double gameweek the fixtures add.

## 3. Ensemble (production control) and the D4 challenger

* **Ridge.** `models/learned.py`: standardised ridge (alpha 10) on last-5 points, last-5/last-3 minutes, xGI, bonus, season points per million and minutes, shrunk PPG, price, number of fixtures (10 features),
  trained on 190,685 walk-forward rows of 2023-24..2025-26 (saved 31 Oct); multiplied by the structural availability and set to 0 in blanks.
* **Control forecast** `xP_ens = 0.5 xP_structural + 0.5 xP_ridge` (RMSE-flat for weights 0.4-0.5; stacking coefficients by position 0.32-0.52 / 0.52-0.76).
* **D4-ens-v1** (`experiments/challenger.py`, hash `b4e9dda62bbc0ab8`): minutes-class probabilities (absent / 1-59 / 60+) from a boosted classifier replace the structural minutes terms for five gameweeks and
  feed a per-position ridge stacked on them; trained through GW12 (one gameweek stale at GW14). Frozen: any change makes a new version.

## 4. Predictive uncertainty (display and confidence, not decisions)

* **Experiment E** (`experiments/mc_calibration.py`): calibrated empirical marginals tilted to the ensemble mean, absence probabilities from D, Gaussian copula with team-mate and opponent correlations;
  intervals cover 52/82/90% at nominal 50/80/90 on the holdout versus 43/72/84 for the production simulator. `optimise/confidence.py` uses it for P(better), expected regret and a model-uncertainty interval
  (bootstrap refits); stated expected advantages are about 3x realised and are read at 0.3-0.7 of face value (S3.7).
* **Match-event simulator** (`models/simulate_events.py`): team goals Poisson, goals/assists allocated within the team, clean sheets from the opponent's goals; coherent by construction, 2-3 points under nominal
  interval coverage, means not recalibrated (S3.4).
* Aleatoric and epistemic uncertainty are *not* both propagated into the optimiser: the optimiser maximises means.

## 5. What the optimiser maximises (`optimise/vendor/open_fpl_solver/solver.py`, `optimise/solver_adapter.py`)

For horizon gameweeks w = w0..w0+H-1 and 0/1 variables for squad x, XI l, captain c, vice v, triple captain tc, bench slot b_o:

```
J = sum_w delta^(w-w0) * [ sum_p P_{p,w} ( l + c + 0.1 v + tc + sum_o beta_o b_o )_{p,w}
                           - 4 * hits_w + dFTvalue_w - 0.2 * transfers_made_w + 0.08 * bank_w ]  (+ optional terminal value)
```
with `P` the ensemble xP, `delta = 0.9` ("decay") or 1.0 ("regular", used for chip plans), bench weights `beta = (0.03 GK, 0.21, 0.06, 0.002)`, vice weight 0.1, `dFTvalue` the change in a *heuristic* value of banked free transfers
(cumulative 1.5, 3.5, 5.1, 6.4, 7.5), and weekly hit limit 1, no transfers in the last two planned weeks. **Therefore J is not "expected points"**: the displayed "Objective" is J; "Expected points GW14" is
the expected points of the XI plus the captain's extra multiple (`xp_lineup`). The three heuristic terms (free-transfer value, 0.2 per-transfer penalty, bank value) are the places where the objective departs from
the stated primary objective; S3.1 found the estimated and heuristic values indistinguishable in realised points, and removing all of them increased reversed transfers and hits.

Legal squads, formation, club limits, selling-price and bank accounting, chip rules (one per week, windows, allowed gameweeks, FH/WC free-transfer treatment, GW19-GW20 Free Hit exclusion) are constraints of the MILP and are
re-checked by an independent validator (`optimise/validate.py`).

**Solver output status (new in Stage 4).** Each plan now records the HiGHS model status, primal objective, dual bound, relative gap and run time, and carries one label: `optimal` (gap <= 1e-6), `within_gap` (stopped at the requested
gap), `time_limited` (best incumbent; only the bound gap is guaranteed), `unknown` (older output). Nothing is called optimal without this evidence.

## 6. Open mismatches between the specification and the implementation

1. No stochastic transitions in the optimiser (future injuries, news, prices): certainty equivalence; the value of waiting is not computed.
2. Free-transfer, bank and per-transfer terms are heuristic; the discount 0.9 is not derived from the problem.
3. Captain/vice/bench weights approximate the exact automatic-substitution expectation (Experiment F computes it exactly for display and prospective test).
4. Prices are static in every forecast and in every plan; selling-price rules are exact.
5. Bonus points are modelled per player, not competitively within the match.
6. Decay in the team model is by gameweek number, not by number of matches played.
