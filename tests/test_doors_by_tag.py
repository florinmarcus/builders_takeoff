"""A tag with no door found by it is a place offered (W1.314). Every case is a small plan drawn here in metres, all values made up; no firm's sheet.
Design: architecture/design/bim-reader-job.md, "Inside doors"."""
from __future__ import annotations

import json
import math
from itertools import pairwise

import pytest

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Basis
from bim.reader.job.door_by_tag import LAID, no_door_by, places_by_tag
from bim.reader.job.door_schedule import Row, read_pages, together
from bim.reader.job.door_tags import Given, Tag
from bim.reader.job.doors import FACE_M, Host, candidates, swings
from tests import joblist_house as d
from tests.test_joblist_doubts import one as hold_one

T = 0.12                                                      # the walls' thickness
A = Host("A", ((0, 0), (6, 0)), ((0, T), (6, T)))             # a level wall
B = Host("B", ((3.0, T), (3.0, 4)), ((3.0 + T, T), (3.0 + T, 4)))              # one that stands on it
WIDE = {"D1": 0.93, "D2": 0.93}


def level(*stretches, y=0.0):
    """Both faces of the level wall along these stretches."""
    return [((a, f), (b, f)) for f in (y, y + T) for a, b in stretches]


def jambs(*xs):
    return [((x, 0), (x, T)) for x in xs]


def tag(x, y, mark="D1"):
    return Tag(mark, (x, y), own=True)


def swing(x, r=0.86):
    return list(pairwise((x + r * math.cos(t * math.pi / 24), T + r * math.sin(t * math.pi / 24)) for t in range(13)))


def offered(drawn, *tags, walls=(A,), no=(), wide=WIDE):
    """Mark, wall, how and the stretch of each place; `no`: the ids of today's places the AI says are no door."""
    def ink(p):
        return any(g.distance_to_segment(p, s) <= FACE_M for s in drawn)
    now = candidates(walls, swings(drawn), ink)
    out = places_by_tag(tags, wide, walls, drawn, ink, [c for n, c in enumerate(now) if n not in no], [c for n, c in enumerate(now) if n in no])
    return [(t.mark, c.wall, c.how, round(c.start, 2), round(c.end, 2), c.broken) for t, c in out]


SHUT = level((0, 6)) + jambs(2, 2.93)                         # drawn shut: the faces run on, a frame each side
POCKET = [((0, 0), (6, 0)), ((0, T), (2, T)), ((2.93, T), (6, T)), *jambs(2, 2.93, 3.9), ((2.4, 0.05), (3.85, 0.05))]             # one face runs on; the leaf is half in its pocket


def test_a_door_drawn_shut_is_offered_between_its_frame_marks():
    assert offered(SHUT, tag(2.5, 0.4)) == [("D1", "A", "frame", 2.0, 2.93, False)]


def test_a_door_that_slides_into_a_pocket_is_offered_at_its_opening_not_its_pocket():
    assert offered(POCKET, tag(2.4, 0.35)) == [("D1", "A", "frame", 2.0, 2.93, True)]


def test_a_pair_of_pocket_doors_with_one_tag_is_one_place():
    drawn = [*level((0, 6)), *jambs(1.0, 2.0, 3.8, 4.8), ((1.2, 0.05), (2.9, 0.05)), ((2.9, 0.05), (4.6, 0.05))]
    assert offered(drawn, tag(2.95, 0.4), wide={"D1": 1.8}) == [("D1", "A", "frame", 2.0, 3.8, False)]


def test_with_no_frame_the_printed_hole_is_laid_at_the_tag():
    assert offered(level((0, 6)), tag(2.465, 0.4)) == [("D1", "A", "tag", 2.0, 2.93, False)]
    assert "taken from its tag" in LAID


def test_a_frame_of_another_size_is_not_the_doors():
    assert offered(level((0, 6)) + jambs(2, 2.6), tag(2.3, 0.4))[0][2] == "tag"


def test_a_line_that_runs_on_past_the_wall_is_no_frame():                                   # a grid line, a dimension's
    assert offered([*level((0, 6)), ((2, -1), (2, 1)), ((2.93, -1), (2.93, 1))], tag(2.3, 0.4))[0][2] == "tag"


