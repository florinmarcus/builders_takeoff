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
from bim.joblist import doubts, nrm
from bim.joblist import lines as li
from bim.joblist.by_eye import Height
from bim.joblist.held import Reading, hold
from tests import joblist_house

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


def read(tmp_path, strips, drawn=(), name="Bedroom", words=(), broken=(), curves=(), traces=(), gaps="open between rooms", space=None, said=None, at=(2, 0.6), inside=(), piers=()):
    """`words`: more text on the plan, with its place; `said`: what the AI calls each text, None when it was not asked; `broken`: strips whose faces `drawn` draws, in pieces;
    `curves`: true curves drawn on the page; `traces`: the AI's inside walls, two rough faces each; `gaps`: its word for every gap, or its words by id; `space`: for every space;
    `inside`: the strips it calls inside walls; `piers`: the solid pieces it boxes, two corners each."""
    page = (pdf := pymupdf.open()).new_page(width=1190, height=842)
    pt = 72 / 25.4
    ends = [line for i, (a, b) in strips.items() if i not in broken for line in (a, b, (a[0], b[0]), (a[1], b[1]))]
    for a, b in (*ends, *drawn):
        page.draw_line([v * pt for v in paper(a)], [v * pt for v in paper(b)], width=0.3)
    for c in curves:
        page.draw_bezier(*([v * pt for v in paper(p)] for p in c), width=0.3)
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
    put(run / "trace.json", {"H": {i: "inside wall" if i in inside else "outside wall" for i in strips}, "walls": [
        {"id": f"T{n}", "side": "inside", "where": "", **{f: [round(v * 10) for p in line for v in paper(p)] for f, line in zip(("face_a", "face_b"), t, strict=True)}}
        for n, t in enumerate(traces, 1)], "piers": [
        {"id": f"M{n}", "box": [round(v * 10) for p in ((x0, y1), (x1, y0)) for v in paper(p)]} for n, (x0, y0, x1, y1) in enumerate(piers, 1)], "doubts": []})
    if isinstance(gaps, dict):
        put(run / "words.json", {"G": gaps, "RG": {}})
    if said is not None:
        ids = "import json, sys; from bim.reader.floor.texts import page_texts; from bim.reader.job.room_names import asked; print(json.dumps([(i, t.text, t.box) for i, t in asked(page_texts(sys.argv[1]), (50, 50, 300, 260))]))"
        got = subprocess.run([sys.executable, "-c", ids, str(tmp_path / "plan.pdf")], capture_output=True, text=True, check=True, cwd=BUILD.parent, env={**os.environ, "PYTHONPATH": str(BUILD.parents[2])})
        put(run / "names.json", [{"id": i, "text": text, "box": box, "said": said[text]} for i, text, box in json.loads(got.stdout)])
    for _ in range(2 if traces or space else 1):
        done = subprocess.run([sys.executable, str(BUILD), str(tmp_path / "config.json"), str(run)], capture_output=True, text=True, check=False)
        assert done.returncode == 0, done.stderr
        got = json.loads((run / "answers.json").read_text())
        if isinstance(gaps, dict):
            break
        put(run / "words.json", {"RG": {x["id"]: {"is": space, "at": x["at"]} for x in json.loads((run / "gaps.json").read_text())["regions"]} if space else {}, "G": {x["id"]: {"what": gaps, "at": x["start"]} for x in got["gaps"]}})
    return got


def quarter(r, at=(5, 0)):
    """A quarter of a circle from the bottom wall up to the right one, drawn as one true curve."""
    k = 0.5522847498 * r
    x, y = at
    return ((x - r, y), (x - r, y + k), (x - k, y + r), (x, y + r))


def along(r, a0, a1, thick=0.1, at=(5, 0)):
    """A straight trace along that wall between two angles, from the right wall round."""
    return tuple(tuple((at[0] - q * math.cos(math.radians(a)), at[1] + q * math.sin(math.radians(a))) for a in (a0, a1)) for q in (r, r + thick))


def test_a_curved_wall_the_ai_traced_parts_two_rooms(tmp_path):
    """W1.336: a stair behind a curved wall in the corner of a room."""
    got = read(tmp_path, SIDES | WHOLE, words=[("Store", (4, 0.7))], curves=[quarter(2.0), quarter(2.1)], traces=[along(2.0, 3, 30), along(2.0, 30, 60), along(2.0, 60, 87)])
    assert got["not_held"] == [] and len(got["curved"]) == 1
    rooms = {r["names"][0]: (round(r["outline_m2"], 1), r["outline_basis"]) for r in got["rooms"].values()}
    assert rooms == {"Store": (round(math.pi, 1), "calculated"), "Bedroom": (round(20 - math.pi * 2.1 ** 2 / 4, 1), "calculated")}


def test_a_curved_wall_that_ends_short_of_a_wall_runs_up_to_it(tmp_path):
    curves = [tuple((x, y + 0.05) for x, y in quarter(r)) for r in (2.0, 2.1)]
    got = read(tmp_path, SIDES | WHOLE, words=[("Store", (4, 0.7))], curves=curves, traces=[along(2.0, 3, 30), along(2.0, 30, 60), along(2.0, 60, 87)])
    assert sorted(len(r["names"]) for r in got["rooms"].values()) == [1, 1]


def test_a_curved_wall_is_one_length_on_the_list_as_long_as_its_arc(tmp_path):
    """W1.336: held in short straight pieces, it is one line of the list, within 1% of its middle line's length, and no piece is a wall of its own there."""
    got = read(tmp_path, SIDES | WHOLE, words=[("Store", (4, 0.7))], curves=[quarter(2.0), quarter(2.1)], traces=[along(2.0, 3, 30), along(2.0, 30, 60), along(2.0, 60, 87)])
    pieces = {i for i, w in got["walls"].items() if not w["external"]}
    mine, = (x for x in li.lines(hold([Reading("Ground", got, joblist_house.doors(), SCALE, "made up")]), nrm.HOLES) if x.item == li.INSIDE_WALL)
    assert len(mine.elements) == len(pieces) > 4
    assert mine.quantity == pytest.approx(math.pi / 2 * 2.05, rel=0.01)


def test_a_nib_cuts_no_room_and_the_one_space_is_asked_about(tmp_path):
    """W1.336: a nib from the left wall, and nothing drawn from its end to the other side."""
    nib = ((0, 2), (1, 2)), ((0, 2.1), (1, 2.1))
    got = read(tmp_path, SIDES | WHOLE, [*nib, ((1, 2), (1, 2.1))], traces=[nib])
    room, = got["rooms"].values()
    assert (room["names"], room["outline_basis"], round(room["outline_m2"], 1)) == (["Bedroom"], "assumed", 19.9)
    assert len(got["joined_not_proven"]) == 1
    asked, = (q for q in got["questions"] if "is held as one space" in q["cause"])
    assert asked["elements"] == [room["region"]] and "(Bedroom), 19.90 m2" in asked["cause"]


