# GW19 Bench Boost analysis (31 Dec 2026, 12:01 UTC data 11:49)

`PACK.md` is the immutable pack produced by `scripts/v11/gw19_refresh.py` (original, hashed and read-only: `~/elite-fpl-evidence/gw19/analysis_20261231T120155Z`). Result: **Bench Boost with the current fifteen, no transfers** (the free optimum, "neither player", is identical).
Palmer and João Pedro strategies are all below it (Palmer for Fernandes -1.10 xP in GW19 and -1.52 through GW22; Pedro for Jackson -1.52 and -2.58; both -2.70 and -3.12; hits never pay). Method: 43 exhaustive HiGHS solves (unrestricted pool, Bench Boost forced in the expiring week, exactly k transfers) plus a GW19-only objective, evaluated with the corrected tools of `docs/v10/GW18_MATH_AUDIT.md`.
Final and last-check refreshes are scheduled in launchd for Fri 1 Jan 11:00 and 16:00 UTC (`com.elitefpl.gw19.final1100`, `com.elitefpl.gw19.check1600`; remove after use).
