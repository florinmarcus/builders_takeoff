"""Two doors side by side that became one place (W1.495). Every case is drawn here in metres, with made-up sizes; no firm's sheet.
Design: architecture/design/bim-reader-job.md, "Two doors side by side"."""
from __future__ import annotations

import json
import math

import pytest

from bim.bimmodel import Basis, Source
from bim.joblist import by_eye as eye
from bim.joblist import lines as li
from bim.joblist import questions as qs
from bim.reader.job.two_doors import rooms_along, why_two
from tests import joblist_house as d
from tests.test_door_openings import places
from tests.test_inside_doors import arc, level
from tests.test_joblist_answers import place_of, read, run

LEAF, START, HALL = 0.8, 2.0, "Hall"
GAPS = (0.05, 0.10, 0.15)
SURE_ROOMS, WIDE = "two rooms stand along one side of it", "more than one single door"


def drawn(*, start, end, leaves=(), curves=()):
    """A level wall with one opening, from first jamb to last. `leaves`: a hinge and the side it opens to, +1 up; `curves`: hinge, from and to in degrees."""
    out = level(0, 0.1, (0, start), (end, 6))
    for x, way in leaves:
        y = 0.1 if way > 0 else 0.0
        out.append(((x, y), (x, y + way * LEAF)))
    for x, a0, a1 in curves:
        out += [*arc((x, 0.1), LEAF, a0, a1), ((x, 0.1), (x, 0.1 + LEAF))]
    return out


def rooms(*above, below=((0, 6, HALL),)):
    """What `proto/w1232/doors.py` looks up: the room on each side at a place along the wall. `above`: from, to and the room's name; between two is a wall."""
    def at(x):
        return [next((name for a, b, name in side if a <= x <= b), None) for side in (above, below)]
    return at


def two(gap, before=0.0, faces=(1, 1)):
    """Two doors, `gap` apart, each to a room of its own; `before`: a cupboard's plain wall in the same opening. The place found, and the rooms."""
    first = START + before
    second = first + LEAF + gap
    end = second + LEAF
    place, = places(drawn(start=START, end=end, leaves=((first, faces[0]), (second, faces[1]))))
    cupboard = ((0, first - 0.05, "Cupboard"),) if before else ()
    return place, rooms(*cupboard, (first if before else 0, first + LEAF, "Bedroom"), (second, 6, "En-suite"))


def reason(place, at, what="single door"):
    return why_two(what, place.start, place.end, at)


# ---- what is no sure door ----------------------------------------------------------------------------------

@pytest.mark.parametrize("before", [0.0, 0.8])
@pytest.mark.parametrize("faces", [(1, 1), (1, -1)], ids=["one face", "opposite faces"])
@pytest.mark.parametrize("gap", GAPS)
@pytest.mark.parametrize("what", ["single door", "pair of doors", "sliding door", "cannot tell"])
def test_two_doors_to_two_rooms_that_became_one_place_are_in_doubt_whatever_the_ai_calls_them(gap, faces, before, what):
    place, at = two(gap, before, faces)
    assert place.leaves == 0 and place.end - place.start == pytest.approx(2 * LEAF + gap + before, abs=0.02)
    assert SURE_ROOMS in reason(place, at, what) and (WIDE in reason(place, at, what)) is (what == "single door")


@pytest.mark.parametrize("gap", GAPS[:2])
def test_two_leaves_that_shut_against_each_other_are_in_doubt_too_where_they_lead_into_two_rooms(gap):
    """Code takes them for a pair, the curves show two leaves, and nothing else speaks. Further apart they are two places already."""
    end = START + 2 * LEAF + gap
    place, = places(drawn(start=START, end=end, curves=((START, 0, 90), (end, 90, 180))))
    assert place.leaves == 2
    assert reason(place, rooms((0, START + LEAF, "Bedroom"), (START + LEAF + gap, 6, "En-suite")), "pair of doors") == SURE_ROOMS
    assert reason(place, rooms((0, 6, "Bedroom")), "pair of doors") == ""


