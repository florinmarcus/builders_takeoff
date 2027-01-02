"""W1.591: whether each metre of a wall is new, in the viewer's file as in the draft (design: architecture/design/viewer.md, "New, or there already"). Every house is
drawn and every size invented."""
from __future__ import annotations

import random
from dataclasses import replace

import pytest

from bim.bimmodel import Source, WallPart
from bim.bimmodel.geometry import shoelace_area
from bim.joblist import held as hh
from bim.joblist import lines as li
from bim.joblist import old_walls as ow
from bim.joblist import questions as qs
from bim.joblist.doubts import NEW_WALLS, Doubt
from bim.joblist.wall_types import SCREEN, STANDS
from bim.run import by_type, listing
from bim.viewer import states
from tests import joblist_house as d
from tests.test_joblist_answers import random_house
from tests.test_parted_walls import HIGH, P, asked_of, said, some_types
from tests.test_run_parts import G
from tests.test_shared_sides import AT
from tests.test_viewer_scene import made


def metres(got, state, floor=None, kind="inside wall"):
    return sum(p["to"] - p["from"] for x in got["things"] if x["kind"] == kind and floor in (None, x["floor"]) for p in x["parts"] if p["state"] == state)


def whole(got):
    """Every wall is told from end to end, and its pieces are its outline cut, no more and no less."""
    for x in (x for x in got["things"] if "parts" in x):
        long = next(s["number"] for s in x["sizes"] if s["what"].startswith("length"))
        ends = [(p["from"], p["to"]) for p in x["parts"]]
        assert ends[0][0] == 0 and ends[-1][1] == pytest.approx(long, abs=0.001) and all(a[1] == b[0] for a, b in zip(ends, ends[1:], strict=False)), x
        assert all((p["by"] is None) == (p["state"] == states.NOT_KNOWN) for p in x["parts"])
        area = sum(abs(shoelace_area(ring)) for p in x["parts"] for ring in p["outline"])
        assert area == pytest.approx(abs(shoelace_area(x["outline"][0])), abs=0.01), x


@pytest.mark.parametrize("seed", range(120))
def test_the_metres_of_each_colour_are_the_drafts_own(seed):
    """New: the draft's total of the new inside walls, floor by floor. Standing and screen: its lines of each."""
    by = random.Random(seed)
    (readings, _), _ = random_house(by)
    of = []
    for r in readings:
        r = replace(r, seen=(HIGH,))
        types = some_types(by, asked_of(r)) if by.random() < 0.8 else {}
        of.append(listing.Storey(r.storey, replace(r, types=by_type.taken({**AT, "types": types}, r.storey, asked_of(r)) if types else None)))
    got, draft, _ = made(*of, all_new=False)
    whole(got)
    at, lines = {f["name"]: f["id"] for f in got["floors"]}, [x.line for x in draft.lines]
    for st, f in at.items():
        new = sum(x.quantity for x in lines if (x.storey, x.item) == (st, NEW_WALLS[li.INSIDE_WALL]))
        assert metres(got, "new", f) == pytest.approx(new, abs=0.02)
        for made_of, state in ((STANDS, "stands already"), (SCREEN, "screen")):
            assert metres(got, state, f) == pytest.approx(sum(x.quantity for x in lines if (x.storey, x.item, x.made) == (st, li.INSIDE_WALL, made_of)), abs=0.02)
        if not any(x.typed for x in lines if x.storey == st):
            assert metres(got, "not known", f) == pytest.approx(sum(x.quantity for x in lines if (x.storey, x.item) == (st, li.INSIDE_WALL) and x.what != li.TOTAL), abs=0.02)
    assert metres(got, "new", kind="outside wall") == 0


def old(a, **state_of):
    """What an old plan says of some walls of a reading: (how long, its state) from the start on."""
    def parts(its):
        at, out = 0.0, []
        for long, state in its:
            out.append(WallPart(at, at + long, state))
            at += long
        return tuple(out)
    held = hh.hold([hh.Reading(G, a, d.doors(), 50, "P-1")])
    walls = {i: held.model.walls[held.ids[G, i]] for i in state_of}
    return ow.OldWalls(Source("P-0", 1, "made by the test"), "", tuple((w.face_a, w.face_b, parts(state_of[i])) for i, w in walls.items()))


def ground(**more):
    return hh.Reading(G, d.ground(), d.doors(), 50, "P-1", seen=(HIGH,), **more)


def parts_of(got, works, i):
    return [(p["from"], p["to"], p["state"], p["by"]) for p in next(x for x in got["things"] if x["id"] == f"f0-{works[0].both[0].ids[G, i]}")["parts"]]


def test_by_the_old_plan_a_wall_is_told_part_by_part_and_what_is_not_clear_is_not_called_new():
    a = d.ground()
    got, _, works = made(ground(old=old(a, P=[(2.0, "stands"), (1.0, "not clear"), (3.0, "new")])), all_new=False)
    whole(got)
    assert parts_of(got, works, "P") == [(0, 2.0, "stands already", "by the old plan"), (2.0, 3.0, "not clear", "by the old plan"), (3.0, 6.0, "new", "by the old plan")]
    assert parts_of(got, works, "U")[0][2:] == ("not known", None)


def test_where_nobody_and_nothing_says_it_every_wall_is_not_known():
    got, _, _ = made(ground(), all_new=False)
    assert {p["state"] for x in got["things"] if "parts" in x for p in x["parts"]} == {"not known"}


def test_a_job_that_a_person_called_all_new_is_new_by_that_answer():
    got, _, _ = made(ground(), said={qs.place(Doubt("status", "", ""), str): "new"}, all_new=True)
    assert {(p["state"], p["by"]) for x in got["things"] if "parts" in x for p in x["parts"]} == {("new", "by your answer that all is new")}


@pytest.mark.parametrize(("types", "by"), [
    ({"S1": {"walls": [P]}}, {"you gave it a type, so the draft counts it as new", "the draft counts it as new: nobody said that it stands"}),
    ({"S1": {"walls": [P]}, STANDS: "none"}, {"by your answer on what stands on this floor"})])
def test_a_new_wall_says_who_makes_it_new(types, by):
    got, _, _ = made(ground(types=said(types)), all_new=False)
    assert {p["by"] for x in got["things"] if x["kind"] == "inside wall" for p in x["parts"]} == by


def test_where_the_old_plan_says_other_than_the_draft_counts_the_wall_says_both():
    got, _, works = made(ground(types=said({"S1": {"walls": [P]}}), old=old(d.ground(), P=[(2.0, "stands"), (4.0, "new")])), all_new=False)
    (_, _, state, by), = parts_of(got, works, "P")
    assert state == "new" and by.endswith("; by the old plan 2.00 m of it stand already")
