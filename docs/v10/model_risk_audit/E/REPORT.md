# Workstream E: objective-function audit (section 7), 29 Dec 2026

Scope: write down the objective that is *actually optimised* (solver, chip rule, squad rule, confidence gates), identify every component and where it comes from, check dimensional consistency and double counting, and measure whether hand-set terminal/heuristic weights can change the recommended strategy.
Evidence base: 10 frozen engine runs in `~/elite-fpl-ledger/engine/GW16..GW18` (GW16 x2, GW17 x2, GW18 x6; 304 stored solves with plan weeks) plus scratch re-solves. Code read: `optimise/vendor/open_fpl_solver/solver.py`, `optimise/solver_adapter.py`, `engine/{plan,evaluate,review,sufficiency,run,solver}.py`, `decision/evalx.py`; docs: `v2/STAGE3_REPORT.md`, `v4/MODEL_SPECIFICATION.md`, `v5/STOCHASTIC_CONTROL.md`, `v7/RESEARCH_STOPPING_CRITERIA.md`, `v8/GW15_TRIPLE_CAPTAIN_REVIEW.md` s12.5, `v10/GW17_POSTMORTEM.md` F, `v10/ROOT_CAUSE_REGISTER.md` ENG-07.
Scripts (all in this folder, read-only on the ledger): `recon.py` (exact objective reconstruction), `grid.py` / `analyze.py` / `decomp.py` (re-scoring of stored plans), `resolve.py` / `resolve_table.py` (scratch re-solves; scratch ledger/engine-home; frozen caches copied; nice 15, 2 workers), `autosub_check.py`.
Status labels: CONFIRMED (reproduced from stored data/code), HYPOTHETICAL (mechanism plausible, not measured), UNSUPPORTED (claimed somewhere, no evidence).

---------------------------------------------------------------------------------------------------

## 1. The objective function, written out

### 1.1 Solver MILP (per solve; `solver.py` lines 846-872, options from `engine/solver.py::_options` + `solver_adapter.DEFAULT_OPTIONS`)

Weeks w in W = {n, ..., n+4} (horizon H = 5, objective `regular` = **undiscounted**), squad s_{pw}, XI l_{pw}, captain c_{pw}, vice v_{pw}, bench slot b_{pwo} (o = 0 GK, 1..3 outfield order), Triple-Captain u_{pw} (<= c_{pw}), chips z^{wc}_w, z^{fh}_w, z^{bb}_w, bank B_w (GBP m, end of week w), free transfers f_w (state at the **start** of week w, integer 0..5), transfers made T_w (0 in WC/FH weeks), hits pi_w (integer, <= 1 per week, pi_w >= T_w - f_w - 15 z^{wc}_w).
mu^e_{pw} = engine e's expected points (control for the deciding solves; D4/avg/cons3 for candidates), rounded to 4 d.p.; BB makes the XI 15 players and zeroes the bench variables.

```
J(plan) = SUM_{w in W} [ G_w - 4 pi_w - lam_tau T_w + lam_b B_w ]  +  V(f_last)                       (1)
G_w     = SUM_p mu_{pw} ( l_{pw} + c_{pw} + u_{pw} + lam_v v_{pw} + SUM_o beta_o b_{pwo} )
V(s)    = SUM_{j=0..s} m_j ,   m = (1.5, 1.5, 2.0, 1.6, 1.3, 1.1)      [ V = 1.5, 3.0, 5.0, 6.6, 7.9, 9.0 ]
f_{w+1} = clamp( f_w - T_w + 1 - z^{wc}_w - z^{fh}_w , 1, 5 )          (WC/FH leave f unchanged)
lam_v = 0.1, beta = (0.03, 0.21, 0.06, 0.002), lam_tau = 0.2, lam_b = 0.08, f_last = f_{n+4}
```
Why V(f_last): the solver adds the per-week gain `V(f_w) - V(f_{w-1})` (with V(f_{n-1}) := 0). Under the undiscounted objective this telescopes to the single **terminal** term V(f_{n+4}) (FT state at the start of the last week; transfers made in the last week are not charged to it). (Under the 0.9-decay objective of `DEFAULT_OPTIONS` it would not telescope; the engine does not use it.)
Additional hard constraints that shape the strategy: <= 1 hit/week; **no transfers in the last two planned weeks** (`no_transfer_last_gws = 2`); FT clamp [1,5]; club limit 3; one chip per week; chip windows; GW19/GW20 Free-Hit exclusion; hit counted only beyond f_w.
Pure expected points of a plan (what `pure_net_points` reports): **P = SUM_w (xp_lineup_w - 4 hits_w)**, xp_lineup = XI + captain extra copy (x3 under TC, all 15 under BB). **Heuristic utility H = J - P** = lam_v SUM mu_vice + SUM_w SUM_o beta_o mu_bench + lam_b SUM_w B_w - lam_tau SUM T_w + V(f_last).

**Exactness check (CONFIRMED).** Re-computing (1) from the stored weeks and the stored `engines.parquet` reproduces the stored objective of all 304 stored solves (control 171, D4 70, avg 33, cons3 30) to max |error| 4.6e-5 (`recon.py`, `recon_all_solves.csv`). So (1) is the complete objective: there is no hidden term.