def test_a_tag_by_a_wall_with_a_real_door_offers_nothing_more():
    drawn = level((0, 2), (2.93, 6)) + jambs(2, 2.93) + swing(2.03)
    assert offered(drawn, tag(2.5, 0.4)) == []


def test_a_door_beside_a_found_one_is_offered_where_it_is():
    drawn = level((0, 2), (2.93, 6)) + jambs(2, 2.93, 3.6, 4.53) + swing(2.03)
    assert offered(drawn, tag(4.0, 0.4)) == [("D1", "A", "frame", 3.6, 4.53, False)]


@pytest.mark.parametrize("at", [(1.5, 1.6), (2.5, -1.4)])
def test_a_tag_in_the_middle_of_a_room_offers_nothing(at):
    assert offered(SHUT, tag(*at)) == []


def test_a_tag_as_near_to_two_walls_offers_nothing_unless_one_has_the_frame():
    plain = [*level((0, 6)), *(((x, T), (x, 4)) for x in (3.0, 3.0 + T))]
    assert offered(plain, tag(2.5, 0.62), walls=(A, B)) == []
    assert offered(plain + jambs(2, 2.93), tag(2.5, 0.62), walls=(A, B)) == [("D1", "A", "frame", 2.0, 2.93, False)]


def test_two_frames_as_near_in_one_wall_offer_nothing():
    assert offered(level((0, 6)) + jambs(1.0, 1.93, 2.73, 3.66), tag(2.33, 0.4)) == []


def test_a_walls_end_may_be_one_side_of_the_frame():
    assert offered(level((0, 6)) + jambs(0.93), tag(0.5, 0.4)) == [("D1", "A", "frame", 0.0, 0.93, False)]


def test_a_frame_in_a_wall_further_off_does_not_draw_the_tag_there():
    far = [((3.0, y), (3.0 + T, y)) for y in (0.3, 1.23)]
    assert offered([*level((0, 6)), *far], tag(2.1, 0.2), walls=(A, B))[0][1:3] == ("A", "tag")


def test_a_curve_that_is_no_door_on_a_short_return_does_not_block_the_wall_the_tag_stands_on():
    back = Host("R", ((1.88, T), (1.88, T + 1.0)), ((2.0, T), (2.0, T + 1.0)))
    shut_there = list(pairwise((2.0 + 0.86 * math.sin(t * math.pi / 24), T + 0.05 + 0.86 * math.cos(t * math.pi / 24)) for t in range(13)))
    drawn = [*level((0, 6)), *jambs(2.0, 2.93), *shut_there]
    now = candidates((back,), swings(drawn), lambda p: False)
    assert [c.how for c in now] == ["swing"]
    got = places_by_tag([tag(2.4, 0.45)], WIDE, (A, back), drawn, lambda p: any(g.distance_to_segment(p, s) <= FACE_M for s in drawn), [], now)
    assert [(c.wall, c.how) for _, c in got] == [("A", "frame")]


def test_where_the_ai_said_no_door_nothing_is_offered_again():
    assert offered(level((0, 2), (2.93, 6)) + jambs(2, 2.93) + swing(2.03), tag(2.5, 0.4), no=(0,)) == []


def test_a_wall_too_short_for_the_hole_takes_no_door():
    stub = Host("S", ((0, 0), (0.7, 0)), ((0, T), (0.7, T)))
    assert offered([((0, 0), (0.7, 0)), ((0, T), (0.7, T))], tag(0.35, 0.3), walls=(stub,)) == []


def test_two_tags_at_one_place_offer_nothing_and_one_printed_twice_is_one():
    assert offered(SHUT, tag(2.4, 0.4), tag(2.6, 0.4, "D2")) == []
    assert len(offered(SHUT, tag(2.4, 0.4), tag(2.6, -0.3))) == 1


def test_a_row_with_no_size_offers_nothing():
    assert offered(SHUT, tag(2.5, 0.4), wide={}) == []


# ---- which tags -------------------------------------------------------------------------------------------------

def row(mark, **kw):
    return Row(**({"mark": mark, "rooms": (), "hole_w": 0.93, "hole_h": 2.1, "leaves": (), "leaf_is": "not told", "fire": "not said", "unread": ""} | kw))