@pytest.mark.parametrize(("low", "high", "says"), [("10.0 m2", "9.5 m2", "come to 19.5 m2, which agrees"), ("10.0 m2", "7 m2", "come to 17 m2, which does not agree"), ("10.0 m2", None, "Not every name in it prints an area")])
def test_an_open_space_with_two_names_is_one_and_is_held_against_the_sum_of_its_prints(tmp_path, low, high, says):
    """W1.349: a nib, and 4 m of open floor. Each side fits its own print, and nothing parts them."""
    nib = ((0, 2), (1, 2)), ((0, 2.1), (1, 2.1))
    prints = [(t, at) for t, at in ((low, (2, 0.42)), (high, (4, 2.82))) if t]
    got = read(tmp_path, SIDES | WHOLE, [*nib, ((1, 2), (1, 2.1))], words=[("Kitchen", (4, 3)), *prints], traces=[nib])
    room, = got["rooms"].values()
    assert (sorted(room["names"]), room["outline_basis"], round(room["outline_m2"], 1)) == (["Bedroom", "Kitchen"], "assumed", 19.9)
    asked, = (q for q in got["questions"] if "is held as one space" in q["cause"])
    assert asked["elements"] == [room["region"]] and says in asked["cause"]


WEDGE = ((1.5, 2.0), (4.5, 2.0)), ((1.5, 2.1), (4.5, 2.4))                   # 100 mm thick at one end, 400 at the other: no wall the BIM model takes


@pytest.mark.parametrize("sign", ["refused", "not measured", "door"])
def test_an_open_line_with_a_wall_seen_or_a_door_on_it_joins_nothing_and_asks(tmp_path, sign):
    """W1.349: P-011's case. The two printed areas fit, so without a question it would be silent."""
    nib = ((0, 2), (1, 2)), ((0, 2.1), (1, 2.1))
    leaf = [(2 + 0.8 * math.cos(t * math.pi / 24), 2.05 + 0.8 * math.sin(t * math.pi / 24)) for t in range(13)]
    drawn = {"refused": WEDGE, "not measured": (), "door": [*pairwise(leaf), ((2, 2.05), (2, 2.85))]}[sign]
    traces = [nib] if sign == "door" else [nib, WEDGE]
    got = read(tmp_path, SIDES | WHOLE, [*nib, ((1, 2), (1, 2.1)), *drawn], words=[("Kitchen", (4, 3)), ("10.0 m2", (2, 0.42)), ("9.5 m2", (4, 2.82))], traces=traces)
    assert [x["rule"] for x in got["not_held"]] == {"refused": ["faces-parallel"], "not measured": ["not measured"], "door": []}[sign]
    assert sorted(r["names"] for r in got["rooms"].values()) == [["Bedroom"], ["Kitchen"]] and got["joined_not_proven"] == []
    asked, = (q for q in got["questions"] if "Is it open there" in q["cause"])
    assert {r["region"] for r in got["rooms"].values()} == set(asked["elements"]) and ("a door" if sign == "door" else "T2") in asked["cause"]


BODY = level(1.8, 2.1, 5.9, 9.4)
SKEWED = {                                                                    # its faces lean by 2 mm, and one end of it stands in BODY
    "run away": (((5.6, 2.102), (8.0, 2.0998)), ((5.6, 2.202), (8.0, 2.2022))),
    "run away by a hair": (((5.6, 2.10025), (8.0, 2.09975)), ((5.6, 2.2), (8.0, 2.2005))),
    "nothing left": (((6.5, 2.102), (8.0, 2.0985)), ((6.5, 2.0985), (8.0, 2.102)))}


@pytest.mark.parametrize("strip", SKEWED)
def test_a_strip_cut_at_a_side_it_runs_along_is_no_sign_far_from_where_it_was_drawn(tmp_path, strip):
    """W1.349: P-011's landing, parted by a strip 1.6 m past it whose one face the cut had run on 500 m; and F-005's, cut to no length, which stopped the run."""
    nib = ((0, 2), (1, 2)), ((0, 2.1), (1, 2.1))
    got = read(tmp_path, SIDES | WHOLE | {"H8": BODY, "H9": SKEWED[strip]}, [*nib, ((1, 2), (1, 2.1))], traces=[nib], inside=("H8", "H9"))
    assert [x["id"] for x in got["not_held"]] == (["H9"] if strip == "nothing left" else [])    # W1.581: the other two are not cut there, and held as drawn
    assert got["open_kept_by_a_sign"] == [] and len(got["joined_not_proven"]) == 1


def test_the_round_end_of_a_bath_is_no_door(tmp_path):
    """W1.349: F-005's ensuite, parted by the round end of a bath. Its two halves are curves of a door's size, and one end of each lies on the open stretch."""
    nib = ((0, 2), (1, 2)), ((0, 2.1), (1, 2.1))
    bath = [(3 + 0.4 * math.cos(t * math.pi / 24), 2.05 + 0.4 * math.sin(t * math.pi / 24)) for t in range(25)]
    sides = [((x, 2.05), (x, 0.8)) for x in (2.6, 3.4)] + [((2.6, 0.8), (3.4, 0.8))]
    got = read(tmp_path, SIDES | WHOLE, [*nib, ((1, 2), (1, 2.1)), *pairwise(bath), *sides], traces=[nib])
    assert got["open_kept_by_a_sign"] == [] and len(got["rooms"]) == 1


def test_two_rooms_with_a_missed_wall_between_them_stay_two_by_its_door_and_without_one_are_asked_about(tmp_path):
    """W1.336, W1.349: the reader took the first metre of a wall and missed the rest. Its door says that something parts them; with no door drawn the two are
    one, which is wrong, and never silent."""
    nib = ((0, 2), (1, 2)), ((0, 2.1), (1, 2.1))
    missed = [((1.8, 2), (5, 2)), ((1.8, 2.1), (5, 2.1)), ((1.8, 2), (1.8, 2.1))]
    leaf = [(1 + 0.8 * math.cos(t * math.pi / 24), 2.1 + 0.8 * math.sin(t * math.pi / 24)) for t in range(13)]
    for n, door in enumerate(([], [*pairwise(leaf), ((1, 2.1), (1, 2.9))])):
        (at := tmp_path / str(n)).mkdir()
        got = read(at, SIDES | WHOLE, [*nib, ((1, 2), (1, 2.1)), *missed, *door], traces=[nib])
        rooms = {tuple(r["names"]): r for r in got["rooms"].values()}
        assert set(rooms) == ({(), ("Bedroom",)} if door else {("Bedroom",)}) and {r["outline_basis"] for r in rooms.values()} == {"assumed"}
        asked, = (q for q in got["questions"] if ("Is it open there" if door else "is held as one space") in q["cause"])
        assert set(asked["elements"]) == {r["region"] for r in rooms.values()} and len(got["joined_not_proven"]) == (not door)


