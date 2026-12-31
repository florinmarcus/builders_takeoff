"""A space no line counts is named with its m2, and the totals say so (W1.461; architecture/design/quantities.md, "Spaces left out").
The house is drawn in `joblist_house.py`, every size invented: upstairs a Landing of 30.00 m2 and a Bathroom of 17.40 m2; downstairs 25.59, 4.00 and 17.40 m2."""
from __future__ import annotations

import pytest

from bim.joblist import answers as an
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs
from bim.joblist import not_counted as nc
from bim.joblist.stairs import Seen
from bim.run import listing
from tests import joblist_house as d

G, F = "Ground floor", "First floor"


def as_stair(a, room="R1", names=()):
    a["rooms"][room] |= {"is": "stair", "names": list(names), "ceiling": "none"}
    return a


def scrap(a, n, x):
    """A leftover of 0.4 x 0.5 m = 0.20 m2 held against the south wall, outside every room."""
    a["rooms"][f"R{n}"] = d.room(f"RG{n}", [], d.loop(((x, 1.0), "assumed", "line", "a"), ((x + 0.4, 1.0), "assumed", "line", "a"), ((x + 0.4, 1.5), "assumed", "line", "a"), ((x, 1.5), "assumed", "line", "a")), 0.2)
    return a


def two_scraps(a):
    """The bathroom drawn smaller, so that the two scraps stand beside it."""
    a["rooms"]["R2"] = d.room("RG2", ["Bathroom"], d.loop(((5.1, 2.0), "assumed", "line", "a"), ((8.0, 2.0), "wall", "E", "b"), ((8.0, 6.0), "wall", "N", "b"), ((5.1, 6.0), "wall", "P", "b")), 11.6)
    return scrap(scrap(a, 8, 5.5), 9, 7.0)


def read(up, ground=None, stairs=None):
    return [h.Reading(G, ground or d.ground(), d.doors(), 50, "P-1"), h.Reading(F, up, d.doors(), 50, "P-2", stairs=stairs)]


def drafted(readings):
    of = [listing.Storey(r.storey, r) for r in readings]
    return listing.draft(of, listing.works(of, {}))


def total(draft, item=li.FLOOR, st=F):
    return next(x for x in draft.lines if (x.line.storey, x.line.item, x.line.what) == (st, item, li.TOTAL))


def gaps(draft):
    return [x for x in draft.not_measured if x.name.startswith("Not counted: ")]


@pytest.mark.parametrize(("names", "called", "why"), [
    ((), "a space with no name read, 30.00 m2", "no word is printed there. It may be a hall, a landing or a room with floor."),
    (("Riser",), "Riser, 30.00 m2", 'only "Riser" is printed there. It may be a hall'),
    (("Stairs",), "Stairs, 30.00 m2", 'the sheet prints "Stairs" there.')])
def test_a_space_taken_for_a_stair_is_named_with_its_floor_its_size_and_why_and_the_totals_are_in_doubt(names, called, why):
    got = drafted(read(as_stair(d.upper(), names=names)))
    one, = gaps(got)
    assert (one.name, one.storey) == (f"Not counted: {called}", F) and why in one.why and one.where.endswith(nc.SAY)
    for item in (li.FLOOR, li.CEILING):
        for st in (F, li.HOUSE):
            x = total(got, item, st)
            assert "ot in it: 1 space, 30.00 m2, named under 'Not measured'" in x.how and x.state == "In doubt"
        assert "ot in it" not in total(got, item, G).how
    assert total(got).line.quantity == pytest.approx(17.4)


def test_a_small_real_stair_in_its_own_walls_is_said_too():
    got = drafted(read(d.upper(), as_stair(d.ground(), "R2", ["Stairs"])))
    assert [x.name for x in gaps(got)] == ["Not counted: Stairs, 4.00 m2"] and "ot in it: 1 space, 4.00 m2" in total(got, st=G).how


def test_two_scraps_are_one_count_after_the_largest():
    up = as_stair(two_scraps(d.upper()))
    of = nc.not_counted(h.hold(read(up)))
    assert nc.named(of) == ["a space with no name read, 30.00 m2", "and 2 scraps under 0.25 m2"]
    got = drafted(read(up))
    assert [x.name for x in gaps(got)] == ["Not counted: a space with no name read, 30.00 m2", "Not counted: 2 scraps under 0.25 m2"]
    assert "ot in it: 1 space, 30.00 m2, and 2 scraps under 0.25 m2" in total(got).how
    alone = nc.not_counted(h.hold(read(two_scraps(d.upper()))))
    assert nc.named(alone) == ["2 scraps under 0.25 m2"] == [nc.added_up(alone)]


def test_a_stair_taken_off_a_hall_is_said_on_the_halls_line_and_nowhere_again():
    got = drafted(read(d.upper(), stairs=(Seen(((0, 0), (0.9, 0), (0.9, 3.0), (0, 3.0)), True, True),)))
    hall = next(x for x in got.lines if (x.line.storey, x.line.item, x.line.what) == (F, li.FLOOR, "Landing"))
    assert "less 2.70 m2" in hall.how and not gaps(got) and "ot in it" not in total(got).how


def test_the_largest_comes_first_and_a_room_refused_is_counted_with_its_size_as_read():
    a = as_stair(d.ground(), "R2", ["Stairs"])
    a["not_held"] = [{"id": f"RG{n}", "what": "room", "names": [name], "outline_m2": m2, "rule": "room-closed", "message": ""} for n, name, m2 in ((7, "Larder", 9.0), (8, "Den", None))]
    of = nc.not_counted(h.hold(read(d.upper(), a)))
    assert nc.named(of) == ["Larder, 9.00 m2 as read", "Stairs, 4.00 m2", "Den, of no known size"]
    assert nc.added_up(of) == "2 spaces, 13.00 m2, and 1 of no known size"


def test_a_storey_with_nothing_left_on_its_floor_still_shows_in_the_houses_total():
    got = drafted(read(as_stair(as_stair(d.upper()), "R2")))
    assert "ot in it: 2 spaces, 47.40 m2" in total(got, st=li.HOUSE).how and [x.storey for x in gaps(got)] == [F, F]


def test_a_floor_missing_between_two_loses_no_space_from_the_houses_total():
    of = [listing.Storey(G, read(d.upper())[0]), listing.Storey("Middle", None, "left out", "P-3"), listing.Storey(F, read(as_stair(as_stair(d.upper()), "R2"))[1])]
    got = listing.draft(of, listing.works(of, {}))
    assert "ot in it: 2 spaces, 47.40 m2" in total(got, st=li.HOUSE).how and len(gaps(got)) == 2


def test_a_space_left_out_is_never_a_question_at_the_third_stop_and_changes_no_number():
    plain, r = read(d.upper()), read(as_stair(d.upper()))
    w = an.work([r, r])
    assert not any(q.id == "stair" for q in w.open) and any(q.id == "stair" for q in w.questions)
    was = {x.key: x.quantity for x in li.lines(h.hold(plain))}
    assert all(x.quantity == was[x.key] for x in w.lines if x.what == "Bathroom")
    assert all(x.why and nc.SAY in x.where for x in needs.left_out(w.both[0]) if x.name.startswith("Not counted"))
