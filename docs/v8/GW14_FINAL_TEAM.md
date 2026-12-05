# GW14: the team to submit (combined production and DEV/D4 evidence, 2026-12-05 01:10 UTC)

Nothing was executed on any account. Frozen-data runs: production control ensemble and the frozen D4 challenger, same freeze (2026-12-04 23:26:40 UTC); prices and budget re-checked live at about 00:50 UTC.

## Decision: play the Free Hit in GW14
| First action | Control ensemble (production), GW14-19 expected points | D4 challenger |
|---|---|---|
| Free Hit | **369.62** (gap 0.03) | **369.35** (gap 0.14) |
| Wildcard | 369.60 (tie; irreversible; upper bound unresolved) | 368.57 (0.78 behind; not separated once unsolved completions are allowed for) |
| No chip | 368.73 | 366.07 |
Free Hit leads no chip by +0.88 (control, thin) and +3.28 (D4; +2.69 above no chip's conservative upper bound). Both engines schedule the remaining chips identically after the Free Hit: Triple Captain GW15, Wildcard GW16, Bench Boost GW19 (weeks illustrative, re-planned weekly). The structural-only engine agrees in sign (+5.15). The ridge-only sensitivity run was abandoned (superseded).

## Free Hit squad (15 players; ids, clubs and live prices verified)
GK: Trafford (LEE, 5.2), Dubravka (TOT, 3.8). DEF: Justin (LEE, 4.6), Silva (BOU, 5.2), Hill (BOU, 5.8), Gabriel (ARS, 8.2, you own, selling 8.1), Thomas (COV, 4.0, you own). MID: Wirtz (LIV, 7.9, own, selling 7.7), Barnes (NEW, 6.3, own, selling 6.2), B.Fernandes (MUN, 11.6), Ahoka (SUN, 4.4), Hughes (CRY, 4.2). FWD: N.Jackson (AVL, 7.2), Calvert-Lewin (LEE, 6.2, own, selling 6.1), Haaland (MCI, 15.7, own, selling 15.6). **Beware two players named Thomas and two named Hughes: the Thomas is Coventry's £4.0m defender and the Hughes is Crystal Palace's £4.2m midfielder.**
* Legal: 2 GK, 5 DEF, 5 MID, 3 FWD; three Leeds players (the maximum); no flags, all status available.
* **Affordability: £99.7m against a budget of £99.7m (retained players count at selling price): exactly zero slack at 00:50 UTC prices.** If the app shows you £0.1m short after any price move, swap Ahoka (SUN, £4.4m) for Yates (NFO midfielder, £4.3m, expected minutes 39); that costs about 0.07 expected points.
* Predicted GW14 minutes (production): Trafford 84, Justin 79, Silva 84, Hill 84, Gabriel 84, Wirtz 79, Barnes 83, B.Fernandes 84, N.Jackson 76, Calvert-Lewin 81, Haaland 83; bench Dubravka 1, Thomas 81, Ahoka 52, Hughes 5.

## Team sheet
* XI (4-3-3): Trafford; Justin, Silva, Hill, Gabriel; Wirtz, Barnes, B.Fernandes; N.Jackson, Calvert-Lewin, Haaland.
* **Captain B.Fernandes, vice-captain Haaland.** Captaincy is a near coin flip (control prefers Haaland by 0.12; D4 by 0.55, the structural model by 0.97 and the A1 stack by 0.13 prefer Fernandes); the engine average favours Fernandes by 0.21 expected points. Changes my earlier note (Haaland captain) because the DEV evidence was added.
* **Bench order:** 1. Dubravka (GK), 2. Thomas, 3. Ahoka, 4. Hughes. (The substitution tool preferred Ahoka before Thomas under its structural simulation; Thomas is more likely to play and scores more when he does, so Thomas stays first.)
* Expected GW14 points: control 56.3 (captain Fernandes; 56.4 with Haaland), D4 58.4, average 57.3. Cumulative GW14-19: control objective 369.62 (weekly XI expectations 353.2), D4 369.35 (352.6).

## Alternatives and checks
* The D4-optimal Free Hit squad (Muharemović, Manzambi, Petrović, Thiaw, O'Nien in place of Justin, Gabriel, Dubravka, Thomas, Ahoka) scores 57.12 on the engine average against 57.30: no better, and it was not price-verified.
* **Tavernier instead of Ahoka:** not a legal swap (zero slack); forcing Tavernier in makes the solver drop others and lowers the deterministic score by 0.3 (56.06 against 56.37); the exact automatic-substitution simulation is inconsistent in sign (structural -0.14, ensemble-calibrated +0.19). No evidence that retaining Tavernier helps; Ahoka stays.
* Qualifications: the automatic-substitution simulation uses the structural model (and its ensemble-calibrated variant over-weights rarely playing players), so its small differences are not decision evidence; the paired GW14 simulation is a normal approximation; the Free Hit's one-week gain does not by itself establish the six-week strategy, which rests on the solver objective. Prices change daily (about 01:30 UTC): submit before then if you can.
* After you submit: tomorrow's jobs are read-only; the hourly squad snapshot will show how your transfers or chip were read.
