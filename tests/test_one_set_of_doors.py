"""One set of outside doors from two looks (W1.447; architecture/design/bim-reader-job.md, "One set of outside doors"): a test for each row of its table, through the doors' file into the
list. The house is `joblist_house.py`'s; every size, tag and place is invented."""
from __future__ import annotations

import importlib.util
import json
import math
import random
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import joblist_house as d
import pytest

from bim.bimmodel import geometry as g
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs, nrm
from bim.joblist.compare import doors_apart
from bim.reader.job.doors import Host

G = "Ground floor"
HERE = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def step():
    """The doors' step as a module; the path it changes is put back."""
    was = list(sys.path)
    sys.path[:0] = [str(HERE / "proto/w1232")]
    spec = importlib.util.spec_from_file_location("doors_step", HERE / "proto/w1232/doors.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    sys.path[:] = was
    return m


def hosts(a):
    return {i: Host(i, *(tuple(map(tuple, w[f])) for f in ("face_a", "face_b"))) for i, w in a["walls"].items()}


def along(a, wall, at):
    s, e = hosts(a)[wall].axis
    return g.dot(g.sub(at, s), g.sub(e, s)) / g.length((s, e))


def look(i, at, wide, mark=None, what="outside door", wall="S", size=None, sure=True, why=()):
    """An opening as the windows' step saves it. `size`: what a schedule prints, width and height."""
    basis = "schedule" if sure else "assumed"
    return {"id": i, "what": what, "wall": wall, "at": list(at), "drawn_m": wide, "mark": mark, "why": list(why), "kind": "window" if what == "window" else "door",
            "opening": i, "width": [size[0], basis] if size else [wide, "scaled"], "height": [size[1], basis] if size else [None, "missing"]}


class Look:
    """The doors' step's own file, built place by place."""

    def __init__(self, a=None):
        self.a = a or d.ground()
        self.out = {"doors": [], "not_held": [], "outside": [], "loose_tags": [], "alone": [], "loose_swings": [], "tags_with_no_door": [], "said": {}, "places": {}}
        self.places, self.tags = {}, []

    def _place(self, i, wall, at, wide, leaves):
        m = along(self.a, wall, at)
        self.places[i] = SimpleNamespace(wall=wall, start=m - wide / 2, end=m + wide / 2, how="swing" if leaves else "break")
        self.out["places"][i] = {"wall": wall, "at": list(at), "how": self.places[i].how, "leaves": leaves, "broken": True}

    def outside(self, i, at, wide, mark=None, hole=None, leaves=0, wall="S"):
        self._place(i, wall, at, wide, leaves)
        self.out["outside"].append({"id": i, "wall": wall, "at": list(at), "mark": mark, "hole": hole or ([None, None] if mark else None)})
        return self.tag(mark, at) if mark else self

    def door(self, i, at, wide, wall="S", kind="door", said="single door"):
        self._place(i, wall, at, wide, 1)
        self.out["said"][i] = said
        self.out["doors"].append({"id": i, "wall": wall, "at": list(at), "kind": kind, "what": said, "mark": None, "drawn_m": wide, "hole_w": [wide, "assumed"], "hole_h": [None, "missing"], "leaf": "single" if kind == "door" else "not said", "leaf_w": None,
                                  "leaf_h": None, "fire": "not said", "doubts": ["no tag stands by it"], "source": "drawn by the test"})
        return self

    def said(self, i, at, wide, what, wall="S"):
        self._place(i, wall, at, wide, 0)
        self.out["said"][i] = what
        return self

    def tag(self, mark, at, loose=False, hole=(0.9, 2.1)):
        self.tags.append(SimpleNamespace(mark=mark, at=tuple(at)))
        if loose:
            self.out["loose_tags"].append({"mark": mark, "at": list(at), "hole": list(hole), "why": []})
        return self


def told(step, theirs, *ours, refused=()):
    """The doors' file joined, and the list made of it. `refused`: what the windows' step found and did not hold."""
    a, hs = theirs.a, hosts(theirs.a)
    out = step.one_set(theirs.out, {"openings": list(ours), "not_held": list(refused)}, hs, {i for i, w in a["walls"].items() if w["external"]}, theirs.places, theirs.tags)
    json.dumps(out)
    held = h.hold([h.Reading(G, a, out, 50, "P-1")])
    outside = [o for o in held.model.openings.values() if o.kind == "door" and held.model.walls[o.wall].external]
    return out, held, sorted(outside, key=lambda o: o.offset.number)


def asked(held, *kinds):
    return [x.text for x in held.doubts if x.kind in (kinds or ("door", "way", "schedule", "outside_door_lost", "inside_door_lost", "door_lost", "lift_door", "no_width"))]


AT, WIDE = (2.5, -0.15), 1.8          # in the south wall, behind the kitchen


# ---- to fall out ------------------------------------------------------------------------------------------------

def test_1_a_door_with_no_tag_and_no_swing_is_held_as_drawn_with_one_question(step):
    _, held, (o,) = told(step, Look(), look("O1", AT, WIDE))
    q, = asked(held)
    assert (o.width.number, o.width.basis.value, o.height.number) == (1.8, "assumed", None) and "1.80 m wide as drawn" in q and "no tag" in q and "is printed" not in q
    assert [x.quantity for x in li.lines(held, nrm.HOLES) if x.item == li.OUTSIDE_DOOR] == [1]


def test_2_a_swing_with_no_tag_is_the_same_door_and_is_not_asked_about_beside_it(step):
    _, held, was = told(step, Look().outside("K1", AT, 1.7, leaves=2))
    assert not was and len(asked(held, "outside_door_lost")) == 1                         # today: only asked
    _, held, got = told(step, Look().outside("K1", AT, 1.7, leaves=2), look("O1", AT, WIDE))
    assert len(got) == 1 and len(asked(held)) == 1 and not asked(held, "outside_door_lost")


@pytest.mark.parametrize(("at", "questions"), [((2.5, -0.1), 1), ((3.6, -0.15), 1), ((2.5, 0.4), 2), ((2.5, 1.2), 2), ((4.0, -0.15), 2)])
def test_2_a_swing_that_shut_in_no_wall_is_answered_only_on_the_line_of_a_door_added(step, at, questions):
    """The door runs from 1.6 to 3.4 m: 0.3 m from that line it is its own swing, further into the room it is another door's."""
    theirs = Look()
    theirs.out["loose_swings"] = [{"id": "K1", "at": list(at)}]
    _, held, _ = told(step, theirs, look("O1", AT, WIDE))
    assert len(asked(held)) == questions


@pytest.mark.parametrize(("sure", "why", "questions"), [(True, (), 0), (False, (), 1), (True, ("tag B7 stands far out", "it may be existing"), 1)])
def test_3_a_size_only_the_windows_step_read_is_its_own(step, sure, why, questions):
    _, held, (o,) = told(step, Look(), look("O1", AT, WIDE, "B7", size=(1.81, 2.1), sure=sure, why=why))
    assert (o.mark, o.width.number, o.height.number, o.width.basis.value) == ("B7", 1.81, 2.1, "assumed" if questions else "schedule") and len(asked(held)) == questions


def test_2_a_door_at_no_wall_answers_no_swing(step):
    theirs = Look()
    theirs.out["loose_swings"] = [{"id": "K1", "at": [2.5, 1.5]}]
    out, _, _ = told(step, theirs, look("O1", (2.5, 1.5), WIDE, wall="Q"))
    assert out["loose_swings"] == theirs.out["loose_swings"]


@pytest.mark.parametrize(("leaves", "said"), [((1, 1), True), ((2, 0), False)])
def test_11_two_swings_with_no_tag_in_one_opening_are_told(step, leaves, said):
    """Two doors side by side that the look sees as one; a pair is one place with two leaves, and a break is no swing."""
    theirs = Look().outside("K1", (1.6, -0.15), 0.9, leaves=leaves[0]).outside("K2", (3.4, -0.15), 0.9, leaves=leaves[1])
    _, held, got = told(step, theirs, look("O1", AT, 3.6))
    q, = asked(held)
    assert len(got) == 1 and ("sees 2 doors" in q) == said


def test_11_two_doors_the_doors_step_could_not_hold_in_one_opening_are_told(step):
    theirs = Look().door("K1", (1.6, -0.15), 0.9).door("K2", (3.4, -0.15), 0.9)
    theirs.out["not_held"] = [{**x, "rule": "x", "message": "it does not fit"} for x in theirs.out["doors"]]
    theirs.out["doors"] = []
    _, held, got = told(step, theirs, look("O1", AT, 3.6))
    q, = asked(held)
    assert len(got) == 1 and "sees 2 doors" in q


def test_4_a_loose_tag_of_the_door_is_used_up_when_the_plan_prints_it_once(step):
    near = (3.3, -0.9)
    _, held, got = told(step, Look().tag("D-7", near, loose=True), look("O1", AT, WIDE, "D7", size=(1.81, 2.1)))
    assert [o.mark for o in got] == ["D7"] and not asked(held)
    far = Look().tag("D7", (6.9, -0.9), loose=True).tag("D7", near)                       # printed twice: the other one is a door of its own
    _, held, got = told(step, far, look("O1", AT, WIDE, "D7", size=(1.81, 2.1)))
    assert [o.mark for o in got] == ["D7", "D7"] and len(asked(held)) == 1


def test_4_a_loose_tag_by_a_door_with_no_tag_is_asked_of_it_and_never_dropped(step):
    _, held, _ = told(step, Look().tag("D7", (4.2, -0.9), loose=True), look("O1", AT, WIDE))
    assert any("the tag D7 stands close by" in q for q in asked(held)) and any("D7" in (o.mark or "") for o in held.model.openings.values())


@pytest.mark.parametrize("hole", [(None, None), (None, 2.1), (1.01, 2.1)])
@pytest.mark.parametrize(("own", "mark"), [(None, "D7"), ("B7", "B7")])
@pytest.mark.parametrize("x", [2.6, 4.7, 5.2])
def test_4_a_loose_tag_at_one_end_of_a_wide_door_is_no_second_door(step, hole, own, mark, x):
    """The list holds such a tag as a door at its own place, with or without a width: 1.2 m from the middle of a front 5 m wide it is the same door."""
    _, held, got = told(step, Look().tag("D7", (x, -0.9), loose=True, hole=hole), look("O1", (4.0, -0.15), 4.95, own))
    q, = asked(held)
    assert [o.mark for o in got] == [mark] and got[0].width.number == 4.95 and "the tag D7" in q


@pytest.mark.parametrize(("x", "doors", "lost"), [(3.7, 1, 0), (3.88, 1, 1), (4.2, 2, 0)])
def test_4_a_loose_tag_beside_the_opening_is_that_door_only_where_its_own_width_lies_over_it(step, x, doors, lost):
    _, held, got = told(step, Look().tag("D7", (x, -0.9), loose=True, hole=(1.0, 2.1)), look("O1", AT, WIDE))          # it ends at 3.4; D7 starts at 3.2, 3.38, 3.7
    assert (len(got), len(asked(held, "outside_door_lost"))) == (doors, lost)              # 2 cm over: two doors, and the BIM model takes one; the other is told


def test_10_two_openings_the_look_gives_one_tag_both_keep_it(step):
    """A tag may name a type: the look has weighed it, and we do not weigh it again."""
    _, _, got = told(step, Look().tag("D7", (2.5, -0.9)), look("O1", (1.6, -0.15), 1.6, "D7"), look("O2", (3.4, -0.15), 1.6, "D7"))
    assert [o.mark for o in got] == ["D7", "D7"]


def test_4_two_loose_tags_in_one_opening_are_both_named_and_neither_is_its_tag(step):
    _, held, got = told(step, Look().tag("D7", (2.6, -0.9), loose=True).tag("D8", (5.2, -0.9), loose=True), look("O1", (4.0, -0.15), 4.95))
    q, = asked(held)
    assert [o.mark for o in got] == [None] and q.count("the tag D7") == q.count("the tag D8") == 1


def test_4_two_prints_beside_two_doors_are_each_used_by_their_own(step):
    theirs = Look().tag("D7", (1.5, -0.9), loose=True).tag("D7", (6.0, -0.9), loose=True)
    _, held, got = told(step, theirs, look("O1", (1.5, -0.15), 1.0, "D7", size=(1.0, 2.1)), look("O2", (6.0, -0.15), 1.0, "D7", size=(1.0, 2.1)))
    assert [o.mark for o in got] == ["D7", "D7"] and not asked(held)


def test_4_two_prints_of_one_tag_near_a_door_are_not_both_its_own(step):
    near = Look().tag("D7", (4.3, -0.9), loose=True).tag("D7", (2.5, -0.9), loose=True)       # the other stands clear of the opening: a door of its own
    _, held, got = told(step, near, look("O1", AT, WIDE, "D7", size=(1.81, 2.1)))
    assert [o.mark for o in got] == ["D7", "D7"] and len(asked(held)) == 1
    within = Look().tag("D7", (2.0, -0.9), loose=True).tag("D7", (3.0, -0.9), loose=True)
    within.out["tags_with_no_door"] = ["D7", "D7"]                                        # the same two prints, told once by the question
    out, held, got = told(step, within, look("O1", AT, WIDE, "D7", size=(1.81, 2.1)))
    q, = asked(held)
    assert [o.mark for o in got] == ["D7"] and "the tag D7 stands by it" in q and not out["tags_with_no_door"]


def test_4_two_doors_of_one_type_take_a_print_each(step):
    theirs = Look().tag("D7", (2.4, -0.9), loose=True, hole=(None, None)).tag("D7", (5.0, -0.9), loose=True, hole=(None, None))         # the first is the nearest to both
    _, held, got = told(step, theirs, *(look(i, (x, -0.15), 1.6, "D7", size=(1.6, 2.1)) for i, x in (("O1", 1.6), ("O2", 3.4))))
    assert len(got) == 2 and not asked(held)


def test_4_a_second_sheets_two_prints_are_answered_one_door_each(step):
    theirs = Look()
    theirs.out["tags_with_no_door"] = ["D7", "D7"]
    out, _, _ = told(step, theirs, look("O1", AT, WIDE, "D7", size=(1.81, 2.1)))
    assert out["tags_with_no_door"] == ["D7"]


def test_4_a_second_sheets_tag_we_hold_is_not_told_as_missing(step):
    theirs = Look()
    theirs.out["tags_with_no_door"] = ["D7", "D8"]
    _, held, _ = told(step, theirs, look("O1", AT, WIDE, "D7", size=(1.81, 2.1)))
    assert ["D8" in q for q in asked(held)] == [True]


def test_5_a_door_in_a_wall_not_held_is_told_as_lost(step):
    a = d.ground()
    _, held, got = told(step, Look(a), look("O1", (2.5, -3.0), WIDE, wall="Q"))
    q, = asked(held)
    assert not got and "Outside door" in q and "could not be held" in q


def test_5_a_door_at_no_wall_is_never_put_in_the_wall_that_has_its_number(step):
    """Another reading numbers its walls anew: S is a wall of that name, and not the one the door was found in."""
    out, held, got = told(step, Look(), look("O1", (2.5, 1.5), WIDE, wall="S"))
    assert not got and len(asked(held, "outside_door_lost")) == 1 and out["doors"][0]["wall"] is None


def test_5_a_door_the_windows_step_could_not_hold_is_not_left_out(step):
    row = {k: v for k, v in look("O1", AT, WIDE, "B7").items() if k not in ("opening", "width", "height", "kind")}
    _, held, got = told(step, Look(), refused=[{**row, "message": "it overlaps another", "why": ["found but not held: it overlaps another"]}])
    assert len(got) == 1 and got[0].width.number == 1.8 and "it overlaps another" in asked(held)[0]


def test_6_a_tag_with_no_width_takes_the_width_drawn(step):
    _, held, (o,) = told(step, Look().outside("K1", AT, 1.7, "D7"), look("O1", AT, WIDE))
    assert (o.mark, o.width.number, o.width.basis.value) == ("D7", 1.8, "assumed") and len(asked(held)) == 1


# ---- to be counted twice ----------------------------------------------------------------------------------------

@pytest.mark.parametrize(("off", "wide", "doors"), [(0.0, 1.8, 1), (0.6, 1.8, 1), (1.7, 1.8, 1), (2.4, 1.8, 2), (3.6, 1.8, 2)])
def test_7_overlapping_is_one_door_and_the_tag_and_size_win(step, off, wide, doors):
    _, held, got = told(step, Look().outside("K1", AT, wide, "D7", [1.75, 2.1]), look("O1", (AT[0] + off, AT[1]), WIDE))
    assert len(got) == doors and (got[0].mark, got[0].width.number) == ("D7", 1.75)
    assert len(asked(held)) == (0 if doors == 1 else 1)                                    # apart: only the untagged one's own question


def test_7_a_wall_lying_on_the_other_is_the_same_place(step):
    a = d.ground()
    theirs = Look(a).outside("K1", AT, 1.8, "D7", [1.75, 2.1])
    hs = hosts(a) | {"S2": Host("S2", ((1.0, -0.28), (4.0, -0.28)), ((1.0, -0.02), (4.0, -0.02)))}
    out = step.one_set(theirs.out, {"openings": [look("O1", AT, WIDE, wall="S2")], "not_held": []}, hs, {"S", "S2"}, theirs.places, theirs.tags)
    assert not out["doors"] and [x["mark"] for x in out["outside"]] == ["D7"]


def test_5_a_door_the_windows_step_refused_is_the_doors_steps_where_that_holds_one(step):
    row = {k: v for k, v in look("O2", (2.9, -0.15), 1.2).items() if k not in ("opening", "width", "height", "kind")}
    _, held, got = told(step, Look().outside("K1", (3.0, -0.15), 0.9, "D7", [0.95, 2.1]), look("O1", (1.8, -0.15), 1.3, what="window"), refused=[{**row, "message": "it overlaps another"}])
    assert [o.mark for o in got] == ["D7"] and not asked(held)


def test_8_two_doors_that_meet_at_a_corner_are_both_held_and_asked(step):
    _, held, got = told(step, Look().outside("K1", (-0.15, 0.6), 0.9, "D7", [0.9, 2.1], wall="W"), look("O1", (0.6, -0.15), 0.9))
    assert len(got) == 2 and sum("close beside it" in q for q in asked(held)) == 2


@pytest.mark.parametrize(("first", "second"), [(1, 0), (0, 1)])
def test_a_door_only_one_reading_has_a_wall_for_is_asked_about(step, first, second):
    """The two readings disagree: the wall stands at the door in one, and not in the other."""
    def reading(has):
        return told(step, Look(), look("O1", AT if has else (2.5, 1.5), WIDE))[1]
    one, two = reading(first), reading(second)
    doors_apart(one, two)
    assert any("second reading" in q for q in asked(one))


@pytest.mark.parametrize(("joined", "name"), [(True, "Open ways our look at the outside walls found: 1"), (False, "Outside doors and open ways our look at the outside walls found: 2")])
def test_the_page_of_what_is_not_measured_names_only_what_is_on_no_line(step, joined, name):
    ours = [look("O1", AT, WIDE), look("O2", (6.5, -0.15), 1.0, what="open way")]
    theirs, seen = Look(), {"openings": ours, "not_held": [], "loose_tags": [], "storey_questions": [], "roof_lights": []}
    out = told(step, theirs, *ours)[0] if joined else theirs.out
    held = h.hold([h.Reading(G, theirs.a, out, 50, "P-1", openings=seen)])
    page = [x for x in needs.left_out(held) if "our look at the outside walls" in x.name]
    assert [x.name for x in page] == [name] and ("so one may still be in the outside walls" in page[0].why) == joined


def test_7_of_two_walls_there_the_one_the_door_was_found_in_is_taken(step):
    a = d.ground()
    hs = hosts(a) | {"S2": Host("S2", ((1.0, -0.6), (4.0, -0.6)), ((1.0, 0.3), (4.0, 0.3)))}
    for wall in ("S", "S2"):
        out = step.one_set(Look(a).out, {"openings": [look("O1", AT, WIDE, wall=wall)], "not_held": []}, hs, {"S", "S2"}, {}, [])
        assert [x["wall"] for x in out["doors"]] == [wall]


def test_8_near_and_not_overlapping_both_are_held_and_both_asked(step):
    _, held, got = told(step, Look().outside("K1", (1.0, -0.15), 0.9, "D7", [0.95, 2.1]), look("O1", (2.5, -0.15), 1.6))
    assert [o.mark for o in got] == ["D7", None] and sum("close beside it" in q for q in asked(held)) == 2
    both = [look("O1", (2.5, -0.15), 1.6), look("O2", (1.0, -0.15), 0.9)]                  # both looks have the second one: nothing to ask of it
    _, held, got = told(step, Look().outside("K1", (1.0, -0.15), 0.9, "D7", [0.95, 2.1]), *both)
    assert len(got) == 2 and not any("close beside it" in q for q in asked(held))


def test_9_a_door_held_with_no_wall_close_by_is_asked_about(step):
    theirs = Look()
    theirs.out["alone"] = [{"id": "S1", "at": [2.5, 0.3], "shut": [[2.1, 0.3], [2.9, 0.3]], "width_m": 0.8, "leaf": "single", "what": "inside door", "mark": None, "held": "D1"}]
    _, held, got = told(step, theirs, look("O1", AT, WIDE))
    assert len(got) == 1 and len(held.model.lone_doors) == 1 and "with no wall" in asked(held)[0]


@pytest.mark.parametrize(("prints", "marks"), [(1, ["D7", None]), (2, ["D7", "D7"])])
def test_10_one_print_of_a_tag_names_one_door(step, prints, marks):
    theirs = Look().outside("K1", (1.0, -0.15), 0.9, "D7", [0.95, 2.1])
    for _ in range(prints - 1):
        theirs.tag("D7", (3.5, -0.9))
    _, held, got = told(step, theirs, look("O1", (3.5, -0.15), 1.6, "D-7" if prints == 1 else "D7", size=(0.95, 2.1)))
    assert [o.mark for o in got] == marks and got[1].width.number == (1.6 if prints == 1 else 0.95) and len(asked(held)) == 2 - prints


def test_11_two_against_one_the_doors_steps_stand_and_are_asked(step):
    _, held, got = told(step, Look().outside("K1", AT, 3.6, "D7", [3.6, 2.1]), look("O1", (1.6, -0.15), 1.6), look("O2", (3.4, -0.15), 1.6))
    assert [o.mark for o in got] == ["D7"] and ["more than one" in q for q in asked(held)] == [True]
    two = Look().outside("K1", (1.6, -0.15), 1.6, "D7", [1.6, 2.1]).outside("K2", (3.4, -0.15), 1.6, "D8", [1.6, 2.1])
    _, held, got = told(step, two, look("O1", AT, 3.6))
    assert [o.mark for o in got] == ["D7", "D8"] and sum("one opening where two" in q for q in asked(held)) == 2


def test_11_a_tag_with_no_width_is_dropped_by_neither_count(step):
    """As the row says, also where the doors' step holds a tag and no width: two tags under one opening, and one tag under two."""
    two = Look().outside("K1", (1.6, -0.15), 1.6, "D7").outside("K2", (3.4, -0.15), 1.6, "D8")
    _, held, got = told(step, two, look("O1", AT, 3.6))
    assert {o.mark for o in held.model.openings.values()} == {"D7", "D8"} and sum("one opening where two" in q for q in asked(held, "door")) == 2
    _, held, got = told(step, Look().outside("K1", AT, 3.6, "D7"), look("O1", (1.6, -0.15), 1.6), look("O2", (3.4, -0.15), 1.6))
    assert [o.mark for o in got] == ["D7"] and sum("more than one opening" in q for q in asked(held)) == 1


def test_10_the_doors_steps_tag_stands_and_the_looks_other_tag_is_told(step):
    _, held, got = told(step, Look().outside("K1", AT, 1.8, "D7", [1.75, 2.1]), look("O1", AT, WIDE, "B7", size=(1.81, 2.1)))
    q, = asked(held)
    assert [o.mark for o in got] == ["D7"] and "reads the tag B7 here" in q
    _, held, got = told(step, Look().outside("K1", AT, 1.8, "D7", [1.75, 2.1]), look("O1", AT, WIDE, "D-7", size=(1.81, 2.1)))
    assert [o.mark for o in got] == ["D7"] and not asked(held)
    _, held, got = told(step, Look().outside("K1", AT, 1.7, "D7"), look("O1", AT, WIDE, "B7", size=(1.81, 2.1)))
    q, = asked(held)
    assert [o.mark for o in got] == ["D7"] and "reads the tag B7 here" in q


@pytest.mark.parametrize(("ours", "mark", "word"), [(None, "D7", "wider"), ("D7", "D7", "wider"), ("B7", "B7", "the tag D7")])
def test_14_a_refused_doors_tag_is_kept_or_told(step, ours, mark, word):
    theirs = Look().door("K1", AT, 0.9)
    theirs.out["not_held"] = [{**theirs.out["doors"].pop(), "mark": "D7", "rule": "x", "message": "it is wider than its wall"}]
    _, held, (o,) = told(step, theirs, look("O1", AT, WIDE, ours))
    q, = asked(held)
    assert o.mark == mark and word in q


def test_8_an_inside_door_close_to_an_outside_one_is_left_as_it_is(step):
    theirs = Look().door("K1", (5.05, 0.6), 0.8, wall="P")                                # in the inside wall that meets the south wall
    out, _, _ = told(step, theirs, look("O1", (4.3, -0.15), 1.2))
    assert out["doors"][0] == theirs.out["doors"][0] and "close beside it" not in out["doors"][1]["doubts"][0]


def test_5_a_door_refused_because_a_window_stands_there_never_takes_its_place(step):
    row = {k: v for k, v in look("O2", (2.9, -0.15), 1.2).items() if k not in ("opening", "width", "height", "kind")}
    _, held, got = told(step, Look(), look("O1", (2.0, -0.15), 1.0, what="window"), refused=[{**row, "message": "it overlaps another"}])
    assert not got and len(asked(held, "outside_door_lost")) == 1
    _, _, got = told(step, Look(), look("O1", (1.8, -0.15), 1.0, what="window"), refused=[{**row, "message": "it overlaps another"}])
    assert len(got) == 1                                                                   # they share a jamb


@pytest.mark.parametrize("hole", [[1.75, 2.1], [None, None]])
def test_10_the_looks_other_tag_is_named_and_its_print_holds_no_second_door(step, hole):
    theirs = Look().outside("K1", AT, 1.8, "D7", hole).tag("B7", (3.7, -0.9), loose=True, hole=(None, None))        # clear of the opening, 1.2 m from its middle
    _, held, got = told(step, theirs, look("O1", AT, WIDE, "B7"))
    q, = asked(held)
    assert [o.mark for o in got] == ["D7"] and "reads the tag B7 here" in q


def test_10_an_opening_with_the_tag_of_its_own_keeps_it_before_one_that_takes_it_over(step):
    theirs = Look().door("K1", (1.6, -0.15), 1.5).tag("D7", (2.5, -0.9))
    theirs.out["not_held"] = [{**theirs.out["doors"].pop(), "mark": "D7", "rule": "x", "message": "it is wider than its wall"}]
    _, _, got = told(step, theirs, look("O1", (1.6, -0.15), 1.6), look("O2", (3.4, -0.15), 1.6, "D7"))
    assert [o.mark for o in got] == [None, "D7"]


@pytest.mark.parametrize(("prints", "marks"), [(1, ["D7", None]), (2, ["D7", "D7"])])
def test_10_a_refused_doors_one_tag_names_one_of_two_openings(step, prints, marks):
    theirs = Look().door("K1", AT, 3.4)
    for n in range(prints):
        theirs.tag("D7", (2 + n, -0.9))
    theirs.out["not_held"] = [{**theirs.out["doors"].pop(), "mark": "D7", "rule": "x", "message": "it is wider than its wall"}]
    _, held, got = told(step, theirs, look("O1", (1.6, -0.15), 1.6), look("O2", (3.4, -0.15), 1.6))
    assert [o.mark for o in got] == marks and len(asked(held)) == 2


def test_6_a_tag_with_no_width_keeps_the_height_and_the_doubt_its_schedule_has(step):
    theirs = Look().outside("K1", AT, 1.7, "D7", [None, 2.1])
    theirs.out["outside"][0]["by_schedule"] = ["the row says to follow"]
    _, held, (o,) = told(step, theirs, look("O1", AT, WIDE))
    q, = asked(held)
    assert (o.width.number, o.height.number, o.height.basis.value) == (1.8, 2.1, "assumed") and "to follow" in q


def test_the_words_say_what_we_read_and_the_source_where_the_size_is_from(step):
    out, _, _ = told(step, Look(), look("O1", (1.5, -0.15), 1.0), look("O2", (4.0, -0.15), 1.0, "B7", size=(1.05, 2.1), sure=False), look("O3", (6.5, -0.15), 1.0, "B8", size=(1.05, 2.1)))
    drawn, unsure, sure = out["doors"]
    assert "we read no tag for it" in drawn["doubts"][0] and "width as drawn" in drawn["source"]
    assert "printed" in unsure["doubts"][0] and all("size from the schedule" in x["source"] for x in (unsure, sure)) and not sure["doubts"]


def test_what_is_added_to_a_door_of_the_doors_step_is_one_question(step):
    theirs = Look().door("K1", (1.0, -0.15), 0.9)
    _, held, _ = told(step, theirs, look("O1", (1.0, -0.15), 0.4, "B7"), look("O2", (1.4, -0.15), 0.35, "B8"))
    added = [q for q in asked(held) if "more than one" in q or "reads the tag" in q]
    assert len(added) == 1 and "B7" in added[0] and "B8" in added[0]


# ---- to be the wrong kind ---------------------------------------------------------------------------------------

def test_12_a_front_with_no_tag_is_asked_in_words_that_say_so(step):
    _, held, got = told(step, Look(), look("O1", AT, 4.4))
    assert len(got) == 1 and "a glazed front" in asked(held)[0]


def test_13_an_inside_door_the_doors_step_holds_stands_once(step):
    out, held, got = told(step, Look().door("K1", AT, 0.9), look("O1", AT, WIDE))
    assert [x["id"] for x in out["doors"]] == ["K1"] and len(got) == 1 and got[0].width.number == 0.9 and len(asked(held)) == 1


@pytest.mark.parametrize("what", ["not a door", "lift door", "outside door or window"])
def test_14_what_the_other_look_said_goes_into_the_one_question(step, what):
    _, held, got = told(step, Look().said("K1", AT, 1.7, what), look("O1", AT, WIDE))
    q, = asked(held)
    assert len(got) == 1 and f'"{what}"' in q


def test_14_a_door_refused_there_is_not_told_as_lost_beside_the_one_held(step):
    theirs = Look().door("K1", AT, 0.9)
    theirs.out["not_held"] = [{**theirs.out["doors"].pop(), "rule": "x", "message": "it is wider than its wall"}]
    _, held, got = told(step, theirs, look("O1", AT, WIDE))
    q, = asked(held)
    assert len(got) == 1 and "wider than its wall" in q


def test_15_an_open_way_held_there_stands_and_is_asked(step):
    _, held, got = told(step, Look().door("K1", AT, 0.9, kind="opening", said="opening with no door"), look("O1", AT, WIDE))
    assert not got and [o.kind for o in held.model.openings.values()] == ["opening"] and any("sees a door here" in q for q in asked(held, "way"))


def test_16_no_window_and_no_front_is_taken_in(step):
    kinds = [look(f"O{n}", AT, WIDE, what=w) for n, w in enumerate(("window", "curtain wall", "open way", "cannot tell", "wall and opening"))]
    theirs = Look().outside("K1", (6.5, -0.15), 0.9, "D7", [0.95, 2.1]).door("K2", (5.05, 3.0), 0.8, wall="P")
    before = json.dumps(theirs.out)
    out, _, _ = told(step, theirs, *kinds)
    assert out.pop("from_the_look") == 0 and out == json.loads(before)


# ---- the whole of it --------------------------------------------------------------------------------------------

def test_the_second_reading_takes_each_door_by_its_place(step):
    a = d.ground()
    a["walls"] = {{"S": "N", "N": "S"}.get(i, i): {**w, "id": {"S": "N", "N": "S"}.get(i, i)} for i, w in a["walls"].items()}
    for room in a["rooms"].values():
        for e in (e for lp in room["loops"] for e in lp):
            e["id"] = {"S": "N", "N": "S"}.get(e["id"], e["id"])
    out, _, got = told(step, Look(a), look("O1", AT, WIDE, wall="S"))
    assert [x["wall"] for x in out["doors"]] == ["N"] and len(got) == 1


def test_every_door_of_both_looks_is_held_or_told_and_none_twice(step):
    """Three doors along the south wall, laid at random and found by either look or both, with a tag, a width, neither, or refused; and an inside door by them. Each place has one door,
    every tag is on the list or in a question, and the inside door is as it was."""
    for seed in range(150):
        rnd, theirs, ours, tags = random.Random(seed), Look(), [], []
        for n in range(3):
            at, wide = (1.2 + 2.4 * n + rnd.uniform(-0.15, 0.15), -0.15), rnd.uniform(0.8, 1.7)
            who, how = rnd.choice(("theirs", "ours", "both")), rnd.choice(("tag and width", "tag", "neither", "refused"))
            how = "tag and width" if who == "theirs" else how                               # alone, only a tagged one was ever held
            if who != "ours":
                tags += [f"D{n}"] if how != "neither" else []
                if how == "refused":
                    theirs.door(f"K{n}", at, wide).tag(f"D{n}", at)
                    theirs.out["not_held"].append({**theirs.out["doors"].pop(), "mark": f"D{n}", "rule": "x", "message": "it does not fit"})
                else:
                    theirs.outside(f"K{n}", at, wide, f"D{n}" if how != "neither" else None, [round(wide, 2) if how == "tag and width" else None, 2.1], leaves=rnd.choice((0, 1)))
            if who != "theirs":
                own = rnd.choice((None, f"D{n}", f"B{n}"))
                tags += [own] if own else []
                ours.append(look(f"O{n}", (at[0] + rnd.uniform(-0.1, 0.1), at[1]), wide, own))
        theirs.door("K9", (5.05, 0.6), 0.8, wall="P")
        out, held, got = told(step, theirs, *ours)
        said = " ".join([*(o.mark or "" for o in got), *asked(held)])
        assert len(got) == 3 and not [t for t in tags if t not in said], (seed, tags, said)
        assert next(x for x in out["doors"] if x["id"] == "K9") == theirs.out["doors"][-1], seed


def test_the_whole_step_on_a_drawn_plan(tmp_path):
    """A drawn south wall with two breaks: one with a swing and no tag, one with neither. No AI: nothing stands in an inside wall. With the look's file both doors are handed on, without it none;
    one the look says stands at an inside wall is lost, not put there."""
    pymupdf = pytest.importorskip("pymupdf")
    a, pt, k = d.ground(), 72 / 25.4, 0.05                                                  # 1:50
    page = (pdf := pymupdf.open()).new_page(width=900, height=700)

    def paper(p):
        return ((60 + p[0] / k) * pt, (150 - p[1] / k) * pt)
    shift = (60 * k, -150 * k)

    def moved(p):
        return [p[0] + shift[0], p[1] + shift[1]]
    drawn = [((x, y), (x2, y)) for y in (0, -0.3) for x, x2 in ((0, 1.6), (3.4, 5.5), (6.4, 8))] + [((x, 0), (x, -0.3)) for x in (1.6, 3.4, 5.5, 6.4)]
    arc = [(5.5 + 0.9 * math.cos(math.radians(7.5 * n)), 0.9 * math.sin(math.radians(7.5 * n))) for n in range(13)]
    for p, q in [*drawn, *zip(arc, arc[1:])]:
        page.draw_line(paper(p), paper(q), width=0.3)
    pdf.save(tmp_path / "plan.pdf")
    for w in a["walls"].values():
        w |= {f: [moved(p) for p in w[f]] for f in ("face_a", "face_b")}
    for e in (e for r in a["rooms"].values() for lp in r["loops"] for e in lp):
        e |= {f: moved(e[f]) for f in ("from", "to")}
    a["walls"] = {"W1": {**a["walls"]["S"], "status": None, "how_found": "found"},
                  "W2": {**a["walls"]["P"], "status": None, "how_found": "found"}}

    def put(name, what):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text(json.dumps(what))
        return str(tmp_path / name)
    config = put("config.json", {"plan": str(tmp_path / "plan.pdf"), "plan_number": "made up", "storey": G, "plan_box_mm": [0, 0, 317, 246]})
    put("run/found.json", {"scale": 50})
    put("run/answers.json", a)
    put("out/words.json", {"K": {}})
    seen = put("openings.json", {"openings": [look(f"O{n}", moved(at), wide, wall="W1") for n, (at, wide) in enumerate((((2.5, -0.15), 1.8), ((5.95, -0.15), 0.9), ((5.05, 3.0), 0.8)), 1)], "not_held": []})
    run = [sys.executable, str(HERE / "proto/w1232/doors.py"), config, str(tmp_path / "run"), put("sheets.json", {"schedules": [], "plans": []}), str(tmp_path / "out"), "--saved"]
    got = []
    for more in ([], ["--openings", seen]):
        done = subprocess.run([*run, *more], capture_output=True, text=True, check=False)
        assert done.returncode == 0, done.stderr
        got.append(json.loads((tmp_path / "out/doors.json").read_text()))
    was, now = got
    assert not was["doors"] and len(was["outside"]) == 2 and any(p["leaves"] == 1 for p in was["places"].values())
    assert [(x["wall"], x["hole_w"]) for x in now["doors"]] == [(None, [0.8, "assumed"]), ("W1", [1.8, "assumed"]), ("W1", [0.9, "assumed"])] and not now["outside"]
