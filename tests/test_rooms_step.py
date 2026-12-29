"""The rough rooms step (proto/w1232/build.py) run whole on a made-up floor: a plan drawn here, the finder's strips and the AI's words written here.
Needs pymupdf (the bim group): skipped without it. Design: architecture/design/bim-reader-job.md."""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from itertools import pairwise
from pathlib import Path

import pytest

from bim.bimmodel import Source
from bim.joblist import doubts
from bim.joblist import lines as li
from bim.joblist.by_eye import Height
from bim.joblist.held import Reading, hold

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


def read(tmp_path, strips, drawn=(), name="Bedroom", words=(), broken=(), said=None, at=(2, 0.6), inside=(), gaps=None):
    """`words`: more text on the plan, with its place; `said`: what the AI calls each text, None when it was not asked; `broken`: strips whose faces `drawn` draws, in pieces."""
    page = (pdf := pymupdf.open()).new_page(width=1190, height=842)
    pt = 72 / 25.4
    ends = [line for i, (a, b) in strips.items() if i not in broken for line in (a, b, (a[0], b[0]), (a[1], b[1]))]
    for a, b in (*ends, *drawn):
        page.draw_line([v * pt for v in paper(a)], [v * pt for v in paper(b)], width=0.3)
    for text, at in ((name, at), *words):
        page.insert_text([v * pt for v in paper(at)], text, fontsize=8)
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
    put(run / "trace.json", {"H": {i: "inside wall" if i in inside else "outside wall" for i in strips}, "walls": [], "piers": [], "doubts": []})
    if gaps is not None:
        put(run / "words.json", {"G": gaps, "RG": {}})
    if said is not None:
        ids = "import json, sys; from find import page_texts; from bim.reader.job.room_names import asked; print(json.dumps([(i, t.text, t.box) for i, t in asked(page_texts(sys.argv[1]), (50, 50, 300, 260))]))"
        got = subprocess.run([sys.executable, "-c", ids, str(tmp_path / "plan.pdf")], capture_output=True, text=True, check=True, cwd=BUILD.parent, env={**os.environ, "PYTHONPATH": str(BUILD.parents[2])})
        put(run / "names.json", [{"id": i, "text": text, "box": box, "said": said[text]} for i, text, box in json.loads(got.stdout)])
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


@pytest.mark.parametrize(("text", "word"), [("ZORBERY", "cannot tell"), ("Study", "no room name")])
def test_a_text_that_may_be_a_second_name_is_never_silent(tmp_path, text, word):
    """W1.337: the AI cannot tell, or it denies what code alone reads as a name. The space keeps its one name and is not sure."""
    got = read(tmp_path, SIDES | WHOLE, words=[(text, (2, 3))], said={"Bedroom": "room", text: word})
    room, = got["rooms"].values()
    assert (room["names"], room["outline_basis"]) == (["Bedroom"], "assumed")
    asked, = [q for q in got["questions"] if "may name a second room" in q["cause"]]
    assert asked["elements"] == [room["region"]] and text in asked["cause"]


@pytest.mark.parametrize(("texts", "words", "cause"), [
    ([("ZORBERY", (2, 3)), ("Snug", (2, 1))], ("cannot tell", "cannot tell"), "is this text its space's name"),
    ([("ZORBERY", (2, 3)), ("91.5 m2", (2, 2.82)), ("Snug", (2, 1)), ("91.5 m2", (2, 0.82))], ("room", "room"), "not this space's own")])
def test_two_rooms_with_one_cause_are_one_question(tmp_path, texts, words, cause):
    walls = SIDES | WHOLE | {"H5": level(1.9, 2.1, 0, 5)}
    got = read(tmp_path, walls, name=texts[-1][0], words=texts[:-1], said=dict(zip(("ZORBERY", "Snug"), words, strict=True)), at=texts[-1][1])
    assert len(got["rooms"]) == 2 and sorted(r["names"] for r in got["rooms"].values()) == [["Snug"], ["ZORBERY"]]
    asked, = [q for q in got["questions"] if cause in q["cause"]]
    assert sorted(asked["elements"]) == sorted(r["region"] for r in got["rooms"].values())
    assert "cannot tell" not in words or sum("ZORBERY" in q["cause"] for q in got["questions"]) == 1


