# Stage 3 report: deadline reliability, challenger management and decision-optimisation research (2026-12-01)

Scope: `~/elite-fpl-staging-2` (branch `staging-2`, five local commits, **nothing pushed, merged or deployed**) plus the approved scheduling. Production is
unchanged beyond the approved hotfix (hashes re-verified at the end). No FPL authentication, transfer or account action. Objective: cumulative realised
points net of hits. **All Stage 3 retrospective results are development evidence**; the previously inspected holdout is development data, so nothing here can
promote a candidate. Pre-registration: `docs/v2/PREREGISTRATION.md` (written before any Stage 3 result existed; file times show it, deviations are listed in section 7).

## 1. What changed operationally

| Item | State |
|---|---|
| Staging branch | committed locally (`git log`: 5 commits since `39cfc77`), tag `candidates-frozen-2026-12-01` marks the frozen candidate definitions; no remote operation |
| Pre-deadline orchestration | installed, runs every 5 minutes (`com.elitefpl.ledger.predeadline`); heavy run starts 125-60 min before the deadline (for GW13: from 16:25 UTC), hard cut-off 40 min before, final refresh 25-6 min before |
| Deadline watcher | kept (every 5 minutes; immutable deadline snapshot within 20 minutes of the deadline) |
| D challenger (`D4-ens-v1`, hash `b4e9dda62bbc0ab8`) | integrated into the **staging** pipeline only (`elitefpl run --challenger D4`); fitted once, stored as a bundle, loaded at run time; the control summary is written to disk before the challenger starts, so a time-out cannot cost the control recommendation |
| Keep-awake | `com.elitefpl.keepawake` holds an idle-sleep assertion until 19:15 UTC on 1 Dec (45 min after the deadline); remove with `launchctl bootout gui/$(id -u)/com.elitefpl.keepawake` and `pkill caffeinate` |
| Rehearsals | two full end-to-end rehearsals with the real pipelines in a throwaway ledger (below) |

### Deadline-reliability design (how each requirement is met)
* **Expensive optimisation early, 90-120 minutes before**: the heavy phase may start from 125 minutes out, i.e. 16:25-16:30 UTC for GW13 (earlier ticks are idle).
* **Lightweight final refresh**: about 6 public requests; compares news, availability, prices, the squad, the deadline and the fixtures with the validated run.
* **Re-optimise only for material changes, only if time remains**: material = a watched player's status, a chance-of-playing move of 25+ points, new news on a non-available player or a price change, or a changed squad/deadline/fixtures; at least 12 minutes must remain; the re-solve is the fast mode (about 40-60 s for both sides).
* **Last validated recommendation retained**: stored per side with every version kept (append-only `history/`); a later failed or timed-out run never overwrites it. `LATEST_RECOMMENDATION.md` always shows the validated plan, its freshness, phase outcomes and problems.
* **Timeouts and fallbacks**: each side is killed with its whole process group at its time limit; production gets one fast-mode retry; the next fallback is production's own latest summary (flagged), then an explicit "NO validated recommendation" alarm.
* **No overlapping runs**: exclusive file lock; a stale "running" state is detected and recorded.
* **Freshness, completion times, failures**: in `predeadline/GW<n>/state.json` and the log.
* **Production before staging**: production runs first at normal priority; staging and the challenger run at low priority and only with the time left; a staging problem never displaces production.
* **Read-only**: only public endpoints; no authentication, transfer or chip action.
* **Mac sleep**: documented in `docs/v2/FORWARD_TEST.md` (instructions, `ops/keep_awake_until_deadline.sh`, optional `pmset schedule wake`). **Finding this evening:** the Mac slept repeatedly (the clock jumped hours between my commands) and calendar-triggered jobs only ran on wake; the keep-awake agent is what makes the 16:25 start dependable. Lid-close still sleeps it.