def test_a_plain_room_is_sure(tmp_path):
    got = read(tmp_path, SIDES | WHOLE)
    room, = got["rooms"].values()
    assert (room["names"], room["outline_basis"], got["second_space"]) == (["Bedroom"], "calculated", [])


def test_a_sign_of_a_second_space_reaches_the_rooms_own_question(tmp_path):
    got = read(tmp_path, SIDES | WHOLE, thin_front(1.5))
    room, = got["rooms"].values()
    assert room["outline_basis"] == "assumed"
    assert [q["elements"] for q in got["questions"] if "Is there a second space in it?" in q["cause"]] == [[room["region"]]]


def void_questions(got):
    return [q["elements"] for q in got["questions"] if "looks like a void: is there floor there?" in q["cause"]]


CROSSED = [((3, 2), (4.5, 3)), ((3, 3), (4.5, 2))]


@pytest.mark.parametrize("words, drawn", [([("VOID", (3, 2.5))], ()), ((), CROSSED), ([("VOID", (3, 2.5))], CROSSED)])
def test_a_room_with_a_void_in_it_is_never_sure_and_asks_once(tmp_path, words, drawn):
    got = read(tmp_path, SIDES | WHOLE, drawn, words=words)
    room, = got["rooms"].values()
    assert (room["names"], room["outline_basis"]) == (["Bedroom"], "assumed")
    assert void_questions(got) == [[room["region"]]]
    assert not [q for q in got["questions"] if "which of these printed texts" in q["cause"]]         # its word is asked about once


def test_the_word_void_outside_the_room_asks_nothing_of_it(tmp_path):
    got = read(tmp_path, SIDES | WHOLE, words=[("VOID", (6, 2.5))])
    room, = got["rooms"].values()
    assert room["outline_basis"] == "calculated" and void_questions(got) == [] and got["voids"] == []


def test_a_space_that_is_itself_a_void_is_not_asked_about_twice(tmp_path):
    got = read(tmp_path, SIDES | WHOLE, CROSSED, name="Void", space="void")
    assert void_questions(got) == [] and got["voids"] == []


@pytest.mark.parametrize("word", ["cannot tell", "no room name"])
def test_a_landing_with_no_name_round_a_void_is_asked_about_whatever_the_ai_says_of_the_word(tmp_path, word):
    """W1.349: only a text that names the space says that it is the void itself."""
    got = read(tmp_path, SIDES | WHOLE, name="VOID", said={"VOID": word}, space="corridor")
    room, = got["rooms"].values()
    assert room["outline_basis"] == "assumed" and void_questions(got) == [[room["region"]]]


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
    assert (room["floor_m2"], room["floor_basis"], room["printed_m2"]) == (pytest.approx(20, abs=0.05), "assumed", 26)
    assert [q["elements"] for q in got["questions"] if "more area than the space has" in q["cause"]] == [[room["region"]]]
    assert sum("ZORBERY" in q["cause"] for q in got["questions"]) == 1


def test_an_area_with_no_name_and_one_the_room_list_gives_otherwise_are_asked_about(tmp_path):
    """W1.533: 4.1 m2 is printed on the plan far from any name, and 7.7 m2 beside the plan; the list gives the room 21 m2, and its name 20."""
    rows = [(text, (x, 3.5 - 0.3 * n)) for n, row in enumerate((("Bedroom", "21.0 m2"), ("Pantry", "13.0 m2"), ("Cellar", "19.0 m2"), ("Hall", "15.0 m2"))) for x, text in zip((11, 13), row, strict=True)]
    got = read(tmp_path, SIDES | WHOLE, words=[("20.0 m2", (2, 0.42)), ("4.1 m2", (3.5, 3)), ("7.7 m2", (11, -1.2)), *rows])
    assert [(x["text"], x["on_plan"]) for x in got["area_read_no_name"]] == [("4.1 m2", True), ("7.7 m2", False)]
    assert [q["cause"] for q in got["questions"] if "area read, no name" in q["cause"]] == ["area read, no name: which room is each? A1 4.1 m2"]
    asked, = [q for q in got["questions"] if "the room list" in q["cause"]]
    assert asked["cause"] == "Bedroom: the name prints 20.0 m2 and the room list 21.0 m2: which is right?" and asked["elements"] == ["Bedroom"]


def again(tmp_path, name, what):
    """The step run once more, with one file of its folder written anew."""
    (tmp_path / "run" / name).write_text(json.dumps(what))
    return subprocess.run([sys.executable, str(BUILD), str(tmp_path / "config.json"), str(tmp_path / "run")], capture_output=True, text=True, check=False)


def test_a_line_that_may_be_a_glass_screen_is_asked_about_and_parts_no_room(tmp_path):
    read(tmp_path, SIDES | WHOLE)
    done = again(tmp_path, "glass.json", [{"id": "S1", "what": "not sure", "space": "RG1", "start": [0, 2], "end": [5, 2]}])
    got = json.loads((tmp_path / "run" / "answers.json").read_text())
    assert done.returncode == 0 and len(got["rooms"]) == 1
    assert [(q["cause"], q["elements"]) for q in got["questions"] if "glass screen" in q["cause"]] == [
        ("S1, a line drawn from wall to wall across RG1: is it a glass screen between two rooms?", ["S1"])]


def test_a_glass_screen_with_a_room_named_on_one_side_alone_is_asked_about_and_both_spaces_are_unsure(tmp_path):
    read(tmp_path, SIDES | WHOLE)
    done = again(tmp_path, "glass.json", [{"id": "S1", "what": "glass screen", "space": "RG1", "start": [5, -9.5], "end": [10, -9.5]}])
    got = json.loads((tmp_path / "run" / "answers.json").read_text())
    assert done.returncode == 0 and len(got["rooms"]) == 2 and {r["outline_basis"] for r in got["rooms"].values()} == {"assumed"}
    asked, = (q for q in got["questions"] if "no room is named on one side of it" in q["cause"])
    assert sorted(asked["elements"]) == ["RG1", "RG2"]


def said_closed(tmp_path, strips, glass=()):
    """The AI calls every open end already closed."""
    gaps = read(tmp_path, strips, inside=("H5",), gaps={})["gaps"]
    assert gaps and again(tmp_path, "glass.json", list(glass)).returncode == 0
    done = again(tmp_path, "words.json", {"RG": {}, "G": {x["id"]: {"what": "already closed", "at": x["start"]} for x in gaps}})
    assert done.returncode == 0
    return json.loads((tmp_path / "run" / "answers.json").read_text())


def test_an_end_that_lies_along_a_held_wall_in_a_corner_is_not_asked_about(tmp_path):
    """Two outside walls 30 mm apart: one is run on to the other, whose own free end then lies along it."""
    got = said_closed(tmp_path, {**SIDES, **WHOLE, "H1": level(4, 4.3, -0.3, 4.97), "H3": upright(5, 5.3, 0, 4.3)})
    assert got["closed_at_a_held_corner"] == ["G2"] and got["said_closed_still_open"] == {}


