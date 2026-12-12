# GW15 Triple Captain review: is TC in GW15 right, and is Haaland the right target?

*Decision-specific, read-only investigation (2026-12-11, ~20:15 UTC). Written for the account owner, who has to make the GW15 chip call before the 2026-12-12 13:30 UTC deadline. Nothing here changes production code, selection criteria, model weights, solver settings, sealed ledger evidence or the FPL account; the development freeze is respected (all analysis scripts live in the session scratchpad, none in the repository). Evidence base: the sealed GW15 decision stages frozen at 17:12 UTC (control, D4 chip studies; engines; actions; autosub; robust; late news), the frozen FPL cache, the odds file, and the 2023-24..2025-26 forecast archive.*

> **UPDATE 2026-12-11 23:45 UTC:** the full 80-schedule enumeration (control and D4), solver break-even re-runs, the points-versus-utility split and the news check are complete: see **section 12**, which supersedes earlier sections where they differ. Headline: the action is unchanged (Triple Captain on Haaland), but the Wildcard-now plan is nominally ahead of TC15 under control by 0.28-0.66 points, inside the tie tolerance and far inside outcome noise.

## 0. Short answers

| Question | Answer |
|---|---|
| Use TC in GW15? | **Yes, play it (on Haaland), subject to tomorrow's pre-deadline checks.** It is a **small, not a decisive edge**: non-anticipative waiting costs about **0.3 expected ordinary points** (≈5% of Haaland's 6.44), against a standard deviation of the realised difference of 5.6 points (sealed structural ledger) to 7.5 (empirical-outcome simulation). The statistically honest statement is "slightly favoured, not demonstrably superior in realised terms". |
| Is Haaland the best GW15 captain? | **Yes, by expectation, under all nine engines** (lead over the next-best attainable captain, Bruno Fernandes: +0.16 structural … +0.90 ridge, +0.53 control; +0.77 in D6 which uses the betting market). Bruno costs £11.6m and is reachable only with the Wildcard; the best captain you own besides Haaland is Gabriel (4.71). In *realised* points Haaland versus Bruno is close to a coin flip (46% vs 45%, 9% ties in the structural simulation). |
| Is Haaland the best TC opportunity in GW15-19? | **Yes.** GW15 vs CHE (H) is the highest player-week of the window under every engine except ridge, which is flat across weeks by construction (indifferent). Next: Haaland GW16 vs HUL (H) 6.14, GW17 at NEW 6.03, GW18 at EVE 6.00, GW19 vs TOT 5.86; best non-Haaland: Bruno GW15 5.91 (Wildcard only), Bruno GW18 5.73, Gabriel GW19 5.22. |
| Strongest alternative? | **Wildcard in GW15 with TC in GW16 (WC15/TC16/BB19)**, not waiting: control objective 313.07 vs 312.79 for TC15/WC16/BB18 (D4: 310.82 vs 310.77). The two are **statistically tied** (solver gap ±0.14 each). |
| Expected gain/loss from waiting? | **Expected loss ≈ 0.31 points** (all players attainable) to 0.33 (current squad only) in expected ordinary points; 0.18-0.35 in simulated realised points (Monte Carlo SE 0.10). Festive-window analogues: 0.36-0.39. |
| Does option value reverse it? | **No.** The value of adapting (replanning weekly with only information available then) is worth +0.03 on top of the best fixed later week; revisions also drift 0.04 *down* (winner's curse of the top forecasts). Revision noise would need to be roughly **three times** the archive's before waiting breaks even. |
| Optimal remaining chip schedule? | Nominal control optimum **WC15/TC16/BB19**; TC15/WC16/BB18 is within 0.28 (D4: within 0.05). All TC-week choices GW15-18 sit within 0.3 of each other in the best schedules (control). **BB15 is clearly worse** (−1.1 control, −2.6 D4, separated beyond the solver gap). |
| What would reverse it tomorrow? | Section 10. Mainly: Haaland expected GW15 xP falling below ≈6.1 (≈4 expected minutes, e.g. a late fitness doubt or credible rest signal); then waiting and TC15 are equal. Below ≈5.9 (≈76 minutes) Bruno overtakes him as captain. |
| Confidence | **Moderate** that TC15-on-Haaland is the expectation-maximising action among TC/WC/none; **high** that Haaland is the best GW15 captain by expectation; **low** that the realised outcome will tell the options apart. |
| Single recommendation | **Play Triple Captain on Haaland in GW15; keep Wildcard and Bench Boost for later; captain Haaland, vice-captain Gabriel.** Tie-break in section 10. |

**Superseded by section 12 (all of this is now finished):** the full 80-schedule × 2-engine enumeration with 600 s refinement is written and queued but **waiting for mains power** (the Mac is unplugged and below 30%, and the battery guard policy is research-on-AC-only; I did not override it). The conclusions below rest on the sealed H2 chip studies (which already evaluated or bounded all 80 schedules per engine, solving 66/80 of them under control and 69/80 under D4 and recording the top five per family) plus new analytic and simulation work. Solver re-solves under perturbed engines were replaced by an exact separability argument (section 6).

## 1. Method and what each number means

* **Incremental TC points** = the captain's ordinary points (TC triples, a normal captain doubles). So the TC value of a player-week is his expected ordinary points; the chip is worth the same as one extra captaincy of that player.
* **Engines** (frozen GW15 set): control (0.5 structural + 0.5 ridge, the production basis), structural, ridge, A1, D4, D5, D6 (+ averages). The ridge engine is flat across GW15-19 for each player (it has no fixture signal), so it cannot rank weeks.
* **xG, xA, P(CS), xBonus** shown in the tables are the **structural model's components**; the ensemble xP blends them with ridge, so components do not sum to the control xP.
* **Simulation columns** (SD, P(≤2), P(≥10/15/20)) come from the structural Monte Carlo (20,000 draws) and are *shape information*, not calibrated probabilities. Where the structural mean differs from control (e.g. De Cuyper 5.22 vs 4.60, Bruno 6.32 vs 5.91) the tails are optimistic for that player. Section 8 gives model-free empirical tails from the archive, which are wider and show more blanks.
* **Non-anticipative** means every simulated decision at gameweek *b* uses only forecasts made at the GW15+*b* origin. Nothing uses outcomes, later forecasts, or the sealed GW15 results.

## 2. TC opportunities GW15-19: top five per gameweek (any legal or realistically attainable squad)

Attainable set = every outfield player with ≥45 expected minutes (Wildcard-attainable; the current squad and one-transfer sets are listed below each table). Ordering is by control xP. P(≤2) is the chance the captain returns 2 or fewer ordinary points (a blank for TC purposes).

### GW15
| Candidate | Fixture, date | xMins ctl / D4 | xG / xA / P(CS) / xBonus (structural) | Ordinary xP: **control** · struct · ridge · A1 · D4 · D5 · D6 | Sim SD | P(≤2) | P(≥10) | P(≥15) | P(≥20) |
|---|---|---|---|---|---|---|---|---|---|
| Haaland (FWD, £15.8m, own) | CHE (H), 12-12 | 83 / 80 | 0.80 / 0.08 / 0.29 / 1.31 | **6.44** · 6.60 · 6.28 · 6.38 · 6.34 · 6.31 · 6.51 | 4.5 | 27% | 21% | 5% | 1% |
| B.Fernandes (MID, £11.6m, Wildcard only) | CRY (A), 12-13 | 84 / 80 | 0.43 / 0.40 / 0.13 / 1.08 | **5.91** · 6.44 · 5.38 · 5.88 · 6.08 · 6.08 · 5.74 | 4.6 | 26% | 22% | 6% | 1% |
| Gabriel (DEF, £8.2m, own) | BOU (H), 12-13 | 84 / 79 | 0.11 / 0.05 / 0.35 / 0.72 | **4.71** · 5.02 · 4.41 · 4.65 · 4.61 · 4.60 · 4.88 | 3.7 | 36% | 10% | 2% | 0% |
| De Cuyper (DEF, £5.7m, own) | EVE (H), 12-13 | 77 / 62 | 0.15 / 0.20 / 0.42 / 0.48 | **4.60** · 5.01 · 4.19 · 4.68 · 4.66 · 4.66 · 4.50 | 4.1 | 39% | 14% | 3% | 0% |
| Barnes (MID, £6.4m, own) | IPS (A), 12-12 | 83 / 76 | 0.34 / 0.14 / 0.24 / 0.48 | **4.54** · 4.61 · 4.48 · 4.64 · 4.69 · 4.69 · 4.66 | 3.8 | 42% | 11% | 3% | 0% |

Best in your squad (control xP): Haaland 6.44, Gabriel 4.71, De Cuyper 4.60, Barnes 4.54, Gibbs-White 4.49.  Best owned-or-one-transfer: Haaland 6.44, Gabriel 4.71, De Cuyper 4.60, Barnes 4.54, Gibbs-White 4.49.

### GW16
| Candidate | Fixture, date | xMins ctl / D4 | xG / xA / P(CS) / xBonus (structural) | Ordinary xP: **control** · struct · ridge · A1 · D4 · D5 · D6 | Sim SD | P(≤2) | P(≥10) | P(≥15) | P(≥20) |
|---|---|---|---|---|---|---|---|---|---|
| Haaland (FWD, £15.8m, own) | HUL (H), 12-19 | 83 / 78 | 0.69 / 0.07 / 0.39 / 1.22 | **6.14** · 6.01 · 6.28 · 6.10 · 5.86 · 5.82 · 6.14 | 4.2 | 31% | 16% | 4% | 1% |
| Gabriel (DEF, £8.2m, own) | MUN (H), 12-20 | 84 / 77 | 0.18 / 0.08 / 0.37 / 0.73 | **5.00** · 5.60 · 4.41 · 5.13 · 5.09 · 5.08 · 5.00 | 4.2 | 31% | 15% | 4% | 1% |
| B.Fernandes (MID, £11.6m, Wildcard only) | ARS (A), 12-20 | 84 / 77 | 0.21 / 0.20 / 0.08 / 0.76 | **4.89** · 4.41 · 5.38 · 4.52 · 4.45 · 4.45 · 4.89 | 3.4 | 43% | 9% | 1% | 0% |
| De Cuyper (DEF, £5.7m, own) | IPS (H), 12-20 | 77 / 57 | 0.19 / 0.26 / 0.43 / 0.49 | **4.85** · 5.50 · 4.19 · 5.02 · 4.98 · 4.97 · 4.85 | 4.4 | 35% | 17% | 4% | 1% |
| Gibbs-White (MID, £8.0m, own) | EVE (H), 12-20 | 84 / 77 | 0.36 / 0.16 / 0.35 / 0.61 | **4.78** · 5.04 · 4.52 · 4.87 · 4.95 · 4.96 · 4.78 | 4.0 | 34% | 13% | 3% | 1% |

Best in your squad (control xP): Haaland 6.14, Gabriel 5.00, De Cuyper 4.85, Gibbs-White 4.78, Calvert-Lewin 4.39.  Best owned-or-one-transfer: Haaland 6.14, Gabriel 5.00, De Cuyper 4.85, Gibbs-White 4.78, Groß 4.66.

### GW17
| Candidate | Fixture, date | xMins ctl / D4 | xG / xA / P(CS) / xBonus (structural) | Ordinary xP: **control** · struct · ridge · A1 · D4 · D5 · D6 | Sim SD | P(≤2) | P(≥10) | P(≥15) | P(≥20) |
|---|---|---|---|---|---|---|---|---|---|
| Haaland (FWD, £15.8m, own) | NEW (A), 12-26 | 83 / 76 | 0.64 / 0.06 / 0.29 / 1.18 | **6.03** · 5.78 · 6.28 · 5.94 · 5.66 · 5.61 · 6.03 | 4.1 | 33% | 15% | 3% | 1% |
| B.Fernandes (MID, £11.6m, Wildcard only) | NFO (H), 12-27 | 84 / 75 | 0.34 / 0.32 / 0.18 / 0.96 | **5.52** · 5.66 · 5.38 · 5.41 · 5.44 · 5.45 · 5.52 | 4.2 | 31% | 16% | 4% | 1% |
| Gabriel (DEF, £8.2m, own) | CRY (A), 12-27 | 84 / 75 | 0.15 / 0.07 / 0.34 / 0.70 | **4.81** · 5.22 · 4.41 · 4.91 · 4.85 · 4.84 · 4.81 | 4.0 | 34% | 13% | 3% | 0% |
| Gibbs-White (MID, £8.0m, own) | MUN (A), 12-27 | 84 / 75 | 0.39 / 0.17 / 0.21 / 0.63 | **4.80** · 5.08 · 4.52 · 4.86 · 4.94 · 4.95 · 4.80 | 4.1 | 38% | 14% | 4% | 1% |
| Palmer (MID, £9.5m, 1 transfer) | COV (A), 12-27 | 82 / 69 | 0.37 / 0.15 / 0.26 / 0.47 | **4.36** · 4.71 · 4.01 · 4.39 · 4.38 · 4.35 · 4.36 | 4.0 | 40% | 12% | 3% | 0% |

Best in your squad (control xP): Haaland 6.03, Gabriel 4.81, Gibbs-White 4.80, Barnes 4.33, Wirtz 4.31.  Best owned-or-one-transfer: Haaland 6.03, Gabriel 4.81, Gibbs-White 4.80, Palmer 4.36, Barnes 4.33.

### GW18
| Candidate | Fixture, date | xMins ctl / D4 | xG / xA / P(CS) / xBonus (structural) | Ordinary xP: **control** · struct · ridge · A1 · D4 · D5 · D6 | Sim SD | P(≤2) | P(≥10) | P(≥15) | P(≥20) |
|---|---|---|---|---|---|---|---|---|---|
| Haaland (FWD, £15.8m, own) | EVE (A), 12-29 | 83 / 75 | 0.63 / 0.06 / 0.28 / 1.17 | **6.00** · 5.72 · 6.28 · 5.89 · 5.59 · 5.54 · 6.00 | 4.0 | 33% | 14% | 3% | 0% |
| B.Fernandes (MID, £11.6m, Wildcard only) | SUN (H), 12-30 | 84 / 74 | 0.38 / 0.36 / 0.22 / 1.01 | **5.73** · 6.07 · 5.38 · 5.70 · 5.76 · 5.76 · 5.73 | 4.5 | 27% | 20% | 5% | 1% |
| Gabriel (DEF, £8.2m, own) | FUL (A), 12-30 | 84 / 74 | 0.10 / 0.04 / 0.37 / 0.73 | **4.73** · 5.05 · 4.41 · 4.69 · 4.62 · 4.60 · 4.73 | 3.7 | 35% | 9% | 2% | 0% |
| Gibbs-White (MID, £8.0m, own) | NEW (A), 12-30 | 84 / 74 | 0.30 / 0.13 / 0.28 / 0.55 | **4.52** · 4.51 · 4.52 · 4.52 · 4.52 · 4.52 · 4.52 | 3.6 | 41% | 10% | 2% | 0% |
| Palmer (MID, £9.5m, 1 transfer) | IPS (A), 12-30 | 82 / 67 | 0.41 / 0.17 / 0.24 / 0.50 | **4.50** · 4.99 · 4.01 · 4.56 · 4.57 · 4.52 · 4.50 | 4.2 | 39% | 14% | 4% | 1% |

Best in your squad (control xP): Haaland 6.00, Gabriel 4.73, Gibbs-White 4.52, Wirtz 4.44, Barnes 4.40.  Best owned-or-one-transfer: Haaland 6.00, Gabriel 4.73, Gibbs-White 4.52, Palmer 4.50, Wirtz 4.44.

### GW19
| Candidate | Fixture, date | xMins ctl / D4 | xG / xA / P(CS) / xBonus (structural) | Ordinary xP: **control** · struct · ridge · A1 · D4 · D5 · D6 | Sim SD | P(≤2) | P(≥10) | P(≥15) | P(≥20) |
|---|---|---|---|---|---|---|---|---|---|
| Haaland (FWD, £15.8m, own) | TOT (H), 01-03 | 83 / 75 | 0.58 / 0.06 / 0.38 / 1.12 | **5.86** · 5.45 · 6.28 · 5.74 · 5.38 · 5.33 · 5.86 | 3.9 | 35% | 13% | 3% | 0% |
| Gabriel (DEF, £8.2m, own) | IPS (H), 01-02 | 84 / 74 | 0.17 / 0.07 / 0.46 / 0.82 | **5.22** · 6.03 · 4.41 · 5.39 · 5.38 · 5.36 · 5.22 | 4.2 | 27% | 15% | 4% | 1% |
| B.Fernandes (MID, £11.6m, Wildcard only) | BHA (A), 01-02 | 84 / 73 | 0.25 / 0.23 / 0.07 / 0.82 | **5.05** · 4.73 · 5.38 · 4.73 · 4.65 · 4.65 · 5.05 | 3.6 | 41% | 10% | 2% | 0% |
| Wirtz (MID, £8.0m, own) | COV (H), 01-02 | 79 / 67 | 0.28 / 0.23 / 0.43 / 0.75 | **4.81** · 5.12 · 4.51 · 4.97 · 4.85 · 4.85 · 4.81 | 3.8 | 29% | 13% | 3% | 0% |
| Isak (FWD, £9.4m, 1 transfer) | COV (H), 01-02 | 78 / 61 | 0.57 / 0.06 / 0.43 / 0.87 | **4.74** · 5.10 · 4.38 · 4.91 · 4.71 · 4.70 · 4.74 | 3.9 | 40% | 12% | 2% | 0% |

Best in your squad (control xP): Haaland 5.86, Gabriel 5.22, Wirtz 4.81, Gibbs-White 4.72, De Cuyper 4.66.  Best owned-or-one-transfer: Haaland 5.86, Gabriel 5.22, Wirtz 4.81, Isak 4.74, Gibbs-White 4.72.


Reading: Haaland is first in every gameweek. The gap to the second-best option is large in GW16 (Gabriel 5.00 vs 6.14) and small in GW15 (Bruno 5.91) and GW17-18 (Bruno 5.52-5.73), but Bruno is only attainable with the Wildcard. There is **no double or blank gameweek in GW15-24** (10 fixtures every week), so no hidden TC bonanza sits in the window unless fixtures are rearranged; none is announced.

## 3. Is Haaland the best GW15 captain?

**Expected points, by engine (Haaland per week; Bruno GW15; margins).**

| Engine | GW15 | GW16 | GW17 | GW18 | GW19 | Bruno GW15 | Haaland − best other, GW15 | TC15 − best later week |
|---|---|---|---|---|---|---|---|---|
| control | 6.44 | 6.14 | 6.03 | 6.00 | 5.86 | 5.91 | +0.53 | +0.29 |
| struct | 6.60 | 6.01 | 5.78 | 5.72 | 5.45 | 6.44 | +0.16 | +0.53 |
| ridge | 6.28 | 6.28 | 6.28 | 6.28 | 6.28 | 5.38 | +0.90 | +0.00 |
| a1 | 6.38 | 6.10 | 5.94 | 5.89 | 5.74 | 5.88 | +0.50 | +0.28 |
| d4 | 6.34 | 5.86 | 5.66 | 5.59 | 5.38 | 6.08 | +0.26 | +0.48 |
| d5 | 6.31 | 5.82 | 5.61 | 5.54 | 5.33 | 6.08 | +0.23 | +0.50 |
| d6 | 6.51 | 6.14 | 6.03 | 6.00 | 5.86 | 5.74 | +0.77 | +0.36 |
| avg | 6.39 | 6.00 | 5.84 | 5.79 | 5.62 | 5.99 | +0.40 | +0.39 |
| cons3 | 6.35 | 6.09 | 5.99 | 5.96 | 5.84 | 5.79 | +0.56 | +0.26 |

**Why the engines disagree.** The structural model rates Bruno (CRY away) almost level with Haaland (6.44 vs 6.60) because it credits United's attack with 2.04 goals; the ridge model (form-based) sees Haaland +0.90 clear. The control blend lands between them. The betting market sides with the model that favours Haaland: for **MCI v CHE** the market implies MCI **2.18** goals (model 2.09), CHE 1.21 (model 1.26), MCI win 59%, over 2.5 goals 66%, clean-sheet chance 0.30 (model 0.29): Haaland's structural xG rises from 0.80 to 0.83 (≈ +0.14 ordinary points). For **CRY v MUN** the market implies United **1.75** goals against the model's **2.04** (−14%), which lowers Bruno by roughly 0.4 points (my estimate from component shares, not a rerun). D6, the only engine that uses odds, therefore shows the widest control-type gap (+0.77). The pipeline's control engine does not use the market for GW15, so the market evidence points *toward* a larger Haaland lead than control shows.

**Evidence that is predictive versus misleading.**

* *Predictive:* the opponent-adjusted team attack (MCI expected goals 2.09-2.18), Haaland's chance volume (season xG/90 0.71; 14 of 14 starts; 99% of available minutes; penalties_order 1; status a, 100% chance, no news; expected minutes 83.4 control / 80.3 D4), and the betting market.
* *Not predictive (tested):* recent realised form. In the archive, for MID/FWD with lead-0 forecasts ≥4.5 (n=774), regressing realised points on the forecast and last-five-gameweek points gives forecast coefficient **1.12 ± 0.22** and form coefficient **0.05 ± 0.07** (cluster-robust). Haaland's last six (2, 2, 2, 9, 8, 6 points; xG 3.7 for 3 goals) therefore adds nothing beyond the forecast; the "three blanks then hauls" shape is noise around a stable ~0.6 xG per game.
* *Misleading pattern:* Haaland's season points per game are **6.0 at home vs 7.6 away** (7 games each, SE ≈1.7 each), but his xG/90 is **0.83 at home vs 0.58 away**; the expectation-relevant measure favours home and the realised split is sampling noise. No head-to-head record against Chelsea-type defences was used: with a handful of matches it has no demonstrated predictive value, and the opposition effect is already inside the model (CHE defence multiplier 0.95, i.e. slightly stingy).
* *Calibration of the asset itself:* in the archive, Haaland-priced forwards (price ≥ £12m, ≥70 expected minutes, n=85) realised **5.71** points against a lead-0 forecast of **6.34** (−0.63, z ≈ −1.3, not significant) with **47%** of starts at ≤2 points. That affects Haaland in every week equally, so it does not change timing, but it argues for treating "6.44" as an upper-middle estimate and the blank rate as high.

**Realised comparison.** In the structural simulation Haaland outscores Bruno in 46.4% of draws (Bruno in 44.9%, ties 8.6%; mean difference +0.06, SD 6.5); against Gabriel 56% (+1.55), De Cuyper 55%, Barnes 56%, Gibbs-White 57%. The captain choice among the top two is therefore a **small-expectation, high-variance** call; the case for Haaland is the engine ordering plus the market, not a probability of beating Bruno on the day.

## 4. Joint chip scheduling through GW19 (TC, WC, BB; first-half chips expire at the GW19 deadline)

Sealed H2 chip studies (frozen 17:12 UTC; horizon GW15-19; 120 s / 0.5% screening, 600 s / 0.05% refinement; hits, transfers, XI, captaincy, bench, bank, banked transfers all optimised jointly; Free Hit already used). Every legal ordering is covered: **80 schedules per engine** (36 with no GW15 chip, 12 WC15, 16 TC15, 16 BB15). The sealed run solved 66/80 (control) and 69/80 (D4) and bounded the rest by an additive screening proxy (allowance 1.5); the queued enumeration is to close that residual.

**Control engine (objective = expected net points + terminal terms, LB = feasible plan, UB = valid dual bound)**

| First action | Best schedule | LB | UB | Gap | Pure net xP (no terminal terms) | Terminal terms |
|---|---|---|---|---|---|---|
| No chip in GW15 (all three kept) | WC16/TC17/BB18 | 312.38 | 312.54 | 0.15 | 297.43 | 14.96 |
| Wildcard GW15 | WC15/TC16/BB19 | 313.07 | 313.21 | 0.14 | 298.12 | 14.95 |
| Triple Captain GW15 | TC15/WC16/BB18 | 312.79 | 312.94 | 0.14 | 297.84 | 14.96 |
| Bench Boost GW15 | BB15/WC16/TC17 | 311.65 | 311.79 | 0.14 | 297.01 | 14.64 |

**D4 engine**

| First action | Best schedule | LB | UB | Gap | Pure net xP (no terminal terms) | Terminal terms |
|---|---|---|---|---|---|---|
| No chip in GW15 (all three kept) | WC16/TC17/BB19 | 310.08 | 310.17 | 0.09 | 295.01 | 15.07 |
| Wildcard GW15 | WC15/BB16/TC18 | 310.82 | 310.97 | 0.15 | 296.06 | 14.75 |
| Triple Captain GW15 | TC15/WC16/BB19 | 310.77 | 310.86 | 0.09 | 295.69 | 15.07 |
| Bench Boost GW15 | BB15/WC16/TC18 | 308.16 | 308.27 | 0.11 | 294.25 | 13.91 |

Solver separation (LB of the row's best minus UB of the other; positive means separated beyond the solver gap): control: TC15 over no-chip **+0.26**, TC15 over BB15 **+1.00**, WC15 over no-chip **+0.53**, WC15 over TC15 **+0.14**, TC15 over WC15 −0.42. D4: TC15 over no-chip **+0.59**, TC15 over BB15 **+2.50**, WC15 over no-chip **+0.64**, WC15 over TC15 −0.04, TC15 over WC15 −0.20.

**Best objective with TC in each week** (best of the stored top-five per family; only five per family are stored, so lower entries are bounds, not exact):

| TC week | Control best schedule (LB) | D4 best schedule (LB) |
|---|---|---|
| GW15 | TC15/WC16/BB18 **312.79** | TC15/WC16/BB19 **310.77** |
| GW16 | WC15/TC16/BB19 **313.07** | WC15/TC16/BB19 310.30 |
| GW17 | WC15/TC17/BB16 313.00 | WC15/TC17/BB16 310.71 |
| GW18 | WC15/TC18/BB16 312.96 | WC15/TC18/BB16 **310.82** |
| GW19 | ≥ 312.22 (WC16/TC19/BB18) | WC15/TC19/BB16 310.44 |

Findings.
1. **The real competitor to TC15 is WC15, not "waiting".** Playing the Wildcard now (7-8 transfers) and TC in GW16-18 matches or slightly beats TC15 in pure expected net points (+0.28 control, +0.37 D4) but the objective gap is +0.28 / +0.05, i.e. tied given gaps of 0.09-0.15 per plan. TC15 forces the Wildcard to GW16 or later; WC15 forces the TC to GW16 or later: the two moves exclude each other in the same week, which is why the schedule comparison is TC15/WC16 versus WC15/TC16.
2. **Bench Boost in GW15 is the weakest first action** under both engines (control −1.14, D4 −2.61 below TC15, separated beyond the solver gap). BB scores best in a later gameweek when the squad is rebuilt.
3. **No chip in GW15 (keep all three) is not a free option**: it trails TC15 by +0.41 (control) / +0.68 (D4) in pure net points and +0.26 / +0.59 after solver bounds. Under the Wildcard-in-GW16 plan the best "no GW15 chip" schedule then spends TC in GW17 for 6.03 instead of 6.44.
4. **TC timing is separable from the rest of the plan here.** The objective difference between TC15 and TC17 in the control best schedules is 312.79 − 312.38 = **0.407 = 6.438 − 6.031** (Haaland's GW15 minus GW17 value) to three decimals, because the WC and BB placements are the same in both plans (WC16, BB18). This makes the analytic break-evens in section 7 exact for that comparison.
5. All five TC weeks sit within **0.85** objective points of each other (control 312.22-313.07; D4 310.30-310.82); none is separated from TC15 by more than a solver gap, except that the no-chip and BB families are separated *below* it.

## 5. Non-anticipative value of waiting (does the +0.26 survive?)

**Framework.** At week *b* (GW15+*b*) the decision maker sees the lead-0 best-captain value for that week and the lead-*k* forecasts of the remaining weeks; revisions of each candidate's forecast path are resampled from archive revision paths of **level-matched analog players in the same season-origin block** (89 blocks, ~370 analogs each; K=5 nearest on 5-week mean forecast, same position; a player who drops out of the pool is treated as a collapsed forecast, not excluded, so there is no survivorship). The stopping rule is learned by backward induction (Longstaff-Schwartz regression on information available at *b*), with 2-fold cross-fitting so the rule is never evaluated on the draws that fitted it. Candidates: the top ~45 by mean control xP plus the top 20 of each week ("all players") or your current outfielders ("squad"). 6,000 scenarios (3,000 in the sweeps).

**Result (all players attainable, archive-scale revisions m = 1).**

| Policy | Expected ordinary points (TC increment) |
|---|---|
| TC in GW15 now | **6.438** |
| Adaptive waiting (skip GW15, then optimal stopping) | **6.129** (gain vs now **-0.310**, by archive season -0.28, -0.33, -0.32) |
| Fixed GW16 / GW17 / GW18 / GW19 | 6.10 / 5.97 / 5.96 / 5.76 |
| Squad-only attainable: adaptive waiting | 6.108 (gain **-0.331**) |

The adaptive rule plays in GW16 85% of the time (squad-only 95%), later only when Haaland's later-week outlook improves or GW16 deteriorates.

**Sensitivity to how informative the future is** (revision scale *m* multiplies the archive revisions; *m* = 0 is "no new information"):

| m | Adaptive wait (expected) | Best fixed later week | Gain vs TC now (all) | Gain vs TC now (squad) |
|---|---|---|---|---|
| 0.0 | 6.144 | 6.144 | -0.294 | -0.294 |
| 0.5 | 6.124 | 6.118 | -0.315 | -0.317 |
| 1.0 | 6.129 | 6.104 | -0.310 | -0.331 |
| 1.5 | 6.166 | 6.090 | -0.273 | -0.344 |
| 2.0 | 6.296 | 6.148 | -0.142 | -0.292 |

*Option value* of adapting = adaptive minus best fixed later = **+0.025** at m=1 (+0.15 at m=2). The **drift** (the mean revision of the top forecasts) is negative, −0.04: elite forecasts at longer leads are on average slightly optimistic. Festive-window analogs only (origins GW13-17, 15 blocks): waiting costs **-0.357** (all), **-0.385** (squad). Extrapolating the m-sweep, waiting only reaches break-even if revisions were roughly **3× archive scale**.

**Reconciling with the earlier "+0.26".** That figure is the solver separation LB(TC family) − UB(no-chip family) = 0.255 (control); the point-estimate difference is 0.407 (= Haaland GW15 − GW17). Under non-anticipative replanning the TC-now advantage is **0.31 expected points**: it *survives in sign and size* (same order as 0.26-0.41), but it is small relative to forecast uncertainty (SD of the realised difference: 5.6 in the sealed structural ledger, 7.2-7.5 in the empirical-outcome simulation of section 8), and the sealed ledger's own estimate that TC-now realises more than waiting is only **P = 0.53**.

## 6. Solver uncertainty versus forecasting uncertainty versus statistical ties

* **Solver:** best-plan gaps 0.09-0.15 points per family. Separations (section 4): TC15 over no-chip is positive beyond the gap in both engines (+0.26 / +0.59); TC15 and WC15 are tied; BB15 is inferior. First action by first action: TC15 ≻ BB15, TC15 ≻ none (solver sense), TC15 ≈ WC15.
* **Pure expected net points versus terminal valuation.** Terminal terms (banked free transfers at 1.5 each, bank at 0.08/£m) are essentially identical for TC15 and no-chip (14.955 both, control; 15.074 both, D4); WC15 carries −0.32 in D4 (14.75). All schedules end with four banked transfers, so changing the assumed value of a banked transfer shifts them equally. **The objective differences in section 4 are therefore pure expected net points**, not valuation artefacts, except for the D4 WC15 figure (net +0.37 over TC15 offset by −0.32 terminal).
* **Forecasting:** a realised-difference SD of 5.6-7.5 points dwarfs every gap in this review (0.1-0.4). Realised results cannot separate these options in one gameweek, or over several.
* **Optimiser's curse (not quantified).** WC15's net-points edge is generated by a 7-8 player rebuild selected on the same forecasts that score it; TC15's edge is one captaincy of a calibrated forecast. A fair shrinkage of the WC15 gain would reduce or reverse its +0.3 lead, but I have no validated shrinkage factor and have not invented one.
* **Verdict:** TC now is **superior to waiting by solver separation (+0.26..+0.59) and by non-anticipative expectation (+0.3)**, but **indistinguishable from Wildcard-now** and **not distinguishable from waiting in realised points**.

## 7. Robustness and break-even thresholds

Computed on the control engine (exact for the TC15-vs-later comparison because of the separability shown in section 4; other cells analytic or simulated). "Break-even" = the move that makes the alternative equal.

| Assumption | Base | TC-now stays best until | Haaland stays GW15 captain until |
|---|---|---|---|
| Haaland GW15-specific xP (rest, minutes, opposition) vs adaptive waiting | 6.44 | **6.12 (−4.9%)**; vs fixed GW16: 6.14 (−4.6%) | vs Bruno 5.91 (−8.2%); vs Gabriel 4.71 (−27%) |
| Expected minutes (xP ∝ minutes) | 83.4 | **79.3 (−4.1)** | 76.5 (−6.9) |
| MCI attacking output only (xG; attacking components ≈72% of xP) | 0.80 | **0.75 (−6.8%)** | ≈ −11% |
| Persistent Haaland discount in all weeks | 0% | stays TC-now best until he is out entirely; the ordering of weeks is unchanged and the TC15-vs-later gap scales to 0.31×(1−δ) | vs Bruno at δ=8% (Wildcard only) |
| Haaland unavailable all five weeks, Bruno attainable (Wildcard) | – | TC15 on Bruno 5.91 still beats any later non-Haaland week (best 5.73): +0.18 | – |
| Haaland unavailable, current squad only | – | **reverses:** best non-Haaland TC in the squad is GW19 Gabriel 5.22 vs 4.71 now (−0.50) | – |
| Forecast engine | control | no engine favours waiting: TC15 − best later = control +0.29, struct +0.53, A1 +0.28, D4 +0.48, D5 +0.50, D6 +0.36, avg +0.39, cons3 +0.26, ridge 0.00 (flat) | Haaland first under all nine; margin vs Bruno 0.16 (struct) … 0.90 (ridge) |
| Future fixture difficulty | GW16 HUL (H) 6.14 | GW16 would need ≈ +5% (xG 0.69→≈0.74) *relative to GW15 in a fixed-schedule comparison*; adaptive waiting has already priced such symmetric surprises (option value only +0.03) | – |
| Banked-transfer value | 1.5/FT | no effect: TC15 and the later schedules both end with 4 FTs | – |
| Future information availability | archive scale | m=0: −0.29; m=1: −0.31; m=2: −0.14; break-even ≈ m=3 | – |
| Congestion (not in the data) | none | **one unverified web hit** lists a Carabao Cup quarter-final at home to Bradford City on Tue 15 Dec; if true GW16 (Sat 19/Sun 20 Dec) follows a midweek game and GW17-19 fall in the festive run (26 Dec to early Jan), which would lower later-week minutes and *favour TC now*. Not modelled; weight low. | – |

**How far must assumptions move before TC-now stops being the expectation-maximising choice?** A GW15-specific 5% fall in Haaland's value (about four expected minutes, about 7% of his xG) equalises TC-now and adaptive waiting; an 8% fall hands the GW15 captaincy to Bruno (not attainable without the Wildcard). Those thresholds are *small relative to the information that arrives at the Friday/Saturday press conferences*, which is why the late-news rule matters more than any model choice.

## 8. Probability and regret (limitations stated)

**Outcome model.** Each week's realised ordinary points are drawn from the archive's lead-0 (forecast, actual) pairs at the same forecast level and position (120 nearest forecasts), independent across weeks given the forecasts; revisions follow the analog paths of section 5. The independence and the pooling are assumptions, and the archive seasons are development data.

**Tail probabilities for a Haaland-type GW15 captain.** The structural simulator (27% / 21% / 5% / 1% for ≤2 / ≥10 / ≥15 / ≥20) is *narrower* than the data. Empirically (archive, lead 0, 95% CI by gameweek-cluster bootstrap):

| Group | n | P(≤2) | P(≥10) | P(≥15) | P(≥20) | mean realised vs forecast |
|---|---|---|---|---|---|---|
| MID/FWD, forecast 5.8-7.2, ≥75 xMins | 173 | 30% (23%-39%) | 29% (22%-36%) | 9% (5%-13%) | 1% | 6.72 vs 6.39 |
| Haaland-priced forwards (≥£12m, ≥70 xMins) | 85 | 47% (36%-58%) | 22% | 7% | 0% | 5.71 vs 6.34 |

So plan on **P(captain returns ≤2) of roughly 30-45%, P(≥10) of 21-29%, P(≥15) of 5-9%, P(≥20) of about 1%** (a blank costs the whole chip value; if Haaland does not play, the chip passes to the vice-captain, Gabriel in the sealed GW15 recommendation).

**TC now versus adaptive waiting (all players attainable; 6,000 scenarios, 2-fold cross-fitted).**

| Statistic | All attainable | Squad only |
|---|---|---|
| Expected difference (wait − now), expected-value basis | -0.31 | -0.33 |
| Expected difference, simulated realised points (MC SE ≈0.10) | -0.18 | -0.35 |
| SD of realised difference | 7.5 | 7.2 |
| Median / p10 / p90 of realised difference | 0 / -9 / 9 | 0 / -9 / 8 |
| P(waiting realises more) / tie / P(now realises more) | 43% / 12% / 45% | 43% / 11% / 46% |
| Expected regret of TC-now (E[max(wait−now,0)]) | 2.73 | 2.60 |
| Expected regret of waiting (E[max(now−wait,0)]) | 2.91 | 2.95 |
| P(waiting loses ≥5) / P(waiting gains ≥5) | 27% / 25% | 28% / 25% |

Interpretation: TC-now is ahead in expectation by 0.2-0.35 points, but the **regret distributions are almost symmetric** (2.7 vs 2.9; P of a ≥5-point swing either way is about a quarter). I am not claiming a probability of being right beyond "slightly more likely than not" (about 57% counting ties for TC-now, consistent with the sealed 53%). Cross-week dependence (form, a Haaland injury that hits every later week) is not captured and would *widen* the spread without changing the sign.

## 9. Historical walk-forward validation

Three archive seasons, 89 five-gameweek windows (27 / 31 / 31); at each origin only forecasts made at that origin are used; candidate pools are outfield players with ≥45 expected minutes (known at the origin); the payoff is the **realised** points of the chosen captain; the adaptive rule is fitted on the **other two seasons** (leave-one-season-out). **These seasons are development data** (model stacking and selection used them), so this is a consistency check, not independent validation; the only genuinely prospective evidence (GW13-14) contains no Triple Captain decisions.

| Policy (payoff = TC increment) | All 89 windows: mean realised points, then mean difference vs now (95% block-bootstrap CI) | 53 windows without a double gameweek (GW15-19 has none) |
|---|---|---|
| TC at window start ("now") | 7.02 | 7.36 |
| Fixed +1 / +2 / +3 / +4 | -0.22 / -0.20 / -0.20 / -0.19 | -0.64 / -0.98 / -1.19 / -0.85 (CI each spans zero) |
| Best-forecast-week rule | +1.81 (CI +0.3 to +4.2) | +0.19 (CI -1.8 to +2.2) |
| Adaptive stopping (leave-one-season-out) | +1.58 (CI +0.1 to +4.2) | **-0.58** (CI -2.7 to +1.4) |

What it shows. (i) Waiting wins historically when a **later week is forecast materially higher** (55 of 89 windows have a later forecast ≥0.5 above "now", mostly double gameweeks); there the forecast-led rule gains about +1.8. (ii) In **non-double-gameweek windows** (the GW15 situation) every waiting rule is negative or flat against "now" (adaptive −0.59, fixed −0.6 to −1.2), none statistically separable (windows overlap; effective sample is smaller than 53). (iii) When "now" is the highest forecast week (GW15's situation, 9 non-DGW windows), waiting lost on average 1.0-1.8, n too small to claim anything. (iv) Forecast calibration of the chosen "now" captain was reasonable in aggregate (mean forecast 6.90, realised 7.02) but varied by season (6.3/7.9/6.4 forecast vs 5.5/9.5/5.9 realised). The walk-forward **agrees in sign with the simulation and cannot prove it**.

## 10. Final decision report

**Ranked table of the strongest TC opportunities (GW15-19).** Ordinary xP = incremental chip points (TC adds one extra captaincy). Schedule objective = best stored LB with that TC week (control / D4). Uncertainty = per-gameweek SD ≈4.0-4.5 and the empirical tails in section 8.

| Rank | Gameweek | Player, fixture | Ordinary xP (control / D4) = incremental TC points | Cumulative schedule objective (control / D4) | Uncertainty |
|---|---|---|---|---|---|
| 1 | GW15 | Haaland v CHE (H), Sat 12 Dec 17:30 | **6.44 / 6.34** | 312.79 / 310.77 (TC15/WC16/BB18; TC15/WC16/BB19) | SD 4.5; P(≤2) 27-47%; gap 0.14 / 0.09 |
| 2 | GW16 | Haaland v HUL (H) | 6.14 / 5.86 | 313.07 / 310.30 (WC15/TC16/BB19) | SD 4.2; one week less information |
| 3 | GW17 | Haaland at NEW (A), Sat 26 Dec | 6.03 / 5.66 | 313.00 / 310.71 (WC15/TC17/BB16) | SD 4.1; festive congestion not modelled |
| 4 | GW18 | Haaland at EVE (A), Tue 29 Dec | 6.00 / 5.59 | 312.96 / 310.82 (WC15/TC18/BB16) | SD 4.0 |
| 5 | GW19 | Haaland v TOT (H) | 5.86 / 5.38 | ≥312.22 / 310.44 | SD 3.9 |
| – | GW15 | Bruno at CRY (A) *(Wildcard only)* | 5.91 / 6.08 | n/a | market lowers it |
| – | GW18 | Bruno v SUN (H) *(Wildcard only)* | 5.73 / 5.76 | n/a | – |
| – | GW19 | Gabriel v IPS (H) | 5.22 / 5.38 | n/a | best owned non-Haaland |

**Explicit answers.**
1. **Should I use TC in GW15?** Yes. Expected edge ≈ +0.3 over adaptive waiting and +0.26..+0.59 beyond solver gaps over keeping all chips; but statistically tied with Wildcard-now, and not separable in realised points.
2. **Is Haaland the optimal GW15 captain?** Yes by expectation (nine of nine engines, and the market); close to a coin flip in realised points against Bruno.
3. **Is Haaland the optimal TC opportunity across GW15-19?** Yes: GW15 is the highest-valued player-week of the window.
4. **Strongest alternative:** Wildcard in GW15 and TC in GW16 (control +0.28 nominal, D4 +0.05; tied). Strongest alternative captain: Bruno (Wildcard-only), then Gabriel.
5. **Expected gain/loss from waiting:** −0.3 expected ordinary points (−0.2 to −0.4 across assumptions); regrets 2.7 (TC-now) vs 2.9 (waiting).
6. **Does option value reverse the recommendation?** No (+0.03 only; break-even needs ≈3× archive revision noise).
7. **Optimal remaining chip schedule:** nominal control optimum WC15/TC16/BB19; recommended TC15/WC16/BB18-19 (control 312.79 / D4 310.77) as the tied, lower-restructuring alternative. BB15 and "no chip in GW15" are worse.
8. **Information tomorrow that would reverse the decision.** (a) Any Haaland fitness or rest news that lowers GW15 expected minutes by ≳4 (xP below ≈6.1): then TC-now ≈ waiting; stay with the existing withdrawal rule. (b) Below ≈5.9 (≈76 minutes): Bruno becomes the GW15 captain, which needs the Wildcard; in that case rerun the validated pipeline and compare WC15 against TC-on-Gabriel (4.71). (c) A fixture rearrangement creating a double gameweek in GW16-19 (none announced). (d) Confirmed rotation around the Carabao tie on 15 Dec, which would strengthen TC-now. (e) A change in chip availability or the deadline. Kick-off is 17:30 UTC, four hours *after* the deadline, so the team sheet cannot be seen; only press-conference news counts.
9. **Confidence:** moderate (see section 0).

**Single actionable recommendation:** **Play Triple Captain on Haaland in GW15.** Keep Wildcard and Bench Boost. Captain Haaland, vice-captain Gabriel.

**Transparent tie-break (applied because TC15 and WC15 are statistically indistinguishable).** (1) Reject options separated below the best by more than the solver gap (BB15, and the no-chip schedule): done. (2) Among tied options prefer the one whose edge does not depend on the optimiser's curse: TC15's edge is a captaincy of a calibrated forecast; WC15's nominal +0.3 is a selected 7-8 player rebuild. (3) Prefer the least restructuring and the most preserved flexibility (the rule already built into the pipeline: TC<BB<FH<WC). (4) Prefer the option that wins under non-anticipative replanning: TC15 (+0.3). All four point to TC15; none is decisive on its own.

## 11. Unfinished items, limitations and how to finish

**Unfinished (items 1, 2 and 4 are resolved in section 12; item 3 remains open).**
1. The full 80-schedule × 2-engine enumeration with 600 s refinement of the top 14 (`/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/tcreview/schedules_all.py`, log `schedules_all.log`) is *queued*: it holds itself until the Mac is on mains power, because the battery guard's policy is research on AC only and the Mac was on battery below 30%. I did not run it on battery and did not touch the guard. It uses the existing validated solver wrapper with unchanged settings, read-only on the sealed inputs. If it finishes before you read this, its results are in `schedules_stage1.json` / `schedules_stage2.json` in that folder; they would fill in the 11-14 unsolved no-chip schedules per engine. They cannot change the sealed best-plan numbers; they could only reveal an unsolved no-chip schedule that beats 313.07 (the additive proxy says they are lower).
2. Solver re-solves under perturbed engine inputs (Haaland minutes ×0.9, MCI attackers ±10%) were not run; section 7's break-evens are analytic and exact only for the TC15-vs-TC17 comparison, approximate elsewhere.
3. No quantified optimiser's-curse shrinkage for the Wildcard plans; no validated Haaland-versus-opponent-class model; no European or domestic cup data in the pipeline (one unverified web result only).
4. Web search found **no December 2026 Haaland injury or squad-rotation report**; the only relevant hit (Carabao quarter-final vs Bradford City, Tue 15 Dec) is unverified.

**Limitations.** Archive seasons are development data (no independent validation exists for chip timing); analog revisions assume the archive's revision structure applies to this season; outcomes are independent across weeks given forecasts; the structural simulator's tails are too thin; the analytic break-evens treat xP as proportional to minutes.

**Reproduce (scratchpad, nothing in the repository).** `lib.py`, `part12.py` (tables, simulation), `valuewait.py` / `valuewait_festive.py` / `vw_regret.py` (non-anticipative simulation), `walkforward.py`, `breakeven.py`, `part_odds_form.py` and `build_report.py` in the scratchpad folder above, run with `~/elite-fpl-staging-2/.venv/bin/python`, with `TCREVIEW_OUT` pointing at the scratchpad folder.

*No FPL account action was taken or is implied. This document is uncommitted by design (decision document); the development freeze, schedulers, battery guard and sealed ledger evidence are untouched.*

## 12. Addendum (2026-12-11, 23:45 UTC): completed enumeration, solver break-evens, points-versus-utility split, verified news

*Written for the account owner. Where this section differs from sections 0-11, this section supersedes them. Full per-schedule tables: [GW15_TRIPLE_CAPTAIN_REVIEW_SCHEDULES.md](GW15_TRIPLE_CAPTAIN_REVIEW_SCHEDULES.md).*

### 12.1 What was run (read-only; sealed evidence, models, rules and solver settings untouched)
All **80 schedules per engine** (control and D4) solved, **0 failures**; the leaders and every schedule whose bound could still matter re-solved at 600 s / 0.05%. **121** break-even re-solves (Haaland's GW15 value ×0.97, 0.95, 0.93, 0.90, 0.85; GW16 ×1.05 and ×1.10; all weeks ×0.90, on 11 key schedules; D4 at ×0.95 and ×0.92) and **44** utility-term re-solves with refinements. **One analysis bug, found and corrected:** my first refinement of the D4 break-even solves reused an already-substituted engine name and silently solved the control projection; those 8 rows were discarded and re-solved correctly, and no figure below uses them. The Mac stayed on mains throughout; the run was single-worker and paused whenever the charge was ≤10% or the Mac was unplugged (it was unplugged for about 80 minutes earlier, and the run waited).

### 12.2 Complete enumeration: first-action families and every Triple Captain week
| Engine | First action | Best schedule | LB | UB | Solved |
|---|---|---|---|---|---|
| control | no chip | TC17/BB18/WC16 | 312.383 | 312.715 | 36/36 |
| control | **WC15** | TC16/BB19/WC15 | **313.070** | 313.188 | 12/12 |
| control | **TC15** | TC15/BB18/WC16 | **312.791** | 312.930 | 16/16 |
| control | BB15 | TC17/BB15/WC16 | 311.648 | 312.118 | 16/16 |
| D4 | no chip | TC17/BB19/WC16 | 310.084 | 310.194 | 36/36 |
| D4 | **WC15** | TC18/BB16/WC15 | **310.815** | 310.964 | 12/12 |
| D4 | **TC15** | TC15/BB19/WC16 | **310.768** | 310.858 | 16/16 |
| D4 | BB15 | TC18/BB15/WC16 | 308.160 | 308.874 | 16/16 |

Separation (best LB of the first action minus the other family's UB; positive = separated beyond solver gaps): **control:** WC15 over TC15 **+0.14**, WC15 over no chip +0.36, **TC15 over no chip +0.08**, TC15 over BB15 +0.67. **D4:** WC15 over TC15 −0.04 (TC15 over WC15 −0.20, so tied), **TC15 over no chip +0.57**, WC15 over no chip +0.62, TC15 over BB15 +1.89.

Best schedule per Triple Captain week (LB / UB):

| TC week | Control | D4 |
|---|---|---|
| GW15 | 312.791 / 312.930 (WC16, BB18) | 310.768 / 310.858 (WC16, BB19) |
| GW16 | 313.070 / 313.188 (WC15, BB19) | 310.302 / 310.645 (WC15, BB19) |
| GW17 | 312.999 / 313.146 (WC15, BB16) | 310.711 / 310.711 (WC15, BB16) |
| GW18 | 312.965 / 313.113 (WC15, BB16) | 310.815 / 310.964 (WC15, BB16) |
| GW19 | 312.832 / 312.984 (WC15, BB16) | 310.439 / 310.592 (WC15, BB16) |

**Correction to sections 0, 4 and 6:** the earlier "TC15 over no chip +0.26" came from a partial solve of the no-chip family; with all 36 solved its bound rises to 312.715, so under control the separation is only **+0.08** (D4: +0.57). The control order is: ten Wildcard-in-GW15 schedules, then TC15/WC16/BB18 at rank 11 of 80.

### 12.3 Does any future individual opportunity exceed Haaland in GW15?
**No.** Haaland GW15 v CHE (H) is **6.44** (control; D4 6.34), the highest player-week of GW15-19 under every engine (ridge is flat across weeks, so it is indifferent). Nothing later reaches it: Haaland GW16 v HUL (H) 6.14, GW17 at NEW 6.03, GW18 at EVE 6.00, GW19 v TOT (H) 5.86; best non-Haaland: Bruno Fernandes GW15 5.91 and GW18 5.73 (Wildcard only), Gabriel GW19 5.22. The ranked table in section 10 stands. **The distinction that matters:** the best *player-week* is GW15, but the best *schedule* under control plays the Wildcard in GW15 and the Triple Captain in GW16-18, because the Wildcard's value is larger when played earlier.

### 12.4 Break-even thresholds verified by solver re-runs
Margin = objective of the best TC15 schedule minus the best schedule in the other family (positive favours TC15).

| Haaland GW15 value | Control: TC15 − no chip | Control: TC15 − WC15 | D4: TC15 − no chip | D4: TC15 − WC15 |
|---|---|---|---|---|
| ×1.00 (6.44) | **+0.407** | **−0.280** | +0.68 (sealed) | −0.048 |
| ×0.97 | +0.214 | −0.473 | | |
| ×0.95 | +0.085 | −0.602 | +0.367 | −0.413 |
| ×0.93 | −0.044 | −0.731 | | |
| ×0.92 | | | +0.177 | −0.774 |
| ×0.90 | −0.237 | −0.938 | | |
| ×0.85 | −0.543 | −1.549 | | |
| GW16 ×1.05 / ×1.10 | +0.407 / +0.407 | −0.587 / −0.894 | | |
| All weeks ×0.90 | −0.049 | −1.215 | | |

* **Against waiting (no chip in GW15):** a linear fit of the solver margins crosses zero at **−6.4%** (Haaland GW15 value 6.03; slope 6.35 against the analytic 6.44), matching the analytic break-even of section 7 (−6.3% against the fixed-schedule alternative). D4 crosses near −10.8%. The −4.9% figure against *adaptive* waiting is a simulation result and has no solver counterpart. A better GW16 does not move this margin (the best no-chip schedule plays its Triple Captain in GW17).
* **Against Wildcard-now the picture is different:** TC15 already trails at today's values (−0.28 control, −0.05 D4), and every fall in Haaland's value widens the gap (a Triple Captain triples the loss; the Wildcard plans only double it). Under control, TC15 would need Haaland's GW15 value to be **+2.6% higher** (6.60) to catch up. So no downside perturbation of Haaland favours TC15 over the Wildcard-now plan; the thresholds in section 7 describe only the comparison with waiting.
* Haaland's expected minutes and MCI's attacking output enter only through his GW15 value, so one scaling covers them (he is the only Man City player in the squad).

### 12.5 Pure expected net points versus banked-transfer utility versus terminal squad valuation
The production objective adds, to expected lineup points (captain doubled or tripled, chips) minus 4 per hit: a vice-captain weight (0.1), bench weights, a banked-transfer value (1.5 for the first, then 2, 1.6, 1.3, 1.1 for further banked transfers), a bank value (0.08 per £m each week) and a 0.2 penalty per transfer. Reconstruction of the leading plans (bench and vice terms re-computed from the engine, banked-transfer utility is the residual and absorbs reconstruction error):

| Plan | Objective | **Pure net points** | Vice | Bench | Bank | Transfer penalty | Banked-transfer utility | FTs banked | GW20-24 held-squad value | GW15-24 net |
|---|---|---|---|---|---|---|---|---|---|---|
| control TC15/WC16/BB18 | 312.791 | **297.836** | 2.448 | 4.415 | 0.192 | −1.20 | 9.10 | 4 | 271.59 | 569.42 |
| control WC15/TC16/BB19 | 313.070 | **298.118** | 2.448 | 4.565 | 0.040 | −1.40 | 9.30 | 4 | 271.14 | 569.26 |
| control no chip TC17/WC16/BB18 | 312.383 | **297.428** | 2.448 | 4.415 | 0.192 | −1.20 | 9.10 | 4 | 271.59 | 569.01 |
| D4 TC15/WC16/BB19 | 310.768 | **295.693** | 2.472 | 4.446 | 0.256 | −1.20 | 9.10 | 4 | 267.10 | 562.79 |
| D4 WC15/TC18/BB16 | 310.815 | **296.063** | 2.757 | 4.095 | 0.000 | −1.60 | 9.50 | 4 | 272.99 | 569.05 |
| D4 no chip TC17/WC16/BB19 | 310.084 | **295.010** | 2.472 | 4.446 | 0.256 | −1.20 | 9.10 | 4 | 267.10 | 562.11 |

* **Control:** WC15 − TC15 = +0.279 objective = **+0.282 pure points** + (−0.003 utility). TC15 − no chip = +0.408 objective = +0.408 pure points. The utility terms neither create nor remove any lead.
* **D4:** WC15 − TC15 = +0.047 objective = **+0.370 pure points** + (−0.323 utility). The D4 "tie" hides a pure-points edge for the Wildcard plan that the utility terms (fewer banked-transfer and bank points, one more transfer) cancel.
* **Pure-points re-optimisation** (all utility weights set to zero, re-solved, then refined; best of the 11 key schedules): **control** WC15/TC17/BB16 **299.239** (UB 299.274) versus best TC15 **298.580** (UB 298.750): Wildcard-now ahead by **+0.66, separated by +0.49 beyond the solver gap**. **D4** WC15/TC18/BB16 296.695 versus TC15 296.536: +0.16, separation +0.01 (tied).
* **Banked-transfer value doubled:** control WC15 +0.279, D4 +0.047 over TC15: **unchanged**, because every plan ends with the same four banked transfers.
* **Terminal squad valuation** is **not** part of the objective (the horizon ends at GW19), so the GW20-24 held-squad column is an incidental by-product, not an optimised quantity. Under control it is equal across plans (271.1-271.6). Under D4 the Wildcard-now plan holds 5.9 more points over GW20-24 (272.99 versus 267.10); treat that as D4 evaluating its own incidentally chosen end squad, not as evidence.

### 12.6 Robustness across forecast engines (fixed plans re-evaluated by all nine engines; optimiser's curse check)
Wildcard-now plan minus TC15 plan, expected net points GW15-19:

| Plans optimised on | control | struct | ridge | A1 | D4 | D5 | D6 | avg | cons3 | Positive |
|---|---|---|---|---|---|---|---|---|---|---|
| control | +0.28 | +2.11 | −0.92 | +0.91 | +0.49 | +0.61 | −0.17 | +0.28 | −0.35 | 6 of 9, mean +0.36 |
| D4 | +1.49 | −1.18 | +2.03 | +0.08 | +0.37 | +0.52 | +0.77 | +0.87 | +1.31 | 8 of 9, mean +0.70 |

Including GW20-24 with the squad held, the control-optimised comparison is mixed (mean −0.26). The no-chip plan trails TC15 under every engine that has a view (−0.36 to −0.81; ridge is flat). So **TC15 beats waiting robustly; Wildcard-now beats TC15 nominally and not robustly.**

### 12.7 Haaland news from authoritative sources (checked 2026-12-11 22:09 UTC)
* **Official FPL API (fetched live):** Haaland status **a (available)**, chance of playing **100% this and next round**, **no news**, £15.8m, 77.2% owned, expected points 6.2. **All 15 players in the squad** are available with no news and no price change since the freeze. Next deadline Sat 12 Dec **13:30 UTC**.
* **Press previews dated 10-11 Dec 2026** (Sports Mole 11 Dec 17:30 UTC, Evening Standard via Yahoo 11 Dec 10:28 UTC, RotoWire 11 Dec, Khel Now 10 Dec): **no injury or doubt reported for Haaland**; all predicted line-ups start him; "Erling Haaland will lead the line" (Evening Standard). The only City doubt is Mateo Kovacic (muscle or heel problem). Man City's manager is Enzo Maresca.
* **Tuesday 8 Dec, Barcelona 2-1 Man City (Champions League):** Haaland scored City's equaliser in the 73rd minute (several match reports). **No source gives his minutes or a substitution**, so I cannot confirm he played the full 90.
* **Not confirmed:** no manager press-conference quote on Haaland or rotation was retrievable. The Premier League and Goal.com pages returned were dated 2018 and 2021 and were discarded; the Man City club pages for the Carabao Cup quarter-final (Bradford City, Tue 15 Dec) returned **HTTP 403**, so that tie rests on a search-engine snippet of a club page and is **unverified**. The only other confirmed City fixture before GW16 is Hull (H) on Sat 19 Dec.
* **Limit:** these are predicted line-ups; the confirmed team sheet arrives about an hour before the 17:30 UTC kick-off, **after** the 13:30 deadline. If Haaland does not play, the Triple Captain passes to the vice-captain (Gabriel).

### 12.8 Does the completed enumeration change the final recommendation?
**It does not change the action under the pre-registered rules, but it weakens the case for TC15 over the Wildcard, and I want that stated plainly.**

* **For TC15:** it beats waiting (no GW15 chip) in both engines (+0.08 control, marginal; +0.57 D4) and under eight of the nine re-evaluating engines (ridge, which is flat across weeks, is indifferent); BB15 is clearly worse; TC15 needs no transfers and no restructuring; its value is one captaincy of the best forecast in the window.
* **Against TC15:** the Wildcard-now plan (WC15 with TC in GW16-18) is ahead on every control measure, **+0.28 in the production objective (+0.14 beyond the solver gap), +0.28 in the plans' pure points, +0.66 in pure-points re-optimisation (+0.49 beyond the gap)**; D4 calls it a tie (+0.05 objective, +0.16 pure); the cross-engine check is mixed. That is 0.3-0.7 points over five gameweeks, against a gameweek-level realised spread of 5-7 points.
* **Why the recommendation still stands:** (1) the pre-registered rule treats chips within 0.3 as tied and breaks the tie by least restructuring; the control gap is 0.279 and D4's is 0.047; (2) the fixed-schedule solver gives the Wildcard-now plan the same information as the Wildcard-in-GW16 plan, so it does not credit the extra week of information a delayed Wildcard buys, and it does not price the optimiser's curse on a 7-8 player rebuild selected on the forecasts that score it: both are unquantified and both favour TC15; (3) the cross-engine evidence is mixed (6 of 9 and 8 of 9); (4) the difference is far smaller than outcome noise.
* **What would flip it:** this holds for the frozen 17:12 evidence. The rule is applied again on fresh data in the verification phase tomorrow (12:45-13:00 UTC). If that run shows the Wildcard-now plan ahead of TC15 by **more than 0.3 under control with D4 agreeing**, the pre-registered rule will select the Wildcard and that run supersedes this memo. If you would rather maximise the nominal control expectation than follow the rule, the alternative is **Wildcard now and Triple Captain in GW16**, worth at most about +0.3-0.7 points in forecast terms and unreliable.

### 12.9 Final recommendation and team sheet
**Triple Captain on Haaland in GW15 remains the recommendation.** No transfer (roll the free transfer; two free transfers next week), no hit, bank £2.4m.

| Slot | Player |
|---|---|
| Starting XI (3-5-2) | Verbruggen; Gabriel, De Cuyper, Van Hecke; Barnes, Gibbs-White, Wirtz, Gomez, Tavernier; Haaland, Calvert-Lewin |
| **Captain (Triple Captain)** | **Haaland** |
| **Vice-captain** | **Gabriel** |
| Bench, in order | 1 Kinsky, 2 Evanilson, 3 Thomas, 4 Diop |
| Chips after GW15 | Wildcard and Bench Boost kept (both expire at the GW19 deadline); Free Hit already used |

Expected GW15 points of this exact sheet: control 60.9, D4 60.6 (no automatic substitutions); 65.4 with automatic substitutions modelled. This is the sealed 19:26 UTC sheet, re-verified against official data at 22:09 UTC. **It is provisional until tomorrow's verification phase (12:45-13:00 UTC) confirms it; I have taken no action on your FPL account and cannot.**
