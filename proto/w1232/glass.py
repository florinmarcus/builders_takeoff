"""Scratch (W1.249): the thin glass screens nobody holds. Code finds each line drawn from wall to wall across a space that holds more
than one name, or is larger than its printed area; a fresh AI session says, by id, whether it is a glass screen (design:
reader-rooms.md, "Glass screens").

    python proto/w1232/glass.py CONFIG.json RUN_DIR [--model VERSION]

Reads RUN_DIR after build.py's last run and changes nothing in it. Writes RUN_DIR/glass: the same strips, trace and words, and glass.json,
the lines and their answers. build.py, then look_rooms --before RUN_DIR, then build.py run on it: the reading with its screens.
RUN_DIR stays the same reading without them.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1])]
from bim.bimmodel.room_rules import AREA_PCT
from bim.reader.floor.ask import AI, PROMPTS, ask, exact, wrong
from bim.reader.floor.left_out import RECORD
from bim.reader.floor.lines import Lines
from bim.reader.floor.pictures import around, tiles, units
from bim.reader.job.screens import candidates

WHAT = {"glass screen", "not a screen", "not sure"}


def to_look_at(rooms: dict) -> list[dict]:
    """The rooms held in which a screen may be missed: two names or more, or larger than the area printed for them."""
    return [r for r in rooms.values() if len(r["names"]) > 1 or (
        r["printed_m2"] and r["outline_m2"] > r["printed_m2"] * (1 + AREA_PCT / 100))]


def main(config: Path, run: Path, model: str) -> None:
    cfg = json.loads(config.read_text(encoding="utf-8"))
    answers, found, words = [json.loads((run / f"{n}.json").read_text(encoding="utf-8")) for n in ("answers", "found", "words")]
    k = found["scale"] / 1000
    drawn = [((a[0] * k, -a[1] * k), (b[0] * k, -b[1] * k)) for a, b in Lines(Path(cfg["plan"])).all]
    spaces = to_look_at(answers["rooms"])
    seen = [(r["region"], s) for r in spaces for s in candidates([[tuple(e["from"]) for e in loop] for loop in r["loops"]], drawn)]
    out = [{"id": f"S{i}", "space": rid, "start": s.start, "end": s.end, "thick_m": s.thick} for i, (rid, s) in enumerate(seen, 1)]
    new = run / "glass"
    shutil.rmtree(new, ignore_errors=True)
    new.mkdir()
    for n in ("found.json", "trace.json", "names.json", RECORD):          # the last two: where there is one
        if n not in ("names.json", RECORD) or (run / n).exists():
            shutil.copy(run / n, new)
    shutil.copytree(run / "pictures", new / "pictures")
    waiting = words.get("apart", {}).get("G", [])             # of gaps beside a wall left out (W1.558)
    (new / "words.json").write_text(json.dumps({"G": words["G"], "RG": {}, "apart": {"G": waiting}}, indent=1), encoding="utf-8")
    got = {}
    if out:
        def down(p):
            return (p[0] / k, -p[1] / k)
        lines = [([*around(*[[down(p) for p in w[f]] for f in ("face_a", "face_b")]), down(w["face_a"][0])],
                  (0.9, 0.4, 0) if w["how_found"] == "traced" else (0.6, 0, 0.6)) for w in answers["walls"].values()]
        lines += [([*(down(p) for p in x["corners"]), down(x["corners"][0])], (0, 0.5, 0.9)) for x in answers["piers"]]
        lines += [([down(s["start"]), down(s["end"])], (0.9, 0, 0)) for s in out]
        # the id stands beside its line, a third of the way along, so that it covers neither the line's middle nor its ends
        places = []
        for s in out:
            (x0, y0), (x1, y1) = down(s["start"]), down(s["end"])
            places.append(((x0 + (x1 - x0) / 3 + 2, y0 + (y1 - y0) / 3 - 2), s["id"]))
        (new / "pictures4").mkdir()
        tiles(Path(cfg["plan"]), cfg["plan_box_mm"], [], new / "pictures4", "plan", lines, places=places)
        listed = "\n".join(f"- {s['id']}: from {units(s['start'], k)} to {units(s['end'], k)}" for s in out)
        got = ask(new, (PROMPTS / "screens.v1.md").read_text(encoding="utf-8") + listed, model, "glass_words",
                  lambda y: wrong({i: x["what"] for i, x in y.get("S", {}).items()}, (s["id"] for s in out), WHAT), "screens.v1.md")["S"]
    (new / "glass.json").write_text(json.dumps([{**s, **got[s["id"]]} for s in out], indent=1), encoding="utf-8")
    said = [x["what"] for x in got.values()]
    print(f"{len(spaces)} spaces looked at, {len(out)} lines; answers { {w: said.count(w) for w in sorted(set(said))} }")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("config", type=Path)
    ap.add_argument("run", type=Path)
    ap.add_argument("--model", type=exact, default=AI)
    a = ap.parse_args()
    main(a.config, a.run, a.model)