@pytest.mark.parametrize("glass", [(), ({"id": "S1", "what": "glass screen", "space": "RG1", "start": [9, -8.05], "end": [10, -8.05]},)])
def test_an_end_the_ai_calls_closed_is_asked_about_unless_something_held_runs_on_from_it(tmp_path, glass):
    got = said_closed(tmp_path, SIDES | WHOLE | {"H5": level(1.9, 2.0, 0, 4)}, glass)
    assert got["closed_at_a_held_corner"] == [] and (got["said_closed_still_open"] == {}) is bool(glass)
    assert any("a wall's end that stands open" in q["cause"] for q in got["questions"]) is not bool(glass)


def test_the_ais_words_on_other_texts_than_the_plans_stop_the_step(tmp_path):
    read(tmp_path, SIDES | WHOLE, said={"Bedroom": "room"})
    done = again(tmp_path, "names.json", [{"id": "T1", "text": "Study", "box": [0, 0, 1, 1], "said": "room"}])
    assert done.returncode != 0 and "names.json is of other texts than the plan's" in done.stderr


def test_a_thing_no_one_takes_for_a_name_raises_no_doubt(tmp_path):
    got = read(tmp_path, SIDES | WHOLE, words=[("ZORBERY", (2, 3))], said={"Bedroom": "room", "ZORBERY": "no room name"})
    room, = got["rooms"].values()
    assert (room["names"], room["outline_basis"]) == (["Bedroom"], "calculated")


@pytest.mark.parametrize("area", ["14 m2", "26 m2", "91.5 m2"])
def test_a_print_that_does_not_fit_is_asked_about_and_the_floor_is_our_outline(tmp_path, area):
    got = read(tmp_path, SIDES | WHOLE, words=[(area, (2, 0.42))], said={"Bedroom": "room"})
    room, = got["rooms"].values()
    assert room["floor_m2"] == pytest.approx(20, abs=0.05) and room["floor_basis"] == "assumed" and "area inside the walls" in room["floor_from"]
    assert [q for q in got["questions"] if room["region"] in q["elements"] and area.split()[0] in q["cause"]]


def test_a_wall_found_in_layers_is_held_as_one(tmp_path):
    got = read(tmp_path, SIDES | LAYERS)
    assert [sorted(ids) for ids in got["layers"]["walls"].values()] == [["H4", "H5"]]
    assert sorted(round(w["thickness_m"], 2) for w in got["walls"].values()) == [0.3, 0.3, 0.3, 0.35]
    room, = got["rooms"].values()
    assert room["outline_basis"] == "calculated" and room["outline_m2"] == pytest.approx(20, abs=0.05)


def test_layers_with_an_inside_wall_between_them_are_asked_about_and_not_joined(tmp_path):
    """W1.504: no drawn floor asked this before."""
    got = read(tmp_path, SIDES | {"H4": level(-0.35, -0.25), "H5": level(-0.1, 0), "H6": level(-0.21, -0.14)}, inside=("H6",))
    asked, = (q for q in got["questions"] if "strips of an outside wall side by side" in q["cause"])
    assert "an inside wall stands between them. Are they one wall?" in asked["cause"] and sorted(asked["elements"]) == ["H4", "H5"] and got["layers"]["walls"] == {}


def test_a_wall_that_stops_just_short_of_the_next_with_no_word_for_its_end_is_asked_about_and_stays_as_drawn(tmp_path):
    """W1.504: no drawn floor asked this before."""
    got = read(tmp_path, SIDES | WHOLE | {"H5": level(2, 2.1, 0.03, 5)}, inside=("H5",), gaps={})
    asked, = (q for q in got["questions"] if "a wall's end stops" in q["cause"])
    assert "stops 30 mm short of the next wall (no word for an end): do they meet?" in asked["cause"] and asked["elements"] == ["H5", "H2"]
    assert got["ends_run_on"]["ran"] == [] and [w["length_m"] for w in got["walls"].values() if w["id"] == "H5"] == [pytest.approx(4.97)]


@pytest.mark.parametrize(("out", "basis"), [(0.027, "assumed"), (0.04, None)])
def test_the_room_beside_an_outside_wall_a_little_out_of_true_is_held(tmp_path, out, basis):
    """W1.520: the wall was refused by a hair, and its room was gone. 27 mm over 4 m is 9% of it; 40 mm is 14%: no wall is made of that."""
    got = read(tmp_path, {"H1": SIDES["H1"], "H3": SIDES["H3"], **WHOLE, "H2": (((-0.3 - out / 2, 0), (-0.3 + out / 2, 4)), ((0, 0), (0, 4)))})
    assert [x["rule"] for x in got["not_held"] if x["what"] == "wall"] == ([] if basis else ["faces-parallel"])
    assert [(r["names"], r["floor_basis"]) for r in got["rooms"].values()] == ([(["Bedroom"], basis)] if basis else [])
    assert any("Slightly uneven walls" in q["cause"] for q in got["questions"]) is bool(basis)


def schedule(tmp_path, leaf, width="Leaf Width", height="Leaf Height", other="826", high="2040"):
    """A door schedule that prints D7 with this leaf."""
    page = (pdf := pymupdf.open()).new_page()
    page.insert_text((60, 70), "Door Schedule", fontsize=9)
    for y, row in ((95, ("Ref", width, height)), (115, ("D7", leaf, high)), (135, ("D8", other, "2040"))):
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


def doors_said(tmp_path, said, sheets=None):
    """The doors step on the run made by `read`, with this word for every place asked about, and the schedule if one was made, or what `sheets` says."""
    (tmp_path / "sheets.json").write_text(json.dumps(sheets or {"schedules": [str(p) for p in tmp_path.glob("schedule.pdf")], "plans": []}))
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


REFUSING = """import runpy, sys
from bim.bimmodel import Basis, BimModel, Refused
sys.path.insert(0, {here!r})
add = BimModel.add_wall
BimModel.add_wall = lambda m, w: Refused("made-up", "refused for this test", {{}}, (), "") if w.basis is Basis.ASSUMED else add(m, w)
sys.argv[0] = {build!r}
runpy.run_path({build!r}, run_name="__main__")
"""


def test_a_stretch_nobody_drew_is_no_sign_of_a_wall_when_the_bim_model_refuses_it(tmp_path, monkeypatch):
    """No drawing we know makes the BIM model refuse such a stretch, so here it is made to. Nobody saw a wall there: the two spaces are one, and asked about."""
    step = tmp_path / "refusing.py"
    step.write_text(REFUSING.format(here=str(BUILD.parent), build=str(BUILD)))
    monkeypatch.setitem(globals(), "BUILD", step)
    monkeypatch.setenv("PYTHONPATH", str(Path(__file__).resolve().parents[1]))
    _, got = read_twice(tmp_path, SIDES | WHOLE | ACROSS, "wall line through an opening")
    assert [x["rule"] for x in got["not_held"]] == ["made-up"] and len(got["walls"]) == 5
    (room,) = got["rooms"].values()
    assert room["outline_m2"] == pytest.approx(20 - 4.1 * 0.1, abs=0.02)


