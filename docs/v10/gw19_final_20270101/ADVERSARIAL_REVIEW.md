# GW19 adversarial review (independent optimiser, entry 5804101)

Written 2027-01-01 ~15:03-15:09 UTC. Reviewer: independent subagent. Read-only everywhere except this file and scratch. Nothing submitted, FPL account/production untouched.
Scratch code + raw API captures: `/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s11/gw19/adv/` (`opt.py` = my own scipy/HiGHS `milp` model; does NOT import `elitefpl.optimise`).
Forecast used: engine run `20270101T110621Z-48556`, `engines.parquet` column `control`, `t`=gameweek. I did not re-derive the forecast; every number below inherits its errors (optimistic start probability for regulars, ~30% too-narrow spread, correlated engines).

## VERDICT

**The incumbent recommendation survives my falsification attempt: Bench Boost, no transfers, Haaland (C), B.Fernandes (VC).** Every alternative I built is at best within a few tenths of a point over GW19-22 (below noise) and Palmer / Joao Pedro routes lose about 4 points each (8-10 if both) over GW19-22. I could not falsify the roll with the forecast as given; I can only say the *transfer-vs-roll* question for GW19 itself (+1.0 for 3 transfers) is a near coin-flip that the later weeks and the free-transfer bank tip to the roll.

One material unverified input: **the number of free transfers is not publicly observable and the pack's "3" is not confirmed by my rule trace (see section 1)**. Confirm it on the transfers page before submitting; a count of 2 makes the 3-transfer plan cost a 4-point hit (roll even clearer), a count of 4-5 does not change the decision.

## 1. Independent legality / price check (raw public API, fetched 14:55 UTC)

Captures saved (sha256 prefixes: bootstrap 0f81ea1e59f163df, transfers 48e2de5fb3e25d71, entry dccc7ff3654622f8, history d6d3537228bcf4a8, picks18 75341c32d0818dbc): `bootstrap.json`, `transfers.json`, `entry.json`, `history.json`, `picks18.json` (scratch dir). bootstrap-static 1,872,146 bytes.

| Item | Result | Source type |
|---|---|---|
| GW19 deadline | **2027-01-01T18:30:00Z** (`events[19].deadline_time`, `is_next=True`; GW18 `finished=True`, deadline 2026-12-29T18:00Z; GW20 deadline 2027-01-05T18:00Z) | official API |
| First GW19 kickoff | LEE v EVE 2027-01-01T20:00Z, i.e. after the deadline; all 10 GW19 fixtures single (no double/blank for anyone) | official API |
| Squad shape | 2 GKP / 5 DEF / 5 MID / 3 FWD, clubs LEE 3, BHA 3, SUN 2, rest 1 -> legal | official (GW18 picks = the 15 named; transfers endpoint shows no transfer after event 17) |
| Statuses | All 15 `status='a'`, no news, `chance_of_playing_next_round` 100 or null. None suspended/flagged | official |
| Prices (tenths) | All 15 match the pack's `price` column | official |
| Sell prices | I recomputed `buy + floor((now-buy)/2)` if now>buy else now, from `entry/5804101/transfers/` (latest buy per player) and, for Haaland (buy 15.5), Kinsky (4.5), Gomez (5.0), the GW1 element-summary price (all three are in the GW1 picks and never transferred). **All 15 sell prices match the pack's `gw19_squad_table.csv` exactly** (Trafford 5.2, Silva 5.3, De Cuyper 5.6, Muharemovic 5.5, Wirtz 7.8, Gross 6.4, Fernandes 11.7, Barnes 6.4, Jackson 7.0, Calvert-Lewin 6.3, Haaland 15.7, Kinsky 4.5, Gomez 5.0, Hume 4.1, O'Nien 3.9). Total selling value 100.4m | inferred from official data |
| Bank | 0.1m (`entry_history.bank=1` at the GW18 deadline; no later transfers in the public list). Total spend limit 100.5m | official + inferred |
| Bench Boost | Not yet used (chips played: freehit GW14, 3xc GW15, wildcard GW17). First-half BB expiry at this deadline is per the pack, not separately verified from a rules page by me | official (chips) / pack (expiry) |
| Players of interest | Palmer id154 CHE MID 9.5 `a` 100/100 (plays NEW at home, GW18 79 min); Joao Pedro id165 CHE FWD 7.8 `a`, next-round 100 but **this-round 75** (stale GW18 flag?) and recent minutes 0,0,0,0,0,28,65,10 (GW11-18: injury return); Gibbs-White 7.9 NFO `a`; Szoboszlai 6.9 LIV `a`; Gabriel 8.4 ARS `a`; Tzolakis 4.8 HUL `a`; Egan 3.9 HUL `a` | official |
| Yellow-card exposure | Silva, De Cuyper, Gross, B.Fernandes, Hume, O'Nien each on 4 yellows (pack also flags this). A 5th booking in GW19 would ban them for GW20 (threshold rule from the pack, not re-verified). Irrelevant to GW19 points; matters for GW20 cover | official counts, rule inferred |

