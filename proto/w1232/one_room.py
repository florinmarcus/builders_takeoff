"""Scratch (W1.251): the open lines that only cut one room in two. Code lists each stretch of an open line with a space on both sides;
a fresh AI session says, by id, whether it is one room or two (design: bim-reader-job.md, "Open lines").

    python proto/w1232/one_room.py CONFIG.json RUN_DIR [--model opus]

Reads RUN_DIR after build.py's last run and changes nothing in it. Writes RUN_DIR/lines: the same strips, trace, words and glass, and
lines.json, the stretches and their answers. build.py, then label.py rooms --before RUN_DIR, then build.py run on it: the reading with those
answers. RUN_DIR stays the reading without.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1])]
from label import units

sys.path.insert(0, str(HERE))        # label.py put proto/w1228 ahead, and that folder has a build.py of its own
from find import around, tiles
from trace_walls import PROMPTS, ask

WHAT = {"one room", "two rooms", "not sure"}


def main(config: Path, run: Path, model: str) -> None:
    cfg = json.loads(config.read_text())
    answers, found = [json.loads((run / f"{n}.json").read_text()) for n in ("answers", "found")]
    k = found["scale"] / 1000
    out = [{**x, "id": f"C{i}"} for i, x in enumerate(answers["open_stretches"], 1)]
    new = run / "lines"
    shutil.rmtree(new, ignore_errors=True)
    new.mkdir()
    for n in ("found", "trace", "glass"):
        if (run / f"{n}.json").exists():
            shutil.copy(run / f"{n}.json", new)
    words = json.loads((run / "words.json").read_text())
    (new / "words.json").write_text(json.dumps({**words, "RG": {}}, indent=1))     # spaces joined are new spaces: label.py asks about those
    got = {}
    if out:
        def down(p):
            return (p[0] / k, -p[1] / k)
        lines = [([*around(*[[down(p) for p in w[f]] for f in ("face_a", "face_b")]), down(w["face_a"][0])],
                  (0.9, 0.4, 0) if w["how_found"] == "traced" else (0.6, 0, 0.6)) for w in answers["walls"].values()]
        lines += [([*(down(p) for p in x["corners"]), down(x["corners"][0])], (0, 0.5, 0.9)) for x in answers["piers"]]
        places = []                                            # the id stands beside its line, a third of the way along
        for s in out:
            (x0, y0), (x1, y1) = down(s["start"]), down(s["end"])
            lines.append(([(x0, y0), (x1, y1)], (0.9, 0, 0)))
            places.append(((x0 + (x1 - x0) / 3 + 2, y0 + (y1 - y0) / 3 - 2), s["id"]))
        for folder, over, at in (("pictures", [], []), ("pictures5", lines, places)):
            (new / folder).mkdir()
            tiles(Path(cfg["plan"]), cfg["plan_box_mm"], [], new / folder, "plan", over, places=at)
        listed = "\n".join(f"- {s['id']}: from {units(s['start'], k)} to {units(s['end'], k)}" for s in out)
        got = ask(new, (PROMPTS / "open_lines.v1.md").read_text() + listed, model, "line_words")["C"]
        if set(got) != {s["id"] for s in out} or any(x["what"] not in WHAT for x in got.values()):
            raise SystemExit("the answer is refused: ids missing or unknown, or a word outside the set")
    (new / "lines.json").write_text(json.dumps([{**s, **got[s["id"]]} for s in out], indent=1))
    said = [x["what"] for x in got.values()]
    print(f"{len(out)} stretches; answers { {w: said.count(w) for w in sorted(set(said))} }")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("config", type=Path)
    ap.add_argument("run", type=Path)
    ap.add_argument("--model", default="opus")
    a = ap.parse_args()
    main(a.config, a.run, a.model)
