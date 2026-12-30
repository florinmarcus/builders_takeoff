"""A floor whose side walls may have the roof space behind them is asked about, once, and no number moves (W1.400; architecture/design/quantities.md,
"Walls to the roof space"). Every storey is drawn by code: the ground floor is 8.6 x 6.6 m outside."""
from __future__ import annotations

import pytest

from bim.joblist import answers as an
from bim.joblist import by_eye as eye
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist.doubts import KINDS, OUTSIDE_WALL, ROUND
from tests import joblist_house as d
from tests.test_joblist_doubts import SEEN, F, G
from tests.test_joblist_no_wall import across

KIND = "roof_behind"
OUT = {"wall": "S", "at": [3.0, 1.35], "hole": [0.8, 2.0], "mark": "D9"}


def floor(x0=0.0, y0=0.0, x1=8.0, y1=6.0, ceiling="not said", thick=0.3):
    """One room inside four outside walls; the corners are those of its inside."""
    o, i = ([(x0 - t, y0 - t), (x1 + t, y0 - t), (x1 + t, y1 + t), (x0 - t, y1 + t)] for t in (thick, 0))
    walls = {n: d.wall((o[k], o[(k + 1) % 4]), (i[k], i[(k + 1) % 4]), True) for k, n in enumerate("SENW")}
    r = d.room("RG1", ["Bedroom"], d.loop(*((i[k], "wall", n, "b") for k, n in enumerate("SENW"))), (x1 - x0) * (y1 - y0))
    return d.storey(walls, {"R1": {**r, "ceiling": ceiling}}, [("Bedroom", ((x0 + x1) / 2, (y0 + y1) / 2))])


def readings(up, low=None, doors=None, seen=()):
    return [h.Reading(G, low or d.ground(), d.doors(), 50, "P-1"), h.Reading(F, up, doors or d.doors(), 50, "P-1", seen=tuple(seen))]


def asked(up, **more):
    held = h.hold(readings(up, **more))
    assert held.refused == []
    return [x.storey for x in held.doubts if x.kind == KIND]


# ---- which floor is asked about --------------------------------------------------------------------------------

@pytest.mark.parametrize(("up", "want"), [
    (floor(), []),                                                            # as big as the floor below
    (floor(ceiling="sloping or stepped"), [F]),                               # sign 1 alone: the size says nothing
    (floor(1.5, 1.5, 6.5, 4.5), [F]),                                         # sign 2 alone: 3 m smaller both ways
    (floor(1.5, 1.5, 6.5, 4.5, "sloping or stepped"), [F]),                   # both: still one question
    (floor(4.0), []),                                                         # set back one way over a wider floor: real outside walls
    (floor(0.45, 0.45, 7.55, 5.55), []),                                      # 0.9 m smaller both ways: under 1 m
    (floor(0.55, 0.55, 7.45, 5.45), [F]),                                     # 1.1 m
    (floor(0.45, 1.5, 7.55, 4.5), []),                                        # 0.9 m one way and 3 m the other
    (floor(-1.0, -1.0, 9.0, 7.0), []),                                        # bigger than the floor below
])
def test_either_sign_asks_once_and_a_floor_set_back_one_way_is_not_asked(up, want):
    assert asked(up) == want


def test_the_plan_need_not_lie_over_the_one_below():
    assert asked(d.moved(floor(1.5, 1.5, 6.5, 4.5), 30.0)) == [F] and asked(d.moved(floor(4.0), 30.0)) == []


def test_the_lowest_floor_is_never_asked_about():
    held = h.hold([h.Reading(G, floor(ceiling="sloping or stepped"), d.doors(), 50, "P-1")])
    assert KIND not in {x.kind for x in held.doubts}


def test_a_section_that_draws_the_ceiling_flat_takes_the_first_sign_away_and_one_that_draws_it_sloping_gives_it():
    said = {w: eye.Ceiling(("Bedroom",), w, SEEN) for w in ("flat", "sloping or stepped")}
    assert asked(floor(ceiling="sloping or stepped"), seen=[said["flat"]]) == [] and asked(floor(), seen=[said["sloping or stepped"]]) == [F]