def test_a_wall_measured_to_its_hatch_is_a_sign_of_a_wall_when_the_bim_model_refuses_it(tmp_path, monkeypatch):
    """W1.452: it is assumed, as a stretch run on is, but it was read and is drawn there. So the line of ours past the nib stays, and is asked about."""
    step = tmp_path / "refusing.py"
    by_size = REFUSING.replace("w.basis is Basis.ASSUMED", "0.12 < abs(w.face_a[0][1] - w.face_b[0][1]) < 0.13")            # that wall alone, also where it is tried first
    step.write_text(by_size.format(here=str(BUILD.parent), build=str(BUILD)))
    monkeypatch.setitem(globals(), "BUILD", step)
    monkeypatch.setenv("PYTHONPATH", str(Path(__file__).resolve().parents[1]))
    nib = ((0, 2), (1, 2)), ((0, 2.1), (1, 2.1))
    hatch = [((x, 2), (x + 0.1 * w, 2.1)) for i in range(43) for w in (1, -1) if 1.02 <= (x := 1.05 + i * 0.09) + 0.1 * w <= 5]
    got = read(tmp_path, SIDES | WHOLE, [*nib, ((1, 2), (1, 2.1)), ((1, 1.975), (5, 1.975)), ((1, 2), (5, 2)), *hatch], words=[("Kitchen", (4, 3))],
               traces=[nib, (((1.05, 1.975), (5, 1.975)), ((1.05, 2.1), (5, 2.1)))])
    assert [(x["id"], x["rule"]) for x in got["not_held"]] == [("T2", "made-up")]
    assert sorted(r["names"] for r in got["rooms"].values()) == [["Bedroom"], ["Kitchen"]] and len(got["open_kept_by_a_sign"]) == 1


def test_one_trace_across_a_way_through_in_a_round_wall_holds_both_sides_of_it(tmp_path):
    """W1.452: a round wall 3.5 m from the lower right corner, its middle 2.4 m not drawn; every piece is held under its own name."""
    r0, at = 3.5, (5, 0)
    curves = [bent(at, r, a, b) for r in (r0, r0 + 0.1) for a, b in ((90, 118), (156, 180))]
    got = read(tmp_path, SIDES | WHOLE, curves=curves, traces=[along(r0, 2, 88)])
    held = [w["id"] for w in got["walls"].values() if w["id"].startswith("T1")]
    assert got["not_held"] == [] and len(got["curved"]) == 2 and len(set(held)) == len(held)
    assert sum(w["length_m"] for w in got["walls"].values() if w["id"].startswith("T1")) == pytest.approx(math.radians(28 + 24) * 3.55, rel=0.02)


def short_bay(side, along_, r=1.0, half=0.06):
    """A round wall of one short piece across a held wall's inner face, its two arcs and its trace: 60 mm of it in the room, and 60 in the wall."""
    w, turn = math.degrees(half / r), {"left": 90, "right": 90, "top": 0, "bottom": 0}[side]
    at = {"left": (0, along_ - r), "right": (5, along_ - r), "top": (along_ - r, 4), "bottom": (along_ - r, 0)}[side]
    return [bent(at, q, turn - w, turn + w) for q in (r, r + 0.1)], tuple(tuple((at[0] + q * math.cos(math.radians(d)), at[1] + q * math.sin(math.radians(d)))
                                                                                for d in (turn - w, turn + w)) for q in (r, r + 0.1))


@pytest.mark.parametrize("bays", [[("left", 1.5)], [("right", 3.0)], [("top", 1.5)], [("bottom", 1.5)], [("left", 1.2), ("left", 2.8)], [("right", 3.0), ("top", 1.5), ("left", 1.5)]])
def test_a_round_piece_that_a_held_face_leaves_no_length_is_refused_and_the_floor_is_read(tmp_path, bays):
    """W1.553: both its ends are within 80 mm of that face, and both go to it. Alone it stopped the floor in settle.py, and a second round wall after it in meets.py.
    The rooms are those of the quarter round wall alone: 3.14 m2 behind it, and 20 - 3.46 m2."""
    short = [short_bay(*x) for x in bays]
    got = read(tmp_path, SIDES | WHOLE, words=[("Store", (4, 0.7))], curves=[quarter(2.0), quarter(2.1), *(c for arcs, _ in short for c in arcs)],
               traces=[along(2.0, 3, 30), along(2.0, 30, 60), along(2.0, 60, 87), *(t for _, t in short)])
    assert sorted((x["id"], x["message"]) for x in got["not_held"]) == [(f"T{n}.1", "A wall face is shorter than 10 mm.") for n in range(4, 4 + len(bays))]
    rooms = {r["names"][0]: (round(r["outline_m2"], 1), r["outline_basis"]) for r in got["rooms"].values()}
    assert rooms == {"Store": (3.1, "calculated"), "Bedroom": (16.5, "calculated")}


@pytest.mark.parametrize("inside", [("H9",), ()])
@pytest.mark.parametrize("faces, says", [
    ((((2, 2.1), (4, 2.1)), ((2, 2), (2, 2))), "A wall face is shorter than 10 mm."),               # one face has no length, either of the two
    ((((2, 2), (2, 2)), ((2, 2.1), (4, 2.1))), "A wall face is shorter than 10 mm."),
    ((((2, 4.1), (4, 3.5)), ((2, 3.6), (4, 3.6))), "The wall's two faces cross."),                  # one face along the side that the other runs into
])
def test_a_found_strip_that_cannot_be_cut_is_refused_in_words_and_the_room_is_read(tmp_path, faces, says, inside):
    """W1.553: face a of the last starts in the wall above and leaves it through its lower side; face b runs the same way as that side, and meets it nowhere."""
    got = read(tmp_path, SIDES | WHOLE | {"H9": faces}, inside=inside)
    assert [(x["id"], x["message"]) for x in got["not_held"]] == [("H9", says)]
    assert [round(r["outline_m2"], 2) for r in got["rooms"].values()] == [20.0]


