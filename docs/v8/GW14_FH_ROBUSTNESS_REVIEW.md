# GW14 Free Hit: robustness review and final team (2026-12-05, 06:25 UTC, deadline 11:00 UTC)

Written for the account owner. Nothing was executed on any FPL account. No pipeline was rerun and no code was changed: saved forecasts of the 23:26:40 UTC freeze, the archived history, the saved H2 chip-study plans and the existing solver on live prices. The automatic-substitution figures are my own light model on saved forecasts (see section 5), not the pipeline.

## 1. Decision
* **Play the Free Hit in GW14** (unchanged). **Squad changed from the earlier "A" to "V"** (Verbruggen/Gibbs-White variant), a modest and statistically indistinguishable change (section 5).
* The Free Hit squad is rented for one gameweek. De Cuyper, Tavernier, Evanilson and Verbruggen stay in your permanent squad and are back in GW15 (saved free transfers are retained after a Free Hit or Wildcard: officially stated, see section 10). Choosing between Free Hit squads changes **only the GW14 score**: the GW15-onward path is identical whichever squad is chosen.

## 2. Final team (live prices checked 06:23 UTC; every player status "a", no news flags)
| Slot | Player | Club | Pos | Now £m | Charged £m | Owned | GW14 | xMins |
|---|---|---|---|---|---|---|---|---|
| XI | Verbruggen | BHA | GK | 4.8 | 4.7 | yes | NFO (A) | 84 |
| XI | Hill | BOU | DEF | 5.8 | 5.8 | no | HUL (H) | 84 |
| XI | Muharemović | LEE | DEF | 5.3 | 5.3 | no | IPS (H) | 84 |
| XI | Silva | BOU | DEF | 5.2 | 5.2 | no | HUL (H) | 84 |
| XI | B.Fernandes (C) | MUN | MID | 11.6 | 11.6 | no | COV (H) | 84 |
| XI | Barnes | NEW | MID | 6.3 | 6.2 | yes | SUN (H) | 83 |
| XI | Wirtz | LIV | MID | 7.9 | 7.7 | yes | CHE (A) | 79 |
| XI | Gibbs-White | NFO | MID | 7.9 | 7.9 | yes | BHA (H) | 84 |
| XI | Haaland (VC) | MCI | FWD | 15.7 | 15.6 | yes | BRE (A) | 83 |
| XI | Calvert-Lewin | LEE | FWD | 6.2 | 6.1 | yes | IPS (H) | 81 |
| XI | N.Jackson | AVL | FWD | 7.2 | 7.2 | no | CRY (H) | 76 |
| Bench 1 | Dubravka | TOT | GK | 3.8 | 3.8 | no | ARS (H) | 1 |
| Bench 2 | Justin | LEE | DEF | 4.6 | 4.6 | no | IPS (H) | 79 |
| Bench 3 | Diop | IPS | DEF | 3.8 | 3.8 | yes | LEE (A) | 84 |
| Bench 4 | Hughes (Crystal Palace) | CRY | MID | 4.2 | 4.2 | no | AVL (A) | 5 |

Formation 3-4-3. Total charged £99.7m against a budget of £99.7m (selling value £97.3m + bank £2.4m): **zero slack**. 2 GK, 5 DEF, 5 MID, 3 FWD; three Leeds players (the maximum). You keep 7 of your 15 (Verbruggen, Diop, Wirtz, Gibbs-White, Barnes, Calvert-Lewin, Haaland); out for the week: Kinsky, Gabriel, Thomas, De Cuyper, Van Hecke, Tavernier, Gomez, Evanilson; in: Hill, Muharemović, Silva, Justin, Dubravka, B.Fernandes, Hughes, N.Jackson. Do not remove and re-add a retained player (the app may re-price him at the current price). If the app shows you short of budget, use the fallback ladder in section 10 (it replaces my earlier Mykolenko suggestion). Prices change next at about 01:30 UTC on 6 December, after the deadline.

Expected GW14 points (captain B.Fernandes): without automatic substitutions control 56.0, D4 58.1, average 57.1 (structural 60.8, ridge 51.2). With automatic substitutions modelled: control 60.1, D4 63.4, average 61.7 (60.1, 63.4 at the archive no-play rate; 58.3, 61.2 if the no-play risk is halved).

