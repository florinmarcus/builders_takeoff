"""The draft of their part, and the sheet of the rest (W1.543; design: architecture/design/part-of-a-job.md). Everything that is worked out before the cut sees the
whole floor: each reader that once took their part for it has a test of its own. Houses are `joblist_house`, every name and size invented."""
from __future__ import annotations

from collections import Counter
from dataclasses import replace

import pytest

from bim.bimmodel import WallPart
from bim.draft import workbook
from bim.joblist import answers as an
from bim.joblist import held as hh
from bim.joblist import lines as li
from bim.joblist import old_walls as ow
from bim.joblist import questions as qs
from bim.joblist import scope
from bim.joblist.scope import PartSaid, place
from bim.joblist.wall_types import TypesSaid
from bim.run import large_gap, listing, money, theirs, work
from tests import joblist_house as d
from tests.test_draft import HIGH
from tests.test_joblist_answers import random_house
from tests.test_joblist_doubts import NOT_PRINTED, drawn
from tests.test_joblist_heights import high
from tests.test_part_of_job import DOORS, OF_THE_FLOOR, three_on_the_right
from tests.test_run_parts import F, G
from tests.test_space_in_no_room import missing

SECOND = "Second floor"


def storey(ground, doors=None, out=None, st=G, **more):
    """A floor as read, and what a person says who leaves these rooms out, by name; None: nothing is said."""
    r = hh.Reading(st, ground, doors or d.doors(), 50, "P-1", **more)
    here = [x for x in hh.hold([r]).model.rooms.values() if hh.is_listed(x)]
    gone = [x for x in here if out and set(x.names) & set(out)]
    return listing.Storey(st, r, told={"not_mine": None if out is None else PartSaid(tuple(map(place, gone)), tuple(place(x) for x in here if x not in gone))})


def drafted(*of, said=None):
    return listing.draft(of, listing.works(of, said or {}))


def sums(lines):
    got = Counter()
    for x in lines:
        if x.line.what != li.TOTAL and x.line.item not in OF_THE_FLOOR:
            got[x.line.storey, x.line.item] += x.line.quantity
    return got


def told(got):
    """Every doubt that stands on a line of the draft, on its sheet, or beside what is not measured."""
    return {y for x in (*got.lines, *got.not_theirs) for y in (*x.line.doubts, *x.line.own)} | {y for x in got.not_measured for y in x.doubts}


def asked(got):
    return " ".join(" ".join((c.text, *map(str, c.cases))) for c in got.causes)


# ---- the draft and its sheet -------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("seed", range(16))
def test_the_draft_and_the_sheet_add_up_to_the_draft_of_the_whole_house(seed):
    import random
    by = random.Random(seed)
    (readings, _), _ = random_house(by)
    of = []
    for r in readings:
        here = [x for x in hh.hold([r]).model.rooms.values() if hh.is_listed(x)]
        gone = [x for x in here if by.random() < 0.4]
        of.append(listing.Storey(r.storey, r, told={"not_mine": PartSaid(tuple(map(place, gone)), tuple(place(x) for x in here if x not in gone))}))
    whole, got = drafted(*(replace(s, told={}) for s in of)), drafted(*of)
    a, b = sums(whole.lines), sums((*got.lines, *got.not_theirs))
    assert a.keys() == b.keys() and dict(b) == pytest.approx(dict(a), abs=1e-6)
    assert all(x.line.quantity >= 0 for x in (*got.lines, *got.not_theirs))                       # as a door that straddles the end of a stretch could do
    lost = {y for y in told(whole) - told(got) if not y.settled}
    assert all(y.text in asked(got) for y in lost)
    walls = [{(x.line.storey, x.line.item, round(x.line.quantity, 6)) for x in lines if x.line.item in OF_THE_FLOOR} for lines in (whole.lines, got.lines, got.not_theirs)]
    assert walls[0] == walls[1] | walls[2] and not walls[1] & walls[2]                            # of each floor in one list, whole


def test_with_nothing_said_or_all_of_it_theirs_the_draft_is_the_one_it_was():
    a, doors = three_on_the_right(), d.doors(*DOORS)
    bare, all_ = (drafted(storey(a, doors, out, seen=(HIGH,)), storey(d.upper(), None, out, F)) for out in (None, ()))
    assert bare == all_ and not bare.not_theirs and not any("your part" in x.description for x in bare.lines)


