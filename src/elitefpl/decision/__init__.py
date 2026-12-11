"""Weekly decision-selection pipeline (read-only with respect to FPL; nothing here authenticates, transfers or plays a chip).

Two pipelines exist side by side:
  * the *standard forecast pipeline* (``elitefpl run`` / ``shadow run`` / ``candidates run`` / ``predeadline``): forecasts, one optimised plan per horizon and a chip-timing search;
  * the *full decision-selection pipeline* in this package (``elitefpl decide``): everything that selected the GW14 Free Hit squad, generalised to any gameweek and chip state
    (frozen information, state validation, engine matrix, H2 chip study under control and D4, first-action enumeration, horizon analysis, robustness, automatic substitutions,
    captaincy and bench optimisation, late-news sensitivity, live verification, report, immutable evidence).
"""

PIPELINE_VERSION = "decision-v1"