## 3. Why the "removals" are not a forecasting artefact (archive tests, 36,331 player-gameweeks, GW6+, three seasons, block bootstrap by gameweek)
| Concern | Result |
|---|---|
| Fixture difficulty overweighted | No. Coefficient of realised points on fixture favourability, given the forecast: +1.57 per unit clean-sheet probability [0.83, 2.26] for defenders/keepers and +0.64 per unit attacking multiplier [0.44, 0.81] for MID/FWD (about +0.17 points per standard deviation). The forecast slightly *under*-weights fixtures. |
| Cheap players overvalued | No. Residual (actual minus forecast) +0.03 (<=4.5m), +0.12 [0.07, 0.16] (4.5-5.5m), +0.12 (5.5-7m). Top-20 cheap outfield "value picks" each gameweek: forecast 3.28, actual 3.70 (under-forecast 0.42 [0.24, 0.62]), so no winner's curse. |
| Established players undervalued | No evidence. Residual by season minutes share: +0.14 [0.09, 0.19] (<25%), +0.10 (25-50%), +0.06 (50-75%), +0.06 [-0.01, 0.13] (>75%). Premium top-10 per gameweek: forecast 4.89, actual 4.85. |
| Minutes of regulars overestimated | The minutes model over-states regulars by 5-7 minutes and under-states rarely used players by 6, but points are not biased by it. |
| Ensemble blend (0.5 structural / 0.5 ridge) | Data-optimal structural weight 0.45 [0.38, 0.53]; for MIDs 0.38 [0.27, 0.49]. |
| False precision | RMSE 2.72 per player-gameweek; the difference between two squads that differ in 4-5 starters has a standard deviation of 6-9 points, so xP gaps of 0.1-0.8 are not resolvable. Normal-approximation P(original beats retain-four) = 0.54. |
| Role improvements, penalty/set-piece changes | Not testable from the archive; Stage 8 W2 is the planned test. Limitation. |

Player-level (production/structural/ridge/D4 GW14 xP): the structural model drives the cheap defenders (Hill 5.02/3.85/4.60, Silva 5.01/3.37/4.46, Muharemović 5.02/3.38/4.57; home against weak sides) and B.Fernandes (6.45 structural, 4.95 ridge, 6.00 D4) and N.Jackson (5.33/3.54/5.03). The outgoing players are valued the same by both models (De Cuyper 3.91/4.20, Gibbs-White 4.36/4.45, Evanilson 3.96/4.25), so they are not "cut by a form model": they are simply not better than the alternatives per pound. Tavernier has the real concern (expected minutes 68, start probability 0.76).