@pytest.mark.parametrize(("what", "above", "below"), [
    ("pair of doors", ((0, 6, "Lounge"),), ((0, 6, HALL),)),
    ("sliding door", ((0, 6, "Lounge"),), ((0, 6, "Dining Room"),)),
    ("pair of doors", ((1.9, 3.8, "Cupboard"),), ((0, 6, "Bedroom"),)),
], ids=["a true pair between two rooms", "a wide sliding door between two rooms", "a cupboard's pair"])
def test_one_wide_door_is_left_alone(what, above, below):
    assert why_two(what, 2.0, 3.7, rooms(*above, below=below)) == ""


def test_a_side_with_no_room_held_is_no_second_room():
    assert why_two("pair of doors", 2.0, 3.7, rooms((0, 2.8, "Bedroom"))) == ""
    assert why_two("pair of doors", 2.0, 3.7, rooms(below=())) == ""


def test_the_corner_of_a_room_is_no_room_beside_the_door_and_a_narrow_doors_width_is():
    def at(corner):
        return why_two("single door", 2.0, 3.2, rooms((0, 2.0 + corner, "Bedroom"), (2.1 + corner, 6, "Store")))
    assert at(0.3) == "" and at(0.45) == SURE_ROOMS


def test_a_common_single_door_is_sure_and_one_wider_than_the_widest_leaf_is_not():
    one_room = rooms((0, 6, "Bedroom"))
    assert why_two("single door", 2.0, 2.9, one_room) == "" and why_two("single door", 2.0, 3.4, one_room) == ""
    assert why_two("single door", 2.0, 3.7, one_room) == f"it is 1.70 m wide, {WIDE}"


def test_the_lengths_along_a_place_add_up_and_a_room_met_twice_is_one():
    above, below = rooms_along(2.0, 3.7, rooms((0, 2.5, "A"), (2.6, 3.0, "B"), (3.1, 6, "A")))
    assert list(above) == ["A", "B"] and above["A"] == pytest.approx(1.1, abs=0.06) and sum(below.values()) == pytest.approx(1.7)


# ---- on the list ------------------------------------------------------------------------------------------

REASON = f"{SURE_ROOMS}, and it is 1.70 m wide, {WIDE}"
PLACE = d.door(1, "P", (5.05, 3.0), 1.7, mark=None, hole_w=[1.7, "scaled"], hole_h=[None, "missing"], leaf_w=None, leaf_h=None,
               doubts=["no swing is drawn and no tag stands by it", REASON], two_doors=REASON)
OTHER = d.door(2, "U", (2.05, 5.0))
OFF = (li.DOORWAY, li.PERIMETER)


def listed(said=None, place=PLACE):
    return run(read(doors=d.doors(place, OTHER)), said=said)


def counted(w):
    return {x.what: (x.quantity, x.basis) for x in w.lines if x.item == li.INSIDE_DOOR}


def test_the_place_is_one_question_that_says_all_that_is_in_doubt_there():
    w = listed()
    mine = [x for x in w.both[0].doubts if x.kind in ("door", "two_doors")]
    assert [x.kind for x in mine] == ["two_doors"] and REASON[1:] in mine[0].text and "no swing is drawn" in mine[0].text
    q, = (q for q in w.open if q.id == "two_doors")
    assert [c.words for c in q.spots[0].choices][:2] == ["One door, as marked", "Two doors side by side"]
    assert sorted(counted(w).values()) == [(1, Basis.ASSUMED), (1, Basis.CALCULATED)]


def test_two_doors_side_by_side_counts_two_by_your_answer_and_no_other_number_moves():
    was = listed()
    now = listed({place_of(was, "two_doors"): "two"})
    assert sum(n for n, _ in counted(now).values()) == 3 == sum(n for n, _ in counted(was).values()) + 1
    (name, got), = ((k, v) for k, v in counted(now).items() if "side by side" in k)
    assert got == (2, Basis.SAID) and "not read" in name and "1700" not in name
    rest = [[(x.storey, x.item, x.what, x.quantity) for x in w.lines if x.item != li.INSIDE_DOOR] for w in (was, now)]
    assert rest[0] == rest[1]
    assert {x.basis for x in now.lines if x.item in OFF and set(x.elements) & set(now.both[0].two)} == {Basis.ASSUMED}          # nobody read how wide each is
    assert "two_doors" not in {q.id for q in now.open}


