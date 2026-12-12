# Pre-registration: replacing the 0.3-point chip threshold (written before any result was computed, 2026-12-12)

## Question
When the optimiser's forecast says "rebuild now" (Wildcard) beats "keep the squad and make limited transfers" by a small margin, does the rebuild actually deliver more points?
The incumbent rule treats chips within 0.3 objective points as tied and otherwise follows the control objective. On 2026-12-12 it selected an eight-player Wildcard on a 0.69-point margin.

## Candidate policy v2 (specified now, independent of GW15)
Rebuild only if the curse-adjusted pure-points margin is positive:

    adj = margin_pure - (1 - r) * G

* margin_pure: forecast lineup points (minus hits) over the 5-week window, rebuild minus limited-transfer plan.
* G: chip-neutral forecast gain of the rebuild squads over keeping the current squad (the part of the advantage that rests on newly bought players), floored at 0.
* r: forecast-advantage realisation ratio of optimiser-style selections (top two by forecast versus the next six in the same position and price band, five-week sums), estimated ONLY on seasons other than the
  one being evaluated (leave-one-season-out), clipped to [0, 1].

v2 is never more willing to rebuild than the incumbent: a rebuild needs both the incumbent's rule (objective margin > 0.3) and adj > 0.

## Data and protocol
* Seasons 2024-25 and 2025-26 (walk-forward archive forecasts `forecasts_s2`, model `ensemble`; historical prices, clubs and minutes; development data used to build the models, so not independent).
* Squads at each decision week come from a simulated weekly one-transfer manager (`experiments.policy_sim`, horizon 3), so they drift like real squads.
* Decision weeks GW6-GW33. At each week two branches from the same squad: LIMITED (no chip; production weekly rule) and REBUILD (Wildcard forced this week). Both then follow the same weekly rule for four more weeks.
* Realised outcome: points of weeks k..k+4 (hits subtracted, automatic substitutions exact). Wildcard scarcity is ignored in the realised comparison (it favours REBUILD, so it is conservative for v2's case).

## Promotion criterion (fixed now)
Promote v2 to decide the chip only if, on the DISAGREEMENT set (incumbent rebuilds, v2 does not), pooled over both seasons:
1. the mean realised REBUILD minus LIMITED difference is below zero with a one-sided 90% block-bootstrap upper bound (blocks of 5 decision weeks) below zero, AND
2. both seasons have a negative mean.
Otherwise the incumbent stays in charge; v2 is reported beside it (shadow) and recorded for prospective evaluation.

## Secondary (descriptive, no decision attached)
Realised versus forecast margin by margin bin (<=0.3, 0.3-1, 1-3, >3), and the slope of realised on forecast margin.