@pytest.mark.parametrize("lean", [0.03, 0.0001, 0.000002, 0.0000005])
def test_a_strip_is_not_cut_along_a_side_that_runs_nearly_its_own_way(tmp_path, lean):
    """W1.581: 1.5 m of strip that leaves the wall above through its lower side, 2 degrees off it and less. Cut there it came out up to 3 km long on paper."""
    faces = ((2, 4 + lean), (3.5, 4 - lean)), ((2, 3.9 + lean), (3.5, 3.9 - lean))
    got = read(tmp_path, SIDES | WHOLE | {"H9": faces}, inside=("H9",))
    held, = (w for w in got["walls"].values() if w["id"] == "H9")
    assert got["not_held"] == [] and held["length_m"] == pytest.approx(1.5, abs=0.01)          # as the same strip with no lean at all
    assert [r["outline_m2"] for r in got["rooms"].values()] == pytest.approx([20 - 1.5 * 0.1], abs=0.02)


def test_a_strip_is_cut_only_at_a_side_that_crosses_it():
    """W1.581: a body 10 by 3. At 2 degrees off the long side the end stays; through the short side, though one face leaves by the long one, it is cut at the short one; at 45 degrees as ever."""
    from bim.reader.floor.lines import square_cut
    body = [(0, 0), (10, 0), (10, 3), (0, 3)]
    flat = ((5, 2.9), (15, 3.25)), ((5, 3.9), (15, 4.25))
    assert square_cut(*flat, [body]) == flat
    a, b = square_cut(((8, 2.0), (20, 2.42)), ((8, 2.96), (20, 3.38)), [body])
    assert (a[0][0], b[0][0]) == pytest.approx((10, 10)) and (a[1], b[1]) == ((20, 2.42), (20, 3.38))
    a, b = square_cut(((5, 2), (9, 6)), ((6, 2), (10, 6)), [body])
    assert (a[0], b[0]) == (pytest.approx((6, 3)), pytest.approx((7, 3)))


def test_a_trace_with_a_face_of_no_length_is_named_as_not_measured_and_the_room_is_read(tmp_path):
    got = read(tmp_path, SIDES | WHOLE, traces=[(((2, 2), (2, 2)), ((2, 2.1), (3, 2.1)))])
    assert [(x["id"], x["rule"], x["message"]) for x in got["not_held"]] == [("T1", "not measured", "traced with a face of no length")]
    assert [round(r["outline_m2"], 2) for r in got["rooms"].values()] == [20.0]


@pytest.mark.parametrize("box, line", [((1, 2, 1.4, 2.05), ((1, 2.02), (1.4, 2.02))), ((-0.1, 2, 5.1, 2.05), ((-0.1, 2.02), (5.1, 2.02)))])
def test_a_boxed_piece_with_both_sides_on_one_drawn_line_is_told_and_the_room_is_read(tmp_path, box, line):
    """W1.563: 5 cm thick as the AI boxed it, and nothing drawn but one line. The first stopped the floor; the second, across the room, made it spaces of 20 and 5 m2."""
    got = read(tmp_path, SIDES | WHOLE, piers=[box], drawn=[line])
    assert got["piers"] == [] and [(x["id"], x["rule"], x["message"]) for x in got["not_held"]] == [
        ("M1", "not measured", "boxed as a solid piece: it has no thickness on the lines drawn there")]
    assert [round(r["outline_m2"], 2) for r in got["rooms"].values()] == [20.0]


def two_pages(path, second=("Ref", "Structural opening size")):
    """A door schedule over two pages: only the first says "door". D7 stands on the second, its size in doubt."""
    pdf = pymupdf.open()
    for title, rows in (("Door Schedule", (("Ref", "Structural opening size"), ("D8", "926 x 2100"))), ("", (second, ("D7", "1590 x 2100 TBC")))):
        page = pdf.new_page()
        page.insert_text((60, 70), title, fontsize=9)
        for n, row in enumerate(rows):
            for x, t in zip((60, 160), row, strict=True):
                page.insert_text((x, 95 + 20 * n), t, fontsize=8)
        for a, b in (*(((50, y), (350, y)) for y in (80, 100, 120)), *(((x, 80), (x, 120)) for x in (50, 150, 350))):
            page.draw_line(a, b)
    pdf.save(path)


