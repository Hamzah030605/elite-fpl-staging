# GW14 chip decision with tightened bounds (study 20261204T214317Z)

State: bank 2.4m, free transfers 1, chips available ['bb', 'fh', 'tc', 'wc']; horizon GW14 to GW19; objective in expected points, undiscounted, as the production chip search. No-chip baseline (stage 0): 347.47. Wall time 21 minutes. **Nothing is executed.**

| First action in GW14 | Best feasible objective (LB) | Upper bound, solved set | Upper bound incl. unsolved completions | Best remaining schedule | Completions solved / refined / total |
|---|---|---|---|---|---|
| Free Hit | 369.62 | 369.65 | 369.65 | FH GW14, TC GW15, WC GW16, BB GW19 | 25 / 1 / 80 |
| Wildcard | 369.60 | 369.79 | 371.62 | WC GW14, TC GW15, BB GW16, FH GW19 | 25 / 5 / 80 |
| No chip | 368.73 | 368.89 | 369.29 | FH GW15, WC GW16, TC GW17, BB GW19 | 25 / 3 / 260 |
| Triple Captain | 368.56 | 368.67 | 368.68 | TC GW14, FH GW15, WC GW16, BB GW19 | 25 / 1 / 105 |
| Bench Boost | 368.00 | 368.18 | 368.89 | BB GW14, WC GW15, TC GW16, FH GW19 | 25 / 3 / 105 |

Separation (LB of the row's first action minus the upper bound *including unsolved completions* of the column's, interaction term assumed at most 1.93, the largest observed; positive = separated):

| | Free Hit | Wildcard | No chip | Triple Captain | Bench Boost |
|---|---|---|---|---|---|
| Free Hit | - | -2.00 | +0.33 | +0.93 | +0.73 |
| Wildcard | -0.04 | - | +0.32 | +0.92 | +0.71 |
| No chip | -0.91 | -2.89 | - | +0.05 | -0.16 |
| Triple Captain | -1.09 | -3.06 | -0.73 | - | -0.33 |
| Bench Boost | -1.64 | -3.62 | -1.28 | -0.68 | - |

**Recommendation: Free Hit in GW14.** Highest best-feasible objective: Free Hit (369.62). It is separated from no chip.
**Strongest alternative: Wildcard**, +0.01 objective points behind; NOT separated (the gap is inside the bound uncertainty).

**Strongest practical alternative: no chip** with the week's transfer decision taken as the production plan makes it (this study's best no-chip schedule rolls the free transfer; transfer-versus-roll differences are ties, Experiment S4.4), 0.88 expected points behind; keeps every chip option open.

**How strong is this?** The recommended chip leads no chip by 0.88 expected points over six gameweeks and is separated from it by only +0.33 against the conservative upper bound (+0.73 against the solved set alone). Stated advantages realise at 0.3 to 0.7 of face value (Stage 3), so the expected realised gain is about 0.3 to 0.6 points against a gameweek outcome standard deviation of 14 to 26: **this is a toss-up between the chip and no chip, with a marginal edge for the chip; it is not a demonstrated advantage.** A Wildcard that ties with a Free Hit is not preferred: it is irreversible and its upper bound is unresolved.

Caveats: the unsolved completions are covered only by additive screening and the largest interaction term observed among the best completions (1.93 points; a different true maximum would move the bounds one for one); a separation is therefore a statement about this solved set plus that assumption, and a margin of a few tenths is not robust. The objective is forecast expected points (stated advantages realise at 0.3 to 0.7 of face value, Stage 3) and the outcome standard deviation of a gameweek decision is 14 to 26 points, so a difference of a few points is a tie in realised terms even when the solver separates it.

## Squad trajectory: Free Hit first

* GW14: chip FH; captain Haaland; hits 0; in -; out -
* GW15: chip TC; captain Haaland; hits 0; in -; out -
* GW16: chip WC; captain Haaland; hits 0; in Trafford, Hill, Groß, Tzolakis, Justin, Ajer; out Kinsky, Verbruggen, Diop, Thomas, Van Hecke, Tavernier
* GW17: chip -; captain Haaland; hits 0; in -; out -
* GW18: chip -; captain Haaland; hits 0; in -; out -
* GW19: chip BB; captain Haaland; hits 0; in -; out -

## Squad trajectory: Wildcard first

* GW14: chip WC; captain Haaland; hits 0; in Trafford, Silva, Hill, Groß, Petrović, Barry, Justin; out Kinsky, Verbruggen, Diop, Thomas, Van Hecke, Tavernier, Evanilson
* GW15: chip TC; captain Haaland; hits 0; in -; out -
* GW16: chip BB; captain Haaland; hits 0; in -; out -
* GW17: chip -; captain Haaland; hits 0; in -; out -
* GW18: chip -; captain Haaland; hits 0; in -; out -
* GW19: chip FH; captain Haaland; hits 0; in -; out -
