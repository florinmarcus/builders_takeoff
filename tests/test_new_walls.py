"""W1.589: one total of the new inside walls, whatever their type and section (design: architecture/design/wall-types.md, "The new walls together"). Every house
is drawn and every size invented."""
from __future__ import annotations

import random
from dataclasses import replace

import pytest

from bim.bimmodel import Basis, WallPart
from bim.joblist import held as hh
from bim.joblist import lines as li
from bim.joblist import old_walls as ow
from bim.joblist.doubts import NEW_WALLS
from bim.joblist.old_work import KINDS
from bim.joblist.scope import PartSaid, place
from bim.joblist.wall_types import SCREEN, STANDS
from bim.run import by_type, listing, old_work, part
from bim.run.question import AtFloor
from tests import joblist_house as d
from tests.test_joblist_answers import random_house
from tests.test_parted_walls import HIGH, INSIDE, QUESTION, asked_of, said, some_types
from tests.test_run_parts import F, G
from tests.test_shared_sides import AT

NEW, OURS = {*NEW_WALLS.values()}, {*INSIDE}


def drafted(*of, all_new=True):
    of = list(of)
    return listing.draft(of, listing.works(of, {}), all_new=all_new)


def floor(types=None, st=G, ground=None, **more):
    return listing.Storey(st, hh.Reading(st, ground or d.ground(), d.doors(), 50, "P-1", seen=(HIGH,), types=types), **more)


def together(draft):
    """The totals of the new walls, by floor and by what they measure."""
    back = {new: item for item, new in NEW_WALLS.items()}
    return {(x.line.storey, back[x.line.item]): x for x in draft.lines if x.line.item in NEW}


def metres(words, of):
    """What a line says in its own words."""
    return float(words.partition(of)[0].rsplit(" ", 2)[-2]) if of in words else 0.0


@pytest.mark.parametrize("seed", range(300))
def test_total_and_screens_and_what_stands_make_the_length_of_inside_walls_in_the_lines_own_words(seed):
    """With a part of the job in a third of them."""
    by = random.Random(seed)
    (readings, _), _ = random_house(by)
    of = []
    for r in readings:
        r = replace(r, seen=(HIGH,))
        types, more = some_types(by, asked_of(r)) if by.random() < 0.8 else {}, {}
        if seed % 3 == 0:
            rooms = [x for x in hh.hold([r]).model.rooms.values() if hh.is_listed(x)]
            gone = {x.id for x in rooms if by.random() < 0.4}
            more = {"told": {"not_mine": PartSaid(tuple(place(x) for x in rooms if x.id in gone), tuple(place(x) for x in rooms if x.id not in gone))}}
        of.append(listing.Storey(r.storey, replace(r, types=by_type.taken({**AT, "types": types}, r.storey, asked_of(r)) if types else None), **more))
    got = drafted(*of, all_new=bool(seed % 2))
    totals, lines = together(got), [x.line for x in got.lines if x.line.item in OURS]
    spoken = {x.storey for x in lines if x.item == li.INSIDE_WALL and x.typed}
    assert {st for st, _ in totals} - {li.HOUSE} == {x.storey for x in lines if x.storey in spoken and x.made not in (SCREEN, STANDS)}
    for (st, item), x in totals.items():
        on = spoken if st == li.HOUSE else {st}
        mine = [y for y in lines if y.storey in on and y.item == item]
        new = [y for y in mine if y.made not in (SCREEN, STANDS)]
        assert x.line.quantity == pytest.approx(sum(y.quantity for y in new), abs=1e-6)
        assert metres(x.how, f"{x.line.unit} of it ha") == pytest.approx(sum(y.quantity for y in new if not y.typed), abs=0.006)
        if item == li.INSIDE_WALL:
            told = metres(x.how, "m of glazed screen") + metres(x.how, "m that stand already")
            assert x.line.quantity + told == pytest.approx(sum(y.quantity for y in mine), abs=0.011)
        assert {*x.line.doubts} == {z for y in new for z in y.doubts} and not x.line.own       # each once, and none of its own


def test_it_stands_before_the_sections_and_is_in_none():
    got = drafted(floor(said({"S1": {"walls": [QUESTION["inside_walls"][0]["place"]], "made": "framed"}})))
    first, *rest = got.groups
    assert first.title == "The new inside walls together" and [x.ref for x in first.lines] == ["T.1", "T.2", "T.3"] and {x.line.item for x in first.lines} == NEW
    assert not any(x.line.item in NEW for g in rest for x in g.lines) and "do not add it to them" in first.items[0][0].note
    assert [x.description for x in first.lines][0] == "New inside walls, length: total of the storey"


