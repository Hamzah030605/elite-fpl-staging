# GW19 final independent decision (1 Jan 2027) - FINAL: issued 14:57 UTC, confirmed unchanged by the unattended 16:00 UTC refresh (pack finished 16:04 UTC); deadline 18:30 UTC (official)

**CHIP:** Bench Boost. **TRANSFERS:** none (roll). **BANK:** £0.1m. **FREE TRANSFERS:** 3 now (derived, unconfirmed), 4 expected at GW20. **CAPTAIN:** Haaland. **VICE:** B.Fernandes.
**XI (cosmetic under Bench Boost):** Trafford; Silva, De Cuyper, Muharemovic; Wirtz, Gross, B.Fernandes, Barnes; N.Jackson, Calvert-Lewin, Haaland. **BENCH:** Kinsky, Gomez, Hume, O'Nien.
**GW19 expected points 70.84** (fifteen players 64.68 + Haaland captain 6.16); **net Bench Boost value 9.04** (gross bench 14.05 - autosub credit 5.58 + vice cover 0.56).

Evidence: the scheduled 11:00 UTC pack (`~/elite-fpl-evidence/gw19/final_20270101T110621Z`, copy in `gw19_final_20270101/`) completed (18 files, all checksums verify, engine run 20270101T110621Z-48556 verified and legal; 12,553 s on battery). Official data re-read 14:53 UTC: deadline 2027-01-01T18:30:00Z, no status, news, price or caution change for the 15 squad players, Palmer, Pedro, Welbeck, Rogers or Gibbs-White since the 11:06 data; chips used Free Hit GW14, Triple Captain GW15, Wildcard GW17; league Steve 1,146, owner 1,144. Web searches found no reliable news later than 31 Dec.
Palmer for Fernandes -1.09 (GW19) / -1.52 (GW22); Pedro for Jackson -1.84 / -2.87; both -2.70 / -3.12; Palmer with Fernandes and Haaland kept -1.48 / -3.19; optimiser buys Palmer only at forecast x1.3 (GW19-only) to x1.5 (GW19-23), Pedro at x2.0. Strongest alternative: Gibbs-White for Wirtz (70.83, -0.52 over five weeks). No Wildcard at GW20 is advised (+0.1 over GW19-23).
**16:00 UTC refresh (fresh official data fetched 16:00 UTC, engine run 20270101T160007Z-53586, verified, legal, pack `check_20270101T160007Z`, manifest verified): same top plan (F|free|k0: 70.84, 239.25 to GW22, 523.03 to GW27), no status, news or price change for any of the 15 players, Palmer, Pedro or Welbeck, and nothing in the 16:00 pack changes the ranking; see section I.**


## A. Official facts (read 14:53 UTC from the public API) versus inferred