@pytest.mark.parametrize(("home", "asked"), [("House Q 91.5m2", True), ("House Q 20.5m2", False)])
def test_the_area_of_a_home_is_checked_against_the_floors_spaces(tmp_path, home, asked):
    got = read(tmp_path, SIDES | WHOLE, words=[(home, (2, 3))], said={"Bedroom": "room", home: "home or storey"})
    room, = got["rooms"].values()
    assert (room["names"], room["outline_basis"], room["printed_m2"]) == (["Bedroom"], "calculated", None)
    assert any("do they hold more than this floor" in q["cause"] for q in got["questions"]) is asked


def test_a_print_larger_than_a_space_already_in_doubt_is_asked_about(tmp_path):
    got = read(tmp_path, SIDES | WHOLE, words=[("26 m2", (2, 0.42)), ("ZORBERY", (2, 3))], said={"Bedroom": "room", "ZORBERY": "cannot tell"})
    room, = got["rooms"].values()
    assert (room["floor_m2"], room["floor_basis"]) == (26, "assumed")
    assert [q["elements"] for q in got["questions"] if "more area than the space has" in q["cause"]] == [[room["region"]]]
    assert sum("ZORBERY" in q["cause"] for q in got["questions"]) == 1


def test_a_thing_no_one_takes_for_a_name_raises_no_doubt(tmp_path):
    got = read(tmp_path, SIDES | WHOLE, words=[("ZORBERY", (2, 3))], said={"Bedroom": "room", "ZORBERY": "no room name"})
    room, = got["rooms"].values()
    assert (room["names"], room["outline_basis"]) == (["Bedroom"], "calculated")


@pytest.mark.parametrize(("area", "floor", "source"), [("26 m2", 26, "the area the sheet gives"), ("91.5 m2", 20, "area inside the walls")])
def test_a_floor_larger_than_its_space_says_where_it_comes_from_and_asks(tmp_path, area, floor, source):
    got = read(tmp_path, SIDES | WHOLE, words=[(area, (2, 0.42))], said={"Bedroom": "room"})
    room, = got["rooms"].values()
    assert room["floor_m2"] == pytest.approx(floor, abs=0.05) and room["floor_basis"] == "assumed" and source in room["floor_from"]
    assert [q for q in got["questions"] if room["region"] in q["elements"] and area.split()[0] in q["cause"]]


def test_a_wall_found_in_layers_is_held_as_one(tmp_path):
    got = read(tmp_path, SIDES | LAYERS)
    assert [sorted(ids) for ids in got["layers"]["walls"].values()] == [["H4", "H5"]]
    assert sorted(round(w["thickness_m"], 2) for w in got["walls"].values()) == [0.3, 0.3, 0.3, 0.35]
    room, = got["rooms"].values()
    assert room["outline_basis"] == "calculated" and room["outline_m2"] == pytest.approx(20, abs=0.05)


def schedule(tmp_path, leaf, width="Leaf Width", height="Leaf Height", other="826"):
    """A door schedule that prints D7 with this leaf."""
    page = (pdf := pymupdf.open()).new_page()
    page.insert_text((60, 70), "Door Schedule", fontsize=9)
    for y, row in ((95, ("Ref", width, height)), (115, ("D7", leaf, "2040")), (135, ("D8", other, "2040"))):
        for x, t in zip((60, 160, 260), row, strict=True):
            page.insert_text((x, y), t, fontsize=8)
    for a, b in (*(((50, y), (350, y)) for y in (80, 100, 120, 140)), *(((x, 80), (x, 140)) for x in (50, 150, 250, 350))):
        page.draw_line(a, b)
    pdf.save(tmp_path / "schedule.pdf")