### Rehearsal results (real pipelines, throwaway ledger, deadline 100 minutes away)
* Rehearsal 1: heavy phase 1334 s (production 298 s, staging with challenger 1027 s, candidate archive about 20 s), final refresh "no material change", validated plans stored, `LATEST_RECOMMENDATION.md` written (both sides: Rice to Barnes, Haaland captain; challenger: same transfer, vice-captain Barnes instead of Wirtz). 
* Rehearsal 2 (after the horizon-aware pool change, with the machine busier): heavy phase 1446 s (production 387 s, staging with challenger 1053 s, candidates about 25 s); refresh "no material change". Production's two 11-week chip solves reached the 240 s limit this time (144 s and 137 s in rehearsal 1) because the machine was loaded; **the real run should have the machine to itself**. Staging is slow mainly because the unrestricted-pool chip-schedule search (about 63 solves of 14-22 s) takes about 7 minutes; the validated top-60 pool would roughly halve that. Even so the heavy phase (about 24 minutes) fits the 85-minute window with a large margin.
* Unit tests cover the phase windows, last-good retention, the retry and fallback chain, staging failure isolation, refresh with and without change, no-time-left, the lock, and process-group kill of a hung side (148 tests pass in total).

## 2. Candidate management (frozen before outcomes)
Control = production 50/50 ensemble. Challenger `D4-ens-v1` frozen (definition hash recorded, bundle refuses to load if the definition changes). E (`E-ens-v3`) kept for experimental
interval reporting, F (`F-v3`) evaluated prospectively, A (`ens_A1_global`) kept as a research candidate; B and C archived as rejected with their negative results
(`docs/v2/archive/REJECTED_EXPERIMENTS.md`). The repeatedly inspected holdout is development evidence. Any change to a frozen candidate creates a new version with its
prospective status reset. Ten gameweeks are a review milestone; effect sizes, calibration, uncertainty, practical significance and decision performance are read together.
Open item: the challenger bundle is trained through GW12; after GW13 is final the training frame and bundle must be refreshed (a `challenger refresh` command is **not yet implemented**; the bundle records `stale_by_gameweeks` in every run so the staleness is visible, and the challenger remains valid, only trained on less data).

## 3. Experiments (mathematical specification, results, cost, limits)
Power note that applies to all policy results: the weekly difference between two independent season paths has a standard error of about 1.2-1.5 points over 72 gameweeks, i.e. a **minimum detectable effect of about 3-4 points per gameweek (110-150 per season)**. Anything smaller cannot be established from two seasons.