def test_no_total_of_their_part_passes_for_the_houses():
    got = drafted(storey(three_on_the_right(), None, ("Store", "Garage")), storey(d.upper(), None, (), F))
    assert {x.line.storey: x.description for x in got.lines if x.is_total and x.line.item == li.FLOOR} == {
        G: "Floor, area to finish: total of your part of the storey", F: "Floor, area to finish: total of the storey", li.HOUSE: "Floor, area to finish: total of your part of the house"}
    assert {x.description for x in got.not_theirs if x.is_total} == {"Floor, area to finish: total of these rooms", "Ceiling, area: total of these rooms"}
    assert {x.line.what for x in got.not_theirs if x.line.item == li.FLOOR} == {"Store", "Garage", li.TOTAL} and not {"Store", "Garage"} & {x.line.what for x in got.lines}


def test_a_floor_where_no_room_is_theirs_is_no_gap_of_the_draft():
    got = drafted(storey(three_on_the_right(), None, ("Kitchen", "Utility", "Store", "Garage")), storey(d.upper(), None, (), F), storey(d.upper(), None, (), SECOND))
    assert not any(x.storey == G and x.name in ("Floor area", "Ceiling area", "Inside doors") for x in got.not_measured)
    assert not any(x.line.storey == G for x in got.lines)
    its = [x for x in got.not_theirs if x.line.item in OF_THE_FLOOR]
    assert {x.line.item for x in its} == {*OF_THE_FLOOR} and all("no room of this floor is yours, so its outside walls are here" in x.how for x in its)
    x, = (x for x in got.lines if x.line.storey == li.HOUSE and x.line.item == li.FLOOR)
    assert "the Ground floor is not in it: it is not your work" in x.how and not x.line.without


@pytest.mark.parametrize("n", range(3))
def test_each_of_two_rooms_of_one_name_and_one_with_none_is_left_out_by_itself(n):
    a = three_on_the_right()
    a["names_read"] = [{**x, "name": "Store"} if x["name"] == "Garage" else x for x in a["names_read"] if x["name"] != "Utility"]
    a["rooms"]["R4"]["names"], a["rooms"]["R2"]["names"] = ["Store"], []
    of = storey(a)
    rooms = list(hh.hold([of.reading]).model.rooms.values())
    its = [x for x in rooms if "Store" in x.names or not x.names]
    assert len(rooms) == 4 and len(its) == 3
    got = drafted(replace(of, told={"not_mine": PartSaid((place(its[n]),), tuple(place(x) for x in rooms if x is not its[n]))}))
    assert [round(x.line.quantity, 2) for x in got.not_theirs if x.line.item == li.FLOOR and not x.is_total] == [round(its[n].outline_area, 2)]