@pytest.mark.parametrize(("leaf", "asked"), [("1500", False), ("626", True)])
def test_a_door_with_no_swing_has_its_printed_leaf_checked_against_the_break(tmp_path, leaf, asked):
    """The doors step after the rooms step: an inside wall with a break of 1.60 m between its jambs, a tag at it, a schedule that prints the leaf."""
    across = [((a, y), (b, y)) for y in (2, 2.1) for a, b in ((0, 1.7), (3.3, 5))] + [((x, 2), (x, 2.1)) for x in (1.7, 3.3)]
    read(tmp_path, SIDES | WHOLE | {"H5": level(2, 2.1, 0, 5)}, across, words=[("Study", (2, 3.3)), ("D7", (2.4, 1.75))], broken=("H5",))
    schedule(tmp_path, leaf)
    (tmp_path / "sheets.json").write_text(json.dumps({"schedules": [str(tmp_path / "schedule.pdf")], "plans": []}))
    (new := tmp_path / "doors").mkdir()
    (new / "words.json").write_text(json.dumps({"K": {"K1": {"what": "sliding door"}}}))
    done = subprocess.run([sys.executable, str(BUILD.with_name("doors.py")), *(str(tmp_path / x) for x in ("config.json", "run", "sheets.json", "doors")), "--saved"], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    door, = json.loads((new / "doors.json").read_text())["doors"]
    assert (door["how"], door["mark"], door["leaf_w"][0]) == ("break", "D7", int(leaf) / 1000)
    assert [d for d in door["doubts"] if "the break in the wall is 1.59 m" in d] == ["the printed width is 0.626 m, the break in the wall is 1.59 m"] * asked


def doors_said(tmp_path, said):
    """The doors step on the run made by `read`, with this word for every place asked about, and the schedule if one was made."""
    (tmp_path / "sheets.json").write_text(json.dumps({"schedules": [str(p) for p in tmp_path.glob("schedule.pdf")], "plans": []}))
    (new := tmp_path / "doors").mkdir(exist_ok=True)
    (new / "words.json").write_text(json.dumps({"K": said}))
    done = subprocess.run([sys.executable, str(BUILD.with_name("doors.py")), *(str(tmp_path / x) for x in ("config.json", "run", "sheets.json", "doors")), "--saved"], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    return json.loads((new / "doors.json").read_text())


def swing(x, y, r=0.84):
    return list(pairwise((x + r * math.cos(t * math.pi / 24), y + r * math.sin(t * math.pi / 24)) for t in range(13)))


@pytest.mark.parametrize(("said", "asked"), [("not a door", [[5 + 2.45, 2.1 - 10]]), ("single door", [])])
def test_a_swing_the_ai_says_is_not_in_this_wall_is_saved_with_the_other_place_it_may_shut(tmp_path, said, asked):
    """Two inside walls meet. The upright one is open where the leaf stands, the level one is drawn right through where the door shuts. The sheet puts the room at (5, -10)."""
    faces = [((x, 2.95), (x, 4)) for x in (1.9, 2.0)] + [((0, y), (5, y)) for y in (2, 2.1)]
    read(tmp_path, SIDES | WHOLE | {"H5": level(2, 2.1, 0, 5), "H6": upright(1.9, 2.0, 2.1, 4)}, [*faces, *swing(2.03, 2.1)], words=[("Study", (3, 3.6)), ("Store", (0.5, 3.6))], broken=("H5", "H6"))
    got = doors_said(tmp_path, {"K1": {"what": said}})
    assert [x["at"] for x in got["loose_swings"]] == [pytest.approx(p, abs=0.02) for p in asked]
    assert len(got["doors"]) == (said == "single door")


@pytest.mark.parametrize("tag", [False, True])
def test_a_break_in_an_outside_wall_answers_for_a_swing_only_with_a_tag(tmp_path, tag):
    """The door shuts in the outside wall, and its swing went to the inside wall its leaf stands along: the break left there would pass for a window, but for a tag."""
    faces = [((x, 0.95), (x, 4)) for x in (3.4, 3.5)] + [((a, y), (b, y)) for y in (-0.3, 0) for a, b in ((-0.3, 3.5), (4.4, 5.3))]
    read(tmp_path, SIDES | WHOLE | {"H6": upright(3.4, 3.5)}, [*faces, *swing(3.55, 0.08)], words=[("Study", (4, 3.6)), ("Store", (0.5, 3.6)), *[("D7", (3.8, -0.6))] * tag], broken=("H4", "H6"))
    schedule(tmp_path, "826")
    got = doors_said(tmp_path, {"K2": {"what": "not a door"}})
    assert [(x["id"], x["mark"], got["places"][x["id"]]["leaves"]) for x in got["outside"]] == [("K1", "D7" if tag else None, 0)]
    assert [(x["id"], x["at"]) for x in got["loose_swings"]] == [("K2", pytest.approx([5 + 3.97, 0.08 - 10], abs=0.02))] * (not tag)


@pytest.mark.parametrize(("what", "leaf", "basis"), [(None, None, None), ("cannot tell", None, None), ("door leaf", 0.826, "assumed")])
def test_a_heading_code_does_not_know_goes_by_the_saved_answer_and_with_none_as_before(tmp_path, what, leaf, basis):
    """An inside wall with a swing and a tag; the schedule's width stands under a heading with words of its own (W1.316)."""
    faces = [((x, 2.95), (x, 4)) for x in (1.9, 2.0)] + [((a, y), (b, y)) for y in (2, 2.1) for a, b in ((0, 2.0), (2.9, 5))]
    read(tmp_path, SIDES | WHOLE | {"H5": level(2, 2.1, 0, 5)}, [*faces, *swing(2.03, 2.1)], words=[("Study", (3, 3.6)), ("Store", (3, 0.8)), ("D7", (2.4, 1.75))], broken=("H5",))
    schedule(tmp_path, "826", "Leaf Width as survey")
    if what:
        (tmp_path / "doors").mkdir()
        (tmp_path / "doors" / "columns.json").write_text(json.dumps({"C": {"C1": {"schedule": "schedule.pdf", "heading": "leaf width as survey", "what": what}}}))
    got = doors_said(tmp_path, {"K1": {"what": "single door"}})
    door, = got["doors"]
    assert door["mark"] == "D7" and (door["leaf_w"] or [None, None]) == [leaf, basis]
    assert any("words we do not know" in x for x in door["doubts"]) == bool(leaf) and door["by_schedule"]


def test_the_words_beside_a_size_go_with_an_outside_door_and_a_tag_at_no_door(tmp_path):
    """The schedule prints TBC beside both holes: D7 stands at a break in the outside wall, D8 by no door (W1.316)."""
    faces = [((a, y), (b, y)) for y in (-0.3, 0) for a, b in ((-0.3, 3.5), (4.4, 5.3))]
    read(tmp_path, SIDES | WHOLE, faces, words=[("Study", (4, 3.6)), ("D7", (3.8, -0.6)), ("D8", (0.6, 2.0))], broken=("H4",))
    schedule(tmp_path, "900 x 2100 TBC", "Structural Opening", "Fire Rating", other="800 x 2100 TBC")
    got = doors_said(tmp_path, {})
    note = ['the door schedule prints "TBC" beside the size']
    assert [(x["mark"], x["hole"], x["by_schedule"]) for x in got["outside"] if x["mark"]] == [("D7", [0.9, 2.1], note)]
    assert [(x["mark"], x["hole"], x["by_schedule"]) for x in got["loose_tags"]] == [("D8", [0.8, 2.1], note)]


def test_an_open_ring_is_cut_another_way_and_the_answers_say_so(tmp_path):
    # W1.331. The front gets thicker on a stretch: only that step keeps the ring open
    front = {"H4": level(-0.3, 0, -0.3, 1.5), "H5": level(-0.3, 0.2, 1.5, 2.5), "H6": level(-0.3, 0, 2.5, 5.3)}
    got = read(tmp_path, SIDES | front)
    outside, (room,) = got["outside"], got["rooms"].values()
    assert outside["closed"] and [(c["wall"], c["to"]) for c in outside["cut_another_way"]] == [("H5", "H6")]
    more, = outside["projections"]
    assert not more["outside"] and [p["how_found"] for p in got["piers"]] == ["a thicker stretch of an outside wall"]
    assert room["outline_m2"] == pytest.approx(5 * 4 - 1 * 0.2) and room["outline_basis"] == "calculated"
    assert next(w for w in got["walls"].values() if w["id"] == "H5")["source"].count("the rest is a pier") == 1


# ---- a wall runs on through its opening (W1.356) ----

ACROSS = {"H5": level(1.95, 2.05, 0, 4.1)}                             # an inside wall across the room, found up to the door only: 0.9 m short of H3


def read_twice(tmp_path, strips, what, **more):
    """The step without words, then with the AI's word for every gap that has a wall ahead: the answers before and after."""
    first = tmp_path / "first"
    first.mkdir()
    before = read(first, strips, inside=("H5", "H6"), **more)
    second = tmp_path / "second"
    second.mkdir()
    said = {x["id"]: {"what": what, "at": x["start"]} for x in before["gaps"] if x["end"]}
    return before, read(second, strips, inside=("H5", "H6"), gaps=said, **more)


def test_a_labelled_gap_becomes_a_stretch_of_wall_that_is_assumed(tmp_path):
    before, got = read_twice(tmp_path, SIDES | WHOLE | ACROSS, "wall line through an opening")
    assert len(before["walls"]) == 5 and len(before["rooms"]) == 1
    (i, new), = [(i, w) for i, w in got["walls"].items() if w["id"] == "H5/on1"]
    assert (new["length_m"], new["basis"], new["external"]) == (pytest.approx(0.9, abs=0.01), "assumed", False)
    assert "through an opening" in new["source"] and ["taken to run on" in q["cause"] for q in got["questions"] if q["id"] == new["question"]] == [True]
    assert [w["basis"] for n, w in got["walls"].items() if n != i] == ["scaled"] * 5                    # the measured walls stay measured
    assert [x["closed_as"] for x in got["gaps"]] == ["wall run on through an opening"]


def test_the_two_rooms_it_parts_are_both_asked_about(tmp_path):
    _, got = read_twice(tmp_path, SIDES | WHOLE | ACROSS, "wall line through an opening")
    assert [r["outline_m2"] for r in got["rooms"].values()] == [pytest.approx(9.75, abs=0.02)] * 2
    assert {r["outline_basis"] for r in got["rooms"].values()} == {"assumed"} == {r["floor_basis"] for r in got["rooms"].values()}
    asked, = [q for q in got["questions"] if "line code drew" in q["cause"]]
    assert sorted(asked["elements"]) == sorted(r["region"] for r in got["rooms"].values())


def test_a_labelled_gap_wider_than_an_opening_is_one_question_and_no_wall(tmp_path):
    _, got = read_twice(tmp_path, SIDES | WHOLE | {"H5": level(1.95, 2.05, 0, 1.5)}, "wall line through an opening")
    assert not [w for w in got["walls"].values() if "/on" in w["id"]]
    assert len([q for q in got["questions"] if "the wall is not run on there (wider than an opening)" in q["cause"]]) == 1


def test_two_stretches_not_in_line_are_one_question_and_no_wall(tmp_path):
    walls = SIDES | WHOLE | {"H5": level(1.95, 2.05, 0, 2), "H6": level(1.98, 2.08, 2.9, 5)}
    _, got = read_twice(tmp_path, walls, "wall line through an opening")
    assert not [w for w in got["walls"].values() if "/on" in w["id"]]
    assert [q for q in got["questions"] if "not in line" in q["cause"]]


def test_a_gap_with_another_word_is_as_before(tmp_path):
    _, got = read_twice(tmp_path, SIDES | WHOLE | ACROSS, "open between rooms")
    assert len(got["walls"]) == 5 and [x["closed_as"] for x in got["gaps"]] == ["open between rooms"]


@pytest.mark.parametrize("word", ["opening with no door", "sliding door"])
def test_an_opening_in_the_stretch_is_held_as_the_ai_says(tmp_path, word):
    """An inside arch and a sliding door: the wall runs on over both, and only the door is a door, and in doubt. The arch has no
    doubt of its own: the wall it stands in is asked about."""
    read_twice(tmp_path, SIDES | WHOLE | ACROSS, "wall line through an opening")
    home, out = tmp_path / "second", tmp_path / "doors"
    (home / "sheets.json").write_text('{"schedules": [], "plans": []}')
    out.mkdir()

    (out / "words.json").write_text(json.dumps({"K": {"K1": {"what": word}}}))
    done = subprocess.run([sys.executable, str(BUILD.parent / "doors.py"), *map(str, (home / "config.json", home / "run", home / "sheets.json", out)), "--saved"],
                          capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    got = json.loads((out / "doors.json").read_text())
    walls = json.loads((home / "run" / "answers.json").read_text())["walls"]
    held, = got["doors"]
    assert (walls[held["wall"]]["id"], walls[held["wall"]]["basis"], held["what"], got["not_held"]) == ("H5/on1", "assumed", word, [])
    assert (held["kind"] == "door") is bool(held["doubts"]) is (word == "sliding door")


def _listed(home):
    """The list's lines on a floor read here, by item and room or kind. Its one door slides, 0.9 x 2.1 m by a made-up schedule; every room is 2.4 m high."""
    out = home / "doors"
    out.mkdir()
    (home / "sheets.json").write_text('{"schedules": [], "plans": []}')
    (out / "words.json").write_text(json.dumps({"K": {"K1": {"what": "sliding door"}}}))
    done = subprocess.run([sys.executable, str(BUILD.parent / "doors.py"), *map(str, (home / "config.json", home / "run", home / "sheets.json", out)), "--saved"],
                          capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    answers, doors = json.loads((home / "run" / "answers.json").read_text()), json.loads((out / "doors.json").read_text())
    doors["doors"][0] |= {"hole_w": [0.9, "schedule"], "hole_h": [2.1, "schedule"]}
    held = hold([Reading("Ground", answers, doors, SCALE, "P-1", seen=(Height(2.4, Source("S-1", 1, "read by eye: a section")),))], ())
    return {(x.item, x.what): x.quantity for x in li.lines(held)}, held.model


@pytest.mark.parametrize("left", [{"H5": level(1.95, 2.05, 0, 2), "H6": level(1.95, 2.05, 2.9, 5)}, {"H5": level(1.95, 2.05, 0.9, 5)}])
def test_the_list_counts_a_wall_in_pieces_as_it_counts_it_whole(tmp_path, left):
    """W1.356: a wall across the room with a door in it, read whole; then left open at the door, in two stretches in line, or short of the wall it meets.
    The length, the areas, the opening taken off and the skirting are the same: 5 m, 12 m2, 10.11 m2, and 13 m a room."""
    a, b = (2, 2.9) if len(left) == 2 else (0, 0.9)
    drawn = [((p, y), (q, y)) for y in (1.95, 2.05) for p, q in ((0, a), (b, 5)) if p < q] + [((x, 1.95), (x, 2.05)) for x in (a, b)]
    more = {"words": [("Study", (2, 3))], "drawn": drawn, "broken": ("H5", "H6")}
    (home := tmp_path / "whole").mkdir()
    read(home, SIDES | WHOLE | {"H5": level(1.95, 2.05, 0, 5)}, inside=("H5",), **more)
    whole, _ = _listed(home)
    read_twice(tmp_path, SIDES | WHOLE | left, "wall line through an opening", **more)
    pieces, model = _listed(tmp_path / "second")
    assert sum(not w.external for w in model.walls.values()) == len(left) + 1
    assert pieces == {k: pytest.approx(v, abs=0.001) for k, v in whole.items()}
    by = {i: v for (i, what), v in pieces.items() if what in ("60 to 120 mm thick", "Study")}
    assert (by[doubts.INSIDE_WALL], by[doubts.WALL_GROSS], by[doubts.WALL_NET], by[doubts.PERIMETER]) == tuple(pytest.approx(v, abs=0.02) for v in (5, 12, 12 - 0.9 * 2.1, 2 * (5 + 1.95) - 0.9))
