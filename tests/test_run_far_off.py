"""One wall read as running far off the plan: its floor is not measured, in plain words, and the job goes on (W1.554; design: architecture/design/run.md,
"A wall far off the plan"). The house is `joblist_house.py`, every size invented."""
from __future__ import annotations

import pytest

from bim.joblist import lines as li
from tests import joblist_house as d
from tests.test_run_height import Base, F, Fake, G, Job, Rooms


def far(long, a=None):
    """The floor with an inside wall that starts at the garage's outside face and runs `long` metres to the east."""
    a = a or d.ground()
    x = d.IN_X + d.T
    a["walls"]["Z"] = {**d.wall(((x, 1.0), (x + long, 1.0)), ((x, 1.1), (x + long, 1.1))), "id": "Z"}
    return a


def drawn(tmp_path, ground):
    tall = {"ceiling_m": 2.4, "walls_stop": "yes"}
    return Job(tmp_path, Rooms({G: (ground, d.doors()), F: (d.upper(), d.doors())})).height(Ground=tall, First=tall).end()


def test_the_floor_is_not_measured_and_the_draft_of_the_other_comes(tmp_path):
    got = drawn(tmp_path, far(3000.0))
    assert {x.line.storey for x in got.draft.lines} == {F}
    why, = (x.why for x in got.draft.not_measured if x.storey == G and "far off the plan" in x.why)
    assert "an inside wall by the Garage was read as 3,000 m long" in why and "--read-again 'Ground floor'" in why
    assert "scale is right, that is a fault of ours" in why and any("a fault of ours" in x for x in next(tmp_path.rglob("status.jsonl")).read_text().splitlines())
    assert any("NOT MEASURED: Ground floor" in x for x in got.notes)
    floor, = (x.line.quantity for x in got.draft.lines if (x.line.storey, x.line.item, x.line.what) == (F, li.FLOOR, li.TOTAL))
    assert floor == pytest.approx(30.0 + 17.4)                # the landing and the bathroom


def test_the_other_floors_are_as_if_a_person_had_left_that_one_out_and_each_house_total_names_it(tmp_path):
    from tests.test_run_parts import house
    floors = house()
    left, wide = (Base(tmp_path / x, Fake(y)) for x, y in (("left", floors), ("wide", {**floors, F: (far(3000.0, floors[F][0]), floors[F][1])})) if (tmp_path / x).mkdir() is None)
    left.look(First={"says": "leave it out"})
    wide.look()
    was, now = ([(x.line.key, x.line.quantity, x.description, x.state) for x in j.doubts()[1].draft.lines] for j in (left, wide))
    assert was == now and {x[0][0] for x in now} >= {G, li.HOUSE} and F not in {x[0][0] for x in now}
    assert all(x[2].endswith("total of the floors measured, without First floor") for x in now if x[0][0] == li.HOUSE)


def test_a_door_height_typed_on_that_floor_is_still_the_houses(tmp_path):
    """Asked on the ground floor alone: what was typed there is not lost with the floor."""
    from tests.test_run_door_height import unread
    tall = {"ceiling_m": 2.4, "walls_stop": "yes"}
    j = Job(tmp_path, Rooms({G: (far(3000.0), d.doors()), F: (d.upper(), d.doors(unread(1, 1.0)))}))
    got = j.height(Ground={**tall, "doors": {"m": 2.05, "of": "hole"}}, First=tall).end()
    first = next(x for x in got.notes if x.startswith(f"{F} ("))
    assert "taken as 2.050 m, as you gave it for the Ground floor" in first
    assert any("1 at 2.050 m, as you gave it for the Ground floor" in x.how for x in got.draft.lines if x.line.item == li.ROOM_WALLS)


@pytest.mark.parametrize("twice", [False, True])
def test_it_is_offered_to_read_it_once_more_only_where_it_was_read_once(twice):
    from bim.run.gates import FIRST, Floor, Page
    from bim.run.run import _once_more
    said = _once_more(Floor(G, Page("a.pdf", 1), (0, 0, 1, 1), "P-1"), twice, "")
    assert ("--read-again 'Ground floor'" in said) is not twice and ("It was read twice." in said) is twice
    assert _once_more(Floor(G, Page("a.pdf", 1), (0, 0, 1, 1), "P-1"), twice, "a step failed") == "Its stairs could not be read either, and come first: a step failed."
    assert f'"{FIRST}"' in _once_more(Floor(G, Page("a.pdf", 1), (0, 0, 1, 1), "P-1", again=True), True, "")


def test_a_line_that_stays_near_the_plan_changes_nothing(tmp_path):
    """Of 200 m, its floor spans some 1,700 m2: measured as before."""
    got = drawn(tmp_path, far(200.0))
    assert {G, F} <= {x.line.storey for x in got.draft.lines} and not any("far off" in x.why for x in got.draft.not_measured)


def test_the_limit_is_ground_and_not_length():
    from bim.bimmodel.regions import body_of
    from bim.joblist.held import Reading, hold
    from bim.run import far_off
    for long, is_far in ((1100.0, False), (1400.0, True)):    # some 8 m deep: 8,900 and 11,300 m2
        h = hold([Reading(G, far(long), d.doors(), 50, "P-1")])
        bodies = [body_of(w) for w in h.model.walls.values()]
        assert (far_off.ground(bodies) > far_off.MOST_M2) is is_far is bool(far_off.why_not(h, G))


@pytest.mark.parametrize("long", [3000.0, 3e6])
def test_the_check_by_a_flood_is_not_run_on_such_a_floor(long):
    """3 km broke the job off; however far the line runs, no grid is laid out."""
    from bim.joblist.held import Reading, hold
    pytest.importorskip("pymupdf")
    from proto.w1272.house import flood
    near, wide = ([*hold([Reading(G, a, d.doors(), 50, "P-1")]).model.walls.values()] for a in (d.ground(), far(long)))
    assert flood(wide, []) is None and flood(near, []) == pytest.approx(48.0, abs=0.5)