def test_the_sheet_of_the_rest_says_its_doubts_in_words_and_names_no_question(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    got = drafted(storey(three_on_the_right(), None, ("Store",)), storey(d.upper(), None, (), F))
    ceiling, = (x for x in got.not_theirs if x.line.item == li.CEILING and x.line.what == "Store")
    assert ceiling.state == "In doubt" and "The ceiling is taken as flat" in ceiling.words[0]
    for name, draft in (("part", got), ("whole", drafted(storey(three_on_the_right()), storey(d.upper(), st=F)))):
        book = openpyxl.load_workbook(workbook.write(draft, "a job", tmp_path / f"{name}.xlsx"))
        assert ("Not your work" in book.sheetnames) is (name == "part")
        if name == "part":
            rows = [[c.value for c in r] for r in book["Not your work"].iter_rows(min_row=4)]
            assert [r[3] for r in rows if r[2] == "Floor, area to finish: Store"] == [pytest.approx(5.8)] and not any("Q" in str(r[8]) for r in rows)


# ---- each reader of the list that once took their part for the whole floor --------------------------------------------------------------------

def test_a_door_that_may_be_missing_is_asked_about_though_no_door_line_is_theirs():
    """The one door held is between the store and the garage, which are not theirs; the schedule has one more, and nobody knows where."""
    got = drafted(storey(three_on_the_right(), {**d.doors(d.door(2, "Q", (6.5, 2.05))), "tags_with_no_door": ["D9"]}, ("Store", "Garage")))
    assert not any(x.line.item == li.INSIDE_DOOR for x in got.lines) and any(x.line.item == li.INSIDE_DOOR for x in got.not_theirs)
    assert "D9" in asked(got)
    got = drafted(storey(three_on_the_right(), d.doors(d.door(1, "P", (5.05, 4.5)), d.door(2, "Q", (6.5, 2.05), doubts=["two tags stand by it"])), ("Store", "Garage")))
    assert any("two tags" in w for x in got.not_theirs for w in x.words) and "two tags" not in asked(got)                  # one on a door that is not theirs is not asked


def test_the_walls_that_wait_for_a_height_are_those_of_the_whole_floor():
    """A height is known for the utility alone. Rather a wall too many than one too few."""
    of = [drafted(storey(three_on_the_right(), None, out, seen=(high(2.4, "Utility"),))) for out in (None, ("Store", "Garage"))]
    whole, mine = (" ".join(x.why for x in got.not_measured if x.name.startswith("Inside walls that wait")) for got in of)
    assert "between Store and Garage, 2.9" in whole and mine == whole


def test_a_wall_that_a_look_takes_out_comes_off_the_whole_floor_before_the_cut():
    """P, 6.0 m with a door, is taken out: 2.0 m of it, beside the store, were theirs."""
    look = an.Seen(G, "Which wall counts?", (li.INSIDE_WALL,), ("P",), (qs.Choice("off", "None", qs.LESS, less=("P",)), qs.Choice("on", "This")))
    of = [storey(three_on_the_right(), d.doors(*DOORS), out, seen=(HIGH,)) for out in (None, ("Kitchen", "Utility", "Garage"))]
    done = [an.work(([s.reading], [s.reading]), seen=(look,), said={look.place: "off"}) for s in of]
    whole, got = (listing.draft([s], [w]) for s, w in zip(of, done, strict=True))
    a, b = sums(whole.lines), sums((*got.lines, *got.not_theirs))
    assert dict(a) == pytest.approx(dict(b), abs=1e-6) and a[G, li.INSIDE_WALL] == pytest.approx(7.0, abs=0.06) and all(x.line.quantity > 0 for x in got.lines)


def test_a_gap_is_large_or_not_beside_the_whole_floor():
    """17.4 m2 in no room are a large part of the 29.59 that are listed; 4.0 are not, though they are of the utility's 4.0 alone."""
    for m2, says in ((17.4, True), (4.0, False)):
        a = missing(f"an empty space of {m2:.2f} m2 at (6.50, 3.00) is no room: a room or a shaft not held?")
        whole, mine = (large_gap.notes(listing.works([storey(a, None, out)], {})) for out in (None, ("Kitchen",)))
        assert mine == whole and bool(mine) is says


def test_what_their_part_has_no_line_of_is_named_though_the_rest_has_one():
    """A height is known for the store alone, and the one door is beyond: their walls have no area, and no door is theirs."""
    got = drafted(storey(three_on_the_right(), d.doors(d.door(2, "Q", (6.5, 2.05))), ("Store", "Garage"), seen=(high(2.4, "Store"),)))
    assert any(x.line.item == li.ROOM_WALLS for x in got.not_theirs) and not any(x.line.item == li.ROOM_WALLS for x in got.lines)
    assert {x.name for x in got.not_measured if theirs.SOME_THERE in x.why} >= {"Walls of the rooms, area (plaster, tiling, paint)", "Inside doors"}


def test_the_doors_told_as_drawn_are_those_of_the_whole_floor():
    doors = d.doors(drawn(1, 1.0, NOT_PRINTED), drawn(2, 2.05, NOT_PRINTED, wall="Q", x=6.5))
    assert listing.as_drawn(listing.works([storey(three_on_the_right(), doors, ("Store", "Garage"))], {}))[0].startswith("2 inside doors: ")


def test_what_stands_by_the_old_plan_makes_up_each_length_of_either_list():
    """An altered floor, and the store alone is theirs. P, of a type of its own, is parted: 2.0 m of its 6.0. Q, between the store and the garage, is theirs whole;
    U and V are of the rest whole. Of every wall the first 0.5 m stand, the next 0.5 m are not clear, and the rest is new."""
    of = storey(three_on_the_right(), None, ("Kitchen", "Utility", "Garage"), types=TypesSaid("2027-01-01T09:00:00+00:00", (("S1", "framed", ("P",)),)))
    walls = [w for w in hh.hold([of.reading]).model.walls.values()]
    old = ow.OldWalls(ow.Source("old.pdf", 1, "the old plan"), "", tuple(
        (w.face_a, w.face_b, (WallPart(0.0, 0.5, "stands"), WallPart(0.5, 1.0, "not clear"), WallPart(1.0, w.length, "new"))) for w in walls))
    of = replace(of, reading=replace(of.reading, old=old))
    got = listing.draft([of], listing.works([of], {}), all_new=False)
    mine, rest = ({x.line.what.partition(",")[0]: x.line for x in lines if x.line.item == li.INSIDE_WALL} for lines in (got.lines, got.not_theirs))
    for x in (*mine.values(), *rest.values()):
        assert x.of_it.stands + x.of_it.new + x.of_it.unclear == pytest.approx(x.quantity, abs=0.001)
    told = [x["type S1"].of_it for x in (mine, rest)]         # P is parted at 2.0 m, and each list has the old plan's word on its own metres
    assert [(round(x.stands, 2), round(x.unclear, 2), round(x.new, 2)) for x in told] == [(0.5, 0.5, 1.0), (0.0, 0.0, 4.0)]
    assert mine["type not given"].of_it.stands == pytest.approx(0.5) and rest["type not given"].of_it.stands == pytest.approx(1.0)
    assert all("counted as new" in x.how for x in (mine["type not given"], rest["type not given"]))


# ---- a floor that is not theirs, and what a person is asked -------------------------------------------------------------------------------------

def not_theirs(st=F):
    return listing.Storey(st, None, "You said so.", "P-2, page 1", is_theirs=False)


def test_a_floor_that_is_not_theirs_is_named_as_that_and_never_as_not_measured():
    got = drafted(storey(d.ground()), not_theirs(), storey(d.upper(), st=SECOND))
    assert not any(x.storey == F for x in got.not_measured) and {x.line.storey for x in got.lines} == {G, SECOND, li.HOUSE}
    x, = (x for x in got.lines if x.line.storey == li.HOUSE and x.line.item == li.FLOOR)
    assert x.description == "Floor, area to finish: total of your part of the house" and "the First floor is not in it: it is not your work" in x.how
    ceilings = [x for x in got.lines if (x.line.storey, x.line.item) == (G, li.CEILING) and not x.is_total]
    assert ceilings and all("the floor above is not your work, and was not read" in x.how and "not measured" not in x.how for x in ceilings)


def test_the_third_stop_puts_no_place_that_bears_on_the_rest_alone():
    """Of the ceilings that of the store is not asked about. Nothing else goes, and where all of it is theirs all is asked."""
    of = [storey(three_on_the_right(), None, out) for out in (None, ("Store",))]
    works = listing.works(of[:1], {})
    floors = scope.floors_of({G: works[0].both[0]}, {G: {scope.NOT_YOURS: of[1].part}})
    whole, mine = (money.doubts(works, work.kept(()), x) for x in (None, floors))
    ceiling, its = (next(x for x in found if x.question == "ceiling") for found in (whole, mine))
    assert set(ceiling.places) - set(its.places) == {f"ceiling|{G}|R3"} and not set(its.places) - set(ceiling.places)
    assert money.doubts(works, work.kept(()), {}) == whole


def test_two_notes_that_are_of_the_whole_floor_say_so():
    a = missing("an empty space of 17.40 m2 at (6.50, 3.00) is no room: a room or a shaft not held?")
    was, now = (large_gap.notes(listing.works([storey(a)], {}), x) for x in ((), (G,)))
    assert "m2 of floor there." in was[0] and "m2 of floor there, of the whole floor, rooms that are not yours too." in now[0]
    done = listing.works([storey(three_on_the_right(), d.doors(drawn(1, 1.0, NOT_PRINTED)))], {})
    assert listing.as_drawn(done)[0].endswith("is as drawn.") and listing.as_drawn(done, in_part=True)[0].endswith("is as drawn, of the whole floor, rooms that are not yours too.")


def test_a_floor_said_not_to_be_theirs_gives_the_same_lines_at_the_first_stop_and_at_the_second():
    """Room by room, or as a whole floor."""
    every = ("Landing", "Bathroom", "Bedroom 1", "Bedroom 2")
    second = drafted(storey(d.ground()), storey(d.upper(), None, every, F), storey(d.upper(), st=SECOND))
    first = drafted(storey(d.ground()), not_theirs(), storey(d.upper(), st=SECOND))
    assert {x.line.storey for x in second.not_theirs} == {F} and {x.line.item for x in second.not_theirs} >= {li.OUTSIDE_WALL, li.ROUND, li.FLOOR}
    both = [{(x.line.storey, x.line.item, x.description): round(x.line.quantity, 6) for x in got.lines} for got in (first, second)]
    assert both[0] == both[1]