### S3.1 State-dependent free-transfer valuation
*Specification.* On a state s (squad, bank, prices) let V_s(f) = max E[sum over the next 5 gameweeks of (xP - 4 x hits)], with f free transfers banked, no heuristic FT terms and transfers allowed
in every week; M_s(f) = V_s(f+1) - V_s(f) is the marginal value of the (f+1)th banked transfer. The solver's heuristic adds, per gameweek, the change in a state value
sum_{j<=n} v_j (v = 1.5, 2.0, 1.6, 1.3, 1.1) plus 0.2 per transfer made.
*Results (22 states from the default policy's paths, 2024-25 and 2025-26).* median (mean, s.e.) of M: **2.63 (2.41, 0.21)** for the 2nd transfer against the heuristic 2.0; **1.34 (1.32, 0.17)** for the 3rd against 1.6;
**0.82 (0.85, 0.34)** for the 4th against 1.3; the 5th is noisy (median 1.05, but one non-converged solve gave -45.6, so the mean is meaningless). So the early transfers look more valuable and the later ones less valuable than the heuristic, within a standard error or two. Conditioning on squad quality, fixture ease and bank is **not identifiable with 22 states** (coefficients are erratic) and injuries are not archived, so state-dependence beyond a monotone shape is not supported.
*Policy test* (season paths, default = heuristic): estimated marginals -0.04 per gameweek [-2.31, +2.33]; no 0.2 penalty +0.01 [-2.32, +2.46]; estimated values without the penalty +0.28 [-2.17, +2.85] (no double counting detectable); **no FT terms at all: -1.86 [-4.79, +0.88], 8 hits against 0, 80 transfers against 72, churn 22.6% against 11.1%**. Removing the terms visibly changes behaviour (more hits and reversals) though the cost in points cannot be established; replacing the heuristic by the estimates changes nothing measurable.
*Cost/limits.* 22 states x 5 solves took about 7 minutes. Horizon 5 (forecast availability) rather than the pre-registered 6.

### S3.2 Planning horizon and discount
*Specification.* Plan over H weeks maximising sum_t d^(t-1) (xP_t - 4 hits_t + FT terms) (d = 1 is the undiscounted objective); evaluated by season-long paths from one common initial squad per season (15 s solver limit, 1% gap); realised points, hits, transfers, churn.
*Results (net points per gameweek relative to H3, d = 0.9, with 95% block-bootstrap interval; two seasons).* H1 -1.10 [-5.31, +2.72] (churn 27%); H3: d 0.8 +0.67, d 1.0 +0.38; H5: d 0.8 -0.11, d 0.9 +0.26, **d 1.0 +1.25 [-1.46, +4.22]** (best point estimate, +45 per season); H8: d 0.9 +0.47 [-1.57, +2.61], d 1.0 -0.15. **Every interval includes zero**; the spread of season totals between configurations (2024-25: 2138-2353, 2025-26: 1831-2000) is mostly path luck. Longer horizons and undiscounted objectives lower churn in places (H5 d 0.9: 8%) but not systematically.
*Cost.* Per season-path: H1 9 s, H3 31 s, H5 125 s, H8 450 s (about 0.25, 0.9, 3.5 and 12.5 s per decision). 
*Reading.* No horizon or discount setting is shown to beat the default; very short horizons (H1) behave worst (churn, lower points), and undiscounted objectives are the best-looking but unproven. The production default of 8 weeks with decay 0.9 is not contradicted.

### S3.3 Terminal squad valuation
*Specification.* Add to the objective lambda x 0.75 x sum over the final-week squad of the player's expected points in the next m = 2 weeks (0.75 = share of squad points that count); horizon 3, lambda in {0.5, 1.0}.
*Fixed-state test* (10 states, reference = the eight-week plan): first-move agreement with the reference: H3 7/10, H5 6/10, H3 + lambda 0.5 5/10, H3 + lambda 1.0 **2/10**; regret under the eight-week objective: H3 -0.42 (the time-limited reference is itself about 0.4 sub-optimal), lambda 0.5 +0.57, lambda 1.0 **+2.42**; paired with H3: +0.99 [+0.23, +1.97] and **+2.84 [+1.50, +4.25]**. As specified, the terminal value moves first moves *away* from the long-horizon plan.
*Policy test:* lambda 1.0 +1.75 per gameweek [-1.04, +4.28] (+63 per season), lambda 0.5 -0.86 [-3.64, +1.64]; churn 13% and 7.5% against 11%. The realised difference is inside noise and contradicts itself across lambda, and the mechanism test says the valuation is mis-specified. **Not supported**; a better terminal value would need a model of the squad's *replacement-adjusted* future value rather than the raw expected points of its members.

### S3.4 Joint match-event simulation
*Specification.* For a fixture: team goals G_a ~ Poisson(lambda_a), G_b ~ Poisson(lambda_b) (optionally lambda x exp(sigma e - sigma^2/2), e ~ N(0,1), for epistemic uncertainty about team strength); minutes of every squad player from the three-class distribution of Experiment D with substitution timing; each goal scored by an on-pitch player with probability proportional to xg90 x minutes, an assist from another on-pitch team-mate (probability 0.75, proportional to xa90 x minutes); clean sheet and goals conceded from the *opposing* team's simulated goals; saves, defensive contribution, cards, bonus as in production.
*Coherence (unit-tested):* team goals equal the sum of players' goals; assists never exceed goals; a goalkeeper's clean sheet occurs only when the opponent scored zero (checked in every simulated match).
*Validation against production's simulator* (same candidate pools; development = 2023-24 to 2025-26 GW19; later = 2025-26 GW20+/2026-27):

| | KS of PIT | 50/80/90% coverage | haul ECE | blank ECE | -log P(best) |
|---|---|---|---|---|---|
| production, dev / later | 0.065 / 0.050 | 43 / 72 / 83 and 43 / 72 / 84 | 0.027 / 0.038 | 0.051 / 0.045 | 2.798 / 3.253 |
| event simulator + minutes model, sigma 0.35, dev / later | 0.032 / 0.044 | 47 / 77 / 88 and 48 / 77 / 88 | 0.021 / 0.030 | 0.033 / 0.032 | 2.844 / 3.127 |

Dependence inside the simulation: team-mates +0.14, opponents -0.13 (realised standardised-residual correlation of team-mates 0.11-0.19). Weaknesses: coverage still 2-3 points below nominal, and the simulated means differ from the ensemble forecast (RMSE 0.65 against 0.43 for production) because the structural rates are not recalibrated. The calibrated marginals of Experiment E remain better calibrated (coverage 52/82/90); the event simulator is the better *structure*. **Recommendation:** combine them (event-simulator dependence, calibrated marginals); not built.

### S3.5 Chips under uncertainty (Bench Boost and Triple Captain only)
*Specification.* Template squads; gains BB = benched points, TC = one extra copy of the captain's points; windows GW3-19 and GW20-38; FIXED = commit at window start to the best forecast week among the next eight; ADAPTIVE = play when this week's forecast gain reaches a threshold chosen on **earlier seasons only** (forced in the last week); AVERAGE = the mean realised gain of the window's weeks; ORACLE = best realised week. Only information available at each deadline is used; legality is respected by construction (one chip per window, expiry).
*Results (6 windows per chip, mean realised gain in points):* BB fixed 9.5, adaptive 13.7, average week 12.3, oracle 28.7; TC fixed 8.5, adaptive 11.0, average week 7.1, oracle 19.0. Adaptive minus fixed: BB +4.2 (sd 5.4), TC +2.5 (sd 13.0). Forecast-driven commitment (FIXED) did **no better than an arbitrary week** for Bench Boost; the adaptive rule is above average week by +1.4 (BB) and +3.9 (TC). With six windows nothing is significant. Wildcard and Free Hit timing under uncertainty was **not studied**; the production schedule search still assumes the forecasts it has.

### S3.6 Optimisation-induced selection bias
*Specification.* Out-of-fold optimism of a selected set = mean(actual - forecast) over the top-15 by the model's own forecast per gameweek. Remedies fitted on earlier data only: R1 position x exposure-bin linear calibration with the cell slope shrunk towards the position slope (empirical Bayes, kappa = 2000 rows); R2 bagged ridge (15 bootstrap refits of the production ridge); R3 a universal haircut (negative control).
*Results.* Optimism of the control's top-15: **+0.25 [-0.03, +0.54] on development (forecasts too low), -0.05 [-0.33, +0.22] later**: there is no stable winner's-curse over-prediction to correct. R1 RMSE +0.005 (worse); captain -0.09 dev / +0.17 later, lineup +0.18 / +0.31 (intervals include 0). R2 RMSE +0.0001 (no change), decisions identical on dev. R3 removes the bias on dev (-0.004) and **overshoots later (-0.25 [-0.53, +0.01])** with no decision effect. Conclusion: do not deploy a haircut; shrinkage by exposure is a harmless but unproven candidate. Related (S3.7): the *expected advantage between the two best captain options* is overstated by the same selection (see below).

### S3.7 Decision confidence
*Specification.* Under the calibrated joint model (absence from D, Gaussian copula, B bootstrap refits for model uncertainty): expected advantage a = E[Y_rec - Y_alt], outcome sd, P(better) = P(Y_rec > Y_alt) + 0.5 P(tie), expected regret E[max(0, Y_alt - Y_rec)], interval of a over bootstrap refits, stability from perturbed re-solves when run; **statistical tie = interval contains zero and |a| < 0.5 points**, else material. `explain_change` lists the input changes between runs.
*Validation* (98 gameweeks; pick = best of the five highest forecasts, alternative = runner-up, doubled): mean stated P(better) 0.527 against realised 0.526; Brier **0.2146** against 0.2238 (constant-variance rule) and 0.2219 (always 0.5): the model's probabilities are mildly better than the baselines. 'Material' calls won 55% and 'ties' 43%. **The stated expected advantage is optimistic: 1.63 points predicted against 0.51 realised** (material cases 1.98 against 1.41): the gap between the top two forecasts is inflated by selection. The probabilities are usable, the advantage magnitudes should be read at roughly 0.3-0.7 of face value until a prospective record exists.
*Live:* `elitefpl confidence report` writes `DECISION_CONFIDENCE.md` from archived artefacts (captain, transfer versus keeping the squad over three gameweeks, challenger differences, why the recommendation changed). Sample for GW13 from the rehearsal (rehearsal ledger, decisions of the production recommendation): captain Haaland over Wirtz, expected advantage 2.07 doubled points, outcome sd 13.4, P(better) 56%, expected regret 4.06, interval [1.85, 2.41] -> material, but luck dominates; Rice to Barnes against keeping the squad over three gameweeks: +1.28 points, outcome sd 39.7, P(better) 51%, expected regret 15.1, interval [0.57, 2.31] -> material in expectation yet practically a coin flip; challenger: same transfer and captain, different vice-captain, XI and bench order. **A decision can be materially better in expectation and still be decided by luck**; the report says both.
*Limit:* perturbation stability needs `--sensitivity` runs, which the scheduled path does not include.

### S3.8 Runtime
*Profile (quiet machine, live GW13 state).*

| Problem | pool | time | objective loss against the best pool |
|---|---|---|---|
| Free Hit, 1 week | full / production-pruned / top-60 | 0.6 s / 0.1 s / 0.4 s | 0 / 0.09% / 0 |
| Wildcard, 7 weeks | full / pruned / top-60 / top-45 | 13.6 s / 2.8 s / 4.2 s / 8.0 s | 0 / 0.15% / 0 / 0.15% |
| four chips forced, 7 weeks | full / pruned / top-60 | 16.3 s / 4.3 s / 5.7 s | 0 / 0.013% / 0 |
| **Wildcard, 11 weeks** | **full** / pruned / top-60 / top-80 | **no feasible plan in 600 s** / 137 s / 318 s / 601 s (limit) | n/a / best (628.65) / -0.21% / -0.38% |

Across 10-11 historical states: production's pruned pool loses 0.15% on average (up to 0.5%; above 0.1% in 6 of 10 states), top-60 per position (by expected points and by expected points per price) loses **0.019% on average, at most 0.096%**, and is 2.5x faster than the full pool for seven-week rebuilds. The solver gap setting is irrelevant (the problems solve to optimality at the root). Parallel scaling of eight schedule solves: 1 worker 147 s, 2 workers 83 s, 4 workers 61 s, 8 workers 56 s; **capping HiGHS threads is harmful** (4 workers: 50 s with the default thread pool, 165 s at 4 threads, 282 s at 2, 360 s at 1, identical objectives). Warm starts and cross-solve caching were **not** tested.
*Decisions taken.* (1) The unrestricted pool is used for Free Hit and rebuilds of up to 8 weeks; **for 11-week solves the pruned pool is used, because the unrestricted problem does not converge in the time limit** (this reverses part of the Stage 2 change; `nochip11_full` is removed). (2) top-60 is a validated speed option (loss under 0.1% on every tested state), documented but not enabled, because you asked for unrestricted rebuilds. (3) Four workers with the default thread pool stay. Why staging was slow: the three 11-week solves (245 s each at the limit) dominated the 922-1027 s runs.

## 4. Fixed-state and trajectory evidence
Fixed-squad decision comparisons: counterfactual decisions (Stage 2, section 6) and the S3.3 first-move test; independent season-policy trajectories: S3.1-S3.3 grid (two seasons, common initial squad). They agree on one point: the heuristic defaults are not beaten by anything tested, and what moves behaviour (FT terms, very short horizons) mostly moves hits and churn.

## 5. Computational performance summary
Frame h8 build 31 s; policy grid 815 s for 30 season-paths on 4 workers; FT valuation about 7 minutes; selection-bias 16 s; event-simulation validation 4-10 minutes; solver profile 507 s; pre-deadline heavy phase 22-24 minutes (rehearsals 1 and 2).

## 6. Tests
148 tests pass (132 before this stage). New: orchestration (phase windows, retention, retry, fallback, refresh, lock, kill), material changes, scoring of candidates, challenger bundle and definition guard (by test through the candidate archive), event-simulation coherence, terminal-value and top-k pool options, decision confidence and `explain_change`, terminal values and churn, horizon-aware pool rule, process-group timeouts. ruff clean.

## 7. Deviations from the pre-registration (all recorded)
S3.1 horizon 5 instead of 6 (forecast availability) and a median-based estimate after one solve failed to converge; S3.2 two seasons instead of three (no walk-forward ridge for the first 14% of 2023-24) and H8 on both; S3.3 policy test on two seasons; S3.5 covers Bench Boost and Triple Captain only; S3.7 stability not run; S3.8 acceptance bar (loss < 0.1% on all tested states) is met only by top-60 pools, not by production's pruned pool, and the 11-week finding was not anticipated. Two process incidents: the first S3.1 and S3.4 runs were killed because the machine was oversubscribed (and one run was invalidated because the Mac slept mid-solve and the solver's wall-clock limit expired); the thread-capping hypothesis was wrong.

