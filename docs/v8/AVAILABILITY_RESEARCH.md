# Historical availability intelligence and rotation (Stage 8, Experiments AB and AD)

Pre-registered (Stage 8 AB, AD). Status: **AD population decomposition done for GW13; the three-season AB/AD analyses run after the GW14 deadline on the downloaded snapshots.**

## AD tonight: where the unflagged zero-minute risk actually is (GW13, 388 unflagged players with minutes this season)
| Group | n | zero minutes | 60+ minutes |
|---|---|---|---|
| all unflagged | 388 | 22.9% [19.0%, 27.4%] | 52.8% |
| owned under 1% | 234 | 32.1% [26.4%, 38.3%] | 39.7% |
| owned 1 to 5% | 94 | 10.6% [5.9%, 18.5%] | 69.1% |
| owned 5 to 15% | 35 | 2.9% [0.5%, 14.5%] | 77.1% |
| owned 15% or more | 25 | 12.0% [4.2%, 30.0%] | 80.0% |
| regulars (60%+ of season minutes) | 164 | **6.1% [3.3%, 10.9%]** | 78.0% |
| rotation (30 to 60%) | 87 | 18.4% [11.6%, 27.8%] | 54.0% |
| fringe (under 30%) | 137 | 46.0% [37.9%, 54.3%] | 21.9% |
| owned 5% or more and regular | 55 | 5.5% [1.9%, 14.9%] | 83.6% |
**Answer to the pre-registered question:** the 23% headline comes overwhelmingly from established non-playing squad members (fringe players: 46%; under 1% ownership: 32%). **For credible FPL assets the unflagged zero-minute rate is about 5 to 7%.** My Stage 7 statement that most minutes risk is rotation among unflagged players was misleading and is corrected there. One gameweek: intervals are wide and a three-season estimate is needed before any decision.
## Plan after GW14 (pre-registered)
* **AB:** flag accuracy by state per season with Wilson intervals; whether the news text adds information beyond the flag and minutes history (rule-based keyword classes: injury type, return date, suspension, loan or transfer, international duty; no language model supplies a probability; chronological splits); time from first news to the deadline; return-from-injury patterns; unexpected absences and starts; injury against tactical absence (flagged against unflagged); expected points gained by replacing the minutes model's availability probability for flagged players with the calibrated one (Experiment P sets and the season simulator). Framework: `experiments/availability.py`.
* **AD:** restrict to credible candidates (top 30 per position by forecast or owned by at least 5%); test the incremental value of starting frequency, substitution pattern, congestion, positional competition and workload beyond the incumbent minutes model; decision-level test as in Experiment P. **No re-opening of rejected minutes-model families without a new information source;** European participation is not available from free sources identified, which is a stated limitation.
**Credible remaining improvement:** for flagged players, bounded by the availability ceiling (+2.1 points per gameweek, perfect knowledge) times a small attainable share; for unflagged credible candidates, bounded by a 5 to 7% absence rate that cannot be forecast better than a few percentage points. **Estimated:** 0.1 to 0.3 points per gameweek, uncertain; **cost:** minutes of compute after the download.
