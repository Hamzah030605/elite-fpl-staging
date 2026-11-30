# Stage 1 preflight (recorded before any file was modified)

Working copy: `~/elite-fpl-staging-2` (independent clone), branch `staging-2`, started 2026-11-30 18:50 UTC.

## Git state before modification
* `HEAD` = `0867b47` ("Add STAGING.md for the second, independent staging clone"), cut from tag `prod-stable-2026-11-28`
  (production commit `39cfc77`).
* `git status`: clean. `git diff --stat HEAD`: empty. `git stash list`: empty.
* Therefore there were **no uncommitted changes to preserve** in this working copy. All earlier uncommitted work
  (robustness retries, fixed-week chip search, Free Hit scan, correlated perturbations, 11 tests) had already been
  committed in production as `8963d02` and is inherited here unchanged.
* Baseline test run before any change: 49 passed.

## Production fingerprint (re-checked at the end of Stage 1)
| item | value before | 
|---|---|
| production `HEAD` | `39cfc778982748d5d23b2ce02fa5a8d62258d17e` on `main` |
| tracked-source hash (src, tests, pyproject, lock) | `daa774927cd9e92f` |
| on-disk source hash | `be7c4d41eb568f08` |
| `data/processed/models/ridge_form.pkl` | `4fc0662bb0942395` |
| `data/processed/latest/summary.json` | `cbcb95017a06838d` |
| `data/elitefpl.sqlite` | `f035a8a9e9dc3308` |
| files under `data/` | 882 |

## Constraints followed
No commit, push, deploy, authentication to FPL, account change or production-setting change. New work lives only in the
staging working tree. Public, unauthenticated FPL endpoints were used (league standings, entry history, picks, live
points) for rule verification; only aggregate counts were retained.