### 1.2 Chip rule (`engine/plan.py::chip_pick`, `families`, `merge_best`)
For every legal chip schedule s the control-engine solve gives (LB_s, UB_s) = (best incumbent over tiers, proven bound). Family a = first-week action in {none, wc, fh, tc, bb}: LB_a = max_{s in a} LB_s - reserve(s), UB_a = max UB_s.
```
S = { a != none : LB_a > UB_none }      best = max_{a in S} LB_a      tied = { a in S : LB_a >= best - 0.30 }
action = none if S empty else the member of tied that is least restructuring in the order TC < BB < FH < WC
```
The decision statistic is **J (equation 1), not P**. D4 is reported (`d4_text`) but does not gate. The Triple-Captain timing withdrawal is the only later override. Reservation values (median single-chip gain across the horizon weeks, charged when a chip's window extends beyond the horizon) were not active in GW16-18 (all windows end GW19, inside the horizon).

### 1.3 Squad rule (`engine/evaluate.py::score_candidate`, `plan.select_squad`)
For each eligible candidate c (generated on control, in the chosen family), with per-week squads S_{c,w}, chip_w, hits h_{c,w}, X_e(S;chip) = best legal XI + captain (x2/x3; all 15 under BB) under engine e:
```
score(c) = (1/4) SUM_{e in {control, d4, avg, cons3}} SUM_{w=1..5} [ X_e(S_{c,w}; chip_w) - 4 h_{c,w} ]            (window mean; avg=(ctl+d4)/2, cons3=(ctl+d4+ridge)/3)
         + 1.5 * f_{c,last} + 0.08 * B_{c,last}                                                                     (terminal terms, LINEAR FT)
         + (1/2) SUM_{e in {control,d4}} [ A_e(S_{c,1}; 0.5) - 4h_{c,1} - (X_e(S_{c,1}) - 4h_{c,1}) ]               (first-week AutoSub credit a_half - P1)
pick = argmin over { c : score(c) >= max score - 0.5 } of the key (hits, n_transfers [0 for WC/FH], -#generating engines, -#retained "established" players, -score)
```
A_e(S;0.5) = Monte-Carlo expected first-week points with FPL auto-substitution, P(play) calibrated on the archive from expected minutes with the **no-play rate halved (hand-set 0.5)**, points-if-played = mu/P, vice takes the armband if the captain does not play, XI/bench/captain re-chosen to maximise it.
So the squad that is finally recommended is **not the solver's argmax**: it is chosen by (1.3) with a 0.5-point tolerance and four non-forecast tie-breaks (fewer hits, fewer transfers, broader engine consensus, more retained players).

### 1.4 Gates on the published recommendation (`engine/review.py`, `sufficiency.py`, `run.py`)
* `solver_uncertainty` (core): ok iff LB_pick - UB_alt > 0 **in J units** (else warn).
* `model_agreement` (core): for each independent unit u in {structural, ridge, D4/D5/D6, A1}, d_u = SUM over weeks u forecasts natively of [net_u(pick) - net_u(alt)] (pure points); win if d_u > 0.05, loss if < -0.05; ok iff n >= 3 and wins >= n-1 and no loss; warn iff wins >= losses; else fail.
* `optimisers_curse` (core): adj = (P_pick - P_alt) - (1 - r) G, r = 0.83 (95% CI 0.54-1.12), G = max(0, NPG_pick - NPG_alt), NPG = chip-neutral gain of newly bought players over keeping today's squad (control, pure points); ok iff adj > 0 else **fail**.
* non-core: `minutes_stress` (sign test), `simpler_alternative` (warn if gap < 1.0, J or P units depending on engines), `single_player_dependence` (warn if < 0.30), `price_knife_edge` (bank < 0.15), `value_of_waiting` (gap < 1.0), `chip_opportunity_cost` (BB_SLOPE 0.37), `statistical_resolution` (P(better)=Phi(d/(1.07 sd)); <0.55 "indistinguishable", 0.55-0.65 "lean", >0.65 "clear"; informational).
* **None of these gates changes the action**: they only set `confidence`, `close_call` and the counter-argument text (run.py l.961; the only action overrides after the chip rule are the Triple-Captain timing withdrawal and, if promoted, the shadow curse-adjusted policy v2).
* **confidence = low** if any core fail, or >= 2 core warns, or >= 4 warns of any kind; **medium** if >= 1 warn; else high. `close_call` if any core check is not ok, or J-gap < 1.0, or P-gap < 1.0.

---------------------------------------------------------------------------------------------------

## 2. Constants register: every weight, origin, validation

| Component | Value / unit | Origin | Validated? |
|---|---|---|---|
| Hit cost | 4 pts per transfer beyond f | FPL rule | exact |
| Captain x2, TC x3 | | FPL rule | exact |
| Vice weight lam_v | 0.1 x mu_vice per week (pseudo-points) | upstream open-fpl-solver default `vcap_weight`; "hand-set" (docs/AUDIT_2026-11-27 l.50) | **No.** Not tested in any elite-fpl study found; roughly P(captain absent) x mu_vice, so ~2.4-2.8 pts per 5-week plan, almost constant across plans |
| Bench weights beta | (0.03 GK, 0.21, 0.06, 0.002) x mu_bench per non-BB week | upstream default, hand-set | Only a plausibility check: GW17 post-mortem F: implied ~1.05 pts/week vs realised auto-sub points 1.56 +/- 0.62 (owner's team GW1-16, 9 substitutions). The engine's own AutoSub simulator gives 2.4 (half no-play rate) to 4.9 (archive rate) pts for the same week (`autosub_check.py`): **two internal estimates of the same quantity differ by 2.3-4.7x** |
| FT state value V | marginals 1.5 / **2.0 / 1.6 / 1.3 / 1.1** (note: code 1.1 for the 5th; the brief's 1.0 is not what is deployed); V(0)=1.5 is a constant offset | upstream `ft_value`, `ft_value_list` | S3.1 (22 states, 2 seasons): estimated marginals 2.63 (2.41 +/- 0.21), 1.34 (1.32 +/- 0.17), 0.85 +/- 0.34, 5th noisy (median 1.05, one non-converged solve = -45.6). Policy test: estimates vs heuristic -0.04 pts/GW [-2.31, +2.33]; **no FT terms at all -1.86 [-4.79, +0.88] pts/GW with 8 hits vs 0 and churn 22.6% vs 11.1%**. MDE of the policy tests 3-4 pts/GW |
| FT value in squad score | linear **1.5 per banked FT** at start of last week | `evaluate.FT_VALUE` | **Not the same function as the solver's** (concave 1.5-2.0-1.6-1.3-1.1); never validated |
| Bank value | solver: 0.08 pts per GBP m **summed over the 5 week-ends** (about 0.4 per GBP m held all window); score: 0.08 per GBP m **at the last week only** | upstream; `evaluate.ITB_VALUE` | No (S5: "pure" objective within noise of incumbent). The two uses differ by a factor of up to 5 |
| Transfer penalty lam_tau | 0.2 per transfer made (free or paid) | upstream `ft_use_penalty` | S3.1: removing it +0.01 pts/GW [-2.32, +2.46] (undetectable) |
| Horizon / discount | 5 weeks, undiscounted | engine `Settings.horizon=5` ("forecast availability" in S3.1); `regular` for chip plans | S3.2: every interval includes 0 (H5, d=1.0 best point estimate +1.25 [-1.46, +4.22] pts/GW) |
| No transfers in last 2 weeks | 2 | upstream default | untested |
| Weekly hit limit | 1 | elite-fpl choice | untested |
| Terminal squad value | **none** | S3.3 tested lambda 0.5/1.0: "not supported" | by design absent: the 5-week truncation values only GW n..n+4 |
| Chip TIE | 0.30 J-points | `plan.TIE` | rationale only |
| SQUAD_TIE | 0.5 score points | `plan.SQUAD_TIE` (rationale: "gaps of a few tenths are not resolvable") | Consistent with pairwise win rate 52-56% for forecast gaps < 0.5 (`tie_policy_history`), but the **tie-breaks applied inside the tie (fewer transfers, consensus, retained) were not among the tie-breaks tested, and the tested ones (minutes, start chance, form, ownership, price, model agreement) all failed to beat the forecast** |
| First-week AutoSub credit | scale 0.5, first week only, control/D4 | `evaluate.auto_requests` | No. Value 2.4-3.4 pts for non-BB candidates vs 0.1-0.4 for BB candidates (so `score` is not comparable across families; it is only used within a family) |
| CONTEND 0.5, ALLOWANCE 1.5, MATERIAL 1.0 | screening/reporting thresholds | H2 chip study / hand-set | ALLOWANCE from H2 (interactions -1.2..+0.9) |
| CURSE_RATIO | 0.83 [0.54, 1.12] | archive 2023-26, computed 2026-12-12 | CI contains 1.0: the gate "fail" is triggered by a point estimate whose interval includes "no curse" |
| BB_SLOPE | 0.37 [-0.21, 1.07] | 3 seasons | CI includes 0 |
| INFLATION 1.07, CUTS 0.55/0.65 | | 392 manager-weeks; tie study | yes (descriptive) |
| Confidence rule (>=2 core warns, >=4 warns) | | hand-set | **never calibrated**: no outcome data link "low/medium/high" to realised results (n = 3 decision weeks available) |

---------------------------------------------------------------------------------------------------

## 3. Dimensional consistency and double counting

**Units.** J adds (i) expected FPL points (P), (ii) probability-weighted points (vice, bench: points x a weight that is meant to be a probability), (iii) FT value (a state value in "points of future benefit"), (iv) bank value (points per GBP m per week-end), (v) a per-transfer charge. All are expressed in points, but (iii)-(v) are not expected points of anything in the plan; H = J - P averages **15.2 +/- 1.3 of ~294 (5.4%)** across the 304 stored solves. That is small as a share of the level but not as a share of what decides: near-top plans differ by ~1.2 in J while the FT term alone differs by 0.55 and all heuristic parts together by a similar amount to the forecast points (section 4.1).
Mixed scales inside one decision: `solver_uncertainty` compares J-margins; `optimisers_curse`, `model_agreement`, `statistical_resolution` use P; `simpler_alternative`/`close_call` use J or P depending on which engine generated the plans (`_gap`). The confidence label therefore combines two incommensurable scales.
**CONFIRMED:** ITB is summed over weeks in J but used once in `score` (x1/5); FT is concave in J and linear in `score`; autosub credit is bench-weights every week in J but one simulated week in `score`.

**Double counting audit**
| Candidate double count | Verdict | Evidence |
|---|---|---|
| FT value as per-week state change *and* as a terminal term | **Not double counted** in the engine (undiscounted objective telescopes to one terminal term V(f_last)); it **would** differ under the `decay` objective | derived from solver.py l.838-866; exact reconstruction (1) |
| FT value in J *and* in `score` | Not double counted (`score` is built from pure plan values + terms, not from J) | evaluate.score_candidate |
| FT value + lam_tau (0.2) + tie-break "fewer transfers" + score's linear 1.5 FT | **Stacked preference for not transferring** (4 layers: generation, score, tie rule, review "simpler alternative"). Each is hand-set; S3.1 found removing the FT terms raises hits 0 -> 8/season and churn 11% -> 23% (points effect undetectable) | CONFIRMED mechanism; effect on points UNSUPPORTED either way |
| Autosub value: bench weights (all weeks) vs first-week simulated credit | Different rules (J vs score), so not summed, but **inconsistent**: ~1.05 pts/wk vs 2.4-3.0 pts for week 1 only (half rate) or 4.9 (archive rate); ENG-07 already noted three valuation bases | CONFIRMED (`autosub_check.py`: bench weights 1.081 vs simulated sub gain 2.43 (half rate) / 4.95 (full) for the GW18 XI) |
| Vice weight vs autosub captain fallback | J counts 0.1 x mu_vice; the first-week simulation in `score` also credits vice-as-captain: separate rules, but the same insurance is valued by two formulas | CONFIRMED, effect small (<= 0.25 in plan differences, GW16 vs BB-first) |
| Bench weights in a BB week | Not double counted (bench variables are forced to 0 under BB, the 4 bench players are in the XI) | solver.py l.464-466 |
| Hit cost and tie-break "fewer hits" | Hits are charged 4 in score and again lexicographically first in the tie-break | CONFIRMED, harmless in practice |
| **FT cap makes the first banked FT free** (not a double count but a structural effect) | With no WC/FH, f_last = min(5, f_n + 4 - SUM T). For f_n = 2 the k-th transfer in the window therefore costs, through V, **0 (k=1), 1.1, 1.3, 1.6, 2.0 (k=5)** plus 0.2 each, plus 4 per hit; a WC/FH week forfeits that week's +1 accrual (in GW16 the plans that wait a week for the Wildcard also spend one FT on a GW16 transfer and so end at f = 4 against 5). Plans making <= 1 transfer all end at f = 5 and V(f_last) is identical across them, so the "1.5" is **inert**. 162 of 304 stored solves end at f = 5, 113 at 4. The only live marginal in the GW16-18 comparisons is the 4->5 step (1.1) | CONFIRMED (`recon_all_solves.csv`, solver l.525-549) |

**Other inconsistencies found**
1. The headline 1.5 (first banked FT) and the 0->1 step never bind in the engine (f_w >= 1 is forced for w > n); live marginals are 2.0 / 1.6 / 1.3 / 1.1 in J and 1.5 flat in `score`.
2. `score` mixes engines with unequal effective weights: control 0.458, D4 0.458, ridge 0.083 (avg and cons3 are blends of the same two models), so "cross-engine" robustness is essentially control + D4.
3. The solver values GW n..n+4 only; weeks after the horizon have zero value, so a plan that buys for the window but is worse afterwards is not penalised. In the final GW16 run the recommended Wildcard squad trailed the no-chip alternative by 0.36 pure points over GW16-20 (control engine; it is the cross-engine score winner, not the control optimum) and by 2.17 when both squads are held to GW25 (`recommendation.json: alternative.cumulative`; squad-held, single engine, indicative only).

---------------------------------------------------------------------------------------------------

## 4. Do the heuristics decide? Evidence from the frozen runs

### 4.1 Decomposition of the chosen chip family's lead (J = P + heuristics), best plan of each family (`decomp.py`, `table_objective_lead_decomposition.csv`)

| Decision (run) | Chosen vs rival | J lead | P lead | heuristic lead | of which FT | bench | vice | bank | penalty | f_last (chosen vs rival) |
|---|---|---|---|---|---|---|---|---|---|---|
| GW16 final (19 Dec) | WC16-BB19 vs wait (WC17-BB19) | +1.707 | +0.363 | +1.344 (79%) | +1.10 | +0.15 | 0 | -0.10 | +0.2 | 5 vs 4 |
| GW16 final | WC-now vs BB-first (WC17-BB16) | +2.391 | **-0.007** | +2.398 | +1.10 | +1.25 | -0.25 | +0.10 | +0.2 | 5 vs 4 |
| GW17 final (26 Dec) | WC17-BB19 vs wait (WC18-BB19) | +0.889 | +0.760 | +0.129 (14%) | 0 | +0.14 | +0.11 | -0.12 | 0 | 5 vs 5 |
| GW17 final | WC-now vs BB-first (WC18-BB17) | +1.877 | **-0.063** | +1.940 | +1.10 | +0.53 | +0.11 | 0 | +0.2 | 5 vs 4 |
| GW18 first run (27 Dec 22:31) | BB19 vs BB18 | +0.911 | **-0.973** | +1.884 (207%) | **+1.10** | +0.30 | 0 | +0.28 | +0.2 | 5 vs 4 |
| GW18 runs 28 Dec - 29 Dec 12:52 (4 runs) | BB19 vs BB18 | +1.087 | +1.205 | -0.118 | 0 | -0.12 | 0 | 0 | 0 | 5 vs 5 |
| GW18 final (29 Dec 16:17) | BB19 vs BB18 | +1.089 | +1.207 | -0.118 (-11%) | 0 | -0.12 | 0 | 0 | 0 | 5 vs 5 |

* **GW18 BB18 308.51 vs BB19 309.42 (27 Dec run): verified and generalised.** The 0.911 gap = P -0.973 + FT +1.10 + bench +0.30 + bank +0.28 + penalty +0.20. The banked-FT term is >100% of the gap, as suspected, **but its weight was the 4->5 marginal 1.1, not 1.5**, and the sign of the forecast-backed difference was the opposite way (BB18 better by 0.97 on stored plans). In every later run both plans end at f = 5, the FT term vanishes and the entire +1.09 is forecast points (P +1.21). The final GW18 chip choice (BB19) is therefore **forecast-backed**; the first run's was heuristic-driven.
* In 3 of 14 (run, rival-family) comparisons the sign of the P-lead disagrees with J's (GW16 final vs BB-first, GW17 final vs BB-first, GW18 27 Dec). In the two Wildcard decisions the chosen action beats its *waiting* rival on forecast points (+0.36, +0.76) but is **level with its Bench-Boost-first rival on forecast points** (-0.007, -0.063) and ahead only through heuristics (+2.4, +1.9).
* Among near-top control plans (within 2.5 J of the best; 36 plan pairs, 10 runs) the mean |J difference| is 1.17, of which mean |P| 0.47, |FT| 0.55, |bench| 0.35, |penalty| 0.10, |bank| 0.09, |vice| 0.05. **The hand-set FT terminal term varies more between near-optimal plans than the forecast points do.** In 28% of these pairs (32% in the three final runs; 50% in GW17 final) the P-ordering disagrees with the J-ordering.

### 4.2 Re-scoring the stored plans under altered weights (`grid.py`; lower-bound caveat below)
Method: for each run, every stored control schedule solve is re-valued with J_theta (equation 1 with altered weights; baseline theta reproduces the published action in 10/10 runs), the incumbent chip rule is re-applied (UB carried as re-scored plan + original gap), and the squad rule is re-applied to the stored candidates (score decomposed exactly into window mean + terminals + autosub credit, the latter backed out from the stored score; 105/105 stored candidates matched their solve by pure points).
**Caveat.** Plans are not re-optimised, so a plan optimal under the default weights is a *lower bound* for the family value under new weights: a flip is real, a non-flip is not proof of stability (see 4.3).

**Which weights matter - chip action (share of decision weeks whose recommended chip action flips)**

| Weight (default -> tested) | 3 final decision weeks: (week,setting) pairs flipping | weeks with >= 1 flip | all 10 runs: pairs flipping | Reading |
|---|---|---|---|---|
| FT value x{0, 0.5, 2} (first FT 0 / 0.75 / 3) | 0/9 | 0/3 | 2/30 (GW16 time-limited run; GW18 27 Dec) | decides only where plans differ in f_last |
| FT valuation week: last (5) -> 4, 3, 2 | 1/9 | 1/3 (GW17 at week 2) | 4/30 | timing of the terminal state matters more than its size |
| FT shape: solver concave -> linear 1.5 / S3.1 estimates | 0/6 | 0/3 | 0/20 | |
| Bank value 0.08 -> 0, 0.3 | 0/6 | 0/3 | 1/20 (GW17 25 Dec) | |
| Bench weights x0, x2 | 0/6 | 0/3 | 0/20 | |
| Vice 0.1 -> 0, 0.2 | 0/6 | 0/3 | 0/20 | |
| Transfer penalty 0.2 -> 0, 0.4 | 0/6 | 0/3 | 0/20 | |
| **All heuristics off (pure P), stored plans** | **2/3 (GW16, GW17: wc -> bb)** | **2/3** | **4/10** | combined effect >> any single weight; **after re-optimisation (4.3) the GW17 flip disappears and the GW16 one is inside solver noise** |
| Full factorial (1,944 combos of the above) | GW16 8.8%, GW17 7.7%, GW18 0.0% | | 0-31% by run (GW17 25 Dec 30.7%) | |
One-at-a-time: 1 flip in 48 final-week pairs (2%), 7 in 160 over all runs (4%). **No single weight flips a final recommendation, except the FT terminal week in GW17; the heuristics jointly decide the GW16/GW17 Wildcard-vs-Bench-Boost-first margin.** Plan-level (which chip schedule) changes equal the action flips in the OAT grid and are higher in the factorial (GW16 final 19.9%).

**Squad rule (roll vs transfer, within the chosen family)**
* GW18 (all 6 runs): the strict score-argmax within the no-chip family is a transfer (Wirtz -> Gibbs-White; 27 Dec run: Tavernier), by 0.20-0.385 score points (final run: window mean +0.510, terminals 0, autosub credit -0.125, pure +0.406). The published **roll is produced by the tie rule** (gap < 0.5, then fewer transfers). The result is on a knife edge in two hand-set quantities at once: with the first-week autosub credit **off**, the gap is 0.510 > 0.5 and the transfer wins; with SQUAD_TIE 0.25 the transfer wins. In the final-week grid the pick flips in 50% (tie 0.5, kappa on/off) to 100% (tie <= 0.25) of settings; FT value and bank value are inert (both plans at f = 5, bank 0).
* GW16 final: tie width 0 selects `cons3|wc:consensus` instead of `d4:best wc`; score gap 0.06. GW17 final: the pick (`d4:best wc`) is the strict argmax in all settings.
* **Effect on points:** GW18 roll gives up +0.41 forecast points over 5 weeks (about +0.34 after the 0.83 realisation ratio); that is the size of the entire squad-rule discretion. Across a season an upper bound is ~0.5 forecast points per decision in weeks where the tie rule binds; the realised effect is not measurable (SD of a weekly XI difference ~5).

### 4.3 Re-solves (scratch, `resolve.py`; 150 s limit, MIP gap 0.2%: **solver noise up to ~0.6 pts, comparable to the differences**; GW18 default BB19 reproduces the stored 310.618 exactly, the time-limited BB18 default re-solve did not and is ignored)
| Case | weights | schedule | J re-opt | P re-opt | P of stored plan | P gain | solver gap (pts) | transfers new / stored | wk-1 moves same | f_last new / stored |
|---|---|---|---|---|---|---|---|---|---|---|
| GW16 final | pure | WC16-BB18 | 290.327 | 290.327 | 289.693 | +0.63 | 0.46 | 11 / 7 | no | 3 / 5 |
| GW16 final | pure | WC16-BB19 | 290.654 | 290.654 | 289.757 | +0.90 | 0.40 | 12 / 7 | no | 2 / 5 |
| GW16 final | pure | WC17-BB16 | 291.048 | 291.048 | 289.764 | +1.28 | 0.30 | 11 / 9 | no | 2 / 4 |
| GW16 final | pure | WC17-BB19 | 290.120 | 290.120 | 289.394 | +0.73 | 0.39 | 9 / 7 | no | 2 / 4 |
| GW16 final | noFT | WC16-BB19 | 296.945 | 290.391 | 289.757 | +0.63 | 0.17 | 11 / 7 | no | 3 / 5 |
| GW16 final | noFT | WC17-BB16 | 296.210 | 290.297 | 289.764 | +0.53 | 0.56 | 10 / 9 | no | 2 / 4 |
| GW16 final | noFT | WC17-BB19 | 296.342 | 289.896 | 289.394 | +0.50 | 0.33 | 8 / 7 | no | 3 / 4 |
| GW17 final | pure | WC17-BB18 | 297.019 | 297.019 | 295.424 | +1.59 | 0.34 | 11 / 8 | no | 2 / 5 |
| GW17 final | pure | WC17-BB19 | 296.507 | 296.507 | 295.542 | +0.97 | 0.59 | 11 / 8 | no | 2 / 5 |
| GW17 final | pure | WC18-BB17 | 296.433 | 296.433 | 295.605 | +0.83 | 0.46 | 9 / 9 | no | 2 / 4 |
| GW17 final | pure | WC18-BB19 | 295.836 | 295.836 | 294.782 | +1.05 | 0.59 | 10 / 8 | no | 2 / 5 |
| GW17 final | noFT | WC17-BB19 | 303.068 | 296.410 | 295.542 | +0.87 | 0.58 | 10 / 8 | no | 3 / 5 |
| GW17 final | noFT | WC18-BB19 | 302.525 | 295.875 | 294.782 | +1.09 | 0.57 | 9 / 8 | no | 3 / 5 |
| GW17 final | FTx2 | WC17-BB19 | 320.880 | 295.542 | 295.542 | +0.00 | 0.32 | 8 / 8 | yes | 5 / 5 |
| GW17 final | FTx2 | WC18-BB19 | 319.992 | 294.782 | 294.782 | +0.00 | 0.50 | 8 / 8 | yes | 5 / 5 |
| GW18 27 Dec | pure | BB18 | 294.713 | 294.713 | 293.954 | +0.76 | 0.22 | 4 / 2 | no | 2 / 4 |
| GW18 27 Dec | pure | BB19 | 294.964 | 294.964 | 292.982 | +1.98 | 0.59 | 4 / 1 | no | 2 / 5 |
| GW18 27 Dec | noFT | BB18 | 300.909 | 294.418 | 293.954 | +0.46 | 0.59 | 3 / 2 | no | 3 / 4 |
| GW18 27 Dec | noFT | BB19 | 301.346 | 294.954 | 292.982 | +1.97 | 0.59 | 4 / 1 | yes | 2 / 5 |
| GW18 final | default | BB19 | 310.618 | 294.581 | 294.581 | +0.00 | 0.00 | 1 / 1 | yes | 5 / 5 |
| GW18 final | pure | BB18 | 295.222 | 295.222 | 293.374 | +1.85 | 0.27 | 4 / 1 | no | 2 / 5 |
| GW18 final | pure | BB19 | 295.970 | 295.970 | 294.581 | +1.39 | 0.30 | 4 / 1 | yes | 2 / 5 |

(`weights`: production = default; pure = FT value, bench, vice, bank, penalty all 0; noFT = FT terms only 0; FTx2 = FT marginals doubled. `J re-opt` is on the stated weights, `P` is always pure points of the plan. Excluded: time-limited default BB18 re-solve. `resolve_results/*.json`, `table_resolves.csv`.)

Reading (CONFIRMED on these 22 solves; small sample, solver noise up to the gap column):
* **Chip action under re-optimisation is more robust than stored-plan rescoring suggested.** GW17: Wildcard-now stays first under pure (WC17-BB18 297.02 vs best BB-first 296.43, wait 295.84), noFT (+0.54) and FTx2 (+0.89, plans identical to production). GW18 27 Dec: BB19 over BB18 by +0.25 (pure) and +0.44 (noFT). GW18 final: BB19 +0.75 (pure). GW16 final: with FT terms off Wildcard-now stays first (+0.6), but under pure points the Bench-Boost-first family leads by +0.39 with solver gaps of 0.30-0.46, i.e. the rule would flip to "Bench Boost now" (tie band 0.3) on a difference inside solver noise. So the stored-plan "all heuristics off flips 2 of 3 final weeks" is **confirmed for 0 of 3 clearly and for 1 of 3 within noise**.
* **The strategy beneath the action is not robust.** Of the 19 pure/noFT re-solves, 17 change the first-week transfer set, all 19 finish with 2-3 banked FT instead of 4-5 (f_last), 18 make more transfers in total (GW18 BB19: 1 -> 4; GW16/17 Wildcard plans 7-9 -> 8-12), and all gain forecast points: **median +0.90 pure points per 5-week plan, range +0.46 to +1.98** (in-sample, before the curse haircut). Doubling the FT value changes nothing in GW17 (the cap already binds), confirming that the terminal value acts only through plans whose f_last is below 5.
* In other words the hand-set terminal terms **do** change the optimal strategy (transfers, bank, FT state) in every solved case, but they change the chip action rarely; they cost ~1 forecast point per window for an unquantified (possibly zero) real benefit.


---------------------------------------------------------------------------------------------------

## 5. Verdict on the question "driven by hand-set heuristics rather than forecast-backed points?"

* **GW18 final decision (roll, BB19): forecast-backed.** BB19 beats BB18 by +1.21 pure points and heuristics are slightly against it (-0.12); the FT term is inert (both plans end at the cap). The preceding 27 Dec run was heuristic-driven (P -0.97, +1.88 from heuristics, FT alone 1.10); a pure-points re-optimisation of that run puts BB19 +0.25 (+/-0.6 gap noise) ahead, so the *recommended* chip was not wrong on pure points either, but the stored BB18 plan was the one bending away from pure points to bank an FT.
* **GW18 transfer-vs-roll: heuristic/tolerance-driven** (tie rule + autosub credit, 0.2-0.4 forecast points).
* **GW16/GW17 Wildcard timing: partly heuristic.** The Wildcard beats waiting on forecast points; it is level with Bench-Boost-first on forecast points, and the heuristics (FT 4->5, bench, penalty) carry it to +1.9/+2.4 J. Under a pure objective the family order is within solver noise (GW16: BB-first +0.39, GW17: WC-now +0.1..+0.6).
* **Strategy itself is sensitive to the terminal heuristics even when the chip action is not:** when all FT/bank/bench/vice/penalty terms are removed the re-optimised plans use 3-4 more transfers (GW18 BB19: 1 -> 4; GW17 WC plans 8 -> 10-11), finish with 2 banked FT instead of 5, and gain 0.8-2.0 forecast points in-sample. These are exactly the points the heuristics trade away; by the S3.6 curse ratio (0.78-0.90 for the larger searches) the realised value of that in-sample gain is smaller still. Whether the heuristic plan is better or worse in realised points is **UNSUPPORTED** (MDE of the policy tests 3-4 pts/GW against effects of 0.2-0.4/GW).

---------------------------------------------------------------------------------------------------

## 6. Findings, ranked by expected practical impact on the owner's points

| # | Weakness | Formulation | Evidence | Severity / effect on points | Status | Historical validation | Proposed correction | Overfit risk | Cost | Promotion criteria |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | **Squad rule's discretion**: tolerance 0.5 + non-forecast tie-breaks (fewer transfers/consensus/retained) override the score argmax; in GW18 6/6 runs the roll is chosen by tie-break against a transfer that scores +0.20-0.385 higher (pure +0.38-0.41 in the 5 later runs) | pick = argmin key over {score >= max - 0.5} | 4.2 | <= 0.4 forecast pts per binding decision (about 0.3 after curse haircut); max ~0.5/decision; **below detectability** | CONFIRMED mechanism; points effect UNSUPPORTED | Tie-break not in the validated list; policy "ties follow the forecast and state the win rate" (memory) is violated by the rule | Report score-argmax as primary, show roll as the tie alternative with the 52-56% win rate; or make tolerance 0 and tie-break only on exact ties | low | trivial | prospective: >= 30 binding decisions with realised points |
| 2 | **Chip-timing decisions at near-ties are decided by hand-set terms** (FT 4->5 marginal 1.1, bench, penalty): GW16/17 WC-now vs BB-first J-lead 2.4/1.9 with P-lead -0.007/-0.063; GW18 27 Dec flipped sign of P | LB_a on J, TIE 0.3 | 4.1, 4.2 | Each such decision 0-2 forecast pts in a 5-week window; real effect unknown | CONFIRMED (stored plans) / partly confirmed by re-solve (GW16 within 0.4 noise; GW17 not) | S3.1/S5/G: heuristics not beaten, not shown to help; MDE 3-4 pts/GW | Publish J and P side by side for chip rules; treat chips within solver gap on P as ties and say the heuristics decided; pre-register one declared basis (ENG-07 fix) | low | none | A held-out replay of >= 20 chip-timing states with realised points |
| 3 | **FT terminal value is state- and cap-dependent, inert or 1.1 depending on f_last; 1.5 headline never binds; solver (concave) and score (linear) disagree; the valuation week matters (GW17 flips at week 2)** | V(f_last), linear 1.5 f_last | 3, 4.2 | FT scale / valuation-week settings flip the chip action in 6/60 (run, setting) pairs, 1/18 in the final weeks | CONFIRMED | S3.1 estimates 2.63/1.34/0.85/1.05 vs 2.0/1.6/1.3/1.1 on 22 states, undetectable policy effect | Use one FT function in J and score; report f_last for every plan; test estimated M on a larger state set | medium (22 states) | solver-heavy (>= 100 states x 5 solves) | out-of-sample policy test with pre-registered MDE |
| 4 | **Autosub valued three ways** (bench weights ~1.05/wk; first-week sim 2.4-3.4 at half-rate/4.9 at archive-rate; realised 1.56 +/- 0.62/wk) and the sim credit is first-week-only | see 1.3 | 3, `autosub_check.py` | Decides GW18 transfer-vs-roll at the margin (0.125 of 0.385); cross-family scores not comparable | CONFIRMED | ENG-07 (already in register) | One declared basis; per-week credit or none | low | modest | Replace after recomputing GW14-18 BB valuations |
| 5 | **Heuristics trade 0.8-2.0 forecast points per window for banked FT** (plans: 1 vs 4 transfers; f_last 5 vs 2) | J vs P re-opt | 4.3 | -0.1 to -0.4 forecast pts/GW in-sample (median 0.18); sign of realised effect unknown | CONFIRMED (in-sample) / UNSUPPORTED (realised) | Stage 3/5 no detectable difference, MDE 3-4/GW | Do not remove; do not claim they help; run the paired test below | n/a | high | see section 8 |
| 6 | **Confidence label mixes J and P scales and is not calibrated**; label changed GW18 medium -> low in the last run with the action unchanged | review.py | 1.4, run table | Misleading on trust, not points | CONFIRMED | none | Either calibrate on realised outcomes or drop labels in favour of the P-lead and its SD | low | low | >= 40 labelled decisions |
| 7 | **Truncation at 5 weeks with zero terminal value** and "no transfers in last 2 weeks" | | 3 | GW16 final: the pick's -0.36 window deficit to the no-chip alternative becomes -2.17 at GW25 (squads held, control only) | HYPOTHETICAL | S3.3 terminal value "not supported" | A replacement-adjusted continuation value (not raw xP) | medium | medium | >= 30 states |
| 8 | **Reservation value = median single-chip gain across 5 horizon weeks** when chips' windows extend beyond the horizon (will apply from GW20 with the second chip set) | | plan.reservation_values | An option value over up to 19 weeks is larger than the median of 5, so chips are probably under-charged and played early | HYPOTHETICAL | bench-boost waiting policies did not beat playing early (existing study) | Use a window-length option value or test | medium | low | before GW20 |

---------------------------------------------------------------------------------------------------

## 7. Unavailable evidence and unsupported conclusions

* **Only GW16, GW17 and GW18 engine runs carry per-schedule plan weeks** (`~/elite-fpl-ledger/engine`). GW14/GW15 were produced by the earlier `decision` pipeline whose stage outputs (`decision/GW15/stages/chipstudy_*`) hold only family LB/UB, not plan weeks, so they cannot be re-scored; the only GW15 decomposition is the one published in `docs/v8/GW15_TRIPLE_CAPTAIN_REVIEW.md` s12.5 (control WC15-TC15 = +0.279 J = +0.282 P - 0.003 utility; D4 +0.047 J = +0.370 P - 0.323 utility), which I did not recompute. The GW6/GW12 reconstructed replays contain frozen inputs but no solves; running the engine on them was not attempted (CPU rule). "Autosub first-week credit on / off / all weeks": on and off were evaluated (kappa in the squad-rule grid); **all weeks was not** (needs ~40 AutoSub optimisations of ~10 s each; a constant -0.125 weekly difference between roll and transfer would turn the 0.51 window-mean gap into about -0.1 over five weeks, HYPOTHETICAL). Vice/bench weights enter only the solver objective (chip rule and candidate generation), not `score`, so they were varied in the chip-rule grid only.
* **n = 3 decision weeks** (10 runs are repeated looks at the same three decisions). Every "share of weeks that flip" is out of 3 (finals) or 10 (runs); no interval is meaningful at this n. They show mechanism, not frequency.
* Stored-plan re-scoring is a lower bound for flips (no re-optimisation); re-solves were done for a handful of schedules only, at gap 0.2% (noise ~0.6 pts) and 150 s limits under heavy machine load (load average 13-30); time-limited solves are excluded.
* The family UB under altered weights is approximated as re-scored plan + original gap.
* No realised-points evaluation of any heuristic setting was possible: the policy-level tests that exist (S3.1-S3.3, S5, G) have MDE 3-4 pts/GW, far above the 0.2-0.4 pts/GW scale of the effects measured here. **Neither "heuristics help" nor "heuristics hurt" is supported.**
* The 4->5 FT marginal in code is 1.1 (brief: 1.0); the 25 Dec GW17 and GW16 first runs include time-limited solves with gaps up to 49 points (flagged in `recon_all_solves.csv`, `gap` column); their rows are kept but not relied on.
* Not examined (outside section 7): forecast quality, curse-ratio estimation, captaincy realised value.

## 8. What I would do after the deadline (concrete)
1. **Paired re-optimisation study (cost ~1.5 h on a quiet machine):** for each archived state with plan weeks (GW16-18 now; every future run keeps `solves.json`), re-solve the 2-4 leading schedules under {production, pure, FTx2, noFT} at gap 0.05%/300 s, 1 worker each; record J, P, f_last, transfers, chip. Extend backwards by rebuilding GW3-GW15 states with `scripts/v10/reconstruct_gw.py` (validate_scenarios already runs these) -> ~25 decision states. Report the share of states whose chip action / first-week transfer set changes (a count with exact binomial interval) and the P given up.
2. **Realised comparison** on the same states using the `docs/v10` historical frames: net realised points of the plan chosen under production vs pure weights over the next 5 GWs, block-bootstrapped by gameweek; decide only if the paired difference clears the 3-4 pts/GW MDE or accept "no evidence" and keep production.
3. Make J and P both first-class in `recommendation.json` (`utility_split` already exists) and stamp `f_last`, `B_last` and the tie-rule binding flag per candidate, so that every later audit needs no reconstruction.
