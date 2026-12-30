"""The step that finds the open pieces of an upper floor (proto/w1232/holes.py), whole, on a plan drawn here; the two looks are written here, no AI (W1.420)."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pytest
from test_joblist_stair_holes import F, li, pair

from bim.joblist import answers as an
from bim.joblist import stair_holes
from bim.joblist import stairs as sr
from tests import joblist_house as d

pymupdf = pytest.importorskip("pymupdf")
pytest.importorskip("numpy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "proto" / "w1232"))

STAIR = [{"outline": [[0, 0], [0.9, 0], [0.9, 3.0], [0, 3.0]], "is_stair": True, "outline_sure": True, "doubts": [], "cuts": [], "up_to": [], "climbs": False}]


@pytest.fixture
def config(tmp_path):
    """The house's upper floor on a sheet at 1:50, its corner 100 mm in and 250 mm down; saved places are of the sheet, metres, y up."""
    k, off = 72 / 25.4, (5.0, -12.5)                               # metres on the sheet at 1:50

    def mm(p):
        return (p[0] + off[0]) * 20 * k, -(p[1] + off[1]) * 20 * k
    doc = pymupdf.open()
    page = doc.new_page(width=420 * k, height=297 * k)
    for a, b in (((0, 0), (8, 0)), ((8, 0), (8, 6)), ((8, 6), (0, 6)), ((0, 6), (0, 0)), ((5, 0), (5, 6)), ((5.1, 0), (5.1, 6)),
                 ((0.9, 0), (0.9, 3)), ((0.9, 3), (2.4, 3)), ((2.4, 3), (2.4, 0)), *(((0, y / 4), (0.9, y / 4)) for y in range(1, 13))):
        page.draw_line(mm(a), mm(b), width=0.3)
    page.insert_text(mm((3, 4.5)), "Landing", fontsize=8)
    doc.save(tmp_path / "plan.pdf")

    def there(p):
        return [p[0] + off[0], p[1] + off[1]]
    u = d.upper()
    for w in u["walls"].values():
        w.update({f: [there(p) for p in w[f]] for f in ("face_a", "face_b")})
    for e in (e for r in u["rooms"].values() for loop in r["loops"] for e in loop):
        e.update({"from": there(e["from"]), "to": there(e["to"])})
    for n in u["names_read"]:
        n["at"] = d.at(*there((3.0, 4.5) if n["name"] == "Landing" else (6.5, 3.0)))
    stairs = [{**STAIR[0], "outline": [there(p) for p in STAIR[0]["outline"]]}]
    out = {"pdf": str(tmp_path / "plan.pdf"), "page": 0, "scale": 50, "box": [0, 0, 1, 1], "top": True}
    for name, got in (("rooms", u), ("doors", d.doors()), ("stairs", stairs)):
        (tmp_path / f"{name}.json").write_text(json.dumps(got))
        out[name] = str(tmp_path / f"{name}.json")
    return out


def test_from_the_sheet_to_the_floor_on_the_list(config, tmp_path, capsys):
    import holes as step
    run = tmp_path / "run"
    faces = [f for f in step.find(config, run) if f.id]
    assert [f.room for f in faces] == ["R1"] and "1 pieces offered in 1 rooms, so 2 looks" in capsys.readouterr().out
    for name in ("plan.png", "ids.png"):
        assert (run / "R1" / name).stat().st_size > 1000
    for look in step.LOOKS:
        (run / "R1" / look).mkdir()
        (run / "R1" / look / "said.json").write_text(json.dumps({"H": {"H1": "open to below"}, "doubts": []}))
    step.measure(config, run)
    saved = json.loads((run / "holes.json").read_text())
    (p,) = stair_holes.pieces(saved)
    assert p.off and p.beside and math.isclose(p.area, 4.5, abs_tol=0.02) and saved[0]["said"] == {"H1": ["open to below"] * 2}
    w = an.work(pair((p,), stairs=sr.seen(json.loads(Path(config["stairs"]).read_text())), upper=json.loads(Path(config["rooms"]).read_text())))
    assert next(x.quantity for x in w.lines if (x.storey, x.item, x.what) == (F, li.FLOOR, "Landing")) == pytest.approx(30 - 2.7 - 4.5, abs=0.02)


def test_one_command_finds_on_every_upper_storey_of_a_house(config, tmp_path, capsys):
    import holes as step
    upper = {"name": F, "plan": config["pdf"], "box_mm": [0, 0, 420, 297], "scale": 50, "readings": [[config["rooms"], config["doors"]]] * 2, "stairs": [config["stairs"]] * 2}
    step.find_all({"page": 1, "storeys": [{"name": "Ground floor"}, upper]}, tmp_path / "house")
    said = capsys.readouterr().out
    assert said.count("1 pieces offered in 1 rooms") == 2 and "1_2, First floor, reading 2" in said
    saved = json.loads((tmp_path / "house" / "1_1" / "config.json").read_text())
    assert saved["top"] and saved["box"] == pytest.approx([0, 0, 1, 1]) and (tmp_path / "house" / "1_2" / "R1" / "ids.png").exists()


@pytest.mark.parametrize(("top", "climbs", "m2"), [(False, True, 4.5 + 0.9), (False, False, 4.5), (True, True, 4.5)])
def test_a_stair_that_starts_here_ends_at_its_break_line_for_the_step_as_for_the_list(config, tmp_path, top, climbs, m2):
    """Its whole flight is 3.0 m long and its line at 2.0. What is past the line is in the piece, once: steps and piece together are the same floor."""
    import holes as step
    at = Path(config["stairs"])
    (s,) = json.loads(at.read_text())
    (x, y), *_ = s["outline"]
    at.write_text(json.dumps([{**s, "cuts": [[[x - 0.1, y + 2], [x + 1, y + 2]]], "up_to": [[x, y], [x + 0.9, y], [x + 0.9, y + 2], [x, y + 2]], "climbs": climbs}]))
    got = [f for f in step.find({**config, "top": top}, tmp_path / "run") if f.id]
    assert sum(f.area for f in got) == pytest.approx(m2, abs=0.03)


def test_the_prompt_names_every_word_the_code_takes():
    import holes as step
    said = (step.PROMPTS / f"holes.{step.NOW}.md").read_text()
    assert all(f'"{w}"' in said for w in step.LABELS) and said.endswith("The ids: \n")