@pytest.mark.parametrize("by", ["hand", "found", "both", "found, its second page issued alone too"])
def test_a_schedule_over_two_pages_asks_its_question_once(tmp_path, by):
    """W1.446: the second page read alone is no door schedule, so the reader of cards took it for another sheet and asked the same again."""
    across = [((a, y), (b, y)) for y in (2, 2.1) for a, b in ((0, 1.7), (3.3, 5))] + [((x, 2), (x, 2.1)) for x in (1.7, 3.3)]
    read(tmp_path, SIDES | WHOLE | {"H5": level(2, 2.1, 0, 5)}, across, words=[("Study", (2, 3.3)), ("D7", (2.4, 1.75))], broken=("H5",))
    two_pages(tmp_path / "schedule.pdf")
    files = [str(tmp_path / "schedule.pdf")]
    if "alone" in by:                                          # it comes first, and says nothing of doors
        with pymupdf.open(files[0]) as pdf:
            pdf.select([1])
            pdf.save(tmp_path / "issued.pdf")
        files.insert(0, str(tmp_path / "issued.pdf"))
    done = subprocess.run([sys.executable, str(BUILD.with_name("schedules.py")), str(tmp_path / "found.json"), "--floors", str(tmp_path / "config.json"), "--files", *files], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    found = json.loads((tmp_path / "found.json").read_text())
    assert [s["page"] for s in found["sheets"]] == [1 if "alone" in by else 2] and found["doors"] == files[-1:]
    sheets = {"schedules": files[-1:], "found": str(tmp_path / "found.json")}
    door, = doors_said(tmp_path, {"K1": {"what": "sliding door"}}, {k: v for k, v in sheets.items() if by == "both" or (k == "found") == by.startswith("found")})["doors"]
    assert (door["mark"], door["hole_w"]) == ("D7", [1.59, "assumed"])
    assert ["TBC" in d for d in door["doubts"]].count(True) == 1, door["doubts"]


@pytest.mark.parametrize(("by", "leaf"), [("schedules", [1.5, "assumed"]), ("found", None)])
def test_a_list_by_hand_alone_is_read_as_before_and_the_finders_by_its_own_rules(tmp_path, by, leaf):
    """D7 twice, with two sizes: by hand the first is held, in doubt, as it always was; on the finder's list nobody chose, so none is (W1.446)."""
    across = [((a, y), (b, y)) for y in (2, 2.1) for a, b in ((0, 1.7), (3.3, 5))] + [((x, 2), (x, 2.1)) for x in (1.7, 3.3)]
    read(tmp_path, SIDES | WHOLE | {"H5": level(2, 2.1, 0, 5)}, across, words=[("Study", (2, 3.3)), ("D7", (2.4, 1.75))], broken=("H5",))
    schedule(tmp_path, "1500")
    with pymupdf.open(tmp_path / "schedule.pdf") as pdf:
        pdf[0].add_redact_annot(pdf[0].search_for("D8")[0], "D7", fontsize=8)
        pdf[0].apply_redactions(graphics=0)
        pdf.save(tmp_path / "twice.pdf")
    files = [str(tmp_path / "twice.pdf")]
    (tmp_path / "found.json").write_text(json.dumps({"sheets": [{"file": files[0], "page": 1, "copies": []}], "doors": files}))
    door, = doors_said(tmp_path, {"K1": {"what": "sliding door"}}, {"schedules": files} if by == "schedules" else {"found": str(tmp_path / "found.json")})["doors"]
    assert (door["mark"], door["leaf_w"]) == ("D7", leaf) and any("twice" in d for d in door["doubts"])


def a_door(tmp_path):
    across = [((a, y), (b, y)) for y in (2, 2.1) for a, b in ((0, 1.7), (3.3, 5))] + [((x, 2), (x, 2.1)) for x in (1.7, 3.3)]
    read(tmp_path, SIDES | WHOLE | {"H5": level(2, 2.1, 0, 5)}, across, words=[("Study", (2, 3.3)), ("D7", (2.4, 1.75))], broken=("H5",))


@pytest.mark.parametrize("where", ["on its page", "in a file of the same name, on the same page"])
def test_a_card_in_doubt_beside_the_door_schedule_is_not_lost(tmp_path, where):
    """The doors' reader has read the row of the table, and nothing else of that page, or of another file's page of that name."""
    a_door(tmp_path)
    schedule(tmp_path, "1500")
    (tmp_path / "b").mkdir()
    same = where == "on its page"
    with (pymupdf.open(tmp_path / "schedule.pdf") if same else pymupdf.open()) as pdf:
        page = pdf[0] if same else pdf.new_page()
        for y, text in ((300, "Reference: D7"), (312, "Leaf 1500 x 2040 TBC")):
            page.insert_text((60, y), text, fontsize=8)
        pdf.save(tmp_path / "b" / "schedule.pdf")
    files = [*([] if same else [str(tmp_path / "schedule.pdf")]), str(tmp_path / "b" / "schedule.pdf")]
    (tmp_path / "found.json").write_text(json.dumps({"sheets": [{"file": f, "page": 1, "copies": []} for f in files], "doors": files[:1]}))
    door, = doors_said(tmp_path, {"K1": {"what": "sliding door"}}, {"found": str(tmp_path / "found.json")})["doors"]
    assert door["leaf_w"] == [1.5, "assumed"] and ["TBC" in d for d in door["doubts"]].count(True) == 1, door["doubts"]


@pytest.mark.parametrize("which", ["under a heading only the AI knows", "in a second height alone"])
@pytest.mark.parametrize("turned", [False, True])
def test_two_schedules_found_that_differ_where_the_first_reading_does_not_show_it_are_both_read(tmp_path, which, turned):
    a_door(tmp_path)
    ai = "AI" in which
    files = []
    for name, leaf, high in (("a", "1500", "2040"), ("b", "1400", "2040")) if ai else (("a", "1500 x 2040", "1500 x 2040"), ("b", "1500 x 2040", "1500 x 1981")):
        schedule(tmp_path, leaf, "Leaf Width nib" if ai else "Leaf Size", "Leaf Height" if ai else "Door Leaf Size", other="826" if ai else "826 x 2040", high=high)
        (tmp_path / "schedule.pdf").rename(tmp_path / f"{name}.pdf")
        files.append(str(tmp_path / f"{name}.pdf"))
    files = files[::-1] if turned else files
    (tmp_path / "doors").mkdir()
    if ai:
        (tmp_path / "doors" / "columns.json").write_text(json.dumps({"C": {f"C{n}": {"schedule": Path(f).name, "heading": "leaf width nib", "what": "door leaf"} for n, f in enumerate(files, 1)}}))
    (tmp_path / "found.json").write_text(json.dumps({"sheets": [{"file": f, "page": 1, "copies": []} for f in files], "doors": files}))
    door, = doors_said(tmp_path, {"K1": {"what": "sliding door"}}, {"found": str(tmp_path / "found.json")})["doors"]
    says = " ".join(door["doubts"])
    assert "b.pdf" in says and ("a.pdf" in says or not ai) and (door["leaf_w"] is None or not ai), door


def test_the_same_door_schedule_on_a_page_that_prints_more_asks_its_question_once(tmp_path):
    a_door(tmp_path)
    schedule(tmp_path, "1500 TBC")
    with pymupdf.open(tmp_path / "schedule.pdf") as pdf:
        for y, text in ((300, "Reference: D8"), (312, "Leaf 700 x 2040")):
            pdf[0].insert_text((60, y), text, fontsize=8)
        pdf.save(tmp_path / "more.pdf")
    files = [str(tmp_path / "schedule.pdf"), str(tmp_path / "more.pdf")]
    got = []
    for its in (files[:1], files):
        (tmp_path / "found.json").write_text(json.dumps({"sheets": [{"file": f, "page": 1, "copies": []} for f in its], "doors": its}))
        got.append(doors_said(tmp_path, {"K1": {"what": "sliding door"}}, {"found": str(tmp_path / "found.json")})["doors"])
    assert got[0][0]["doubts"] and got[0] == got[1]


def test_two_schedules_of_one_name_in_two_folders_listed_by_hand_are_both_read(tmp_path):
    a_door(tmp_path)
    schedule(tmp_path, "1500")
    (tmp_path / "b").mkdir()
    with pymupdf.open(tmp_path / "schedule.pdf") as pdf:                   # the later one holds no D7
        for old in ("D7", "D8"):
            pdf[0].add_redact_annot(pdf[0].search_for(old)[0], old.replace("D", "E"), fontsize=8)
        pdf[0].apply_redactions(graphics=0)
        pdf.save(tmp_path / "b" / "schedule.pdf")
    got = doors_said(tmp_path, {"K1": {"what": "sliding door"}}, {"schedules": [str(tmp_path / "schedule.pdf"), str(tmp_path / "b" / "schedule.pdf")]})
    assert [(d["mark"], d["leaf_w"][0]) for d in got["doors"]] == [("D7", 1.5)] and got["schedule_rows"] == 4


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


def lean(p, q, t=0.1, short=0.0):
    """A slanted wall's two faces round its middle line p to q, cut square, `short` of q."""
    n = math.dist(p, q)
    u = (q[0] - p[0]) / n, (q[1] - p[1]) / n
    q = q[0] - u[0] * short, q[1] - u[1] * short
    return tuple(((p[0] - u[1] * s, p[1] + u[0] * s), (q[0] - u[1] * s, q[1] + u[0] * s)) for s in (t / 2, -t / 2))


def test_three_walls_at_a_y_part_three_rooms_and_a_line_square_across_one_stops_nothing(tmp_path):
    """W1.367: one wall from the left, two at 45 degrees on to the right wall's side; a window's end is drawn square across one, 56 mm short of that wall."""
    left, up, down = level(1.95, 2.05, 0, 4), lean((4, 2), (5, 3)), lean((4, 2), (5, 1))
    end = lean((4, 2), (5, 3), short=0.056)
    got = read(tmp_path, SIDES | WHOLE, [*left, *up, *down, (end[0][1], end[1][1])], words=[("Store", (4.6, 2)), ("Study", (2, 3))], traces=[left, up, down])
    half = 0.05 * math.sqrt(2)
    rooms = {r["names"][0]: (r["outline_m2"], r["outline_basis"]) for r in got["rooms"].values() if r["names"]}
    assert set(rooms) == {"Bedroom", "Study", "Store"} and {b for _, b in rooms.values()} == {"calculated"}
    assert rooms["Store"][0] == pytest.approx((1 - half) ** 2, abs=0.01)                              # the triangle between the two slanted walls
    for name in ("Study", "Bedroom"):
        assert rooms[name][0] == pytest.approx(5 * 1.95 - (1 - 0.05 + half) ** 2 / 2, abs=0.01)


def bent(at, r, d0, d1):
    """A quarter or less of a circle, as one true curve."""
    k = 4 / 3 * math.tan(math.radians(d1 - d0) / 4)
    (c0, s0), (c1, s1) = ((math.cos(math.radians(d)), math.sin(math.radians(d))) for d in (d0, d1))
    return tuple((at[0] + r * x, at[1] + r * y) for x, y in ((c0, s0), (c0 - k * s0, s0 + k * c0), (c1 + k * s1, s1 - k * c1), (c1, s1)))


def test_a_round_stair_boxed_in_square_parts_the_rooms_on_both_sides(tmp_path):
    """W1.383: a stair with a round end 1 m wide each way from (2, 2), its lower right corner filled solid. The upper right quarter is a curved wall, 0.2 m thick."""
    at = (2, 2)
    top, low = level(3, 3.2, 0, 2), level(0.65, 1, 0, 2)
    chord = [tuple((at[0] + r * math.cos(math.radians(d)), at[1] + r * math.sin(math.radians(d))) for d in (0, 45)) for r in (1.2, 1)]
    more = [tuple((at[0] + r * math.cos(math.radians(d)), at[1] + r * math.sin(math.radians(d))) for d in (45, 90)) for r in (1.2, 1)]
    side = ((3.2, 1.3), (3.2, 2)), ((2.72, 1.3), (3, 2))
    under = ((2, 0.65), (2.7, 0.65)), ((2, 1), (2.7, 1.28))
    got = read(tmp_path, SIDES | WHOLE, [*top, *low, ((3.2, 0.65), (3.2, 2)), ((2, 0.65), (3.2, 0.65))], words=[("Store", (0.8, 2))], traces=[top, low, chord, more, side, under],
               curves=[bent(at, 1, a, a + 90) for a in (-90, 0)] + [bent(at, 1.2, 0, 90)], piers=[(2.7, 0.65, 3.2, 1.3)], at=(4, 0.3))
    rooms = {r["names"][0]: r for r in got["rooms"].values() if r["names"]}
    assert set(rooms) == {"Bedroom", "Store"} and not got["not_held"]
    assert rooms["Store"]["outline_m2"] == pytest.approx(2 * 2 + math.pi / 2, abs=0.02) and {r["outline_basis"] for r in rooms.values()} == {"assumed"}
    boxed = [w for w in got["walls"].values() if "average thickness" in w["source"]]
    assert boxed and {w["basis"] for w in boxed} == {"assumed"} and len({w["question"] for w in boxed}) == 2             # one question for each side of the box
    assert sum("is it solid between the two sides" in q["cause"] for q in got["questions"]) == 2


@pytest.mark.parametrize("lining_only", [False, True])
def test_a_wall_with_a_hatch_and_no_line_behind_it_parts_two_rooms(tmp_path, lining_only):
    """W1.394: a lining at 1.975 and 2 m across the room, insulation hatched above it up to 2.1 m, and no line there. The AI traces the wall, or its lining alone."""
    hatch = [((x, 2), (x + 0.1 * w, 2.1)) for i in range(54) for w in (1, -1) if 0 <= (x := 0.05 + i * 0.09) + 0.1 * w <= 5]
    trace = ((0, 1.975), (5, 1.975)), ((0, 2), (5, 2)) if lining_only else ((0, 2.1), (5, 2.1))
    got = read(tmp_path, SIDES | WHOLE, [((0, 1.975), (5, 1.975)), ((0, 2), (5, 2)), *hatch], words=[("Store", (2, 3))], traces=[trace])
    rooms = {r["names"][0]: (round(r["outline_m2"], 2), r["outline_basis"]) for r in got["rooms"].values()}
    assert rooms == {"Bedroom": (9.88, "calculated"), "Store": (9.5, "assumed")} and not got["not_held"]        # sure where the line is drawn, not behind the hatch
    wall, = (w for w in got["walls"].values() if w["id"] == "T1")
    assert wall["basis"] == "assumed" and wall["thickness_m"] == pytest.approx(0.125, abs=0.002)
    assert sum("edge of its hatch" in q["cause"] for q in got["questions"]) == 1


def test_two_ends_open_at_one_refused_wall_are_one_question_that_names_it(tmp_path):
    """W1.395: a wall across the room, held on both sides; its middle metre is drawn with one line only, so code refuses it. The AI calls both ends closed."""
    a, b = [(((x0, y), (x1, y))) for x0, x1 in ((0, 2), (3, 5)) for y in (2, 2.1)][:2], [((3, y), (5, y)) for y in (2, 2.1)]
    drawn = [*a, *b, ((2, 2), (2, 2.1)), ((3, 2), (3, 2.1)), ((2, 2), (3, 2))]
    got = read(tmp_path, SIDES | WHOLE, drawn, traces=[a, b, (((2.05, 2), (2.95, 2)), ((2.05, 2.1), (2.95, 2.1)))], gaps="already closed")
    assert [n["id"] for n in got["not_held"]] == ["T3"] and set(got["open_at_a_refused_wall"].values()) == {"T3"}
    asked = [q["cause"] for q in got["questions"] if "stands open" in q["cause"]]
    assert len(asked) == 1 and asked[0].startswith("T3, a wall that was read and is not held (no drawn line along a face)")
    assert {r["outline_basis"] for r in got["rooms"].values()} == {"assumed"}


def test_a_refused_strip_that_lies_in_a_held_wall_is_not_what_stands_at_an_open_end(tmp_path):
    """W1.395: one wall found twice, 40 mm apart; the second is refused. The open end is asked about by its gap, not by its double."""
    got = read(tmp_path, SIDES | WHOLE | {"H5": level(2, 2.1, 0, 3), "H6": level(2.04, 2.14, 0, 3)}, inside=("H5", "H6"), gaps="already closed", space="room")
    assert [n["id"] for n in got["not_held"]] == ["H6"] and got["open_at_a_refused_wall"] == {}
    assert any("What stands there?" in q["cause"] for q in got["questions"])