**Free transfers: NOT verifiable from public data.** `/my-team/` (authenticated) is the only source. My rule trace over the public history (transfers per GW: 2(-4 hit),0,0,3,0,0,0,4,1,1,1,1,FH,3xc,1,WC,0): if chips do not consume banked FTs and +1 accrues each week (cap 5) I get **5** at GW19; if a Wildcard resets the bank to 1 I get **2**; the pack says **3**. I cannot reproduce the pack's 3 from either reading. The three readings change the analysis as follows: 2 FT -> the 3-transfer alternative costs -4; 3 FT -> as analysed; 4-5 FT -> rolling has no FT-bank value at the cap (5 caps at 5), so a free k=1 transfer costs nothing in FT terms, but no k=1 plan beats the roll on xP anyway (below). **Action: read the number on the transfers page.**

## 2. Independent solve (my own MILP)

Objective GW19-only: sum of 15 `control` xP at t=19 (Bench Boost: all 15 count) + captain's xP once more. Constraints: 2/5/5/3, <=3/club, budget 100.5m (sell price for held players, current price for buys), exactly k players changed. Pool 588 transactable players (excluded status u/n). HiGHS, mip_rel_gap 1e-9.

| k | Objective | Plan |
|---|---|---|
| 0 | **70.845** | roll (pack 70.84, match) |
| 1 | 70.827 | Gibbs-White 7.9 for Wirtz 7.8 (the pack's k=1 Egan-for-O'Nien is 70.75; pack's plan optimises GW19-22, not GW19 only) |
| 2 | 71.506 | Gabriel 8.4 + Szoboszlai 6.9 for B.Fernandes 11.7 + O'Nien 3.9; bank 0.4 |
| 3 | **71.849** | Gabriel 8.4, Tzolakis 4.8, Szoboszlai 6.9 for B.Fernandes 11.7, Kinsky 4.5, O'Nien 3.9; bank 0.1 (pack 71.85, **match, same three swaps**) |
| 4 | 72.017 (-4 hit => 68.02) | Gabriel, Thiago, Justin, Szoboszlai for Jackson, Muharemovic, Fernandes, O'Nien |
| 5 | 72.360 (-8 => 64.36) | as k=4 plus Tzolakis for Kinsky |
| 6,7,8 | 72.304, 72.312, 71.971 (all far worse after hits) | |

Captain is Haaland in every plan. Hits never pay for a one-week Bench Boost uplift.

Objective GW19-22 (squad held, BB only GW19, best XI and captain each later week, no further transfers):

| k | Objective | Plan |
|---|---|---|
| 0 | **238.829** | roll (captain Haaland, Fernandes in GW20) (pack 239.25; pack adds something I do not, gap 0.42, ranking identical) |
| 1 | 238.738 | Egan for O'Nien |
| 2 | 238.687 | Tzolakis, Egan for Kinsky, Hume |
| 3 | 238.419 | Tzolakis, Egan, Van Hecke for Kinsky, O'Nien, Silva |
| 4 / 5 / 6 | 238.194 / 237.795 / 237.599 (before hits) | |

The GW19-only optimum (k=3 Gabriel/Tzolakis/Szoboszlai) is worth **+1.01 in GW19** but **-2.63 over GW20-22** (roll squad 55.0/57.6/55.4 vs 53.8/56.9/54.6), mostly because it sells Fernandes (GW20 xP 6.00). Net over GW19-22: roll 238.82 vs 237.20 (k=3, -1.62) and 236.86 (k=2). So "spend transfers now" does not pay when the squad is held.

### Two-stage solve (transfers at GW19 and GW20, prices constant, XI GW20-22, FTs: k19<=3 at GW19, k20 <= 4-k19 at GW20)
This lets the roll spend its banked FTs at GW20 and lets the spend-now plans "rent" players for the Bench Boost and undo at GW20.

| k19,k20 | Objective GW19-22 |
|---|---|
| 0,0 | 238.829 |
| 0,2 (also 0,3 / 0,4) | **239.359** (Hughes, Van Hecke for Gomez, Hume) |
| 1,0 / 1,2 | 238.738 / 239.268 |
| 2,0 / 2,1 / **2,2** | 238.687 / 238.899 / **239.504** (Thiago, Justin bought for GW19 BB, then swapped for Gabriel, Kusi-Asare at GW20) |
| 3,0 / 3,1 | 238.419 / 238.808 |

Best spend path (2,2) beats best roll path (0,2) by only **0.145 pt**, and consumes all four FTs; the roll path leaves two FTs banked for GW21+, which this 4-week horizon gives no credit for. Modelled value of a banked FT is therefore roughly 0.15-0.3 pt each or more. **I rate spend-2-now and roll as a statistical tie on forecast; the roll is preferred on robustness (keeps FTs, keeps Fernandes for the bank-of-future).** This is a weaker "roll" argument than the pack's (pack: roll 239.25 vs 3-transfer 238.24, gap 1.0).

## 3. Palmer and Joao Pedro forced in (my MILP, best reinvestment, k<=3)

Forecast (`control`): Palmer GW19..22 = 4.30 / 4.44 / 4.29 / 3.78 (xmins 76.8); Pedro = 2.53 / 2.59 / 2.52 / 2.36 (xmins 25.1 flat across weeks, i.e. an injury-return bench/sub profile: minutes 28, 65, 10 in GW16-18). Fernandes 5.39 / 6.00 / 5.77 / 5.73, Haaland 6.16 / 5.86 / 6.45 / 6.03.

| Strategy | GW19-only best | GW19-22 best (held) | vs roll (70.85 / 238.83) |
|---|---|---|---|
| Palmer k=1 (sell Fernandes, 2.3m unspent) | 69.75 | 232.65 | -1.10 / -6.18 |
| Palmer k=2 | 70.495 (Thiago in, Jackson out) | **234.83** (Delap in, Jackson + Wirtz out) | -0.35 / -4.00 |
| Palmer k=3 | 70.856 (Ajer, Thiago, Palmer for Jackson, Fernandes, O'Nien) | 234.74 | +0.01 / -4.09 |
| Pedro k=1 (forced to sell Haaland, only 7.8 fits) | 66.44 | 226.64 | -4.4 / -12.2 |
| Pedro k=2 | 69.00 (Pedro + Justin for Jackson + Muharemovic) | **234.62** | -1.84 / -4.21 |
| Pedro k=3 | 69.63 | 234.53 | -1.2 / -4.3 |
| Both k=2 | 68.14 | 229.23 | -2.7 / -9.6 |
| Both k=3 | 68.73 | 230.60 | -2.1 / -8.2 |

Two-stage (GW19 + GW20 transfers) does not rescue them: best with Palmer in at GW19 = 238.48 (and that path sells him again at GW20); best with Pedro = 237.15; versus 239.36 for the best roll path.

**Smallest uniform xP uplift (all four weeks) that makes the forced strategy beat the roll in my objective:**
* Palmer: **x1.006** (GW19 xP 4.32) to beat the roll in GW19 alone; **x1.231** (5.29) to beat the GW19-only 3-transfer optimum 71.85; **x1.24** (5.33) to beat the held-squad roll 238.83; **x1.176** (5.05) to beat the best two-stage roll path 239.36. Palmer must be forecast about as well as Fernandes (5.39) to justify the swap.
* Pedro: **x1.48** (3.75) vs roll GW19-only; **x1.88** (4.75) vs the 71.85 optimum; **x1.83** (4.63) vs held-squad roll; **x1.82** (4.6) vs two-stage roll. That is roughly a 50-60% starter (about 45-55 expected minutes) each week rather than 25.
What supports an uplift: Palmer takes penalties (order 1), is Chelsea's minutes-secure regular (79 min GW18) and plays NEW at home; what does not: his own last-6 average is 4.0, xG/90 0.25, and all five engine columns put him at 4.0-4.6. Pedro: 17 points in GW17 is the reason his ownership is 40%, but his minutes fell to 10 in GW18 and the public flag still shows this-round chance 75.

## 4. Strongest cases against the roll

**Spend one transfer.** No k=1 plan beats the roll under `control` (GW19 70.83 best vs 70.85; GW19-22 238.74 vs 238.83; two-stage 239.27 vs 239.36). Only argument: if the banked count is already 5 the first transfer is free of FT-bank cost. Even then the best k=1 plan is a tie. Weak case.

**Spend three (Fernandes->Szoboszlai, Kinsky->Tzolakis, O'Nien->Gabriel).** GW19 +1.01 (+0.96 after vice-captain cover: Gabriel 4.90 replaces Fernandes as the vice, cover worth 0.092 x xP). Across engine columns the GW19 gain is +2.41 struct, +1.69 d4, +1.20 d6, **-0.23 ridge**, +1.18 on the mean of five columns. But the same plan loses **-2.63 over GW20-22** (-2.6 to -3.5 in every engine) and spends all three FTs (pack: FT count at GW20 drops 4 -> 1). With SDs from the engine (`sd`), P(3-transfer plan outscores roll in GW19) is 0.56 (0.54 with the spread widened 30%). The best case for it is a strict GW19 view: the Bench Boost week is worth more than any other week this half, so some weight on GW19 is defensible. Against: the gain is 0.14 sd of the outcome difference; an error in the start probabilities of new entrants (Szoboszlai 0.95 / Gabriel / Tzolakis) is the dominant risk, the forecast is known to be optimistic for regulars, and a hit (if FT is really 2) makes it -3.0.

**Spend two (Thiago + Justin in for Jackson + Muharemovic, rent for the BB, undo at GW20).** Two-stage objective 239.50 vs roll path 239.36 (+0.145). A statistical tie that burns both banked FTs. This is the strongest plan I found against the roll and it is not strong.

**Palmer.** Loses 4.0 over GW19-22 (k=2). Would need Palmer GW19 xP >= 5.05-5.33. Not supported.

**Pedro.** Loses 4.2 over GW19-22 (k=2). Would need >= 4.6 xP, ie a confirmed starting role. Not supported at present; the decisive information (Chelsea team news) may become available from Chelsea's pre-match press conference before the 18:30 deadline: check it.

**Different captain.** Haaland xP 6.16 vs Fernandes 5.39 (gap 0.77). All six engine columns favour Haaland: control +0.77, struct +0.48, ridge +1.06, d4 +0.59, d5 +0.55, d6 +1.12 (no engine reverses it; but they are correlated). No other owned player is near (Wirtz 4.82, Gross 4.64, Calvert-Lewin 4.60); no purchasable captain beats Haaland (best non-owned is Gabriel 4.90, Thiago 4.88, Isak 4.76). Variance argument for Fernandes: sd of (Fernandes - Haaland) outcomes ~4.9 (6.4 with +30% spread), so P(Fernandes outscores Haaland) = 0.44 (0.45 widened): Haaland is only a 56% favourite on any given week and 78.6% of managers own him, so Fernandes (21.9% owned) is the differential captain. The expected cost of that differential is 0.77 pts. Only worth it if the objective is rank variance rather than expected points; the user's stated objective is expected performance, so keep Haaland. Vice-captain: P(Haaland fails to appear) = 0.092 (pack) so Fernandes as vice is worth about 0.5 pt, is the right choice (next best owned), and plays Saturday 12:30 (before Haaland's Sunday 16:30 kickoff).

**Information that would flip the decision:** (i) the transfers page shows 2 free transfers (roll even clearer) or 5 (first transfer free of bank cost; still a tie); (ii) Haaland flagged (then Fernandes captain, and a premium swap becomes live); (iii) credible Chelsea team news that Pedro starts (xmins >= 55) or any news that Szoboszlai/Gabriel/Tzolakis are unavailable (kills the 3-transfer case); (iv) evidence the control's Fernandes GW20 xP 6.00 is overstated (it is the main reason the k=3 plan loses later); (v) any of Silva/De Cuyper/Gross/Fernandes/Hume/O'Nien suspended via a ban not in the public data.

## 5. Other legal strategies tried

* **Selling Haaland** (k=1,2,3, captain becomes Fernandes): GW19-only 68.79 / 70.42 / **71.12**; GW19-22 230.86 / 234.85 / 235.47 (Isak/Thiago/Gabriel in). Best is -3.4 vs roll over four weeks. It is the struct engine that likes this (struct k=3 plan sells Haaland: +3.55 GW19, +5.48 over 4 weeks under struct but **-3.5 under control, -12.9 under ridge**). Not robust.
* **Selling both Haaland and Fernandes**: 69.34 (k=3) / 226.2. Reject.
* **Hits** k=4..8: GW19-only 72.02 / 72.36 / 72.30 / 72.31 / 71.97 before 4/hit, i.e. 68.0 / 64.4 or lower after hits; 4-week 238.19 / 237.80 / 237.60 before hits. No hit pays.
* **Rent-and-undo** (BB-week only upgrade, reverse at GW20): see 2-stage table; best +0.145 over the roll path.
* **Wildcard GW20**: not investigated (out of scope for the 20 min limit).

## 6. Robustness: the individual engine columns disagree more than "correlated agreement" suggests

Re-solving with each engine column substituted (struct, ridge, d4, d6) in place of `control`:

| Engine | roll GW19 | best k<=3 GW19 | roll GW19-22 | best k<=3 GW19-22 | Palmer best GW19 / GW19-22 | Pedro best GW19 / GW19-22 |
|---|---|---|---|---|---|---|
| control | 70.85 | 71.85 | 238.83 | 238.74 (k=1 Egan for O'Nien; roll k=0 is best) | 70.86 / 234.83 | 69.63 / 234.62 |
| struct | 71.84 | 75.39 | 239.21 | **244.69** (sells Haaland) | 74.35 / 241.93 | 71.67 / 238.84 |
| ridge | 69.85 | 70.33 | 240.22 | 241.52 | 69.16 / 237.68 | 69.03 / 238.37 |
| d4 | 71.04 | 73.31 | 234.64 | 236.29 | 72.32 / 233.63 | 70.54 / 232.64 |
| d6 | 71.11 | 72.39 | 239.10 | 239.07 | 71.27 / 235.14 | 69.94 / 234.91 |

Cross-evaluation (plan optimised under one engine, valued under others, 4 weeks): the struct plan (sell Haaland) is -3.5 under control and -12.9 under ridge; the ridge plan is -1.9 under control; i.e. single-engine optima overfit the engine. On the **mean of the five columns** the GW19-22 best k<=3 plan is a 1-transfer Petrovic-for-Kinsky (-0.07 vs roll, a tie) and the roll is mean-5 optimal within noise; the GW19-only 3-transfer plan (Gabriel, Szoboszlai, Roefs for Fernandes, Kinsky, O'Nien) is +1.21 for GW19 but -2.64 for GW20-22. Palmer (k<=3, reinvested) beats the roll over GW19-22 only under struct (241.93 vs 239.21, **+2.7**, still below struct's own best 244.69; ridge -2.5, d4 -1.0, d6 -4.0), and in GW19-only under struct (+2.5), d4 (+1.3) and d6 (+0.2) but not ridge (-0.7) or control (+0.01). Pedro beats the roll under no engine over four weeks and in GW19 only never (struct 71.67 vs 71.84). Palmer's model support is therefore thin, engine-specific (struct, whose start handling for regulars is described in the notes as optimistic) and never sufficient to beat the best alternative plan within the same engine. I do not treat it as decision-changing, but it is the one place where the owner's Palmer preference has any model support.

## 7. What I could not verify / defects

* Free-transfer count (above), any pending GW19 transfers made by the owner since the GW18 deadline (public API shows none), and official chip-expiry wording were not checked from a rules page.
* My objective takes `control` at face value: no re-estimation of start probabilities; the xP includes appearance probability but I did not test each player's minutes separately.
* My multi-week objective ignores GW21+ transfers and price changes; two-stage covers only GW20 transfers. The FT bank beyond GW20 is given no credit (a bias against the roll of ~0.15-0.3 pt per banked FT; the pack credits more).
* My numbers differ from the pack's in the horizon objective (roll 238.83 vs 239.25, 0.42 difference); cause not identified (pack likely adds something such as cover/autosub terms). GW19-only numbers match the pack to two decimals (70.84 / 71.85 / 69.75).
* Captain SD/probabilities use the engines' `sd` column, known to be ~30% too narrow; I showed both.
* Bench Boost scoring: all 15 `control` xP sum to 64.68 (+6.16 captain = 70.84, matches the pack). Best XI without BB = 50.63 + 6.16 = 56.79; the pack's net BB contribution 9.04 implies an autosub/cover value of 14.05 - 9.04 = 5.01 for a normal week. I confirmed the arithmetic, not the 5.01 autosub term (which I did not rebuild).

## 8. Conclusion

Confirm the free-transfer count on the transfers page, then execute the incumbent: Bench Boost GW19, no transfers, Haaland (C), B.Fernandes (VC), bank 0.1m. I could not falsify it: the best alternative (rent two players for the Bench Boost and undo at GW20) is a statistical tie at +0.15 pt and gives away the banked FTs; the 3-transfer plan gains ~1 point in GW19 and loses ~2.6 over GW20-22; Palmer and Pedro cost 4 points over four weeks and need forecast uplifts of ~+18-24% (Palmer) and ~+80% (Pedro) to break even. The recommendation is a weak favourite on the transfer question, a clear favourite on Palmer/Pedro, and a clear favourite (56/44) on Haaland as captain.
