"""Subprocess entry point for one decision stage: ``python -m elitefpl.decision.run_stage <stage> <stage_dir>`` (the orchestrator sets ELITEFPL_DATA_DIR for frozen-data stages)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from elitefpl.decision import stages_a as A
from elitefpl.decision import stages_b as B


def main(stage: str, out: Path) -> int:
    c = json.loads((out / "ctx.json").read_text())
    ctx = A.Ctx(event=c["event"], rec=Path(c["rec"]), fhash=c["fhash"], run_dir=Path(c["run_dir"]), stage_dirs={k: Path(v) for k, v in c["stage_dirs"].items()},
                workdir=Path(c["workdir"]), bundle=Path(c["bundle"]), params=c["params"], log=lambda m: print(m, flush=True))
    table = {"frozen": A.stage_frozen, "engines": A.stage_engines, "horizons": B.stage_horizons, "robust": B.stage_robust, "autosub": B.stage_autosub, "latenews": B.stage_latenews,
             "decision": B.stage_decision}
    if stage in table:
        table[stage](ctx, out)
    elif stage.startswith("chipstudy_"):
        A.stage_chipstudy(ctx, out, stage.split("_", 1)[1])
    elif stage.startswith("actions_"):
        A.stage_actions(ctx, out, stage.split("_", 1)[1])
    else:
        print(f"unknown stage {stage}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], Path(sys.argv[2])))
