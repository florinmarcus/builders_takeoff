"""W1.586: the inside face of the outside walls on lines of its own (design: architecture/design/linings.md). Every house is drawn and every size invented."""
from __future__ import annotations

import random
from dataclasses import replace

import pytest

from bim.bimmodel import geometry as g
from bim.draft.sections import PART
from bim.joblist import held as hh
from bim.joblist import lines as li
from bim.joblist.scope import PartSaid, place
from bim.run import listing
from tests import joblist_house as d
from tests.test_draft import HIGH
from tests.test_joblist_answers import random_house
from tests.test_run_parts import F, G

NAME = "Inside face of the outside walls, to be lined where boards go on it"


def floor(st=G, ground=None, doors=(), seen=(HIGH,), **more):
    return listing.Storey(st, hh.Reading(st, ground or d.ground(), d.doors(*doors), 50, "P-1", seen=seen), **more)


def drafted(*of, not_yours=(), all_new=True):
    of = list(of)
    return listing.draft(of, listing.works(of, {}), not_yours, all_new=all_new)


def rows(got, item, total=False):
    return [x for x in got.lines if x.line.item == item and x.is_total is total]


def by_room(got, item):
    return {(x.line.storey, x.line.room): x.line.quantity for x in rows(got, item)}


def faces(h, room):
    """By hand: of each side of a room that stands on a wall, its length by the height, outside and inside walls apart, and what stands on no wall; nothing off."""
    m, r, out = h.model, h.model.rooms[room], {True: 0.0, False: 0.0, None: 0.0}
    for e in (e for loop in r.loops for e in loop if e.kind not in ("open", "assumed") and (r.storey, e.id) not in h.screens):
        w = m.walls[e.id] if e.kind in ("wall", "end") else None
        out[w and w.external] += g.length((e.start, e.end)) * min(r.height.number, w.height.number if w and w.height.number else 99.0)
    return out


@pytest.mark.parametrize("seed", range(300))
def test_linings_and_the_rest_are_the_walls_to_finish_room_by_room(seed):
    """With a part of the job in a third of them. The linings are held against a sum of our own, by whose face each side is and by where each door stands."""
    by = random.Random(seed)
    (readings, _), _ = random_house(by)
    of, held = [], {}
    for r in (replace(r, seen=(HIGH,)) for r in readings):
        h, more = hh.hold([r]), {}
        if seed % 3 == 0:
            rooms = [x for x in h.model.rooms.values() if hh.is_listed(x)]
            gone = {x.id for x in rooms if by.random() < 0.4}
            more = {"told": {"not_mine": PartSaid(tuple(place(x) for x in rooms if x.id in gone), tuple(place(x) for x in rooms if x.id not in gone))}}
        of.append(listing.Storey(r.storey, r, **more))
    works = listing.works(of, {})
    held = {st: w.both[0] for w in works for st in w.both[0].model.storeys}
    got = listing.draft(of, works, all_new=bool(seed % 2))
    all_, linings = by_room(got, li.ROOM_WALLS), by_room(got, li.LINING)
    assert set(linings) <= set(all_)
    for (st, i), whole in all_.items():
        h, face = held[st], faces(held[st], i)
        walls = li.room_walls(h, i)
        off = {True: 0.0, False: 0.0}
        for o in (h.model.openings[x] for x in walls.doors if x not in walls.left_in):
            off[h.model.walls[o.wall].external] += li._sides(h, i, windows=True)[1][o.id] * min(walls.high, o.height.number)
        assert linings.get((st, i), 0.0) == pytest.approx(face[True] - off[True], abs=0.005)
        assert linings.get((st, i), 0.0) + face[False] - off[False] + face[None] == pytest.approx(whole, abs=0.01)
    for x in rows(got, li.LINING, total=True):
        on = {x.line.storey} if x.line.storey != li.HOUSE else {st for st, _ in linings}
        assert x.line.quantity == pytest.approx(sum(v for (st, _), v in linings.items() if st in on), abs=1e-6)