## 4. Squad comparison, GW14 only (the Free Hit squad is temporary)
Expected points, best XI and captain chosen under each engine; "auto-sub" = my model of automatic substitutions (section 5).
| Squad | Control | D4 | Avg | Cons3 | Struct | Ridge | Auto-sub control / D4 | Auto-sub, half no-play risk |
|---|---|---|---|---|---|---|---|---|
| A original (control optimum) | 56.37 | 58.36 | 57.30 | 55.35 | 61.84 | 51.86 | 59.87 / 63.00 | 58.25 / 61.05 |
| G combined avg(ctrl,D4), keeps Gibbs-White (+Muharemović, O'Nien; -Justin, Gabriel, Ahoka) | 56.34 | 58.60 | 57.41 | 55.49 | 61.58 | 52.06 | 59.82 / 63.29 | 58.20 / 61.27 |
| **V three-model avg(ctrl,D4,ridge), keeps Verbruggen (+Verbruggen, Muharemović, Gibbs-White, Diop; -Trafford, Gabriel, Thomas, Ahoka)** | 56.15 | 58.11 | 57.07 | 55.39 | 61.09 | 52.44 | **60.20 / 63.36** | **58.40 / 61.22** |
| Retain De Cuyper, Tavernier, Evanilson, Verbruggen (control) | 55.53 | 56.94 | 56.17 | 55.05 | 58.81 | 53.60 | 60.48 / 63.55 | 58.05 / 60.54 |
| D4 optimum (Manzambi, Petrović, Thiaw, O'Nien) | 55.82 | 58.54 | 57.12 | 54.84 | 61.89 | 50.88 | 60.33 / 65.03 | 58.27 / 62.23 |
| Current squad, no chip, roll the free transfer | 53.81 | 53.04 | | | | | 58.60 / 59.42 | 56.26 / 56.43 |
| Current squad, best normal move (Van Hecke to Hill) | 54.51 | 54.28 | | | | | 59.24 / 60.61 | 56.92 / 57.65 |

Differences among A, G and V are at most about 0.4 points on any engine: **no squad is distinguishable from another** (paired standard error of the model 0.03-0.05, per-gameweek standard deviation of the differences 2-4). V is selected because (a) it is the consensus optimum of three models, which limits optimiser's-curse bias, (b) it is best of the three on the substitution-aware value under both no-play assumptions (+0.35 against A at the archive rate, +0.15 at half the rate), (c) it keeps two established players (Verbruggen, Gibbs-White) and drops the least established one (Ahoka, 3 starts), its bench has two reliable outfield substitutes (Justin 79, Diop 84 expected minutes). Costs: 0.2-0.25 lower on the three plain-forecast engines, 0.75 lower on the pure structural model. The D4-optimum squad scores highest under D4 and substitution-aware, but its edge is D4-specific (+0.46 / +0.02 under control at full / half risk) and it is the squad that D4's own forecast selected (optimiser's curse), so it is not adopted. Retaining the four players is only favoured by the pure form (ridge) model (+1.7) and by the substitution model at the full no-play rate (bench depth); at half the rate it is 0.2 below the original.

## 5. Automatic substitutions and reliable minutes (method and limits)
Each player's probability of any minutes is calibrated on the archive from expected minutes (separately for goalkeepers and outfield players, 3 seasons); points when playing = forecast divided by that probability (capped); independent appearances (no correlation between teammates, a simplification); FPL rules (GK1/GK2; outfield bench in priority order; at least 3 DEF, 2 MID, 1 FWD; vice-captain takes the armband if the captain plays no minutes); 6,000 paired scenarios, the same draws for every squad. The no-plays risk for nailed starters in the archive is about 9%, which implies about 1.2 starters missing per squad and an automatic-substitution gain of 3-4 points; this probably overstates it (it includes players whose expected minutes were mis-forecast), so every comparison is repeated with half the no-play risk (gain 1.7-2.2). The ordering of A/G/V is the same sign at both, the size is not. The calibration was built for the control minutes model; the D4 column uses D4's minutes with the same calibration, less reliable. Previously I used the structural simulator for this; its calibrated variant is inconsistent in sign, so I did not use it here.

Reliability: in V, all 11 starters have expected minutes of at least 76 (mean 82); probability that all 11 play 0.29 (control) against 0.28 for A.

## 6. Chip and horizon (H2 fixed-schedule plans; objective includes heuristic terms, lineup sums do not)
FH-first and no-chip plans reach **the identical squad (and 4 free transfers) at the end of GW19** under both engines, because both play the Wildcard in GW16 from the same permanent squad. All four first-half chips are spent by GW19 in every plan (first-half chips expire at the GW19 deadline; the second-half set is fresh and unaffected by this decision). So the Free Hit choice changes nothing after GW19, apart from the option of waiting.
| Horizon (lineup xP, GW14 = squad V) | FH14 control | no chip control | difference | FH14 D4 | no chip D4 | Wildcard-14 D4 | FH minus none (D4) | FH minus WC14 (D4) |
|---|---|---|---|---|---|---|---|---|
| GW14 | 56.03 | 53.81 | +2.22 | 58.11 | 53.04 | 55.87 | +5.07 | +2.24 |
| GW14-16 | 173.45 | 167.15 | +6.30 | 175.98 | 167.56 | 185.00 | +8.42 | -9.02 |
| GW14-19 (all chips spent) | 352.82 | 352.51 | **+0.31** | 352.18 | 349.42 | 352.12 | **+2.76** | +0.06 |
| GW14-24 (saved forecasts, end squad held, no transfers) | 620.74 | 620.43 | +0.31 | 620.70 | 617.94 | 619.46 | +2.76 | **+1.24** |
Intermediate horizons favour the plan that spends its big chip earlier (the Wildcard-14 plan plays Bench Boost in GW16), so only GW14-19 and later are fair comparisons. Solver objectives GW14-19 (original squad A): control FH 369.62, WC 369.60, none 368.73; D4 FH 369.35, WC 368.57, none 366.07 (upper bounds leave Wildcard unresolved under control; D4 puts FH 0.78 ahead of Wildcard and 3.28 ahead of none).
* **GW25-38 (no forecasts exist; scenarios):** FH versus none: no state difference at GW20, so the advantage is unchanged (+0.3 control, +2.8 D4); what it does not capture is the option value of holding the Free Hit for a chip week that appears between GW15 and GW19; break-even is the probability that a materially better Free-Hit week (+10-20 points) appears in GW15-19: about 2-3% if the control engine is right, 14-28% if D4 is right (the fixture list for GW15-19 is already known, which argues for the low end; I cannot estimate it). Wildcard-14 versus FH under D4: end squad worth -0.24 points per gameweek over GW20-24; if that persists 0%, 50% or 100% over GW25-38 the Wildcard trails by 1.2, 2.9 or 4.5 points through GW38. Control Wildcard-14 continuation is not available (the earlier file stored no per-week plan): at the objective level it ties with FH.
* Free-transfer accounting: FH-first keeps 1 free transfer into GW15 (no accrual); none rolls to 2; both plans arrive at 4 free transfers in GW19. This is already in the solver objective.

## 7. Plan after the Free Hit (both engines, illustrative; re-planned weekly)
GW15 Triple Captain on Haaland with the permanent squad (no transfer, 1 free transfer banked), GW16 Wildcard (control plan sells Kinsky, Verbruggen, Diop, Thomas, Van Hecke, Tavernier for Trafford, Hill, Groß, Tzolakis, Justin, Ajer), GW17-18 normal weeks, GW19 Bench Boost; no hits planned.

## 8. Strongest alternatives
* Same chip, original squad A: about 0.35 lower on the substitution-aware average of control and D4 (0.2 higher on plain control); indistinguishable.
* Different chip: Wildcard in GW14 (tie under control at the objective level; 0.8 lower objective and 1.2 lower through GW24 under D4; irreversible); no chip (0.3 lower under control, 2.8 lower under D4 over GW14-19, plus the option value).

## 9. Limitations
Forecasts frozen at 23:26 UTC; live status and price flags re-checked at 06:23 UTC (none) but injury/line-up news after the freeze is not in the forecasts. (Superseded: the retained free transfer after a Free Hit or Wildcard IS officially stated, section 10.) Substitution model: independent appearances, calibrated probabilities (section 5). Control Wildcard continuation unavailable. Nothing after GW24 is forecast.

Files: docs/v8/stage8/gw14_alt_squads.json, gw14_autosub_squads_dnp1.0.json, gw14_autosub_squads_dnp0.5.json, gw14_final_configs.json, gw14_autosub_chip_compare.json, gw14_horizon_plans.json, gw14_player_comparison.json.

## 10. Final verification before submitting (2026-12-05 06:33-06:50 UTC)
**Prices.** Exact arithmetic at live prices (tenths of £m): retained players are charged at selling price (derived with the official rule, 50% of any rise, rounded down: Verbruggen 4.7, Barnes 6.2, Wirtz 7.7, Gibbs-White 7.9, Haaland 15.6, Calvert-Lewin 6.1, Diop 3.8 = 52.0), the eight new players at the current price (Hill 5.8, Muharemović 5.3, Silva 5.2, B.Fernandes 11.6, N.Jackson 7.2, Dubravka 3.8, Justin 4.6, Hughes (CRY) 4.2 = 47.7); 52.0 + 47.7 = 99.7. Running total 4.7, 10.5, 15.8, 21.0, 32.6, 38.8, 46.5, 54.4, 70.0, 76.1, 83.3, 87.1, 91.7, 95.5, 99.7. Budget = selling values of the current 15 (97.3) + bank (2.4, equal to the official last-deadline bank) = 99.7. **Slack 0.0.** A total of 99.9 cannot be reproduced from these prices; the two natural wrong totals are 100.3 (every player at the current price) and 99.9 (any two retained players at the current price, for example Barnes 6.3 and Verbruggen 4.8, or Wirtz 7.9 alone). The official FAQ budget wording: "When using a Wildcard, you must remain within your current budget" (the Free Hit uses the same budget). Limits of the check: selling prices cannot be read from the public endpoints (only the authenticated my-team page shows them), so they are derived from exact purchase prices; the replayed bank equals the official bank, which validates the transfer ledger, not each selling price.
**If the app says you are over budget** (squad otherwise unchanged; only the first bench defender changes; expected points on my substitution-aware metric, mean of control and D4, V = 61.78 at the archive no-play rate, 59.81 at half):
| Short by | Swap | Cost after | Impact |
|---|---|---|---|
| up to 0.2 | Justin (LEE 4.6) to Pau (AVL DEF 4.4) | 99.5 | 61.04 / 59.34 (-0.7 / -0.5); starting XI and captain unchanged |
| up to 0.3 | Justin to F.Kadıoğlu (BHA DEF 4.3) | 99.4 | 60.77 / 59.17 (-1.0 / -0.6) |
| up to 0.6 | Justin to Thomas (COV DEF 4.0, you own him) | 99.1 | 60.96 / 59.30 (-0.8 / -0.5) |
Alternative that rebuilds more (the three-model optimum under the smaller budget; short by 0.1: De Cuyper, Evanilson, Thomas, Ahoka in; Silva, N.Jackson, Diop, Hughes out): 61.76 / 59.25, i.e. level with V on the full-risk metric but 0.5 points lower on plain control (55.7 against 56.2) and 1.1 lower on D4; I prefer the one-player swap. File: stage8/gw14_min_swap_fallbacks.json, gw14_budget_ladder.json.
**Free transfers (official text, Premier League pages published 18 May 2026 (Rules, FAQ) and 20 Jul / 3 Dec 2026 (chips)):**
* Rules: "when playing either a Wildcard or your Free Hit chip, any saved free transfers are retained for the following Gameweek. If you had 2 saved free transfers, you will still have 2 saved free transfers the Gameweek after playing the chip."
* FAQ: "When either chip is played, the free transfer received for that Gameweek is used up as part of activating the chip. Any free transfers already saved up from earlier Gameweeks aren't affected and remain available as normal."
* Maximum saved: 5 ("The maximum number of free transfers you can store in any Gameweek is 5"); the 2026/27 article: "You will still be able to roll up to five free transfers" and no December top-up this season (no Africa Cup of Nations).
* Triple Captain: no sentence links it to transfers; it triples the captain's points only. One chip per gameweek; the Free Hit cannot be played in consecutive gameweeks; the first set of chips expires at the GW19 deadline and a second set follows.
* The official pages are no longer silent: my earlier statement ("not officially stated") is superseded. The retained-transfer rule is the one the solver implements (carry the count unchanged through Wildcard and Free Hit weeks: the chip week's own free transfer is used, the one-per-week accrual then lands as usual) and it was the only one of three candidate rules with zero mismatches in 464 manager-weeks (19 decisive; the other two had 5 and 14 misses).
* In the solver (solver.py lines 511-541, 594-596): next week's free transfers = this week's minus transfers counted, plus 1, minus 1 if Wildcard or Free Hit, clamped to 1-5, with Wildcard-week transfers not counted. The saved plans reproduce the official rule exactly: Free Hit first 1, 1, 2, 2, 3, 4 (GW14-19) and no chip 1, 2, 2, 2, 3, 4. Wildcard in GW16 with 2 free transfers leaves 2 for GW17 (1 saved + 1 new); Triple Captain weeks behave as normal weeks. The GW15-38 plan therefore stays valid on this point; nothing changes.
* The free-transfer count for GW14 (1) is derived, not read from your account: your history shows exactly one transfer in each of GW10-13 and 4 free ones in GW9, consistent with 1 available now. Check that the transfers page shows 1 before you activate the chip; the Free Hit uses it up.
**Dates to know.** The live API gives the GW19 deadline as Fri 1 Jan 2027 18:30 UTC and chip windows 2-19 / 20-38. The 2026 articles say Sat 2 Jan 13:30 GMT; the hosted FAQ copy says Tue 30 Dec 18:00 (an out-of-date season). Use the deadline the app shows; plan to finish the first-half chips earlier than the last hour.
