# Prospective evaluation of the alternative decision policy (pre-registered 2026-12-12, before any prospective result)

## Question
Should the curse-adjusted policy v2 (`docs/v10/PREREG_POLICY_BACKTEST.md`) ever replace the incumbent rule's Wildcard or Free Hit choice?
The retrospective backtest (56 decisions) found no disagreement, so it could not answer. This protocol collects forward evidence.

## What is recorded, automatically, every gameweek
* Before the deadline: the mechanical recommendation, the challenger, every compared plan, their forecasts and the run that produced them.
* The owner's optional stated choice; after the deadline, the team actually played.
* Once the gameweek is final: official points of every recorded plan (official automatic substitutions).
* Once five gameweeks are final: the recommended and challenger squads held unchanged for those five weeks.

## Which gameweeks count
* From GW16 2026-27. **GW15 and everything earlier is excluded**: GW15 motivated the policy.
* A gameweek counts for the primary test only if the incumbent played a Wildcard or Free Hit and the challenger recorded a different plan.
* The last publication made before the deadline is the one judged. Later runs, re-runs or edits do not exist for this purpose.

## Primary outcome
D = challenger minus mechanical, five-week held-squad points (`prospective.score_horizon`): week one exactly as recorded; weeks two to five the same fifteen players (for a Free Hit,
the squad owned before it), XI, captain and bench from that week's own published forecast, no transfers, no chips, official points.

## Promotion requires ALL of
1. at least 8 counting gameweeks;
2. mean D above 0, with a one-sided 90% bootstrap lower bound above 0;
3. no single gameweek contributing more than half of the summed D;
4. the owner's explicit approval. Promotion is never automatic.

Otherwise the incumbent rule stays.

## What this can realistically show
There are two Wildcards and two Free Hits per season, so **8 counting gameweeks cannot occur within one season**. v2 will therefore not be promoted on prospective evidence in 2026-27.
It stays a second opinion on the dashboard.

## Secondary (reported, decides nothing)
For every gameweek and every pair of recorded plans whose forecasts differ: the share of the forecast difference that actually happened (`prospective.realisation`). This is evidence about the
ratio r = 0.83 that v2 assumes. Changing r, the rules above or the policy means a new version of this protocol and a fresh count.
