# Forward-test ledger and shadow testing: operations guide

Purpose: collect genuinely out-of-sample evidence. Historical archives lack injury news, so the only way to learn how the
engines behave on real availability information, and the only unbiased test of production against staging, is to archive what
was knowable before each deadline and score it afterwards. Nothing in the ledger influences any decision.

## Where things live
| What | Path |
|---|---|
| Ledger (outside every repository) | `~/elite-fpl-ledger/` (override with `ELITEFPL_LEDGER_DIR`) |
| Hourly archive of news/availability, prices, fixtures, squad state | `news/`, `fixtures/`, `squad/` (deduplicated, never overwritten) |
| Immutable deadline-time snapshots | `deadline/GW<n>/<UTC stamp>/` (read-only files and directories, SHA-256 manifest) |
| Full pipeline runs of the staging engine | `runs/<UTC stamp>/` (forecast table, recommendation, provenance) |
| Shadow records (production and staging side by side) | `shadow/GW<n>/<UTC stamp>/{production,staging}/` + `record.json`, `manifest.json` |
| Realised scores and the cumulative comparison | `shadow/scores/GW<n>.json`, `shadow/cumulative.json` |
| Health, storage, logs | `health.json`, `logs/snapshot.log` (rotating), `logs/launchd-*.{out,err}` |

## Scheduled jobs (macOS launchd, user agents; installed 2026-11-30)
| Label | Interval | Command | Network use |
|---|---|---|---|
| `com.elitefpl.ledger.snapshot` | hourly, at minute 5 (wall-clock trigger) | `elitefpl snapshot` | 2 bulk requests (bootstrap-static, fixtures) + about 5 public entry pages, once per run |
| `com.elitefpl.ledger.deadline-watch` | every 5 minutes on the clock | `elitefpl snapshot --deadline-watch` | none unless a deadline is under 20 minutes away; then one capture (about 7 requests) per deadline |

Both run the staging-2 code (`~/elite-fpl-staging-2/.venv`), never authenticate, and never touch production. The deadline-watch
job is an addition to the approved hourly job: an hourly cadence cannot reliably land inside the last minutes before a
deadline. Remove either with `launchctl bootout gui/$(id -u)/<label>` and delete its plist in `~/Library/LaunchAgents/`.
**The Mac must be awake.** launchd cannot run jobs while the machine sleeps or the user is logged out; a missed hour is a gap in
the archive (a first version used interval triggers, which count awake time only and did not fire for 2.5 hours on 2026-11-30; they were
replaced by wall-clock triggers, which launchd runs on wake). To capture the Tuesday 1 Dec 18:30 UTC deadline, keep the Mac awake
from about 18:00 UTC (or run `elitefpl snapshot` by hand shortly before it).

### Guarantees
* **Idempotent**: unchanged news, fixtures and squad state are not rewritten (content hash); a file is never replaced.
* **No overlap**: an exclusive lock makes a second concurrent run exit immediately with `{"skipped": "busy"}`.
* **Bounded requests**: no per-player calls; at most about 7 requests per run and about 7 more per deadline capture.
* **Failures**: each run retries 3 times with exponential back-off (20 s, 40 s), logs every attempt, records
  `consecutive_failures`, `last_error`, `last_success_at` in `health.json`, and exits non-zero only after the retries.
* **Storage monitoring**: `health.json` carries ledger size and free disk; warnings at a 2 GB ledger or under 5 GB free.
* **Immutable deadline snapshots**: written read-only with a manifest; `elitefpl ledger --verify` re-hashes everything and also
  reports any file that is writable again. Predictions are never rewritten retrospectively: a new run adds a new record.

## Candidate forecasts (Stage 2 finalists, forecasts only)
`elitefpl candidates run` archives, immutably under `candidates/GW<n>/<stamp>/`, for every player and each of the next five gameweeks:
the production ensemble (identical to production's own projection: verified to 0.0 difference), the structural forecast, the
fixture-aware ridge ensemble (Experiment A), the minutes-distribution stacked ensemble (Experiment D) with its minutes probabilities,
and the naive and shrunk points-per-game baselines. `elitefpl candidates score --event N` compares them with realised points
(accuracy, top-20, captain among the 20 most-owned, template-squad lineup) once the gameweek is final. No decision uses them.

## Pre-deadline job (opt-in, not installed)
`elitefpl predeadline` runs one shadow run and one candidate archive when the next deadline is 3 to 8 hours away and nothing was
recorded in that window (idempotent if scheduled hourly). It costs 20-40 minutes of CPU per gameweek, so `ops/com.elitefpl.ledger.predeadline.plist`
is provided but not loaded; without it the shadow and candidate records exist only when someone runs the commands.

## Commands
```
elitefpl snapshot                       # one idempotent capture now
elitefpl ledger --health                # last success/failure, storage report
elitefpl ledger --verify                # integrity and immutability check of every archive
elitefpl ledger --event 13              # score the archived forecast of GW13 against realised points
elitefpl shadow run                     # production + staging from one frozen information set (about 20-40 minutes)
elitefpl shadow score --event 13        # realised points of every archived recommendation, then the cumulative comparison
elitefpl shadow report                  # cumulative comparison only
elitefpl candidates run | score --event N | report   # Stage 2 candidate forecasts
elitefpl predeadline                    # opt-in job body (see above)
```

## How a shadow run guarantees identical information
1. The public data (bootstrap-static, fixtures, the entry's public pages and every element history) is fetched once into a frozen
   cache; element histories younger than 3 hours are copied from existing caches, so a run costs a handful of requests.
2. Each side gets a private data directory seeded with a copy of the frozen cache plus its own model files. The production
   repository is only *executed* (its code is read, its `data/` is never touched). The staging run writes its full run archive into the ledger.
3. After both runs the cache of each side is compared with the frozen manifest. `identical_information` is true only if neither
   side changed a frozen page and any extra page fetched was byte-identical on both sides. Otherwise it is recorded as false.
4. Both recommendations are copied into `shadow/GW<n>/<stamp>/`, hashed, and made read-only.

## What is recorded for each side
Recommended XI, captain and vice-captain, bench order, transfers (and the alternatives from the 1/3/5-week and no-chip plans),
hits, chip recommendation and the chip schedule, expected points, validation results, the model description, the code identity
(git commit plus hashes of any uncommitted files) and the run log. **Predictive intervals are not produced by either engine yet**;
Experiment E of Stage 2 develops them, and until then the field is recorded as null rather than invented.

## Scoring rules
`shadow score` applies each recommendation to the realised gameweek with the official mechanics (automatic substitutions in bench
order with formation limits, vice-captain fall-back, Triple Captain, Bench Boost) and subtracts 4 per hit. Scores read before the
gameweek lockdown (09:00 UK time the day after the last match) are marked `final: false` and are excluded from the cumulative
comparison, because bonus points can still change.

## Reading the cumulative comparison
Prospective results from single gameweeks are very noisy: the Stage 1 counterfactual pilot measured standard deviations of 15 to
26 points per four-week decision between policies, which puts the minimum detectable difference for 16 such decisions at 11 to
18 points (docs/v2/counterfactual_pilot.json). The cumulative comparison therefore reports the interval alongside the point
estimate and is evidence to accumulate, not a decision rule. Promotion rests on the retrospective counterfactual evaluation plus
this prospective record taken together.