def test_only_a_tag_of_this_sheet_with_no_door_and_no_doubt_and_an_inside_row_is_offered():
    tags = [tag(1, 1, "D1"), tag(2, 1, "D2"), tag(3, 1, "D3"), tag(4, 1, "D4"), Tag("D5", (5, 1)), tag(6, 1, "D6")]
    rows = {m: row(m, not_inside=m == "D4") for m in ("D1", "D2", "D3", "D4", "D5", "D6")}
    given = Given({"K1": "D1"}, {"K2": "tag D3 stands as near to another door"}, ())
    assert [t.mark for t in no_door_by(tags, given, rows)] == ["D2", "D6"]


def test_two_rows_that_differ_only_in_a_word_are_still_one_row():                            # as before W1.314
    a, b = row("D1"), row("D1", not_inside=True)
    assert together([a, b])["D1"] == a and together([a, b])["D1"].unread == "" and together([a, b])["D1"].not_inside


@pytest.mark.parametrize(("cell", "is_"), [("External", True), ("Garden gate", True), ("Window", True), ("Outside store", True), ("Study", False), ("Gated lobby", False)])
def test_a_row_that_says_outside_window_or_gate_is_marked(cell, is_):
    words, xs = [("Door", (12, 11, 20, 14)), ("Schedule", (21, 11, 35, 14))], (10, 40, 70, 100)
    for y, cells in ((20, ("Ref", "Room", "Leaf Width")), (28, ("D1", cell, "826"))):
        words += [(t, (x + 2 + 13 * n, y + 2, x + 13 + 13 * n, y + 5)) for x, c in zip(xs[:3], cells, strict=True) for n, t in enumerate(c.split())]
    rules = [((10, y), (130, y)) for y in (20, 28, 36)] + [((x, 20), (x, 36)) for x in (*xs, 130)]
    assert read_pages([(words, rules)])["D1"].not_inside is is_


def test_the_list_says_in_words_that_the_place_is_taken_from_the_tag():
    held = hold_one(doors=d.doors(d.door(1, "P", (5.05, 3.0), how="tag", hole_w=[0.9, "assumed"], hole_h=[2.1, "assumed"], doubts=[LAID])))
    opening, = held.model.openings.values()
    assert {x.basis for x in (opening.offset, opening.width, opening.height)} == {Basis.ASSUMED} and LAID in held.model.questions[opening.width.question].cause
    assert opening.offset.basis is Basis.ASSUMED and LAID in held.model.questions[opening.offset.question].cause


# ---- the step, run whole ------------------------------------------------------------------------------------------

pymupdf = pytest.importorskip("pymupdf")          # the BIM group

from tests.test_ask_once_more import run  # noqa: E402
from tests.test_rooms_step import SIDES, WHOLE, read, schedule  # noqa: E402
from tests.test_rooms_step import level as strip  # noqa: E402

NAMES = [("Study", (2, 3.3))]


def plan(tmp_path, *more, words=(("D7", (2.4, 1.75)),), leaf="826", rows=True):
    """Two rooms, the wall between them drawn right through, and a tag at it."""
    faces = [((0, y), (5, y)) for y in (2, 2.1)]
    read(tmp_path, SIDES | WHOLE | {"H5": strip(2, 2.1, 0, 5)}, [*faces, *more], words=[*NAMES, *words], broken=("H5",))
    schedule(tmp_path, leaf)
    (tmp_path / "sheets.json").write_text(json.dumps({"schedules": [str(tmp_path / "schedule.pdf")] * rows, "plans": []}))
    (tmp_path / "run" / "pictures").mkdir(exist_ok=True)


FRAME = [((x, 2), (x, 2.1)) for x in (2.0, 2.83)]


def doors(folder):
    return json.loads((folder / "doors" / "doors.json").read_text())


def test_the_ai_is_asked_about_the_tags_place_and_the_door_is_held(tmp_path):
    plan(tmp_path, *FRAME)
    r, asked, folder = run(tmp_path, "doors", {"K": {"T1": {"what": "sliding door"}}})
    assert r.returncode == 0, r.stderr
    got, = asked
    assert "a leaf drawn shut" in got.lower() and "- T1: from" in got and "D7" not in got and "tag" not in got.lower()
    door, = doors(folder)["doors"]
    assert (door["how"], door["mark"], door["leaf"], door["leaf_w"][0]) == ("frame", "D7", "sliding", 0.826)
    assert doors(folder)["loose_tags"] == [] and doors(folder)["tags_with_no_door"] == [] and doors(folder)["ai_calls"] == 1


