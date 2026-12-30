"""How this storey's plan lies over the plan of the storey below (W1.421; design: bim-reader-job.md, "A storey laid over the one below"). No AI.

    python proto/w1232/over.py CONFIG.json RUN_DIR BELOW_CONFIG.json BELOW_RUN_DIR

After the last build.py of both. Writes `over` into RUN_DIR/answers.json, for the list: {"below", "below_walls", "shift", "signs", "why", "weight"}. The run below is only read.
`below_walls` marks the plan it was compared with: a run below that is built anew needs this step again, else the list asks.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from bim.joblist.places import walls_mark
from bim.reader.job.door_sheet import read_door_sheet
from bim.reader.job.laid_over import Plan, laid_over


def plan(config: Path, run: Path) -> Plan:
    cfg, answers = json.loads(config.read_text()), json.loads((run / "answers.json").read_text())
    scale = json.loads((run / "found.json").read_text())["scale"]
    sheet, k = read_door_sheet(Path(cfg["plan"])), scale / 1000
    x0, y0, x1, y1 = cfg["plan_box_mm"]

    def on(p) -> bool:
        return x0 * k < p[0] < x1 * k and -y1 * k < p[1] < -y0 * k
    words = [(w[0], ((w[1][0] + w[1][2]) / 2 * k, -(w[1][1] + w[1][3]) / 2 * k)) for w in sheet.words]
    return Plan([s for s in sheet.lines(scale) if on(s[0]) and on(s[1])], [w for w in words if on(w[1])],
                [tuple(p) for w in answers["walls"].values() if w["external"] for f in ("face_a", "face_b") for p in w[f]], scale)


def main(config: Path, run: Path, below_config: Path, below: Path) -> None:
    got = laid_over(plan(config, run), plan(below_config, below))
    path = run / "answers.json"
    out = json.loads(path.read_text())
    out["over"] = {"below": json.loads(below_config.read_text())["plan_number"], "below_walls": walls_mark(json.loads((below / "answers.json").read_text())),
                   "shift": got.shift and [round(v, 4) for v in got.shift],
                   "signs": list(got.signs), "why": got.why, "weight": round(got.weight, 1)}
    path.write_text(json.dumps(out, indent=1))
    print(out["over"])


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:5]))
