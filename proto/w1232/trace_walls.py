"""Scratch (W1.232): a fresh AI session says what each found strip is, and traces the walls no finder found.

    python proto/w1232/trace_walls.py RUN_DIR [--model opus]

It sees the pictures only: not the count, no measured area. Writes trace.json and the raw answer beside it.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

PROMPT = """You trace the walls of a building plan for an estimator. In ./pictures: plan_r*_c*.png are overlapping tiles
of one floor plan, ceilings.png is the same floor's ceiling plan (there the walls are filled black: use it to see what is
a wall; never read positions off it). Added by us on the plan tiles: a faint blue grid with numbers along the top and
left. The numbers are sheet units: 100 units = 10 mm of paper, one grid square. Give every position in these units; you
can place a line to about 5 units by its distance to the grid lines. Purple ids H1, H2 ... mark long strips a program
found. Green, red and cyan strips are new walls the program has already: do not trace them.

The spaces on this plan must be closed by walls. Trace every OTHER wall that stands round or between the spaces: the
thin grey or black double lines, and any outside wall with no H id. Look at every tile.
- One entry for each straight wall, as its two faces (the two drawn lines), each a line [x1,y1,x2,y2].
- A wall runs straight on through its doors and windows: a door leaf or swing does not break it. So a wall whose line
  goes on past a door is ONE wall from end to end, over the door opening too.
- A double door or a door between two short stubs in a corridor also stands in a wall: trace the wall from the one side
  wall to the other, as thick as the stubs.
- Where two walls meet, one runs through; the other stops at the face it meets. Stop at the face of a coloured wall too,
  and where an existing wall carries on in line from the end of a coloured wall, start it exactly at that end.
- Do not trace: furniture, worktops, stairs, the lines of a window, door leaves, dimension lines, glazed screens (marked
  CW), or an opening with nothing drawn in it.
- "piers": a column, pilaster, chimney breast or boxed-out shape that stands in or against a wall and sticks into a space:
  its outer rectangle, up to the wall's face [x1,y1,x2,y2]. A small one inside a bigger one: the bigger only.

Answer with ONE JSON object only:
{"H": {"H1": "outside wall|inside wall|not a wall"},
 "walls": [{"id": "T1", "side": "outside|inside", "face_a": [x1,y1,x2,y2], "face_b": [x1,y1,x2,y2], "where": ""}],
 "piers": [{"id": "K1", "box": [x1,y1,x2,y2], "where": ""}],
 "doubts": [""]}
Before you answer, walk round every space in turn, also the stair, lift, cupboards and corridors, and check that each side
is a coloured wall, an H strip, a traced wall, a glazed screen, or truly open.
"""


def ask(run: Path, prompt: str, model: str, name: str) -> dict:
    cmd = ["claude", "-p", "--settings", '{"disableAllHooks": true}', "--setting-sources", "", "--tools", "Read",
           "--model", model, "--output-format", "json", prompt]
    r = subprocess.run(cmd, cwd=run, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=1700,
                       check=False)
    (run / f"{name}_raw.json").write_text(r.stdout)
    text = json.loads(r.stdout)["result"]
    got = json.loads(text[text.index("{"):text.rindex("}") + 1])
    (run / f"{name}.json").write_text(json.dumps(got, indent=1))
    return got


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("--model", default="opus")
    a = ap.parse_args()
    got = ask(a.run, PROMPT, a.model, "trace")
    print(f"{got['H']}; {len(got['walls'])} walls and {len(got['piers'])} piers traced; doubts {len(got['doubts'])}")
