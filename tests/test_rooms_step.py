"""The rough rooms step (proto/w1232/build.py) run whole on a made-up floor: a plan drawn here, the finder's strips and the AI's words written here.
Needs pymupdf (the bim group): skipped without it. Design: architecture/design/bim-reader-job.md."""
from __future__ import annotations

import json
import math
import subprocess
import sys
from itertools import pairwise
from pathlib import Path

import pytest

pymupdf = pytest.importorskip("pymupdf")

BUILD = Path(__file__).resolve().parents[1] / "proto" / "w1232" / "build.py"
AT, SCALE = (100, 200), 50                                            # where the room's corner stands on the sheet, mm; 1:50


def paper(p):                                                         # metres, y up, to paper mm, y down
    return AT[0] + p[0] * 1000 / SCALE, AT[1] - p[1] * 1000 / SCALE


def level(y0, y1, x0=-0.3, x1=5.3):
    return ((x0, y0), (x1, y0)), ((x0, y1), (x1, y1))


def upright(x0, x1, y0=0, y1=4):
    return ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))


SIDES = {"H1": level(4, 4.3), "H2": upright(-0.3, 0), "H3": upright(5, 5.3)}      # a room of 5 m by 4 m, its bottom wall apart
WHOLE = {"H4": level(-0.3, 0)}
LAYERS = {"H4": level(-0.35, -0.25), "H5": level(-0.14, 0)}                       # two layers, 0.11 m between them


def thin_front(y):
    """A thin wall right across the room, with a door in it: a cupboard nobody read a wall for."""
    arc = [(2 + 0.8 * math.cos(t * math.pi / 24), y + 0.04 + 0.8 * math.sin(t * math.pi / 24)) for t in range(13)]
    return [((a, f), (b, f)) for f in (y, y + 0.04) for a, b in ((0, 2), (2.8, 5))] + [*pairwise(arc), ((2, y + 0.04), (2, y + 0.84))]


def read(tmp_path, strips, drawn=(), name="Bedroom"):
    page = (pdf := pymupdf.open()).new_page(width=1190, height=842)
    pt = 72 / 25.4
    ends = [line for a, b in strips.values() for line in (a, b, (a[0], b[0]), (a[1], b[1]))]
    for a, b in (*ends, *drawn):
        page.draw_line([v * pt for v in paper(a)], [v * pt for v in paper(b)], width=0.3)
    page.insert_text([v * pt for v in paper((2, 0.6))], name, fontsize=8)
    pdf.save(tmp_path / "plan.pdf")
    run = tmp_path / "run"
    run.mkdir()

    def put(path, what):
        path.write_text(json.dumps(what))
    put(tmp_path / "new.json", {"types": {}, "walls": {}})
    put(tmp_path / "config.json", {"plan": str(tmp_path / "plan.pdf"), "ceilings": "", "new_walls": str(tmp_path / "new.json"), "plan_number": "made up", "ceilings_number": "",
                                   "storey": "Ground", "job": "none", "date": "", "plan_box_mm": [50, 50, 300, 260], "not_covered": []})
    put(run / "found.json", {"scale": SCALE, "scale_how": "", "candidates": 0, "texts": [], "new_walls": [], "strips": [
        {"id": i, "finder": "test", "finder_id": i, "face_a": [paper(p) for p in a], "face_b": [paper(p) for p in b]} for i, (a, b) in strips.items()]})
    put(run / "trace.json", {"H": dict.fromkeys(strips, "outside wall"), "walls": [], "piers": [], "doubts": []})
    done = subprocess.run([sys.executable, str(BUILD), str(tmp_path / "config.json"), str(run)], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    return json.loads((run / "answers.json").read_text())


def test_a_plain_room_is_sure(tmp_path):
    got = read(tmp_path, SIDES | WHOLE)
    room, = got["rooms"].values()
    assert (room["names"], room["outline_basis"], got["second_space"]) == (["Bedroom"], "calculated", [])


def test_a_sign_of_a_second_space_reaches_the_rooms_own_question(tmp_path):
    got = read(tmp_path, SIDES | WHOLE, thin_front(1.5))
    room, = got["rooms"].values()
    assert room["outline_basis"] == "assumed"
    assert [q["elements"] for q in got["questions"] if "Is there a second space in it?" in q["cause"]] == [[room["region"]]]


def test_a_wall_found_in_layers_is_held_as_one(tmp_path):
    got = read(tmp_path, SIDES | LAYERS)
    assert [sorted(ids) for ids in got["layers"]["walls"].values()] == [["H4", "H5"]]
    assert sorted(round(w["thickness_m"], 2) for w in got["walls"].values()) == [0.3, 0.3, 0.3, 0.35]
    room, = got["rooms"].values()
    assert room["outline_basis"] == "calculated" and room["outline_m2"] == pytest.approx(20, abs=0.05)