def test_where_nobody_gave_a_type_the_draft_is_the_one_it_was():
    got = drafted(floor(), floor(st=F, ground=d.upper()))
    assert not together(got) and not any("glass may be in it" in x.how for x in got.lines)
    only_none = drafted(floor(said({SCREEN: "none"})))
    assert not together(only_none)                            # a word on glass alone says nothing of what is new


def test_the_houses_total_names_the_floor_of_which_nobody_said_a_word():
    one = said({"S1": {"walls": [QUESTION["inside_walls"][0]["place"]]}})
    x = together(drafted(floor(one), floor(st=F, ground=d.upper())))[li.HOUSE, li.INSIDE_WALL]
    assert x.description.endswith("without First floor") and "the First floor is not in it: nobody said there which walls are new" in x.how
    alone = together(drafted(floor(one)))
    assert {st for st, _ in alone} == {G}                     # one floor: its own total is the house's


def test_a_floor_where_all_of_it_stands_lacks_nothing():
    """The ground floor has no new wall, and a person said so: the house's total is whole."""
    every = said({STANDS: {"walls": [x["place"] for x in QUESTION["inside_walls"]]}})
    up = floor(st=F, ground=d.upper())
    q = asked_of(up.reading)
    other = replace(up, reading=replace(up.reading, types=by_type.taken({**AT, "types": {"S1": {"walls": [q["inside_walls"][0]["place"]]}}}, F, q)))
    got = together(drafted(floor(every), other))
    assert G not in {st for st, _ in got} and "without" not in got[li.HOUSE, li.INSIDE_WALL].description
    assert "m that stand already" in got[li.HOUSE, li.INSIDE_WALL].how


def test_in_a_job_that_is_not_all_new_it_is_in_doubt_until_every_metre_was_spoken_of():
    places = [x["place"] for x in QUESTION["inside_walls"]]
    some, every = said({"S1": {"walls": places[:1]}}), said({"S1": {"walls": places[:1]}, STANDS: {"walls": places[1:]}})
    was, now = (together(drafted(floor(x), all_new=False))[G, li.INSIDE_WALL] for x in (some, every))
    assert any(y.kind == "some_there" for y in was.line.doubts) and was.state == "In doubt"
    assert not any(y.kind == "some_there" for y in now.line.doubts) and "no type given" not in now.how
    typed = together(drafted(floor(said({"S1": {"walls": places}})), all_new=False))[G, li.INSIDE_WALL]
    assert typed.state == "In doubt"                          # a type does not say that a wall is new
    none = drafted(floor(said({STANDS: "none"})), all_new=False)
    new = together(none)[G, li.INSIDE_WALL]                   # that none stands makes all of it new, type or not
    assert new.line.quantity == pytest.approx(10.1, abs=0.05) and not any(y.kind == "some_there" for y in new.line.doubts)
    assert any(y.kind == "some_there" for x in none.lines if x.line.item == li.FLOOR for y in x.line.doubts)                       # the floors are as they were


def test_what_the_old_plan_says_stands_makes_the_total_a_question():
    """All of the ground floor's inside walls stand by the old plan, and a person gave them a type and not a word that they stand."""
    r = floor(said({"S1": {"walls": [x["place"] for x in QUESTION["inside_walls"]]}})).reading
    walls = hh.hold([r]).model.walls.values()
    r = replace(r, old=ow.OldWalls(ow.Source("old.pdf", 1, "the old plan"), "", tuple((w.face_a, w.face_b, (WallPart(0.0, w.length, "stands"),)) for w in walls)))
    got = drafted(listing.Storey(G, r), all_new=False)
    for x in together(got).values():
        assert x.state == "In doubt" and "m of it on the Ground floor stand already" in x.how
    assert sum("Which holds?" in c.text for c in got.causes) == 1


def test_a_type_settles_nothing_that_the_old_plan_leaves_open():
    """Every wall typed, and a person said which stand. The old plan is not clear of half of each: the lines with a price stay in doubt."""
    p = [x["place"] for x in QUESTION["inside_walls"]]
    for types in ({"S1": {"walls": p}}, {"S1": {"walls": p[1:]}, STANDS: {"walls": p[:1]}}, {"S1": {"walls": p}, STANDS: "none"}):
        r = floor(said(types)).reading
        walls = hh.hold([r]).model.walls.values()
        r = replace(r, old=ow.OldWalls(ow.Source("old.pdf", 1, "the old plan"), "",
                                       tuple((w.face_a, w.face_b, (WallPart(0.0, w.length / 2, "new"), WallPart(w.length / 2, w.length, "not clear"))) for w in walls)))
        got = drafted(listing.Storey(G, r), all_new=False)
        priced = [x for x in got.lines if x.line.item in OURS and "S1" in x.line.what]
        assert len(priced) == 3 and all(any(y.kind == "some_there" for y in x.line.doubts) for x in priced) and together(got)[G, li.INSIDE_WALL].state == "In doubt"