@pytest.mark.parametrize("said", ["single door", "pair of doors"])
def test_a_door_laid_at_its_tag_is_held_as_assumed_and_never_sure(tmp_path, said):
    """The schedule prints a leaf and no hole: no number of the door was measured, so none is `scaled`."""
    plan(tmp_path)
    r, _, folder = run(tmp_path, "doors", {"K": {"T1": {"what": said}}})
    assert r.returncode == 0, r.stderr
    door, = doors(folder)["doors"]
    assert (door["how"], door["leaf_w"], door["doubts"][0]) == ("tag", [0.826, "assumed"], LAID)
    assert door["hole_w"] == [0.826, "assumed"] and door["hole_h"][1] == door["leaf_h"][1] == "assumed" and door["drawn_m"] is None
    assert not any(t["measured_widths"] for t in doors(folder)["by_size"])
    assert "scaled" not in door["source"] and "sure 0" in r.stdout


def test_not_a_door_leaves_the_tag_a_question_as_before(tmp_path):
    plan(tmp_path)
    r, _, folder = run(tmp_path, "doors", {"K": {"T1": {"what": "not a door"}}})
    assert r.returncode == 0, r.stderr
    got = doors(folder)
    assert got["doors"] == got["loose_swings"] == [] and [t["mark"] for t in got["loose_tags"]] == got["tags_with_no_door"] == ["D7"]


@pytest.mark.parametrize("framed", [False, True])
def test_an_open_way_is_held_between_a_frame_and_never_where_it_was_laid_at_the_tag(tmp_path, framed):
    """Laid, it has no width anyone measured. Either way it is no door, so the tag stays a question."""
    plan(tmp_path, *FRAME * framed)
    r, _, folder = run(tmp_path, "doors", {"K": {"T1": {"what": "opening with no door"}}})
    assert r.returncode == 0, r.stderr
    got = doors(folder)
    assert [(x["kind"], x["mark"], x["hole_w"][1]) for x in got["doors"]] == [("opening", None, "scaled")] * framed and got["not_held"] == []
    assert [t["mark"] for t in got["loose_tags"]] == got["tags_with_no_door"] == ["D7"]


def test_one_mark_at_two_places_called_doors_is_held_at_neither(tmp_path):
    plan(tmp_path, words=[("D7", (1.0, 1.75)), ("D7", (4.0, 1.75))])
    r, _, folder = run(tmp_path, "doors", {"K": {"T1": {"what": "single door"}, "T2": {"what": "single door"}}})
    assert r.returncode == 0, r.stderr
    assert doors(folder)["doors"] == [] and len(doors(folder)["loose_tags"]) == 2


def test_an_older_answer_run_again_lists_the_places_and_holds_nothing_from_them(tmp_path):
    from tests.test_rooms_step import doors_said
    plan(tmp_path, *FRAME)
    got = doors_said(tmp_path, {})
    assert [(x["mark"], x["how"], x["asked"]) for x in got["by_tag"].values()] == [("D7", "frame", False)]
    assert got["doors"] == [] and got["places"] == got["said"] == {} and [t["mark"] for t in got["loose_tags"]] == ["D7"]


@pytest.mark.parametrize("more", [{"rows": False}, {"words": ()}])
def test_with_no_schedule_or_no_loose_tag_nothing_is_asked_or_added(tmp_path, more):
    plan(tmp_path, *FRAME, **more)
    r, asked, folder = run(tmp_path, "doors")
    assert r.returncode == 0 and asked == [] and "by_tag" not in doors(folder), r.stderr


def test_a_tag_by_an_outside_wall_is_offered_nowhere(tmp_path):
    plan(tmp_path, words=[("D7", (2.4, 0.3))])
    r, asked, folder = run(tmp_path, "doors")
    assert r.returncode == 0 and asked == [] and [t["mark"] for t in doors(folder)["loose_tags"]] == ["D7"], r.stderr
