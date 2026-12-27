# gw17_postmortem — tools and raw results behind GW17_POSTMORTEM.md
- `tools/` : every script used (read-only analyses). Paths point at the session scratchpad (`.../scratchpad/s10/gw17pm`); frozen pre-deadline inputs are preserved in `~/elite-fpl-evidence/gw17/`.
- `results/` : raw text/CSV outputs. PROVISIONAL until GW17 is data-checked.
- Re-score when GW17 is final: `tools/refresh_postmortem.sh` (re-fetches official data into a new dated folder, preserves previous outputs). `tools/watch_gw17_final.sh` waits for `data_checked` and runs it once.
- Scripts never write to a ledger, never call the FPL account (public read-only GETs only), and never modify models.