def test_the_viewers_file_lights_the_new_walls_for_it_and_none_that_stands():
    from tests.test_viewer_scene import fits, made
    p = [x["place"] for x in QUESTION["inside_walls"]]
    file = made(floor(said({"S1": {"walls": p[:1]}, STANDS: {"walls": p[1:2]}})))[0]
    fits(file)
    of = {x["id"]: set(x["things"]) for x in file["lines"]}
    stands = next(set(x["things"]) for x in file["lines"] if STANDS in x["text"])
    assert of["T.1"] and stands and not of["T.1"] & stands and "every type" in next(x["how"] for x in file["lines"] if x["id"] == "T.1")


def two_floors(high_up=True, types_up=True):
    """A type on each floor; upstairs there may be no height, or no word."""
    up = floor(st=F, ground=d.upper())
    q = asked_of(up.reading)
    types = by_type.taken({**AT, "types": {"S1": {"walls": [x["place"] for x in q["inside_walls"]]}}}, F, q) if types_up else None
    return floor(said({"S1": {"walls": [QUESTION["inside_walls"][0]["place"]]}})), replace(up, reading=replace(up.reading, types=types, seen=(HIGH,) if high_up else ()))


def test_an_area_of_the_house_names_the_floor_that_has_no_height():
    """Its length is whole, and its areas are the ground floor's alone."""
    got = together(drafted(*two_floors(high_up=False)))
    assert not got[li.HOUSE, li.INSIDE_WALL].line.without
    for item in INSIDE[1:]:
        x = got[li.HOUSE, item]
        assert x.line.without == (F,) and x.description.endswith("without First floor") and "the First floor is not in it: no new wall there has a height" in x.how
    assert not any(x.line.without for x in together(drafted(*two_floors())).values())


def test_the_viewer_lights_no_wall_of_a_floor_that_the_total_lacks():
    from tests.test_viewer_scene import made
    for types_up in (False, True):
        file, got, _ = made(*two_floors(types_up=types_up))
        house = {x.ref for x in got.lines if x.line.item in NEW and x.line.storey == li.HOUSE}
        on = {t["floor"] for x in file["lines"] if x["id"] in house for t in file["things"] if t["id"] in x["things"]}
        assert len(house) == 3 and len(on) == 1 + types_up


@pytest.mark.parametrize("seed", range(60))
def test_both_answers_of_an_altered_house_are_each_as_it_is_alone(seed):
    """What the work is on floors and ceilings (W1.569), and which walls are of what type, a screen or stand: given together, no line of the one is moved by
    the other, neither its number nor its words nor how far to trust it."""
    by = random.Random(seed)
    (readings, _), _ = random_house(by)
    plain, walls, rooms, both = ([] for _ in range(4))
    for r in (replace(r, seen=(HIGH,)) for r in readings):
        q = asked_of(r)
        types = {**some_types(by, q), **({STANDS: {"walls": "all others"}} if by.random() < 0.5 else {})}
        typed = replace(r, types=said(types, q) if types else None)
        places = [x["place"] for x in old_work.asked({"rooms": part.seen(hh.hold([r]), r.storey)}, AtFloor(r.storey, all_new=False)).get("rooms", ())]
        answer = {k: by.choice([by.choice(KINDS), {p: by.choice([*KINDS, "unknown"]) for p in places}]) for k in ("ceiling", "floor")} if places else None
        told = {"old_work": old_work.taken({**AT, "old_work": answer}, r.storey, old_work.asked({"rooms": part.seen(hh.hold([r]), r.storey)},
                                                                                                  AtFloor(r.storey, all_new=False)))} if answer else {}
        plain.append(listing.Storey(r.storey, r))
        walls.append(listing.Storey(r.storey, typed))
        rooms.append(listing.Storey(r.storey, r, told=told))
        both.append(listing.Storey(r.storey, typed, told=told))

    def lines(of):
        got = drafted(*of, all_new=False)
        return [[(x.storey, x.description, x.line.quantity, x.line.how, x.state) for x in where if (x.line.item in (li.FLOOR, li.CEILING)) is of_rooms]
                for where in (got.lines, got.aside) for of_rooms in (False, True)]
    (w_lines, _, w_aside, _), (_, r_lines, _, r_aside), now = lines(walls), lines(rooms), lines(both)
    assert now == [w_lines, r_lines, w_aside, r_aside]
    if seed == 0:
        assert lines(plain) != now