*Direct from official data:* GW19 deadline 2027-01-01T18:30:00Z (next deadline GW20 2027-01-05T18:00:00Z); chip windows (`chips`): Bench Boost 1-19 (expires at this deadline) and 20-38, Wildcard 2-19 and 20-38, Free Hit 2-19 and 20-38, Triple Captain 1-19 and 20-38; squad 15 players, 11 play, at most 3 per club, total spend 100.0m, selling price = purchase + half the rise (`transfers_sell_on_fee` 0.5), `max_extra_free_transfers` 4 (so at most 5 banked); chips used by the owner: Free Hit GW14, Triple Captain GW15, Wildcard GW17; no squad player suspended or flagged; bank £0.1m (history) and squad value £101.9m (GW18 entry history). GW18 is data-checked. *Inferred, not independently confirmed:* three free transfers now and four at GW20 (derived: two banked plus one); that banked free transfers survive a Wildcard (the official rules text is silent; an empirical check on 50 managers' public histories, GW2-12, mispredicted 0 of 19 discriminating weeks for "count unchanged, no +1" versus 14 of 19 for "reset to 1": `docs/v2/STAGE1_REPORT.md`); the GW19 picks are not visible before the deadline (404), so the saved team could not be read.

## B. Defects and whether they touch today's decision
| Defect | Status | Touches today's action? |
|---|---|---|
| Review stage KeyError when the only chip expires this week | **fixed in the active engine** (51fa010; 331 tests) | yes: it blocked the GW19 run; fixed before any run |
| Affordability applied after the top-n cut in `suspension_tree.best_response` | corrected only in independent analysis (`audit_lib.best_response_fixed`); **unresolved in the engine** | no: it affects GW20 response values, not the GW19 ranking (roll minus Palmer +1.72 vs +1.70 under both searches) |
| First-week-only autosub credit in `score_candidate` | unresolved | no: all Bench Boost candidates share the same first week |
| Main-vs-equal review comparator, stop-rule sort, confidence reacting to battery warnings | unresolved (labels only) | no action effect; today's label 'medium' carries a battery warning |
| Booking rate 0.20 vs calibrated 0.158 per appearance | corrected in independent analysis; unresolved in the engine | no: bookings in GW19 ban for GW20 |
| Predictive spread about 30% too narrow | unresolved | affects simulated probabilities only; no probability of winning is claimed |
| "Independent units"/nine-engine wording; uncalibrated P(start) display | unresolved | wording only; the P(start) display matters for reading Pedro and is handled by sensitivity |
| Simulation lacked autosubs/vice cover and used a stale bank (GW18 study) | corrected in independent analysis | not used for today's numbers |
| Decision packs depending on launchd one-shots rather than the tick | partly mitigated (the 11:00 pack ran unattended) | no |

## C. Final comparison table (comparable horizons; expected points under the control forecast, hits charged; 'sim' = paired 2-week simulation, Monte Carlo SE about 0.05 but the simulator's spread is about 30% too narrow)
| strategy | transfers in (buy £) | out (sell £) | hits | GW19 | to GW20 | to GW22 | to GW24 | to GW27 | net BB | bank | FT@GW20 | solver gap (pts) | captain/vice | sim 2wk vs roll |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ROLL (incumbent) | - | - | 0 | 70.84 | 126.3 | 239.25 | 353.34 | 523.03 | 9.04 | 0.1 | 4 | 0.04 | Haaland/B.Fernandes | 0.0 |
| best 1 transfer | Egan 3.9 | O'Nien 3.9 | 0 | 70.75 | 125.79 | 238.74 | 352.83 | 522.51 | 8.97 | 0.1 | 3 | 0.38 | Haaland/B.Fernandes | -0.52 |
| best 2 transfers | Tzolakis 4.8, Egan 3.9 | Kinsky 4.5, Hume 4.1 | 0 | 70.72 | 125.75 | 238.69 | 352.78 | 522.46 | 9.08 | 0.0 | 2 | 0.22 | Haaland/B.Fernandes | -0.63 |
| best 3 transfers (5-week optimum) | Tzolakis 4.8, Egan 3.9, Justin 4.6 | Kinsky 4.5, O'Nien 3.9, Muharemović 5.5 | 0 | 70.86 | 125.67 | 238.24 | 351.88 | 520.9 | 9.04 | 0.7 | 1 | 0.43 | Haaland/B.Fernandes |  |
| best hit (4 transfers) | Petrović 4.5, Egan 3.9, Van Hecke 5.1, Justin 4.6 | Kinsky 4.5, O'Nien 3.9, Hume 4.1, Muharemović 5.5 | 1 | 66.2 | 121.43 | 234.19 | 348.33 | 517.35 | 8.52 | 0.0 | 1 | 0.11 | Haaland/B.Fernandes |  |
| Palmer only (best) | Palmer 9.5 | B.Fernandes 11.7 | 0 | 69.75 | 124.78 | 237.73 | 351.82 | 521.51 | 8.82 | 2.3 | 3 | 0.0 | Haaland/Wirtz | -1.64 |
| Palmer only, 3 transfers | Petrović 4.5, Egan 3.9, Palmer 9.5 | Kinsky 4.5, O'Nien 3.9, B.Fernandes 11.7 | 0 | 69.54 | 124.57 | 237.52 | 351.61 | 521.3 | 8.65 | 2.3 | 1 | 0.33 | Haaland/Wirtz |  |
| Pedro only (best) | Justin 4.6, João Pedro 7.8 | Muharemović 5.5, N.Jackson 7.0 | 0 | 69.0 | 123.81 | 236.38 | 350.02 | 519.04 | 7.77 | 0.2 | 2 | 0.59 | Haaland/B.Fernandes | -2.58 |
| Both (best) | Palmer 9.5, João Pedro 7.8 | B.Fernandes 11.7, N.Jackson 7.0 | 0 | 68.14 | 123.18 | 236.13 | 350.22 | 519.9 | 7.82 | 1.5 | 2 | 0.08 | Haaland/Wirtz | -4.68 |
| GW19-only best (3 swaps) | Tzolakis 4.8, Gabriel 8.4, Szoboszlai 6.9 | Kinsky 4.5, O'Nien 3.9, B.Fernandes 11.7 | 0 | 71.85 | 125.67 | 237.2 | 348.45 | 516.05 | 9.67 | 0.1 | - | 0.06 | Haaland/Gabriel |  |
| GW20 Wildcard prep (BB19+WC20, k3) | Tzolakis 4.8, Gabriel 8.4, Szoboszlai 6.9 | Kinsky 4.5, O'Nien 3.9, B.Fernandes 11.7 | 0 | 71.85 | 127.31 | 240.36 | 354.8 | 524.49 | 9.67 | 0.1 | 1 | 0.35 | Haaland/Gabriel |  |

Strongest argument for / against, by row. *Roll:* a local optimum (no single same-position swap beats its incumbent over four weeks by more than +0.2: O'Nien to Egan), keeps four transfers and £0.1m; against: GW19-only gains +1.0 are available. *One/two transfers:* cost 0.5-0.6 points over the two-week simulation for no GW19 gain; against the roll only if a transfer is needed for availability. *Three transfers (5-week optimum):* equals the roll in GW19 (70.86), costs 1.0 to GW22 and two free transfers. *Hit:* -4.6 in GW19. *Palmer:* independent per-90 reconstruction gives 3.32 (engine 4.30), xGI/90 0.38 against Fernandes 0.72, so the engine is already above his season rates; penalty taker (order 1), direct free-kick order 3. *Pedro:* strong per-90 (xG/90 0.68) but the value is his start probability. *GW19-only three swaps:* +1.01 now, -2.05 to GW22 and -6.98 to GW27 if held, one free transfer; with a GW20 Wildcard it is +1.11 to GW22, ending with 3 banked transfers instead of 5. *Wildcard prep:* worth +0.1 over GW19-23 (later weeks unquantified).

## D. Probability and scoring checks
*Consistency:* inside the structural model P(appear) >= P(start) in 38,810 of 38,810 backtest rows; the displayed start probability (raw, optimistic) and appearance probability (calibrated) are different objects and are not combined in any calculation (the Bench Boost value uses expected points and P(appears) only). Live-run component-level consistency could not be re-checked because the live run does not archive the per-player minutes-state components. *Independent reconstruction* (season per-90 xG/xA/clean-sheet/bonus/card rates, FPL scoring rules, the engine's expected minutes and P(appears), no opponent adjustment; `independent_scoring_reconstruction.csv`): fifteen-player total 71.62 against the engine's 64.68 (+10.7%, mostly goalkeepers and defenders: season clean-sheet rates are high and unadjusted), correlation across the fifteen 0.82, mean absolute difference 0.52; Haaland 6.10 vs 6.16, Fernandes 5.24 vs 5.39, Wirtz 4.35 vs 4.82, Jackson 4.43 vs 4.14, Calvert-Lewin 4.73 vs 4.60. The previous 70.84 is reproduced exactly from the fifteen xP (64.68) plus Haaland's captain extra (6.16). The independent method does not change any ranking that matters: Palmer 3.32 (engine 4.30), Pedro 2.66 at the engine's minutes, and Pedro reaches Jackson's 4.43 only at a start probability of about 0.6 (about 0.5 on the engine's own scaling).

## E. Per-player detail (all 15; last five matches' minutes and points; underlying per-90; set pieces; fixtures to GW27)
See `player_detail.csv` (copy of the scratch table) and `gw19_squad_table.csv`. Headlines: every player started every one of the last five matches except Gomez (78/90/79/70/76 minutes, 4th-highest bench xP, Brighton at home to United), De Cuyper (67/90/86/80/67), Jackson (59/90/87/76/80) and Barnes (90/75/90/84/90); Fernandes, Groß, Barnes, Haaland, Calvert-Lewin, Jackson (order 3), Hume (order 3) are penalty-order players; O'Nien and Hume (Sunderland v Hull at home) and Muharemovic/Calvert-Lewin/Trafford (Leeds v Everton at home) carry the clean-sheet value; six players are one booking from a ban (Silva, De Cuyper, Groß, Fernandes, Hume, O'Nien: four cautions each), which matters for GW20 only (calibrated P(at least one banned) about 0.53-0.60).


## F. Independent adversarial review (separate subagent, own MILP, raw public API; full text `gw19_final_20270101/ADVERSARIAL_REVIEW.md`)
It could not falsify the roll. Verified independently at 14:55 UTC: deadline 2027-01-01T18:30Z, squad 2/5/5/3 and club limits, all 15 statuses 'a', all 15 **sell prices recomputed from the transfer history match the pack exactly** (total 100.4m, bank 0.1m, budget 100.5m). Own MILP (scipy/HiGHS, not the engine's): GW19-only k=0 70.845, k=1 70.83, k=2 71.51, k=3 71.849 (the same three swaps as the pack: Gabriel, Tzolakis, Szoboszlai for Fernandes, Kinsky, O'Nien); hits never pay. Squad held GW19-22: roll 238.83 against 237.20 for the three swaps (+1.01 in GW19, -2.63 over GW20-22). Two-stage (transfers at GW19 and GW20): best roll path 239.36, best spend path 239.50 (+0.15, a statistical tie that uses all four transfers). Palmer best (k2) 234.83 over GW19-22 (about 4.0 below the roll; needs xP x1.18-1.24 on its held-squad objective); Pedro best 234.62 (about 4.2 below; needs x1.5-1.9); both 229-231. Haaland beats Fernandes as captain by 0.77 xP (every engine column +0.48 to +1.12; Fernandes outscores him in about 44% of simulated outcomes). Selling Haaland costs 3.4 over four weeks. One reviewer caution: the structural-only forecast's best plan beats the roll by 5.5 over four weeks but sells Haaland and loses 3.5 under the control forecast and 12.9 under ridge; the mean over five columns leaves the roll optimal within noise.
**Free transfers.** The reviewer could not reproduce 3 (it traced 5 if chips do not affect the bank, 2 if a Wildcard resets it). My own trace over the official history reproduces the three readings: **chip weeks leave the banked count unchanged (the rule supported empirically: 0 of 19 discriminating weeks mispredicted) gives 3; "+1 still added" gives 5; "reset to 1" gives 2.** The count is not confirmed by official data. The decision does not depend on it: with 2 the three-swap plan would cost a hit; with 4-5 the best spend-now path is a 0.15-point tie.

## G. Acceptance questions (status, with evidence)
| # | Question | Status |
|---|---|---|
| 1 | Latest official data verified? | PASS (14:53 and 14:55 UTC independently, and again by the unattended 16:00 UTC refresh on data fetched 16:00 UTC) |
| 2 | Every current player's availability checked? | PARTIAL: official flags and minutes yes; no reliable press-conference text later than 31 Dec was found (searches returned other seasons) |
| 3 | Every legal transfer count optimised? | PASS (k=0..3, k=4 hit, reviewer to k=8; solver gaps <= 0.6 points) |
| 4 | Affordability before truncation? | PASS for the strategy MILPs (budget is a constraint, no shortlist); the engine's own response search still truncates (disclosed) |
| 5 | Spare budget reinvested optimally? | PASS |
| 6 | Palmer genuinely investigated? | PARTIAL: minutes, per-90 stats, penalty order 1, fixtures, break-even, independent reconstruction; no current Chelsea press text |
| 7 | Pedro genuinely investigated? | PARTIAL: minutes, base rates (n=68), manager quotes of 31 Dec, break-even; no confirmed line-up exists |
| 8 | Better players outside my preferences considered? | PASS (whole pool; Gabriel, Szoboszlai, Thiago, Gibbs-White, Isak, Egan etc. appear) |
| 9 | Bench Boost scoring independently verified? | PARTIAL: components reconstructed (total 71.62 vs 64.68, r=0.82) and the reviewer's MILP reproduces 70.845/71.849; the net 9.04 uses the engine's own autosub model |
| 10 | Captaincy independently verified? | PASS (Haaland by 0.77 xP, 56/44) |
| 11 | Vice-captain cover accounted? | PASS (0.56 in the net Bench Boost) |
| 12 | Autosubs in the normal-week comparison? | PASS (5.58) |
| 13 | Future free transfers correctly valued? | PARTIAL: nine-week costs of spending 1/2/3 now are 1.1/1.0/2.3 with solver gaps of 1.3-1.6 |
| 14 | GW20 Wildcard investigated? | PARTIAL: horizon GW19-23 only (+0.1); later benefits not quantified |
| 15 | Absence risks not double counted? | PARTIAL: the plan values add no layer; the simulation's extra injury/ban layers are bounded but not used for the ranking |
| 16 | Compared with simple forecasts? | PASS |
| 17 | Correlated agreement challenged? | PASS |
| 18 | Solver vs predictive accuracy distinguished? | PASS |
| 19 | Reversal assumptions tested? | PASS (break-even scales x1.3-1.5 Palmer, x2.0 Pedro; free-transfer count; engines) |
| 20 | Unresolved defects disclosed? | PASS |
| 21 | Strongest alternative independently checked? | PASS |
| 22 | Stale inputs guarded? | PASS (16:00 UTC refresh on data fetched 16:00 UTC; the publisher marks a result STALE if its data are more than six hours old) |
| 23 | Hindsight bias avoided? | PASS |
| 24 | Prospective evidence preserved? | PASS (hashed packs; git) |
| 25 | Executable without another question? | PASS for the action (Bench Boost, no transfers, Haaland C, Fernandes VC); the free-transfer count does not affect a roll |

## H. Publication and engineering status (1 Jan 2027, 15:25 UTC)
Published copies: this private repository (branch `staging-2`; a private repository returns 404 to anyone who is not signed in with access, which is a permissions matter and not a branch or name problem) and, with the owner's approval, ONE sanitised unlisted gist that is updated in place: https://gist.github.com/Hamzah030605/a0b7fa795fa3219837b2ffcab652b82e (latest text, no login: https://gist.githubusercontent.com/Hamzah030605/a0b7fa795fa3219837b2ffcab652b82e/raw, the bare form that always shows the newest revision).

Publication defects found by the owner's outside review, and what was done (script `scripts/v11/gw19_publish.py`, commit 392c6e3, tested under launchd with no PATH and no Claude session: commit ee4346e, remote blob hashes equal, gist updated, unauthenticated read 200 with identical content):
1. Every published field (chip, transfers with exact buy and sell prices, bank, captain, vice, XI, bench, expected points) is now derived from ONE explicitly selected strategy (default: highest GW19-22 zero-hit plan; an independent override file `docs/v10/GW19_FINAL_JUDGEMENT.json` wins). Previously the transfers came from the top strategy while XI, bench and captain came from the engine's own recommendation.
2. That strategy is verified before publication: 15 distinct players, 2/5/5/3, at most 3 per club, bank not negative and equal to the plan's bank, hits = max(0, transfers - free transfers), captain highest outfield forecast, no unavailable player, expected points reproduced within 0.06.
3. A manifest that is unreadable or mismatched prevents a verified publication (status FAILED, the last verified recommendation shown).
4. `git add`, `git commit` and `git push` return codes are checked and the intended files are proved on the remote by blob hash (not just tip equality).
5. Statuses: INITIAL, RUNNING, FINAL, FAILED, STALE.
6. Exact buy and sell prices and the complete actionable decision are in the published text.
7. The 16:00 refresh, the publisher and the watchdogs are launchd one-shots that work without a Claude session; the publisher finds `gh` and `git` by absolute path because launchd has no PATH.
8. The gist was read back without authentication (curl, no token) and matched byte for byte.
Two further defects found while doing this: the nine-week free-transfer solves in the 11:00 pack hit the solver time limit (5 of 5) and the pack's report section for them was a Python traceback, which the sanitiser correctly refused to publish; the report script now prints a clear message instead (the free-transfer values quoted come from the 31 December analysis run). The 11:00 pack also lists 4 of 43 strategy solves with no solution inside their limit. The pack is not edited (checksums).
The 16:00 UTC refresh is now lean (engine run, strategy solves, Bench Boost-only solves, corrected simulation; the challenge groups are skipped because the full pack took 3.5 hours on battery); it is expected to finish around 17:15 UTC. The watchdogs at 16:30, 17:15 and 17:50 publish RUNNING or FAILED with the last verified recommendation if it has not finished.

## I. The 16:00 UTC refresh (started by launchd at 16:00:01 UTC with no Claude session; finished and published FINAL at 16:04:56 UTC)
- Fresh data fetched 16:00 UTC, engine run 20270101T160007Z-53586: status verified, legal, confidence medium, "Bench Boost, roll the transfer". The run took 4 minutes 55 seconds on mains power (the 11:00 pack took 12,553 s on battery, which is why the solver limits were the binding constraint there).
- Squad flags: none. Status available, no news, for all 15 (Wirtz, Fernandes, Calvert-Lewin, Haaland 100% chance flags). Prices and sell prices identical to the 11:00 pack (total sell value 100.4, bank 0.1).
- Top zero-hit strategy F|free|k0 (no transfers): GW19 70.84, GW19-22 239.25, GW19-24 353.34, GW19-27 523.03, net Bench Boost 9.04; captain Haaland, vice B.Fernandes. Previous top strategy = now top strategy; squad flag/news changes: none.
- Paired corrected simulation vs the roll (two-week): Palmer for Fernandes -1.69 +-0.05; Pedro+Justin for Jackson+Muharemovic -2.57; both -4.74; best one transfer (Egan for O'Nien) -0.51 (probability it beats the roll 0.47); the roll is the top plan.
- Across the two packs, the 39 strategies that solved in both agree to within 0.15 points in GW19-22, except three where the 11:00 solver ran out of time: P|keep Fernandes|k2 (+1.4 now), J|for Calvert-Lewin|k2 (-1.7 now) and the four-transfer hit plan B|sell Fernandes|k4 (+15.2 now, a time-limited incumbent at 11:00). The roll leads every listed plan in expected points at GW19-22, GW19-24 and GW19-27 in both packs. The closest is the one-transfer Egan-for-O'Nien plan, behind by 0.51 to GW22 (0.10 in GW19); in the paired two-week simulation its probability of scoring more than the roll is 0.47, so that pair is a near tie in outcome terms, with the roll ahead in expectation.
- Three solves (P keep Fernandes k1, J for Jackson k1, J for Calvert-Lewin k1) again found no solution inside 150 s; they are single-transfer variants that are dominated by other listed plans. The challenge groups (reinvestment, retain, break-even scale, engines, Wildcard, free-transfer value) were not re-run in the lean refresh; the 11:00 pack and the 31 December analysis hold them.
- Publication: repository commits 14064e3 and b913cd8 (remote blob hashes equal), gist updated and read back without authentication.