def test_a_slope_held_as_flat_for_its_printed_height_is_still_a_sign():
    """W1.366 holds that ceiling flat, and asks. The sign is what the look at the room saw."""
    height = eye.Height(2.4, SEEN, ("Bedroom",), printed=("Bedroom",))
    held = h.hold(readings(floor(ceiling="sloping or stepped"), seen=[height]))
    assert {"drop", KIND} <= {x.kind for x in held.doubts}


def test_a_floor_with_no_outside_wall_held_is_not_asked():
    bare = floor(1.5, 1.5, 6.5, 4.5, "sloping or stepped")
    for w in bare["walls"].values():
        w["external"] = False
    held = h.hold(readings(bare))
    assert KIND not in {x.kind for x in held.doubts}


# ---- what the question does --------------------------------------------------------------------------------------

def test_no_number_moves_and_only_the_outside_walls_of_that_floor_are_in_doubt(monkeypatch):
    rs = readings(floor(1.5, 1.5, 6.5, 4.5), doors=d.doors(outside=[OUT]))
    now = li.lines(h.hold(rs))
    monkeypatch.setattr(h.pl, "smaller_both_ways", lambda *_: False)
    was = li.lines(h.hold(rs))
    assert [(x.key, x.quantity) for x in now] == [(x.key, x.quantity) for x in was]
    assert {(x.storey, x.item) for x, y in zip(now, was, strict=True) if x.clear != y.clear or x.doubts != y.doubts and any(q.moves(x.item) for q in set(x.doubts) - set(y.doubts))} == {(F, OUTSIDE_WALL), (F, ROUND)}
    door = next(x for x in now if x.storey == F and x.item == li.OUTSIDE_DOOR)
    assert KIND in {q.kind for q in door.doubts} and not any(q.moves(door.item) for q in door.doubts if q.kind == KIND)       # it may lead to the loft: said, and its count stands


@pytest.mark.parametrize(("said", "settled"), [("no", True), ("yes", False), ("unknown", False)])
def test_no_settles_it_and_yes_leaves_the_length_in_doubt(said, settled):
    first = readings(floor(1.5, 1.5, 6.5, 4.5))
    base = an.work((first, first), (), (), None)
    [spot] = next(q for q in base.questions if q.id == KIND).spots
    assert spot.place.startswith(f"{KIND}|{F}|")
    now = an.work((first, first), (), (), {spot.place: said})
    x, y = (next(x for x in w.lines if (x.storey, x.item) == (F, OUTSIDE_WALL)) for w in (base, now))
    assert y.quantity == x.quantity and any(q.asks == KIND and q.moves(y.item) for q in y.doubts) is not settled


@pytest.mark.parametrize("ceilings", [("sloping or stepped", "flat"), ("not said", "sloping or stepped")])
@pytest.mark.parametrize("printed", [False, True])
def test_a_slope_in_one_part_of_a_space_found_again_is_still_a_sign(ceilings, printed):
    """A wall said to be none makes one space of two rooms: what the look saw in one of them is not lost with it, nor is an answer given before."""
    up = across(low=("Store",))
    for i, word in zip(("R1", "R2"), ceilings, strict=True):
        up["rooms"][i]["ceiling"] = word
    first = readings(up, seen=[eye.Height(2.4, SEEN, ("Store", "Landing"), printed=("Store", "Landing"))] if printed else ())
    out = {f"not_new|{F}|Z": "no"}
    base = an.work((first, first), (), (), out)
    assert all((F, "Z") not in x.ids for x in base.both)
    [spot] = next(q for q in base.questions if q.id == KIND).spots
    now = an.work((first, first), (), (), {**out, spot.place: "yes"})
    x = next(x for x in now.lines if (x.storey, x.item) == (F, OUTSIDE_WALL))
    assert any(q.asks == KIND and q.moves(x.item) for q in x.doubts)


def test_the_two_readings_ask_it_once():
    first, second = (readings(up) for up in (floor(1.5, 1.5, 6.5, 4.5), floor(1.5, 1.5, 6.51, 4.5)))
    assert [len(q.spots) for q in an.work((first, second), (), (), None).questions if q.id == KIND] == [1]


def test_it_is_a_question_for_whoever_looks_at_the_plan():
    assert KINDS[KIND].who == "plan"
