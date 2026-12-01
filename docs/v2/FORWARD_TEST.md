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

## Pre-deadline orchestration (installed 2026-11-30, every 5 minutes)
`elitefpl predeadline` is called every five minutes (`com.elitefpl.ledger.predeadline`); each call decides from the clock alone what is due, holds an
exclusive lock (no overlapping runs) and is idempotent. Per gameweek:

| Phase | When (minutes before the deadline) | What |
|---|---|---|
| Heavy run | 125 down to 60; hard cut-off at 40 | One shadow run on one frozen information set: **production first** (normal priority, about 5 minutes), then staging with the D4 challenger (low priority, 15-20 minutes), then the candidate archive. Every side is killed (whole process group) when it runs out of time; a side with no time left is skipped and recorded. |
| Final refresh | 25 down to 6 | About 6 public requests. Re-optimises (fast mode, about 1 minute, production first) only if something **material** changed and at least 12 minutes remain. |
| Always | | The last *validated* recommendation per side is retained (`predeadline/GW<n>/last_good/`, every version kept under `history/`), written to `LATEST_RECOMMENDATION.md` with its data freshness, phase outcomes and failures. |

Material change = for a player in the squad, a first-week transfer, a captain pick or the top eight projections: a status change, a change of at
least 25 points in the chance of playing, new news on a non-available player, or a price change; or a changed squad (a transfer or chip was made),
a moved deadline or moved fixtures. Fallbacks, in order: the last validated run of this job (retained even if later runs fail); if production fails the
heavy run it is retried once in fast mode; then production's own latest summary if it is for this gameweek (flagged FALLBACK); otherwise an explicit
"NO validated recommendation" alarm. A failed staging or challenger run never displaces the production recommendation. All execution is read-only with
respect to FPL. Read `~/elite-fpl-ledger/LATEST_RECOMMENDATION.md` for the current answer.

## Keeping the Mac awake (the single biggest reliability risk)
launchd cannot run anything while the Mac sleeps, and no software can wake a sleeping Mac without administrator rights. Before each deadline window
(from 125 minutes before the deadline until 45 minutes after it):
1. Keep it plugged in and the lid open (a closed lid sleeps it unless an external display is attached). In System Settings > Battery (or Energy), turn on
   "Prevent automatic sleeping on power adapter when the display is off".
2. Run `~/elite-fpl-staging-2/ops/keep_awake_until_deadline.sh` in a terminal (it holds a `caffeinate` assertion until 45 minutes after the next deadline; stop it
   with Ctrl-C or `pkill caffeinate`). It changes no setting.
3. Optional, needs your password: schedule a wake for the start of the window, for example for the GW13 window (this Mac's clock is UTC):
   `sudo pmset schedule wake "12/01/2026 16:15:00"`. List scheduled events with `pmset -g sched`.
4. The orchestrator also holds a `caffeinate` assertion while a run is in progress, but that only protects a run that has already started.
5. Check afterwards: `elitefpl ledger --health` (last success), `~/elite-fpl-ledger/logs/snapshot.log`, and `predeadline/GW<n>/state.json`.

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
elitefpl predeadline                    # orchestrator tick (called every 5 minutes by launchd)
elitefpl challenger train | info        # frozen, versioned D4 challenger bundle (staging only)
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