def test_it_is_named_for_what_was_measured_and_says_what_it_is_part_of():
    got = drafted(floor())
    x, total = rows(got, li.LINING)[0], rows(got, li.LINING, total=True)[0]
    assert x.description.startswith(f"{NAME}, less its doors: ") and total.description == f"{NAME}, less its doors: total of the storey"
    assert all(y.how.startswith(f"{PART} ") for y in rows(got, li.LINING) + [total]) and "an old or solid inside wall that gets boards is yours to add" in x.how and "windows are not read" in x.how
    assert any("boarded, plastered wet" in w for w in x.words) and sum("boarded, plastered wet" in c.text for c in got.causes) == 1
    finish = next(y for y in rows(got, li.ROOM_WALLS) if y.line.room == x.line.room)
    assert f"{x.line.quantity:.2f} m2 of it lie on the inside face of outside walls" in finish.how
    assert f"{total.line.quantity:.2f} m2 of it lie on" in rows(got, li.ROOM_WALLS, total=True)[0].how


def test_in_a_job_that_is_not_all_new_some_of_it_may_be_there_already():
    got = drafted(floor(), all_new=False)
    assert all(listing.SOME_STAYS in x.how for x in rows(got, li.LINING) + rows(got, li.LINING, total=True))


def test_an_outside_door_comes_off_it_and_an_inside_door_does_not():
    """One of each in rooms of the ground floor, 0.9 x 2.1 m."""
    size = {"hole_w": [0.9, "schedule"], "hole_h": [2.1, "schedule"]}
    plain = sum(by_room(drafted(floor()), li.LINING).values())
    inside = sum(by_room(drafted(floor(doors=(d.door(1, "P", (d.P + 0.05, 1.5), **size),))), li.LINING).values())
    assert inside == pytest.approx(plain)
    outside = sum(by_room(drafted(floor(doors=(d.door(1, "S", (2.0, -0.15), **size),))), li.LINING).values())
    assert outside == pytest.approx(plain - 0.9 * 2.1, abs=0.01)


def test_with_no_height_there_is_none_and_the_house_names_the_floor_that_lacks_it():
    assert not rows(drafted(floor(seen=())), li.LINING) + rows(drafted(floor(seen=())), li.LINING, total=True)
    got = drafted(floor(), floor(F, d.upper(), seen=()))
    house, = (x for x in rows(got, li.LINING, total=True) if x.line.storey == li.HOUSE)
    assert house.line.without == (F,) and "the First floor is not in it: no ceiling height" in house.how


def test_it_goes_with_the_inside_walls_and_not_with_the_finishes():
    """Who rules out finishes may still board; who rules out inside walls does not see it."""
    every, no_finish, no_walls = (drafted(floor(), not_yours=x) for x in ((), ("Wall finishes",), ("Inside walls",)))
    assert by_room(no_finish, li.LINING) == by_room(every, li.LINING) and not rows(no_finish, li.ROOM_WALLS) + rows(no_finish, li.ROOM_WALLS, total=True)
    assert not rows(no_walls, li.LINING) and by_room(no_walls, li.ROOM_WALLS) == by_room(every, li.ROOM_WALLS) and not any("line of its own" in x.how for x in no_walls.lines)


def test_what_is_not_theirs_has_its_linings_on_its_own_sheet():
    r = floor().reading
    rooms = [x for x in hh.hold([r]).model.rooms.values() if hh.is_listed(x)]
    told = {"not_mine": PartSaid(tuple(place(x) for x in rooms[:1]), tuple(place(x) for x in rooms[1:]))}
    got, whole = drafted(listing.Storey(G, r, told=told)), by_room(drafted(floor()), li.LINING)
    theirs, rest = by_room(got, li.LINING), {(x.line.storey, x.line.room): x.line.quantity for x in got.aside if x.line.item == li.LINING}
    assert theirs and rest and not set(theirs) & set(rest) and {**theirs, **rest} == pytest.approx(whole)


def test_no_line_of_before_is_moved():
    """But for the words on the walls to finish, and the new lines."""
    got, was = drafted(floor(), floor(F, d.upper())), None
    with pytest.MonkeyPatch.context() as m:
        m.setattr(listing.linings, "added", lambda lines, *_: lines)
        was = drafted(floor(), floor(F, d.upper()))
    now = [x for x in got.lines if x.line.item != li.LINING]
    assert [(x.description, x.line.quantity, x.state, x.how.partition("; ")[0]) for x in now] == [(x.description, x.line.quantity, x.state, x.how.partition("; ")[0]) for x in was.lines]
