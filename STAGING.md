# Staging replica 2 of elite-fpl

An **independent clone** (its own `.git`, its own `.venv`, its own `data/` copy) cut from the saved production tag
`prod-stable-2026-11-28`. It shares nothing with `~/elite-fpl` or `~/elite-fpl-staging`, so experiments here cannot
affect them, and its git history also works as an extra local backup of the project.

| | Production | Staging 1 | Staging 2 (this) |
|---|---|---|---|
| Folder | `~/elite-fpl` | `~/elite-fpl-staging` | `~/elite-fpl-staging-2` |
| Branch | `main` | `staging` | `staging-2` |
| Git history | own `.git` | shares production's `.git` (worktree) | own `.git` (clone; `origin` = production) |
| Dashboard port | 8501 | 8502 | use `--port 8503` |

Read-only against the FPL API: it never logs in, makes transfers or plays chips.

```bash
cd ~/elite-fpl-staging-2
.venv/bin/pytest -q
.venv/bin/elitefpl run --sensitivity 24
.venv/bin/elitefpl dashboard --port 8503
```

## Pull production fixes into this copy
`git fetch origin && git merge origin/main`

## Promote a feature to production (needs the owner's explicit approval)
From `~/elite-fpl`: `git fetch ~/elite-fpl-staging-2 staging-2 && git merge FETCH_HEAD`, run the tests, then tag
a new `prod-stable-<date>`. Only promote changes that meet the acceptance criteria in `docs/AUDIT_2026-11-27.md`.

## Roll back
Production: `cd ~/elite-fpl && git switch --detach prod-stable-2026-11-28`.
