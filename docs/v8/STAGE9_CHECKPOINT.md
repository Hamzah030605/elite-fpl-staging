# Stage 9 checkpoint: weekly decision engine, fail-closed isolation, scheduling (2026-12-11)

Tag: `stage9-decision-engine-2026-12-11` (branch `staging-2`, repository elite-fpl-staging). Previous checkpoint: `7f81769` (GW14 Free Hit robustness review, pushed 2026-12-05).

| Commit | Content |
|---|---|
| 59bb57c | fail-closed test isolation (`elitefpl/safety.py`, markers, conftest, `tests/test_safety.py`), ledger incident audit, `scripts/v8/ledger_audit.py` |
| 15023e2 | the decision pipeline `src/elitefpl/decision/`, `decide` CLI, GW14 regression audit and script, D6 wiring, GW15 chip studies, documentation |
| (this commit) | pre-deadline decision hook and verification phase (`forward/predeadline.py`), launchd agents (`ops/`), the GW15 recommendation, this checkpoint |

Validation at the checkpoint: 250 tests pass with the live ledger and shadow-work variables pointed at trap directories (nothing written); ruff clean on every file in the change; `decide coverage` 25/25; `decide verify` ok; `scripts/v8/ledger_audit.py` ok (138 + 8 manifest files, 189/189 news hashes); a fake-clock rehearsal of the pre-deadline sequence on a scratch ledger delivered through the real hook subprocess. Production (`~/elite-fpl`, head 204dcff) is untouched. Nothing here promotes an experimental model: D4, D5 and D6 remain sensitivity evidence behind the unchanged control ensemble.

## Rollback
1. **Scheduling only** (leaves the code in place, nothing runs by itself): `launchctl bootout gui/$(id -u)/com.elitefpl.decision.tick; launchctl bootout gui/$(id -u)/com.elitefpl.keepawake.dynamic; rm ~/Library/LaunchAgents/com.elitefpl.{decision.tick,keepawake.dynamic}.plist`.
2. **The pre-deadline job back to its previous behaviour** (no decision hook, no verification phase): `git checkout 7f81769 -- src/elitefpl/forward/predeadline.py tests/test_predeadline.py`; the original is also saved at `~/elite-fpl-backups/d6-wire-2026-12-11/predeadline.py.orig`. The decision package stays but is never called.
3. **Everything back to the 2026-12-05 state**: `git branch backup-before-rollback && git reset --hard 7f81769` (the branch keeps the Stage 9 work; the ledger and its decision evidence are not in git and are untouched). Then remove the two agents as in 1.
4. **Back to this checkpoint** from any later state: `git checkout stage9-decision-engine-2026-12-11`.
The live ledger's markers (`~/elite-fpl-ledger/.LIVE_LEDGER`, `~/elite-fpl-shadow-work/.LIVE_STATE`) are independent of git; keep them.

## Moving to another Mac
Clone the repository, rebuild the venv, restore the ledger and shadow-work folders from a verified archive (docs/v8/…, `shasum -a 256`), recreate the two markers, run `elitefpl ledger --verify` and `scripts/v8/ledger_audit.py`, then install the agents from `ops/` (edit the absolute paths if the user name differs).