## 8. Unresolved limitations
(1) Two seasons of paths cannot resolve effects below 110-150 points per season; none of the policy-level differences is established. (2) The challenger bundle has no automated refresh after each gameweek (training frame rebuild is manual). (3) Injury-conditioned free-transfer values cannot be tested historically. (4) The terminal-value specification was wrong; no better one was tried. (5) Wildcard/Free Hit timing under uncertainty and warm starts are untested. (6) The event simulator is not recalibrated; the combined model is unbuilt. (7) The stated captain advantage is optimistic. (8) The Mac must stay awake.

## 9. Recommendations
1. Keep production unchanged. Keep the heuristic FT values, the 8-week horizon and decay 0.9; none of the alternatives is shown to be better.
2. Leave the orchestration running; keep the Mac awake through the deadline windows. After GW13 is final, refresh the challenger training data (manual until automated) before the GW14 deadline.
3. Prospective review at 10 gameweeks (milestone, not threshold): D4 forecast RMSE, captain and lineup totals against the control; E interval coverage; F lineup totals; read with the confidence calibration.
4. Next research, in order: (a) automate the challenger refresh and a per-gameweek scoring job; (b) calibrated-marginals-plus-event-dependence simulator; (c) a replacement-adjusted terminal value; (d) Wildcard/Free Hit timing under uncertainty; (e) re-test top-60 as the rebuild default once 20 more states are available.
5. Decisions for you: whether to enable the top-60 pool for rebuilds (2.5x faster, loss 0.02% on average); whether to extend the keep-awake agent beyond GW13 (it expires 45 minutes after tonight's deadline).