def test_a_place_taller_than_its_wall_is_still_one_question():
    w = run(read(doors=d.doors({**PLACE, "hole_h": [2.6, "assumed"]}, OTHER), seen=(eye.Height(2.4, Source("S-1", 1, "a section"), of_walls=True),)))
    mine = [x for x in w.both[0].doubts if x.kind == "two_doors"]
    assert len(mine) == 1 and "taller than the height given" in mine[0].text and REASON[1:] in mine[0].text


@pytest.mark.parametrize(("key", "n", "basis"), [("one", 1, Basis.SAID), ("size", 1, Basis.ASSUMED), ("unknown", 1, Basis.ASSUMED), ("no", 0, None)])
def test_every_other_answer_counts_no_door_more(key, n, basis):
    w = listed({place_of(listed(), "two_doors"): key})
    mine = [v for k, v in counted(w).items() if "826" not in k]
    assert mine == ([(n, basis)] if n else [])


def test_the_answer_holds_for_both_readings_and_a_tag_is_not_said_of_both_doors():
    tagged = {**PLACE, "mark": "D7", "hole_w": [0.9, "assumed"], "leaf_w": [0.826, "assumed"], "leaf_h": [2.04, "assumed"]}
    w = run(read(doors=d.doors(tagged, OTHER)), read(doors=d.doors({**tagged, "at": [5.05, 3.01]}, OTHER)),
            said={place_of(listed(place=tagged), "two_doors"): "two"})
    x, = (x for x in w.lines if "side by side" in x.what)
    assert x.quantity == 2 and "D7" in x.how and "of one of the two" in x.how and w.both[0].two and w.both[1].two


def test_a_reading_saved_before_has_the_list_it_had():
    old = {k: v for k, v in PLACE.items() if k != "two_doors"} | {"doubts": PLACE["doubts"][:1]}
    assert "two_doors" not in {q.id for q in listed(place=old).questions} and "door" in {q.id for q in listed(place=old).questions}


def test_what_the_draft_says_we_did_is_what_we_did():
    said = qs.pick(qs.ASKED["two_doors"][1], "two").then
    assert "Two doors are counted" in said and "in doubt" in said


# ---- the step, whole --------------------------------------------------------------------------------------

def test_the_step_marks_the_place_from_the_drawing_and_keeps_its_count(tmp_path):
    """Two rooms parted by a wall, over a hall; two leaves with no curve in the hall's wall, one each side of the wall between the rooms."""
    pytest.importorskip("pymupdf")
    from tests import test_ask_once_more as step
    from tests.test_rooms_step import SIDES, WHOLE
    from tests.test_rooms_step import read as rooms_step
    folder = tmp_path / "run"
    first, last = 1.6, 3.35
    faces = [((a, y), (b, y)) for y in (1.5, 1.6) for a, b in ((0, first), (last, 5))] + [((x, 1.5), (x, 1.6)) for x in (first, last)]
    across, between = (((0, 1.5), (5, 1.5)), ((0, 1.6), (5, 1.6))), (((2.42, 1.6), (2.42, 4)), ((2.52, 1.6), (2.52, 4)))
    leaves = [((first, 1.6), (first, 2.4)), ((last, 1.6), (last, 2.4))]
    rooms_step(tmp_path, SIDES | WHOLE | {"H8": across, "H9": between}, [*faces, *between, *leaves], name="Hall", at=(2, 0.6),
               words=(("Bedroom", (1, 3)), ("Study", (4, 3))), broken=("H8", "H9"), inside=("H8", "H9"))
    (tmp_path / "sheets.json").write_text('{"schedules": [], "plans": []}')
    r, _, _ = step.run(tmp_path, "doors", {"K": {"K1": {"what": "single door"}}})
    assert r.returncode == 0, r.stderr
    got = json.loads((folder / "doors" / "doors.json").read_text())
    one, = got["doors"]
    assert one["two_doors"] in one["doubts"] and SURE_ROOMS in one["two_doors"] and math.isclose(one["hole_w"][0], last - first, abs_tol=0.02)
