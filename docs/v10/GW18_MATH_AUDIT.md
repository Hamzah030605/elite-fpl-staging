# GW18 final mathematical challenge (29 Dec 2026, staging only, no deployed code changed)

Inputs: engine run 20261229T125235Z-77310 (data 12:52 UTC) and the immutable pack `~/elite-fpl-evidence/gw18/final_20261229T125234Z` (untouched). Audit code and outputs: `docs/v10/gw18_math_audit/` (analysis scripts only; the pack's own study script and the deployed engine are unchanged). Evidence copies: `~/elite-fpl-evidence/gw18/audit_20261229/`.

**Headline.** The pack's paired simulation, on which the Bench-Boost-now justification rested, contained four modelling flaws, all against waiting. With them corrected the paired difference moves from BB18 ahead by 0.95 to **Roll + BB19 ahead by +0.90 over two weeks and +1.61 over five weeks (P(BB18 better) 0.454 / 0.451)**. That is still a statistical tie (the sd of the paired difference is 9.0 two-week, 13.3 five-week), but the sign is stable across every corrected sensitivity and agrees with the engine's own mechanical choice. The earlier statement that "waiting is worth a positive amount on 0 of 9 bases" is **retracted**.

## 1. Exact reconciliation (published simulation, n = 20,000, seed 18, reproduced to the third decimal)

| | forecast GW18 | forecast GW19 | forecast two-week | simulated two-week | adjustment |
|---|---|---|---|---|---|
| BB18, no transfers | 68.804 | 57.528 | 126.332 | 125.811 | −0.521 |
| Roll + BB19 | 55.849 | 71.091 | 126.940 | 124.864 | −2.076 |
| relative (BB19 − BB18) | | | +0.608 | −0.947 | **−1.555** (the 1.65 in the question comes from rounding to 126.30 and 127.00) |

Shapley attribution of the −1.555 over the three risk factors (order-averaged, all 7 factorial runs):

| Component | BB18 | BB19 | relative (BB19 − BB18) |
|---|---|---|---|
| sampling noise, −2 point floor on draws, XI selection (simulation without any extra risk minus forecast) | +0.248 | +0.266 | +0.018 |
| rotation / start probability | inside both the forecast and every draw (appearance probability from expected minutes): the no-extras simulation reproduces the forecasts, so **no adjustment** | | 0.000 |
| extra injuries in GW19 (2.5% unflagged, official chance for flagged) | −0.334 | −1.113 | −0.779 |
| yellow-card bans (booked in GW18, out in GW19) | −0.732 | −3.029 | −2.297 |
| best GW19 response with the free transfers left (future transfers) | +0.298 | +1.801 | +1.502 |
| automatic substitutions and vice-captain cover | **not modelled in the pack's simulation** (omission, not an adjustment) | | |
| planned GW19 moves (BB18: Silva, Wirtz out for Gabriel, Hughes; roll: Wirtz out for Gibbs-White) | in the forecast and in the simulation equally | | 0.000 |

**The omissions and errors, as a bridge from the published difference to the corrected one** (BB19 − BB18, two-week):

| Step | difference | step |
|---|---|---|
| published | −0.947 | |
| + automatic substitutions and vice cover in every week | +0.455 | +1.402 |
| + a booking counts only if the player appears in GW18 | +0.487 | +0.032 |
| + the response uses the plan's own bank after its GW19 moves (was the GW18 bank) | +0.123 | −0.364 |
| + booking rate recalibrated to history (0.158 per appearance) | +0.210 | +0.088 |
| + response search filters replacements for affordability before keeping the top six | **+0.904** | +0.694 |

(The order matters for the steps; the total correction is +1.851. The first step is verified independently: with no extra risk the simulation with autosubs gives BB19 − BB18 = +1.039 against the engine's deterministic autosub-aware forecast gap of +1.11 (131.26 vs 132.37).) Reason for the first step: the pack's table mixed bases. Its "net Bench Boost value" (basis A, +1.01) is substitution-aware, but its simulation was not, so the "risk side" of −1.56 contained about 1.0 point that is only the missing bench cover.

## 2. Is suspension risk counted twice?

* **Between the waiting table and the simulation: no.** The table adds s × (forecast gap) to a risk side taken once from the simulation; bans enter once. But the risk side was computed in a world without autosubs and subtracted from an autosub-aware gap (inconsistent bases, section 1).
* **Between the simulation and the forecast: partly, in the direction that hurts waiting.** The forecast's expected minutes already contain the historical average of absences (including bans, rough estimate about 1% of regular player-matches) and the simulation then layers explicit bans (about 14% per at-risk player) and a flat 2.5% injury on top. The 'availability held at forecast' variant (all explicit risk replaces baseline absence instead of adding to it) is the upper bound for this effect and moves the two-week difference to **+2.67**. The true double count is far smaller than that bound (the baseline suspension rate is about 1%, against 14%), so the corrected +0.90 is conservative on this point.
* **Booking independent of playing**: the published draw booked a player whether or not he appeared in GW18 (effect +0.03 when fixed).
* **Not modelled**: straight reds (0.4% per appearance as a sensitivity: −0.02), and bookings of replacement players (response never buying a player himself on four cautions: −0.07).

## 3. The 67%, explained

P(at least one of five booked) = 1 − Π(1 − p_i) = 1 − 0.786 × 0.801 × 0.808 × 0.808 × 0.808 = **0.668**, from the engine's per-appearance rate p = (yellows + 12 × 0.13)/(appearances + 12) (prior: 12 pseudo-appearances at the league rate 0.13):

| Player | yellows | appearances | raw rate | shrunk p | P(appears GW18) | p × P(appears) |
|---|---|---|---|---|---|---|
| Hume (SUN) | 4 | 14 | 0.286 | 0.214 | 0.908 | 0.194 |
| B.Fernandes (MUN) | 4 | 16 | 0.250 | 0.199 | 0.908 | 0.181 |
| Silva (BOU) | 4 | 17 | 0.235 | 0.192 | 0.908 | 0.174 |
| De Cuyper (BHA) | 4 | 17 | 0.235 | 0.192 | 0.840 | 0.161 |
| Groß (BHA) | 4 | 17 | 0.235 | 0.192 | 0.908 | 0.174 |

Problems found: (i) the per-appearance rate was applied per match without multiplying by the chance of appearing (0.84-0.91): the conditional version gives 0.622. (ii) **It does not predict.** Historical check on every player-appearance with four cautions in 2023-24, 2024-25 and 2025-26 (n = 2,513): predicted 0.202, actual booked **0.158** (ratio 0.78; by season 0.167, 0.160, 0.147; 2026-27 so far 0.136 on 44). Splitting by predicted rate the actual rate is flat (0.137, 0.172, 0.145, 0.155 for predicted 0.151, 0.196, 0.242, 0.338; OLS slope −0.01): the player-specific shrinkage carries no information, and players one booking from a ban appear to be booked less than average. (iii) The best estimate is a flat 0.158 per appearance, i.e. 0.144 per match after the chance of appearing, giving **P(at least one booked) = 0.533** (0.513-0.552 over the standard error). (iv) Independence: teammates in the same match (De Cuyper and Groß, BHA at Spurs) with a Gaussian copula correlation of 0.3 change P(≥1) from 0.669 to 0.655: negligible; the other three are in different matches. (v) Expected minutes enter only through P(appears). The sample-size caveat is the history (2,513 appearances, se 0.007), not the current players (14-17 appearances each, which is why the shrinkage exists and also why it adds nothing).

## 4. Distribution of the number of suspensions for GW19 (current squad, five at risk)

| Number banned | 0 | 1 | 2 | 3 | 4 | 5 | P(≥1) | P(≥2) | mean |
|---|---|---|---|---|---|---|---|---|---|
| engine rate (published) | 0.332 | 0.410 | 0.202 | 0.050 | 0.006 | 0.000 | 0.668 | 0.258 | 0.99 |
| engine rate × P(appears) | 0.378 | 0.406 | 0.174 | 0.037 | 0.004 | 0.000 | 0.622 | 0.216 | 0.88 |
| **calibrated 0.158 × P(appears)** | **0.467** | **0.384** | **0.126** | **0.021** | **0.002** | 0.000 | **0.533** | **0.149** | **0.71** |
| engine rate × 0.5 | 0.594 | 0.326 | 0.072 | 0.008 | 0.000 | 0.000 | 0.406 | 0.080 | 0.49 |
| engine rate × 1.5 | 0.172 | 0.363 | 0.306 | 0.129 | 0.027 | 0.002 | 0.828 | 0.465 | 1.48 |

(The BB18 strategy sells Silva in its own GW19 plan, so four players are at risk in its tree.)

## 5. The GW19 response tree, verified

Every scenario's response was re-checked independently (15 players, 2/5/5/3 by position, at most three per club, funds = bank + actual selling prices of the sold players − market prices of the bought, each buy available, no hit): all LEGAL, with the plan's own bank (roll £0.0m after Wirtz → Gibbs-White, two free transfers left; BB18 £0.7m after Silva, Wirtz → Gabriel, Hughes, **one** free transfer left). Examples (roll + BB19): Fernandes banned: sell £11.7m, buy Wirtz £8.1m (bank £0.0m → £3.6m, +4.36); Hume banned: sell £4.1m, buy Egan £3.9m (+3.31); Silva banned: sell £5.3m, buy Mukiele £5.3m (+3.89); Fernandes and Hume banned: Ødegaard £6.8m and Gabriel £8.4m for £11.7m and £4.1m (+9.24). **Defect found:** `suspension_tree.best_response` keeps the top six replacements by expected points before testing affordability (its docstring says 'affordable'), so with a bank of £0.0m cheap enablers are never considered: the deployed tree returned 'no response' for Hume; the corrected search finds Hume → Egan. This understates the BB19 response (mean gain 2.85 vs 3.54) and not BB18's (0.56). The deployed tree is used by the run's own suspension-response section and review; it is **not** changed during the freeze.

## 6. Two-week simulation against five-week forecasts (disclosure) and the extension

The pack's simulation is two-week by construction (bookings in GW18 ban in GW19; the response is a GW19 action). The pack's five-week forecasts are plan values with no simulation. They are not the same quantity, and the 'risk side' was taken from the two-week world and subtracted from five-week gaps on bases B and C. No validated multi-week simulation exists. As a bridge I extended the simulation through GW22 using each plan's own planned squads, XIs and captains in GW20-22 (autosubs on, planned hits charged, no further bans or injuries, no re-optimisation of later transfers): the extension is **not validated**. Result: published-style −1.91 (BB18 ahead), **corrected +1.61 (waiting ahead)**; the five-week forecast gap (autosub-aware) is +1.74.

## 7. Paired difference distribution, BB19 minus BB18 (positive = waiting better), n = 20,000

| | mean (se) | median (se) | sd | 5th pct (se) | 95th pct (se) | P(BB18 better) (se) | expected regret: choose BB18 / BB19 |
|---|---|---|---|---|---|---|---|
| published two-week | −0.947 (0.061) | −0.954 (0.072) | 8.68 | −15.37 (0.11) | +13.22 (0.17) | 0.544 (0.003) | 3.01 / 3.96 |
| **corrected two-week** | **+0.904 (0.064)** | +0.997 (0.082) | 9.02 | −14.21 (0.14) | +15.55 (0.13) | **0.454 (0.003)** | **4.06 / 3.16** |
| corrected five-week | +1.606 (0.094) | +1.674 (0.124) | 13.25 | −20.57 (0.22) | +23.29 (0.21) | 0.451 (0.004) | 6.12 / 4.51 |

Standard errors are simulation sampling error only (200 bootstrap resamples for the quantiles). **Model uncertainty is a different and much larger thing**: the two-week mean ranges from −0.95 (published model) to +2.67 (extreme double-count bound) across defensible variants, about 60 times the sampling error; the forecast gap itself is uncertain (validated shrinkage 0.37, 95% interval −0.21 to 1.07, which maps the corrected two-week difference to −0.35 to +0.98 at the interval ends); and the sd of 9 is the irreducible outcome variance: the corrected edge is about 0.1 sd. The engines' own two-week plan-value gaps (fixture-aware engines): control +0.61, D4 +1.15, structural +1.72, D5 +1.16, A1 +0.82, D6 +0.94, average +0.88, consensus +0.42; ridge −0.41 (ridge is fixture-blind and cannot see the GW18/GW19 fixture difference, by design). Five-week plan-value gaps are mixed (−1.64 to +1.05).

## 8. Sensitivity (corrected model; BB19 − BB18, two-week; P(BB18 better))

| Variant | difference | P(BB18 better) |
|---|---|---|
| corrected base | +0.904 | 0.454 |
| booking rate per appearance 0.10 / 0.20 / 0.25 | +0.978 / +0.822 / +0.643 | 0.453 / 0.456 / 0.465 |
| unflagged injury 0% / 5% | +0.942 / +0.836 | 0.452 / 0.457 |
| all appearance probabilities ×0.93 / ×1.04 | +1.681 / +0.455 | 0.418 / 0.480 |
| minutes challenger M1 ratios on appearance and expected points | +0.593 | 0.467 |
| straight reds 0.4% | +0.889 | 0.455 |
| response with 1 / 2 / 3 free transfers | +0.155 / +0.575 / +0.724 | 0.490 / 0.469 / 0.462 |
| response never buys a player on four cautions | +0.837 | 0.458 |
| that, plus 5% injury and 0.25 bookings (pessimistic for waiting) | +0.498 | 0.470 |
| availability held at forecast (double-count bound) | +2.674 | 0.380 |

**Shrinkage and free-transfer value.** Waiting is worth Δ(s) = s × (forecast gap +1.039) + (risk side −0.135): −0.135 at s = 0, +0.073 at 0.2, **+0.250 at the validated 0.37**, +0.488 at 0.6, +0.904 at 1 (five-week: −0.135, +0.213, +0.509, +0.910, +1.606); break-even s = 0.13 (0.08 five-week). Free transfers at the start of GW20 are 1.50 for BB18 and 2.09 for roll + BB19 (+0.59 for waiting); at a value of v per banked transfer waiting gains a further 0.59 v (v = 1: +0.84 at s = 0.37; the engine's heuristic is 1.5, never validated against realised points: Stage 3 found no setting beating the defaults). **In the corrected model BB18 is better only if the forecast gap is shrunk below s = 0.13, and then by at most 0.14; across the sensitivities waiting is better by +0.16 to +2.67.**

## 9. Why the main review and the equal review disagree

Same code, different comparator. The main review compares the recommendation (roll + BB19, pure GW18-22 294.033) with the **objective runner-up**, 'Bench Boost with 1 transfer (BB18)', pure 293.208: lead +0.83, so the curse check is **ok**; model agreement is 3 of 4 units, so **warn**; one core warn is not enough for low confidence (the rule: low if any core fail, two core warns or four warns), so the label is **medium**. The equal review of the same plan compares it with the **best other plan by pure points**, 'no chip, 2 transfers' (295.085): lead −1.05, so the curse check **fails**, model agreement against that plan **fails**, and a core fail makes the label **low**. The equal review's comparator is closer to the definition of the curse check; the main review's is a presentation choice.

## 10. Availability of all fifteen (official data 12:52 UTC)

All fifteen: status available, chance 100% or no flag, nobody suspended (status 's' on none). GW18 fixtures: LEE (A at Hull), BOU (A at Palace), BHA (A at Tottenham), LIV (A at Villa), MCI (A at Everton), MUN (H v Sunderland), NEW (H v Forest), TOT (H v Brighton), AVL (H v Liverpool), SUN (A at United). Appearance probability from expected minutes, start probability (model / M1):

| Player | xMins | P(start) model | P(start) M1 | P(any appearance) | xP |
|---|---|---|---|---|---|
| Trafford | 83.9 | 0.95 | 0.92 | 0.904 | 3.57 |
| Silva | 83.9 | 0.95 | 0.91 | 0.908 | 3.96 |
| De Cuyper | 78.0 | 0.95 | 0.96 | 0.840 | 4.49 |
| Muharemović | 83.9 | 0.95 | 0.93 | 0.908 | 3.91 |
| Wirtz | 67.1 | **0.77** | **0.88** | 0.826 | 3.87 |
| Groß | 83.3 | 0.95 | 0.96 | 0.908 | 4.09 |
| B.Fernandes | 83.8 | 0.95 | 0.92 | 0.908 | 5.83 |
| Barnes | 82.0 | 0.95 | 0.92 | 0.902 | 4.45 |
| Gomez | 77.8 | 0.95 | 0.87 | 0.837 | 3.76 |
| Calvert-Lewin | 82.3 | 0.95 | 0.94 | 0.907 | 4.30 |
| Haaland | 83.6 | 0.95 | 0.95 | 0.908 | 6.54 |
| Kinsky | 83.9 | 0.95 | 0.93 | 0.904 | 3.05 |
| N.Jackson | 76.1 | 0.95 | 0.89 | 0.836 | 4.31 |
| Hume | 83.1 | 0.95 | 0.90 | 0.908 | 3.24 |
| O'Nien | 79.4 | 0.91 | 0.84 | 0.862 | 2.91 |

P(all fifteen appear) = 0.157; expected number not appearing 1.73 (the same in either week). The model's start probability is optimistic for regulars (validated: predicted 0.945, actual 0.829); the minutes challenger corrects this and only disagrees materially on Wirtz.

## 11. Captaincy: Haaland against B.Fernandes (separate matches, independent)

Haaland E[points] 6.54, appearance 0.908; Fernandes 5.84, 0.908. With the vice-captain taking over when the captain does not appear: captain Haaland / vice Fernandes 14.15, the reverse 12.89, difference **+1.27 (se 0.014)**, P(Haaland as captain gives more) 0.463 (sd of the difference 9.0: the mean edge comes from Haaland's upside). Under M1: +1.22. Sensitivity: Haaland appearance 0.80: +2.54; Haaland expected points 10% lower: +0.09; **20% lower with appearance 0.85: −0.37**. The captaincy edge survives a 10% haircut to Haaland's forecast and reverses at 20%. Fixtures: Everton v City Tue 29 Dec 20:15 UTC; United v Sunderland Wed 30 Dec 19:30 UTC (Fernandes, Hume and O'Nien are in the same match: correlation not modelled).

## 12. Does any single transfer justify a free transfer?

Wirtz → Gibbs-White (the only single transfer the engine ever chooses): BB18 + the transfer: +0.87 two-week (se 0.05, P 0.545), +1.57 five-week (P 0.551), sd of the difference 7.6 / 12.3; under M1 five-week +0.92. Moving the same transfer from GW19 (where the roll plan makes it anyway) to GW18 for the BB19 plan: **+0.105 (se 0.027), P 0.498: nothing**. Two transfers with BB19 are −1.6 (two-week). A banked free transfer is worth 0.5-1.5 by the engine's own heuristic, the premise (Wirtz starts 77%) is disputed by M1 (88%), and the edge is 0.1 sd: **no single transfer is robust enough; keep the free transfers.**

## 13. The strongest mathematical arguments

*Against Bench Boost now (for waiting):* the engine's autosub-aware forecast gap is +1.04 two-week (+1.74 five-week), eight of eight fixture-aware engines agree in sign on the two-week plan-value gap (+0.4 to +1.7; ridge, which cannot see fixtures, is −0.4), the corrected paired simulation gives +0.90 / +1.61, expected regret favours waiting (3.16 vs 4.06), waiting leaves 0.6 more free transfers, and the pack's risk estimate of −1.56 was inflated by the omitted bench cover, the response-search truncation, a stale bank and an overstated booking rate. *For Bench Boost now:* the difference is about 0.1 standard deviation (P(BB18 better) 0.45, the lower five percent of the paired difference is −14 points), the shrinkage that the data support for forecast gaps between weeks is only 0.37 (95% interval −0.21 to 1.07: at s = 0 waiting loses 0.14), the response value of waiting (+3.5 points) rests on unvalidated booking, injury and response assumptions while BB18 depends little on them, and waiting needs action on New Year's Day (Fri 1 Jan 18:30 UTC deadline) with the chip lost if missed.

## 14. Minutes challenger (shadow) as an independent check

Recorded in the run: same XI value ordering and captain (Haaland); XI value 55.85 (model) vs 55.56; bench 12.96 vs 12.23; P(all XI start) 0.459 vs 0.429; the only material disagreement is Wirtz (0.77 vs 0.88). Re-running the corrected simulation with M1 ratios on appearance probability and expected points (GW19 uses the GW18 ratios: an approximation): waiting +0.59 (P(BB18 better) 0.467), five-week unchanged in sign. M1 therefore **corroborates the corrected conclusion and does not support the one-transfer plans**. M1 remains shadow-only; nothing here changes any forecast.

## 15. 16:00 refresh and the exact final decision

The owner asked not to wait for 16:00 and to assume nothing changes. A read-only refresh of the official data at **14:50 UTC** found **no change for any of the 15 squad players or the plan players** (status, chance of playing, news, price, cautions) since the 12:52 data; the only league-wide changes were two players outside the squad (Palestra, Virgil). The decision below therefore uses the 12:52 engine run (data verified unchanged at 14:50). The one-shot job for 16:00 (`com.elitefpl.gw18.check1600`) remains scheduled and will write a check pack to `~/elite-fpl-evidence/gw18/`; it was not awaited. If it shows a new flag on a starter, the first-line rule stands: re-run and re-decide.

**FINAL DECISION (mechanical, challenger and final judgement now agree):** no chip this gameweek; **no transfers** (keep the free transfers); Bench Boost in GW19.
* XI (3-4-3): Trafford; De Cuyper, Silva, Muharemović; B.Fernandes, Barnes, Groß, Wirtz; Haaland (C), N.Jackson, Calvert-Lewin. Vice-captain B.Fernandes. Bench in order: Kinsky, Gomez, Hume, O'Nien. (Against the saved team: N.Jackson in for Gomez.)
* Bank £0.1m; free transfers 2 now (derived: confirm), 3 at the GW19 deadline.
* Expected points: GW18 55.85 (59.73 with automatic substitutions), GW19 71.09 with the Bench Boost, GW18-19 126.94, GW18-20 182.05, GW18-22 294.03, squad held to GW27 577.57.
* Strongest alternative: Bench Boost now with no transfers: 68.80 / 57.53 / 126.33 / 294.39; corrected paired difference in favour of the roll +0.90 two-week (P(BB18 better) 0.454), +1.61 five-week. **Effectively tied (the edge is about 0.1 standard deviation).** Reason for selecting the roll: the corrected simulation, the engine's autosub-aware forecast, the engine objective and the mechanical recommendation all point the same way; every corrected sensitivity favours it; it keeps the free transfers and the response option; the cost of being wrong is at most about 0.14 points at zero shrinkage.
* Confidence: low.

## Report deficiencies added by this audit (fix after GW18)

1. `scripts/v10/gw18_bb_study.py`: simulation has no autosubs/vice cover, uses a stale bank, a mis-scaled booking rate, and mixes bases in the waiting table.
2. `engine/suspension_tree.best_response`: affordability filter after the top-n cut (docstring says before); response understated whenever the bank is tight.
3. `engine/investigate.suspension_exposure`: per-player booking rates carry no information (history); a flat 0.158 per appearance is better calibrated; probability not multiplied by P(appears).
4. The pack's decision summary gave no reconciliation of plan-level, objective and simulation rankings (the sign flipped between them).
5. The FT value (1.5) in the objective decides the mechanical pick; unvalidated.
