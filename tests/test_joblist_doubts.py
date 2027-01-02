"""What a doubt does to the list (W1.280; architecture/design/quantities.md, "Doubts"). The house is drawn in `joblist_house.py`; numbers by hand."""
from __future__ import annotations

import random
from dataclasses import replace

import pytest

from bim.bimmodel import Basis, Source, Value
from bim.joblist import asks as ak
from bim.joblist import by_eye as eye
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs
from bim.joblist import places as pl
from bim.joblist.compare import _near, compare, doors_apart, pair_rooms
from bim.joblist.doubts import KINDS, Doubt, as_data, of_reader, text
from tests import joblist_house as d

SEEN = Source("S-1", 1, "read by eye: a section")
G, F, OPEN = "Ground floor", "First floor", "Kitchen + Dining Room (one open space)"
IN_THE_WALL = d.door(1, "P", (5.05, 3.0))
NO_WIDTH = d.door(1, "P", (5.05, 3.0), mark=None, hole_w=[None, "missing"], leaf_w=[None, "missing"])
SWING = {"outside": [{"id": "K1", "wall": "E", "at": [8.15, 3.0]}], "doors": [], "places": {"K1": {"at": [8.15, 3.0], "leaves": 1}}}


def one(a=None, doors=None, seen=(), asks=()):
    """The ground floor alone: no stair is looked for, so nothing is in doubt but what the case adds."""
    return h.hold([h.Reading(G, a or d.ground(), doors or d.doors(), 50, "P-1", seen=tuple(seen))], asks)


def house(a=None, u=None, doors=None, seen_g=(), seen_f=(), asks=()):
    return h.hold([h.Reading(G, a or d.ground(), doors or d.doors(), 50, "P-1", seen=tuple(seen_g)), h.Reading(F, u or d.upper(), d.doors(), 50, "P-1", seen=tuple(seen_f))], asks)


def changed(**more):
    return {**d.ground(), **more}


def printed(a, *texts):
    a["unsure_texts"] = [{"text": t, "box": [*d.at(x - 0.1, y + 0.1), *d.at(x + 0.1, y - 0.1)]} for t, x, y in texts]
    return a


def asked(cause, *elements):
    return [{"id": "Q1", "cause": cause, "elements": list(elements)}]


def in_doubt(held, st=G):
    """The lines of a storey that are a question, but for the ceilings nobody drew flat."""
    return {(x.item, x.what) for x in li.lines(held) if x.storey == st and x.basis is Basis.ASSUMED and x.item != li.CEILING}


def get(lines, st, item, what):
    return next(x for x in lines if (x.storey, x.item, x.what) == (st, item, what))


def ask(n, kind, meanwhile, answer=None, **more):
    return ak.Ask(n, kind, f"Question {n}?", {c: f"answer: {c}" for c in ak.CHOICES[kind]}, meanwhile, answer=answer, **more)


SKIRT, FLOORS = li.PERIMETER, li.FLOOR
ALL = li.TOTAL
BOTH_SIDES = {(SKIRT, OPEN), (SKIRT, "Garage"), (SKIRT, ALL)}
DOORWAYS = (li.DOORWAY, "all")


# ---- the table ----------------------------------------------------------------------------------------------

def test_a_plain_house_has_no_line_in_doubt():
    assert in_doubt(one()) == set()


def test_every_doubt_held_is_a_kind_of_the_table_and_a_question_in_the_bim_model():
    held = house(printed(d.ground(), ("Lift", 6.5, 3.0), ("Store", 1.0, 1.0)), doors=d.doors(NO_WIDTH))
    assert {x.kind for x in held.doubts} <= set(KINDS) and {x.text for x in held.doubts} <= {q.cause for q in held.model.questions.values()}


# Said apart from the code, by hand. f floor, c ceiling, s skirting; i, o inside and outside doors; w inside walls, e outside walls, r round the outside;
# h the walls of a room, g and n one side of the inside walls with and less their openings, d the floor in the doorways, u windows.
# After "+": more of it may be there, so its total is in doubt. "waits": the number stands until the answer.
CHANGES = """level +h status - some_there fcshiowergndu new_by_you wgn boarded - finish - type - stair +fch said_walls +hs said_ceiling +c said_part +c said_open c no_floor f round_it csh under_it c open_plan - no_name - words - screen - no_effect -
    scrap +fc side fcsh joined fcsh stair_beside fcsh stair_in fcsh stair_off f stair_more fcsh no_stair +fcsh lift_in fcsh void_in fcsh walked fcsh hole_lost fcsh floor_hole fs open_above c ceiling_hole c all_hole f all_open c+h ceiling ch slopes c+h drop chgn
    two_parts fcsh at_hole s at_screen s units s windows_in h doors_in hn room_lost +fcsh no_rooms +fcsh space wergn+fcsh unfilled +fc no_ring er ring_bodies er+fc runs_in +wgn beside +fcsher faces_out wgn roof_behind er open_end wegnsh end_lost sh+wegn not_new fcshwergnd wall_head gn wall_wait gn wall_side gn wall_two gn wall_door gn inside_wall_lost fcsh+wgn
    outside_wall_lost fcsh+er wall_out fcsh reader fcshwergnd room_right fcsh size_walls wergnd size_inside wgnd door iosnhd schedule iosnhd way snh window uh no_height uh window_lost h+u opening_lost sh+uo openings_asked +uo windows_asked +u no_width iosnhd inside_door_lost sh+idn outside_door_lost snh+o door_lost sh+iodn door_out snh lift_door sh+n
    two_doors iosnhd two_wide snhd walls_go_on -
    lone_door i lone_door_out - one_space fcsh slope_said - screen_door - door_in_front +i door_before_way +i door_said i lone_wide -
    ask_skirting waits:s ask_apart waits:fcsh ask_split waits:fcsh ask_parted fcsh ask_ceiling ch
    differ fcshiowergndu second fcshiowergndu only_second fcshiowergndu looked fcshiowergndu"""


def test_the_table_is_as_said_by_hand():
    letter = dict(zip((FLOORS, li.CEILING, SKIRT, li.INSIDE_DOOR, li.OUTSIDE_DOOR, li.INSIDE_WALL, li.OUTSIDE_WALL, li.ROUND, li.ROOM_WALLS, li.WALL_GROSS, li.WALL_NET, li.DOORWAY, li.WINDOW), "fcsiowerhgndu", strict=True))
    want = {k.replace("ask_", "ask "): v for k, v in zip(CHANGES.split()[::2], CHANGES.split()[1::2], strict=True)}
    assert set(want) == set(KINDS)
    for kind, said in want.items():
        now, _, more = said.removeprefix("waits:").strip("-").partition("+")
        k = KINDS[kind]
        assert ({letter[x] for x in k.changes}, {letter[x] for x in k.adds}, k.guess) == (set(now), set(more), not said.startswith("waits")), kind


@pytest.mark.parametrize("kind", sorted(KINDS))
def test_only_the_table_says_what_a_kind_changes(kind):
    k = KINDS[kind]
    for x in li.lines(one()):
        now = replace(x, known=Basis.CALCULATED, doubts=(Doubt(kind, G, "Hm?"),))
        assert now.clear is (x.item not in (*k.changes, *k.adds) or not k.guess)      # one that waits for an answer is told by its number


# Said apart from the code: the kinds that stand on no line, and why. A new kind that names no line fails here.
NO_LINE = {"status": "asked once, of the whole job", "finish": "asked once, of the whole job", "no_effect": "it asks nothing",
           "boarded": "on the inside face of the outside walls alone, a line told out of finished ones (tests/test_linings.py)"}
NEEDS_HEIGHT = {"level"}                                      # it doubts the room walls alone, which have no line until a height is given


def lost(held):
    """The kinds held that stand on no line and on no total. Every doubt on a line is one held, on its own storey's lines or a total, of a kind that names the line's item."""
    got = li.lines(held)
    for x in got:
        for doubt in (*x.doubts, *x.own):
            k = KINDS[doubt.kind]
            assert doubt in held.doubts and x.item in (*k.changes, *k.adds, *k.named_on) and (x.storey in (doubt.storey, li.HOUSE))
    return {doubt.kind for doubt in held.doubts if not any(doubt in (*x.doubts, *x.own) for x in got)}


@pytest.mark.parametrize("kind", sorted(KINDS))
def test_every_kind_of_doubt_stands_on_a_line_or_a_total(kind):
    held = rich(eye.Height(2.4, SEEN))
    held.doubts += [Doubt(kind, st, f"Hm, {st}?") for st in (G, F)]
    on = {st for st in (G, F) for x in li.lines(held) if any(y.text == f"Hm, {st}?" for y in (*x.doubts, *x.own))}
    assert on == (set() if kind in NO_LINE else {G, F})
    assert lost(held) <= set(NO_LINE)


def test_a_glass_screen_on_a_storey_with_no_inside_wall_is_named_on_the_outside_walls():
    a = changed(glass=[{"id": "S1", "what": "glass screen"}])
    a["walls"] = {i: w for i, w in a["walls"].items() if w["external"]}
    held = one(a)
    assert "screen" in kinds(held) and "screen" not in lost(held)


@pytest.mark.parametrize(("cause", "kind"), [
    ("G1, an open line: where does it stand?", "joined"), ("a side of the outline is a line code drew: what stands there?", "side"), ("G1, a wall's end that stands open, no wall ahead: what stands there?", "open_end"),
    ("an empty space of 3.20 m2 at (3.00, 2.00) is no room: a shaft?", "space"), ("about 4.3 m2 at (1.00, 2.00) is held as no room; is a wall missed there?", "space"),
    ("ceiling height not printed or not told for this room", None), ("what nobody foresaw", "reader")])
def test_a_question_of_the_reading_is_turned_into_a_kind(cause, kind):
    assert of_reader(cause)[0] == kind


def no_stair(a=None):
    """The floor lines of a storey over another, with no stair held on it: which of them ask for the stair."""
    got = {x.what: x.questions for x in li.lines(house(u=a or d.upper())) if (x.storey, x.item) == (F, FLOORS)}
    return {what for what, said in got.items() if text("stair_in") in said}, {what for what, said in got.items() if text("no_stair") in said}


def nameless(a, **more):
    """The landing, with nothing that says what it is."""
    a["rooms"]["R1"] |= {"is": "room", "names": ["Living Room"], **more}
    return a


def test_a_stair_not_held_is_asked_of_the_hall_alone():
    assert no_stair() == ({"Landing", ALL}, set())
    assert no_stair(nameless(d.upper(), **{"is": "corridor"})) == ({"Living Room", ALL}, set())


def test_the_room_whose_words_name_the_stair_comes_before_the_hall():
    a = d.upper()
    a["unsure_texts"] = [{"text": "Stair", "box": [*d.at(6.0, 3.1), *d.at(6.2, 3.0)]}]
    assert no_stair(a) == ({"Bathroom", ALL}, set())


@pytest.mark.parametrize(("name", "want"), [("Hall", "Hall"), ("LANDING", "LANDING"), ("Stairs", "Stairs")])
def test_a_room_whose_printed_name_says_hall_or_stair_is_asked_whatever_its_label(name, want):
    assert no_stair(nameless(d.upper(), names=[name])) == ({want, ALL}, set())


def test_a_room_labelled_a_stair_and_still_counted_as_floor_is_asked_before_the_hall():
    a = d.upper()
    a["rooms"]["R2"]["is"] = "stair"
    assert no_stair(a) == ({"Bathroom", ALL}, set()) and no_stair(nameless(a)) == ({"Bathroom", ALL}, set())


@pytest.mark.parametrize("label", ["shaft", "lift", "void"])
def test_only_a_stair_is_the_stair(label):
    def with_one(what):
        a = d.upper()
        a["rooms"]["R2"] |= {"is": what, "ceiling": "none"}
        return a
    assert no_stair(with_one(label)) == ({"Landing", ALL}, set()) and no_stair(with_one("stair")) == (set(), set())


def test_with_no_hall_and_no_word_only_the_total_is_in_doubt_and_the_ceiling_total_below():
    """A stair in a living room with no word, on a storey with no hall: the room's own line says nothing, a known limit."""
    assert no_stair(nameless(d.upper())) == (set(), {ALL})
    below = {x.what for x in li.lines(house(u=nameless(d.upper()))) if (x.storey, x.item) == (G, li.CEILING) and text("open_above") in x.questions}
    assert below == {ALL}


def test_a_storey_with_no_room_is_asked_for_its_rooms_and_not_for_its_stair():
    held = house(u={**d.upper(), "rooms": {}, "names_read": [], "questions": []})
    assert "no_rooms" in {x.kind for x in held.doubts} and "no_stair" not in {x.kind for x in held.doubts}


def test_a_question_of_the_reading_we_do_not_know_may_change_the_room_and_the_inside_walls():
    got = in_doubt(one(changed(questions=asked("What nobody foresaw?", "RG3"))))
    assert got == {(FLOORS, "Garage"), (SKIRT, "Garage"), (FLOORS, ALL), (SKIRT, ALL), (li.INSIDE_WALL, "60 to 120 mm thick")}       # it names a room and no wall: no doubt of the length round the house (W1.516)


def test_the_ids_of_the_reading_are_said_in_words():
    a = changed(questions=asked("RG3 is 17.40 m2, beside RG2, W9 and G7: a wall missed?", "RG3"))
    a["walls"]["P"]["id"], a["rooms"]["R2"]["names"] = "W9", []
    assert any(x.text == "Garage is 17.40 m2, beside a space with no name, a wall and a place on the plan: a wall missed?" for x in one(a).doubts)


# ---- what is found, or may be there, and is not held ----------------------------------------------------------

LOST = {"mark": "D9", "hole": [1.0, 2.1]}


@pytest.mark.parametrize(("doors", "more"), [
    ({"doors": [], "outside": [], "not_held": [{"id": "D7", "mark": "D7", "wall": "P", "at": [5.05, 3.0], "rule": "x"}]}, set()),
    ({"doors": [], "outside": [], "said": {"D7": "lift door"}, "places": {"D7": {"wall": "P", "at": [5.05, 3.0]}}}, set()),
    ({"doors": [], "outside": [], "said": {"D7": "outside door or window"}, "places": {"D7": {"wall": "P", "at": [5.05, 3.0]}}}, set()),
    ({"doors": [], "outside": [], "loose_tags": [{**LOST, "at": [5.05, 3.0]}]}, set()),
    ({"doors": [], "outside": [], "loose_swings": [{"id": "K1", "at": [5.05, 3.0]}]}, set()),
    (d.doors(d.door(1, "Z", (5.05, 3.0))), set()),
    (d.doors(d.door(1, "P", (5.05, 3.0), 9.0)), set()),
    (d.doors(NO_WIDTH), {(li.INSIDE_DOOR, "single leaf width not read, 2040 mm high")}),
    (d.doors(d.door(1, "P", (5.05, 3.0), doubts=["no swing is drawn"])), {(li.INSIDE_DOOR, "single leaf 826 x 2040 mm"), DOORWAYS}),
    (d.doors(d.door(1, "P", (5.05, 3.0), kind="opening", leaf="not said", leaf_w=None, leaf_h=None, doubts=["the wall is drawn right through"])), set())])
def test_a_door_that_may_be_there_doubts_the_skirting_on_both_sides(doors, more):
    want = {x for x in BOTH_SIDES if NO_WIDTH not in doors["doors"] or x[1] == ALL}   # with no width the two rooms have no skirting line at all
    assert in_doubt(one(doors=doors)) == want | more


@pytest.mark.parametrize(("more", "asked"), [
    ({}, 1),
    ({"loose_tags": [{**LOST, "at": [5.05, 3.7]}]}, 0),                                    # its tag asks already
    ({"loose_tags": [{**LOST, "at": [5.05, 3.8]}]}, 1),                                    # another door's tag, over 0.75 m off
    ({"not_held": [{"id": "D7", "mark": "D7", "wall": "P", "at": [5.05, 3.3], "rule": "x"}]}, 0),
    ({"said": {"K2": "outside door or window"}, "places": {"K2": {"wall": "P", "at": [5.05, 2.6]}}}, 0),
    ({"doors": [d.door(1, "P", (5.05, 3.5), 0.8, doubts=["two tags"])]}, 1),               # a door held beside it, itself in doubt, asks nothing about this one
    ({"loose_swings": [{"id": "K1", "at": [5.05, 3.0]}, {"id": "K1", "at": [5.05, 3.4]}]}, 1),
    ({"loose_swings": [{"id": "K1", "at": [5.05, 3.0]}, {"id": "K2", "at": [5.05, 4.5]}]}, 2)])
def test_a_swing_in_no_wall_is_asked_once_and_not_where_a_lost_door_is_asked_about(more, asked):
    held = one(doors={**d.doors(), "loose_swings": [{"id": "K1", "at": [5.05, 3.0]}], **more})
    got = [x for x in held.doubts if "swing is drawn here" in x.text]
    assert len(got) == asked and all(x.kind == "inside_door_lost" and len(x.about) == 2 for x in got)
    assert not got or got[0].at == (5.05, 3.0)


@pytest.mark.parametrize(("y", "asked"), [(3.6, 0), (3.8, 1)])
def test_a_swing_near_a_tag_held_as_a_door_in_an_outside_wall_is_not_asked_twice(y, asked):
    held = one(doors=d.doors(loose=[{**LOST, "at": [8.9, 3.0]}]) | {"loose_swings": [{"id": "K1", "at": [8.9, y]}]})
    assert len(held.model.openings) == 1 and sum("swing is drawn here" in x.text for x in held.doubts) == asked


@pytest.mark.parametrize("doors", [
    SWING, {"doors": [], "outside": [{**LOST, "id": "K1", "wall": "E", "at": [8.15, 3.0], "hole": [None, None]}]}, {"doors": [], "outside": [], "loose_tags": [{**LOST, "at": [8.9, 3.0], "hole": [None, None]}]}])
def test_an_outside_door_with_no_size_doubts_the_room_behind_it(doors):
    held = one(doors=doors)                                   # one held with no width leaves the garage no line at all
    assert not any(x.clear for x in li.lines(held) if x.item == SKIRT and x.what in ("Garage", ALL))
    assert next(x for x in li.lines(held) if x.what == OPEN and x.item == SKIRT).clear


def test_a_tag_with_no_place_doubts_every_door_and_the_skirting_of_the_storey():
    got = in_doubt(one(doors={**d.doors(IN_THE_WALL), "tags_with_no_door": ["D9"]}))
    assert got == {(li.INSIDE_DOOR, "single leaf 826 x 2040 mm"), DOORWAYS, (SKIRT, ALL)}


@pytest.mark.parametrize(("a", "want"), [
    (changed(not_held=[{"id": "RG9", "what": "room", "names": ["Store"], "rule": "x", "message": "It lies over another."}]), {(FLOORS, ALL), (SKIRT, ALL)}),
    (changed(not_held=[{"id": "X", "what": "wall", "rule": "x", "message": "Too thin."}]), {(FLOORS, ALL), (SKIRT, ALL), (li.INSIDE_WALL, "60 to 120 mm thick")}),
    (changed(questions=asked("P: a wall's end that stands open, 0.4 m: what stands there?", "P")), {*BOTH_SIDES, (li.INSIDE_WALL, "60 to 120 mm thick")}),
    (changed(questions=asked("an empty space of 3.20 m2 at (3.00, 2.00) is no room", "P")), {*BOTH_SIDES, (FLOORS, ALL), (li.INSIDE_WALL, "60 to 120 mm thick")}),
    (printed(d.ground(), ("Stair", 12.0, 3.0)), {(FLOORS, ALL), (SKIRT, ALL)})])
def test_what_is_found_and_not_held_doubts_the_totals_it_would_add_to(a, want):
    assert in_doubt(one(a)) == want


def test_a_doubt_goes_out_as_data_with_what_it_names_its_place_and_how_much_may_be_missing():
    """Of a room not held its m2 as read, and of a floor not filled what is not, 48.0 less 30.6 m2; a space between walls has its place and its rough size. No word of a doubt goes with it."""
    a = no_garage()
    a["not_held"] = [{"id": "RG9", "what": "room", "names": ["Store"], "rule": "x", "message": "It lies over another.", "outline_m2": 3.2}]
    a["questions"] = asked("an empty space of 3.20 m2 at (3.00, 2.00) is no room", "P")
    held = one(a)
    out = as_data(held.doubts)
    of = {x["kind"]: x for x in out}
    assert len(out) == len(held.doubts) and all(x.keys() == {"kind", "storey", "names", "whole_storey", "at", "m2", "settled"} for x in out)
    assert of["room_lost"] == {"kind": "room_lost", "storey": G, "names": [], "whole_storey": False, "at": None, "m2": 3.2, "settled": False}
    assert round(of["unfilled"]["m2"], 1) == 17.4 and (of["space"]["at"], of["space"]["m2"]) == ([3.0, 2.0], 3.2) and held.ids[G, "P"] in of["space"]["names"]
    assert "Store" not in str(out)


def test_an_inside_wall_refused_doubts_the_rooms_round_it():
    a = d.ground()
    a["walls"]["X"] = {**d.wall(((3.0, 0.0), (3.0, 1.0)), ((3.02, 0.0), (3.02, 1.0))), "id": "X"}
    assert in_doubt(one(a)) == {(FLOORS, OPEN), (FLOORS, ALL), (SKIRT, OPEN), (SKIRT, ALL), (li.INSIDE_WALL, "60 to 120 mm thick")}


def test_a_storey_with_no_room_held_doubts_the_house():
    got = li.lines(house(u={**d.upper(), "rooms": {}, "names_read": []}))
    assert all(text("no_rooms") in get(got, li.HOUSE, item, ALL).questions for item in (FLOORS, li.CEILING, SKIRT))
    assert get(got, G, FLOORS, "Garage").clear and text("no_rooms") not in get(got, G, FLOORS, ALL).questions


def test_two_things_lost_in_the_same_words_are_two():
    held = one(changed(not_held=[{"id": f"X{n}", "what": "wall", "rule": "x", "message": "Too thin."} for n in (1, 2)]))
    assert len({x.text for x in held.doubts if x.kind == "inside_wall_lost"}) == 2


def test_a_doubt_on_a_space_that_has_no_line_doubts_no_total_but_that_the_space_is_left_out_does():
    a = stair_below()
    a["questions"] = asked("a side of the outline is a line code drew: what stands there?", "RG2")       # a side of the stair, which is in no total anyway
    held = one(a)
    assert in_doubt(held) == {(FLOORS, ALL)} and {x.kind for x in get(li.lines(held), G, li.FLOOR, ALL).own} == {"stair"}                    # W1.461
    dry = (ask(2, ak.SKIRTING, "all", "not wet", rooms=((G, "Garage"),)),)
    assert in_doubt(one(printed(d.ground(), ("Lift", 6.5, 3.0)), asks=dry)) == {(FLOORS, "Garage"), (FLOORS, ALL)}


def test_a_total_says_more_may_be_there_only_when_it_may():
    on_a_line, lost = one(printed(d.ground(), ("Lift", 6.5, 3.0))), one(printed(d.ground(), ("Lift", 12.0, 3.0)))
    assert [("more may be there" in get(li.lines(x), G, FLOORS, ALL).how) for x in (on_a_line, lost)] == [False, True]


# ---- what the sheet prints ----------------------------------------------------------------------------------

def test_a_printed_area_does_not_hide_a_lift():
    a = printed(d.ground(), ("Lift", 6.5, 3.0))
    a["rooms"]["R3"]["printed_m2"] = 17.4
    x = get(li.lines(one(a)), G, FLOORS, "Garage")
    assert not x.clear and text("lift_in") in x.questions


def test_a_printed_area_against_a_side_we_drew_is_a_question_with_both_areas():
    a = d.ground()
    a["rooms"]["R3"].update(printed_m2=12.0, outline_basis="assumed")
    x = get(li.lines(one(a)), G, FLOORS, "Garage")
    assert not x.clear and "12.00 m2" in x.how and "17.40 m2" in x.how


def test_a_second_name_printed_in_a_room_is_said_on_its_line_and_changes_nothing():
    x = get(li.lines(one(printed(d.ground(), ("Store", 6.5, 3.0)))), G, FLOORS, "Garage")
    assert x.clear and any('"Store"' in q for q in x.questions)


def test_a_hole_answers_only_for_the_word_printed_in_it():
    hole = [eye.Hole("Landing", (3.0, 2.0), SEEN, (0.0, 0.0))]
    x = get(li.lines(house(u=printed(d.upper(), ("Stair", 1.0, 1.0), ("Lift", 4.0, 5.0)), seen_f=hole)), F, FLOORS, "Landing")
    assert text("lift_in") in x.questions and text("stair_in") not in x.questions


@pytest.mark.parametrize("word", ["Void", "Lift"])
def test_a_void_or_lift_upstairs_doubts_the_ceiling_under_it_and_no_other(word):
    flat, hole = [eye.Ceiling(("Kitchen", "Garage", "Utility"), "flat", SEEN)], [eye.Hole("Landing", (3.0, 2.0), SEEN, (0.0, 0.0))]
    got = li.lines(house(u=printed(d.upper(), (word, 6.5, 3.0)), seen_g=flat, seen_f=hole))
    assert text("open_above") in get(got, G, li.CEILING, "Garage").questions and not get(got, G, li.CEILING, "Garage").clear
    assert get(got, G, li.CEILING, OPEN).questions == (text("open_plan"),) and get(got, G, FLOORS, "Garage").clear


def stair_upstairs(found):
    u = d.upper()                                             # the landing is the stair's own space, or a corridor with the stair somewhere in it
    u["rooms"]["R1"] |= {"ceiling": "none", "is": "stair", "names": []} if found else {"ceiling": "not said"}
    if found:                                                 # with a room's name in it, it is a room (W1.462)
        u["names_read"] = u["names_read"][1:]
    return printed(u, ("Stair", 1.0, 1.0)) if found else u


@pytest.mark.parametrize(("found", "asked"), [(True, []), (False, [OPEN, ALL])])
def test_a_stair_upstairs_opens_the_ceiling_under_it_or_doubts_it_and_no_other(found, asked):
    """Its own space has an outline, so the ceiling under it is open and nothing is asked (W1.313). The landing is over all of the big room."""
    got = li.lines(house(a=stair_below(), u=stair_upstairs(found)))
    assert [x.what for x in got if x.storey == G and x.item == li.CEILING and text("open_above") in x.questions] == asked
    assert (OPEN in {x.what for x in got if x.storey == G and x.item == li.CEILING}) is not found
    assert get(got, G, li.CEILING, "Garage").quantity == pytest.approx(17.4)


def stair_below():
    a = d.ground()
    a["rooms"]["R2"]["ceiling"] = "none"
    return a


def test_a_storey_we_cannot_lay_over_the_one_below_doubts_all_its_ceilings(monkeypatch):
    monkeypatch.setattr(pl, "shift_down", lambda *_: None)
    got = li.lines(house(a=stair_below(), u=stair_upstairs(True)))
    assert text("open_above") in get(got, G, li.CEILING, ALL).questions and text("open_above") not in get(got, F, li.CEILING, ALL).questions


# ---- which kind a finding is, and what is none ----------------------------------------------------------------

def kinds(held):
    """The kinds held, but for those any house has."""
    return sorted(x.kind for x in held.doubts if x.kind not in ("level", "status", "type", "finish", "ceiling", "open_plan"))


def outside_wall_refused():
    a = d.ground()
    a["walls"]["X"] = {**d.wall(((9.0, 0.0), (9.0, 1.0)), ((9.02, 0.0), (9.02, 1.0)), True), "id": "X"}
    return a


def parted_and_printed(m2):
    a = d.ground()
    a["rooms"]["R1"]["printed_m2"] = m2
    return a


PLACE = {"D7": {"wall": "P", "at": [5.05, 3.0]}}
PART = (ask(4, ak.SPLIT, "one", "two", rooms=((G, "Kitchen"),), corner=(2.1, 3.9)),)


@pytest.mark.parametrize(("held", "want"), [
    (lambda: one(), []),
    (lambda: one(changed(glass=[{"id": "S1", "what": "not a screen"}])), []),
    (lambda: one(changed(glass=[{"id": "S1", "what": "glass screen"}])), ["screen"]),
    (lambda: one(outside_wall_refused()), ["outside_wall_lost"]),
    (lambda: one(changed(not_held=[{"id": "RG3", "what": "room", "rule": "room-area", "message": "Held after all."}])), []),
    (lambda: one(changed(questions=asked("G1, an open line: where does it stand?", "RG1", "RG3"))), ["joined"]),
    (lambda: one(stair_below() | {"questions": asked("G1, an open line: where does it stand?", "RG1", "RG2")}), ["joined", "stair", "stair_beside"]),
    (lambda: one(changed(questions=asked("ceiling height not printed or not told for this room", "RG1"))), []),
    (lambda: one(doors=d.doors(d.door(1, "Z", (5.05, 3.0)))), ["inside_door_lost"]),
    (lambda: one(doors=d.doors(d.door(1, "E", (8.15, 3.0), 9.0))), ["outside_door_lost"]),
    (lambda: one(doors=d.doors(outside=[{**LOST, "id": "K1", "wall": "Z", "at": [8.15, 3.0]}])), ["outside_door_lost"]),
    (lambda: one(doors=d.doors(outside=[{"id": "K1", "wall": "E", "at": [8.15, 3.0]}])), []),
    (lambda: one(doors=SWING), ["outside_door_lost"]),
    (lambda: one(doors={**d.doors(), "said": {"D7": "lift door"}, "places": PLACE}), ["lift_door"]),
    (lambda: one(doors={**d.doors(), "said": {"D7": "not a door"}, "places": PLACE}), []),
    (lambda: one(doors={**d.doors(loose=[{**LOST, "at": [8.9, 3.0]}]), "tags_with_no_door": ["D9"]}), ["door"]),
    (lambda: one(doors=d.doors(d.door(1, "P", (5.05, 3.0), kind="opening", leaf="not said", leaf_w=None, leaf_h=None, doubts=["the wall is drawn right through"]))), ["way"]),
    (lambda: one(parted_and_printed(25.6), asks=PART), []),
    (lambda: one(parted_and_printed(20.0), asks=PART), ["two_parts", "two_parts"]),
    (lambda: one(asks=(ask(2, ak.SKIRTING, "all", "not wet", rooms=((G, "Utility"),), units=((G, "Kitchen"),)),)), []),
    (lambda: one(asks=(ask(2, ak.SKIRTING, "all", "not wet, not behind units", rooms=((G, "Utility"),), units=((G, "Kitchen"),)),)), ["units"]),
    (lambda: one(seen=[eye.Hole("Utility", (9.0, 9.0), SEEN, (0.0, 4.0))]), ["floor_hole"]),
    (lambda: one(seen=[eye.Hole("Attic", (1.0, 1.0), SEEN, (0.0, 4.0))]), ["floor_hole"]),
    (lambda: one(seen=[eye.Bay("Attic", (1.5, -0.3), 1.6, 1.0, 0.5, SEEN)]), ["outside_wall_lost"]),
    (lambda: one(seen=[eye.Ceiling(("Attic",), "flat", SEEN)]), ["no_effect"])])
def test_what_kind_each_finding_is(held, want):
    assert kinds(held()) == want and lost(held()) <= {*NO_LINE, *NEEDS_HEIGHT}


# ---- a door comes off every side its hole faces -------------------------------------------------------------

def test_a_door_in_a_wall_with_one_room_on_both_faces_comes_off_twice():
    a = d.ground()
    a["walls"]["N1"] = {**d.wall(((6.5, 0.0), (6.5, 4.0)), ((6.6, 0.0), (6.6, 4.0))), "id": "N1"}
    a["rooms"]["R3"]["loops"] = [d.loop(((5.1, 0), "wall", "S", "b"), ((6.5, 0), "wall", "N1", "a"), ((6.5, 4.0), "end", "N1", None), ((6.6, 4.0), "wall", "N1", "b"),
                                        ((6.6, 0), "wall", "S", "b"), ((8.0, 0), "wall", "E", "b"), ((8.0, 6.0), "wall", "N", "b"), ((5.1, 6.0), "wall", "P", "b"))]
    a["rooms"]["R3"]["outline_m2"], a["names_read"][-1]["at"] = 17.0, d.at(7.5, 5.0)
    # 17.8 round the room, and 4.0 up one side of the short wall and down the other: 25.8, less 0.9 twice
    assert get(li.lines(one(a, d.doors(d.door(1, "N1", (6.55, 2.0))))), G, SKIRT, "Garage").quantity == pytest.approx(24.0)


def test_a_door_in_a_wall_read_as_two_leaves_comes_off_the_rooms_on_both_sides():
    a = d.ground()                                            # a second leaf, 50 mm further on: the garage is 2.75 m wide, 2 x (2.75 + 6.0) = 17.5
    a["walls"]["P2"] = {**d.wall(((5.15, 0.0), (5.15, 6.0)), ((5.25, 0.0), (5.25, 6.0))), "id": "P2"}
    a["rooms"]["R3"].update(outline_m2=16.5, loops=[d.loop(((5.25, 0), "wall", "S", "b"), ((8.0, 0), "wall", "E", "b"), ((8.0, 6.0), "wall", "N", "b"), ((5.25, 6.0), "wall", "P2", "b"))])
    got = li.lines(one(a, d.doors(IN_THE_WALL)))
    assert get(got, G, SKIRT, "Garage").quantity == pytest.approx(16.6) and get(got, G, SKIRT, OPEN).quantity == pytest.approx(21.1)


def test_a_door_opens_to_the_nearest_room_and_not_the_one_behind_it():
    a = d.ground()                                            # a duct 0.15 m deep between the wall and a second one; the garage starts behind both
    a["walls"]["P2"] = {**d.wall(((5.25, 0.0), (5.25, 6.0)), ((5.35, 0.0), (5.35, 6.0))), "id": "P2"}
    a["rooms"]["R3"].update(outline_m2=15.9, loops=[d.loop(((5.35, 0), "wall", "S", "b"), ((8.0, 0), "wall", "E", "b"), ((8.0, 6.0), "wall", "N", "b"), ((5.35, 6.0), "wall", "P2", "b"))])
    a["rooms"]["R4"] = d.room("RG4", ["Duct"], d.loop(((5.25, 0), "wall", "P2", "a"), ((5.25, 6.0), "wall", "N", "b"), ((5.1, 6.0), "wall", "P", "b"), ((5.1, 0), "wall", "S", "b")), 0.9)
    a["names_read"].append({"name": "Duct", "at": d.at(5.2, 3.0)})
    got = li.lines(one(a, d.doors(IN_THE_WALL)))
    assert [get(got, G, SKIRT, x).quantity for x in ("Duct", "Garage")] == [pytest.approx(12.3 - 0.9), pytest.approx(17.3)]


def test_a_door_across_the_end_of_a_wall_comes_off_each_room_by_its_share():
    # 1.0 m wide, 4.25 to 5.25: 0.75 on the kitchen, 0.15 on the garage, and the 0.1 at the wall's end goes to the larger
    got = li.lines(one(doors=d.doors(outside=[{**LOST, "id": "K1", "wall": "S", "at": [4.75, -0.15]}])))
    assert get(got, G, SKIRT, OPEN).quantity == pytest.approx(22.0 - 0.85) and get(got, G, SKIRT, "Garage").quantity == pytest.approx(17.8 - 0.15)


def test_a_room_with_no_length_left_has_no_skirting_line_and_is_named(monkeypatch):
    held, real = one(), li.skirting
    monkeypatch.setattr(li, "skirting", lambda h_, i: (Value(0.0, Basis.CALCULATED), ()) if h_.model.rooms[i].names == ("Utility",) else real(h_, i))
    assert (SKIRT, "Utility") not in {(x.item, x.what) for x in li.lines(held)}
    assert [(n.name, n.why) for n in needs.left_out(held)] == [("Skirting: Utility", "No wall is left on any side of it.")]


def test_open_ways_are_counted_by_storey_on_the_not_measured_page():
    ways = [d.door(n, "P", (5.05, y), kind="opening", leaf="not said", leaf_w=None, leaf_h=None) for n, y in ((1, 1.0), (2, 4.0))]
    assert [(n.name, n.storey) for n in needs.left_out(house(doors=d.doors(*ways, d.door(3, "U", (2.05, 5.0), 0.8))))] == [("Open ways with no door in them: 2", G)]


@pytest.mark.parametrize("order", [1, -1])
def test_a_door_between_two_bays_of_one_wall_is_held(order):
    bays = [eye.Bay(room, (x, -0.3), 1.6, 1.0, 0.5, SEEN) for room, x in (("Kitchen", 1.5), ("Garage", 6.5))][::order]
    held = one(doors=d.doors(outside=[{**LOST, "id": "K1", "wall": "S", "at": [4.5, -0.15]}]), seen=bays)
    assert [x.quantity for x in li.lines(held) if x.item == li.OUTSIDE_DOOR] == [1] and not [x for x in held.doubts if x.kind == "outside_door_lost"]


def test_a_glass_screen_is_in_no_skirting_and_is_asked_about():
    u = d.upper()                                             # the bathroom cut in two by a screen 2.9 m long: walls alone 3.0 + 2.9 + 3.0 each
    u["rooms"]["R2"].update(outline_m2=8.7, loops=[d.loop(((5.1, 0), "wall", "S", "b"), ((8.0, 0), "wall", "E", "b"), ((8.0, 3.0), "other", "S1", None), ((5.1, 3.0), "wall", "P", "b"))])
    u["rooms"]["R3"] = d.room("RG3", ["Ensuite"], d.loop(((5.1, 3.0), "other", "S1", None), ((8.0, 3.0), "wall", "E", "b"), ((8.0, 6.0), "wall", "N", "b"), ((5.1, 6.0), "wall", "P", "b")), 8.7)
    u["names_read"] = [*u["names_read"][:-1], {"name": "Bathroom", "at": d.at(6.5, 1.0)}, {"name": "Ensuite", "at": d.at(6.5, 5.0)}]
    u["glass"] = [{"id": "S1", "start": [5.1, 3.0], "end": [8.0, 3.0], "what": "glass screen", "space": "RG2"}]
    held = house(u=u)
    for name in ("Bathroom", "Ensuite"):
        x = get(li.lines(held), F, SKIRT, name)
        assert x.quantity == pytest.approx(8.9) and not x.clear and text("at_screen", "2.9") in x.questions
    assert any(x.kind == "screen" for x in held.doubts)


# ---- the questions to the estimator -------------------------------------------------------------------------

def two_bedrooms():
    u = d.upper()
    u["rooms"]["R1"]["names"], u["rooms"]["R2"]["names"] = ["Bedroom"], ["Bedroom"]
    u["names_read"] = [{"name": "Bedroom", "at": d.at(2.0, 3.0)}, {"name": "Bedroom", "at": d.at(6.5, 3.0)}]
    return u


@pytest.mark.parametrize("more", [{"seen_f": [eye.Ceiling(("Bedroom",), "flat", SEEN)]}, {"seen_f": [eye.Hole("Bedroom", (1.0, 1.0), SEEN, (0.0, 0.0))]},
                                  {"asks": (ask(3, ak.APART, "in", rooms=((F, "Bedroom"),)),)}])
def test_a_name_two_rooms_have_stops_the_run(more):
    with pytest.raises(ValueError, match=r"2 rooms go by the name 'Bedroom'.*\(2\.0, 3\.0\) or \(6\.5, 3\.0\)"):
        house(u=two_bedrooms(), **more)


def test_a_place_in_the_room_tells_two_of_one_name_apart():
    got = [x for x in li.lines(house(u=two_bedrooms(), seen_f=[eye.Ceiling(((6.5, 3.0),), "flat", SEEN)])) if (x.storey, x.item, x.what) == (F, li.CEILING, "Bedroom")]
    assert sorted((round(x.quantity, 1), text("ceiling") in x.questions) for x in got) == [(17.4, False), (30.0, True)]


def test_the_order_of_the_questions_changes_nothing():
    two = ask(2, ak.SKIRTING, "all", "not wet", rooms=((F, "Bathroom"),)), ask(3, ak.APART, "in, no skirting", rooms=((F, "Bathroom"),))
    assert li.lines(house(asks=two)) == li.lines(house(asks=two[::-1]))


@pytest.mark.parametrize("answer", [None, "in"])
def test_a_question_on_a_stair_says_that_it_changes_nothing(answer):
    u = d.upper()
    u["rooms"]["R1"]["ceiling"] = "none"
    held = house(u=u, asks=(ask(3, ak.APART, "apart", answer, rooms=((F, "Landing"),)),))
    assert any("Question 3" in x.text and "changes nothing" in x.text for x in held.doubts) and not any(x.waits for x in li.lines(held))


def test_a_room_listed_apart_says_that_its_doors_and_walls_are_still_counted():
    got = li.lines(house(doors=d.doors(IN_THE_WALL), asks=(ask(3, ak.APART, "apart", "apart", rooms=((G, "Garage"),)),)))
    x = get(got, G, FLOORS, "Garage")
    assert x.apart and "doors and walls stay in their own counts" in x.how and get(got, G, li.INSIDE_DOOR, "single leaf 826 x 2040 mm").quantity == 1


def test_a_space_parted_twice_still_says_what_was_printed_of_the_whole():
    u = d.upper()
    u["rooms"]["R1"].update(printed_m2=20.0, outline_basis="assumed", names=["Landing", "Study"], loops=[d.loop(
        ((0, 0), "wall", "S", "b"), ((2.0, 0), "wall", "S", "b"), ((5.0, 0), "wall", "P", "a"), ((5.0, 3.0), "wall", "P", "a"), ((5.0, 6.0), "wall", "N", "b"), ((0, 6.0), "wall", "W", "b"))])
    u["names_read"] = [{"name": "Landing", "at": d.at(1.0, 3.0)}, {"name": "Study", "at": d.at(4.0, 1.0)}, {"name": "Bathroom", "at": d.at(6.5, 3.0)}]
    asks = ask(4, ak.SPLIT, "one", "two", rooms=((F, "Landing"),), corner=(2.0, 0.0)), ask(5, ak.SPLIT, "one", "two", rooms=((F, "Study"),), corner=(5.0, 3.0), along="x")
    held = house(u=u, asks=asks)
    assert len({i for x in held.doubts if x.kind == "two_parts" for i in x.about}) == 3


# ---- the floor check, and a hole in the wrong room ------------------------------------------------------------

def no_garage():
    a = d.ground()
    del a["rooms"]["R3"]
    a["names_read"].pop()
    return a


def test_a_floor_the_rooms_and_walls_do_not_fill_doubts_its_floor_and_ceiling_totals():
    held = one(no_garage())
    assert in_doubt(held) == {(FLOORS, ALL)}
    x, over = (get(li.lines(held), G, item, ALL) for item in (FLOORS, li.CEILING))
    want = "The rooms and walls held on the Ground floor do not fill it: 48.0 m2 inside the outside walls, 30.6 m2 held. A room or a wall is missing, or held twice."
    assert want in x.questions and want in over.questions
    assert get(li.lines(house(no_garage())), li.HOUSE, FLOORS, ALL).basis is Basis.ASSUMED
    assert not any(x.kind == "unfilled" for x in one().doubts)


def test_the_floor_check_lets_two_hundredths_go_and_counts_the_boxings():
    def filled(high, box=None):                               # the garage read short of the north wall, which leaves 2.9 m x the rest in no room
        a, x = d.ground(), d.P + 0.1
        a["rooms"]["R3"] = d.room("RG3", ["Garage"], d.loop(((x, 0), "wall", "S", "b"), ((d.IN_X, 0), "wall", "E", "b"), ((d.IN_X, high), "assumed", None, None), ((x, high), "wall", "P", "b")), 2.9 * high)
        a["rooms"]["R3"]["outline_basis"] = "assumed"
        a["piers"] = [{"id": "B1", "corners": [[x, box], [d.IN_X, box], [d.IN_X, 6.0], [x, 6.0]]}] if box else []
        return [x.kind for x in one(a).doubts].count("unfilled")
    assert [filled(5.7), filled(5.6), filled(5.6, 5.6)] == [0, 1, 0]        # 0.87, 1.16 and 0 m2 of 48
    full, counts = d.ground(), []
    for low in (5.7, 5.6):                                    # as much held twice: a boxing in the room
        full["piers"] = [{"id": "B1", "corners": [[d.P + 0.1, low], [d.IN_X, low], [d.IN_X, 6.0], [d.P + 0.1, 6.0]]}]
        counts.append([x.kind for x in one(full).doubts].count("unfilled"))
    assert counts == [0, 1]


def test_a_storey_whose_outside_walls_do_not_close_says_that_nothing_checked_its_floor():
    a = no_garage()
    for f in ("face_a", "face_b"):                            # the east wall, 1 m short
        a["walls"]["E"][f] = [p if p[1] > 3 else [p[0], p[1] + 1] for p in a["walls"]["E"][f]]
    held = one(a)
    for item in (FLOORS, li.CEILING):
        x = get(li.lines(held), G, item, ALL)
        assert not x.clear and any(q.startswith("The floor check did not run on the Ground floor") for q in x.questions)
    assert get(li.lines(held), G, FLOORS, "Utility").clear


def test_a_hole_that_would_be_cut_out_of_another_room_is_refused_and_says_so():
    seen = eye.Hole("Kitchen", (1.5, 1.5), SEEN, (2.1, 3.9))                # the corner of the L: 1.5 m each way from there is in the utility
    held = one(seen=[seen])
    assert held.model.holes == {} and get(li.lines(held), G, FLOORS, "Utility").quantity == pytest.approx(4.0)
    x = get(li.lines(held), G, FLOORS, OPEN)
    assert not x.clear and any("it does not lie in that room: 1.93 m2 of it is beyond the walls round it" in q for q in x.questions)
    assert get(li.lines(held), G, FLOORS, "Utility").clear
    into_the_wall = eye.Hole("Garage", (2.95, 2.0), SEEN, (8.0, 0.0))        # a printed size runs from wall to wall behind the plaster: 50 mm into the parting wall
    for good in (replace(seen, corner=(0.0, 0.0)), into_the_wall):
        assert len(one(seen=[good]).model.holes) == 1


# ---- two readings -------------------------------------------------------------------------------------------

def both(a, b):
    doors_apart(a, b)
    return compare(li.lines(a), li.lines(b), pair_rooms(a.model, b.model))[0]


def test_what_only_the_second_reading_doubts_is_on_the_line():
    a, b = one(doors=d.doors(IN_THE_WALL)), one(printed(d.ground(), ("Lift", 6.5, 3.0)), {**d.doors({**IN_THE_WALL, "doubts": ["two tags stand by it"]}), "tags_with_no_door": ["D9"]})
    assert in_doubt(a) == set()
    got = {(x.item, x.what): x.questions for x in both(a, b) if not x.clear and x.item != li.CEILING}
    assert set(got) == {*BOTH_SIDES, (FLOORS, "Garage"), (FLOORS, ALL), (li.INSIDE_DOOR, "single leaf 826 x 2040 mm"), DOORWAYS}
    assert text("second", text("lift_in")) in got[FLOORS, "Garage"] and any("two tags" in q for q in got[SKIRT, OPEN]) and any("D9" in q for q in got[SKIRT, ALL])


def test_a_doubt_of_the_second_reading_goes_on_the_doors_it_is_about():
    clear, checked = d.door(1, "P", (5.05, 1.0)), d.door(2, "P", (5.05, 4.0))
    a, b = one(doors=d.doors(clear, {**checked, "doubts": ["two tags"]})), one(doors=d.doors({**clear, "doubts": ["two tags"]}, checked))
    assert [x.clear for x in both(a, one(doors=d.doors(clear, {**checked, "doubts": ["two tags"]}))) if x.item == li.INSIDE_DOOR] == [True, False]
    assert not any(x.clear for x in both(a, b) if x.item == li.INSIDE_DOOR)


def test_what_the_second_reading_read_by_eye_is_not_clear_in_the_first():
    a = li.lines(one())
    b = [replace(x, known=Basis.BY_EYE) if x.what == "Garage" and x.item == FLOORS else x for x in a]
    x = get(compare(a, b, {x.room: x.room for x in a if x.room})[0], G, FLOORS, "Garage")
    assert not x.clear and any("read by eye" in q for q in x.questions)


def test_what_changes_nothing_in_the_second_reading_doubts_nothing():
    x = get(both(one(), one(printed(d.ground(), ("Store", 6.5, 3.0)))), G, FLOORS, "Garage")
    assert x.clear and x.questions == ()


def test_a_room_only_the_second_reading_found_doubts_the_total_however_small():
    a = li.lines(one())
    cupboard = replace(get(a, G, FLOORS, "Garage"), what="Cupboard", room="R9", quantity=0.3)
    got, _, extra = compare(a, [cupboard, *a], {x.room: x.room for x in a if x.room and x.room != "R9"})
    x = get(got, G, FLOORS, ALL)
    assert [y.what for y in extra] == ["Cupboard"] and not x.clear and any("Cupboard, 0.30 m2" in q for q in x.questions)


def test_a_door_only_the_second_reading_found_doubts_the_doors_and_both_rooms_however_small():
    small = d.door(2, "P", (5.05, 5.0), 0.3)                  # 0.3 m of 21.1 m: under 2%
    got = both(one(doors=d.doors(IN_THE_WALL)), one(doors=d.doors(IN_THE_WALL, small)))
    assert {(x.item, x.what) for x in got if not x.clear and x.item != li.CEILING} == {*BOTH_SIDES, (li.INSIDE_DOOR, "single leaf 826 x 2040 mm"), DOORWAYS}


def test_a_door_read_with_two_sizes_doubts_no_other_door():
    other = d.door(2, "P", (5.05, 5.0), 0.8)
    got = both(one(doors=d.doors(IN_THE_WALL, other)), one(doors=d.doors(IN_THE_WALL, {**other, "leaf_w": [0.7, "schedule"]})))
    assert [(x.what, x.clear) for x in got if x.item == li.INSIDE_DOOR] == [("single leaf 726 x 2040 mm", False), ("single leaf 826 x 2040 mm", True)]


def door_lines(first, second):
    return {(x.item, x.what): x for x in both(one(doors=d.doors(*first)), one(doors=d.doors(*second))) if x.unit == "nr"}


HERE, THERE = (5.05, 1.0), (5.05, 4.5)


@pytest.mark.parametrize(("first", "second", "said"), [
    ([d.door(1, "P", HERE)], [d.door(1, "P", THERE)], ["did not find it", "found door D1 here"]),                                   # as many, at another place
    ([d.door(1, "P", HERE)], [d.door(1, "U", (2.05, 5.0))], ["did not find it", "found door D1 here"]),                              # in another wall
    ([d.door(1, "P", HERE)], [d.door(1, "P", (5.05, 1.35))], ["did not find it", "found door D1 here"]),                             # over 0.3 m off
    ([d.door(1, "P", HERE, 0.9), d.door(2, "P", THERE, 0.8)], [d.door(1, "P", HERE, 0.8), d.door(2, "P", THERE, 0.9)], ["has it as single leaf 726 x 2040 mm", "has it as single leaf 826 x 2040 mm"]),
    ([d.door(1, "P", HERE), d.door(2, "P", THERE)], [d.door(2, "P", HERE), d.door(1, "P", THERE)], ["gives it tag D2", "gives it tag D1"]),
    ([d.door(1, "P", HERE)], [d.door(1, "P", HERE, mark=None)], ["gives it no tag"]),
    ([d.door(1, "P", HERE)], [d.door(1, "P", HERE, fire="FD30")], ["has it as single leaf 826 x 2040 mm, fire rating FD30"]),
    ([d.door(1, "P", HERE)], [d.door(1, "P", HERE, kind="opening", mark=None, leaf="not said", leaf_w=None)], ["has an open way there"])])
def test_two_readings_with_as_many_doors_and_not_the_same_ones_do_not_agree(first, second, said):
    got = door_lines(first, second)
    assert got and not any(x.clear for x in got.values())
    asked = " ".join(q for x in got.values() for q in x.questions)
    assert all(x in asked for x in said)
    assert all(x.clear for x in door_lines(first, first).values())


def test_one_door_less_of_many_is_no_agreement():
    big = d.storey({"X": d.wall(((0, 0), (100, 0)), ((0, 0.1), (100, 0.1)))}, {}, [])
    row = [d.door(n, "X", (1 + 1.5 * n, 0.05)) for n in range(52)]
    a, b = one(big, d.doors(*row)), one(big, d.doors(*row[:-1]))
    got = {x.quantity: x for x in both(a, b) if x.unit == "nr"}
    assert got[1].questions == ("Please check this door: our second reading did not find it.",) and got[51].clear and len(got) == 2
    assert not _near(51, replace(got[51], quantity=52)) and _near(52, replace(got[51], quantity=52))


def test_a_door_in_an_outside_wall_in_one_reading_and_an_inside_one_in_the_other_is_in_doubt():
    a = d.ground()
    a["walls"]["P"]["external"] = True
    near = d.doors(d.door(1, "P", HERE))
    said = [q for x in both(one(doors=near), one(a, near)) if x.item == li.INSIDE_DOOR for q in x.questions]
    assert any("our second reading has it in an outside wall" in q for q in said)


def test_two_narrow_doors_close_together_are_not_both_the_one_of_the_other_reading():
    near = d.doors(d.door(1, "P", (5.05, 1.25), 0.4, mark="D2"), d.door(2, "P", (5.05, 0.80), 0.4, mark="D1"))      # both within 0.3 m of the one door of the other reading
    a, b = one(doors=d.doors(d.door(1, "P", (5.05, 1.0), 0.4))), one(doors=near)
    assert (len(a.model.openings), len(b.model.openings)) == (1, 2) and pair_rooms(a.model, b.model).get("O2") == "O1" and "O1" not in pair_rooms(a.model, b.model)
    assert not any(x.clear for x in both(a, b) if x.unit == "nr")
    a, b = one(doors=d.doors(d.door(1, "P", (5.05, 1.0), 0.4))), one(doors=near)
    asked = [x.questions for x in both(b, a) if x.unit == "nr" and not x.clear]
    assert asked == [("Please check this door: our second reading did not find it.",)]


def test_two_outlines_are_one_room_only_when_they_share_over_half_of_each():
    def split(at):                                            # the garage's 6.0 m parted at `at`: the space under the line keeps the name
        a, x = d.ground(), d.P + 0.1
        a["walls"]["Q"] = d.wall(((x, at), (d.IN_X, at)), ((x, at + 0.1), (d.IN_X, at + 0.1)))
        a["rooms"]["R3"] = d.room("RG3", ["Garage"], d.loop(((x, 0), "wall", "S", "b"), ((d.IN_X, 0), "wall", "E", "b"), ((d.IN_X, at), "wall", "Q", "a"), ((x, at), "wall", "P", "b")), 2.9 * at)
        a["rooms"]["R4"] = d.room("RG4", ["Store"], d.loop(((x, at + 0.1), "wall", "Q", "b"), ((d.IN_X, at + 0.1), "wall", "E", "b"), ((d.IN_X, 6.0), "wall", "N", "b"), ((x, 6.0), "wall", "P", "b")), 2.9 * (5.9 - at))
        a["names_read"] = [*a["names_read"][:-1], {"name": "Garage", "at": d.at(6.5, 1.0)}, {"name": "Store", "at": d.at(6.5, 5.7)}]
        return one(a).model
    whole = one().model
    for at, pair in ((3.3, "R3"), (2.7, "R4")):               # 55 and 45 hundredths of the garage; then its other part is the larger
        assert {k: v for k, v in pair_rooms(whole, split(at)).items() if v == "R3"} == {pair: "R3"}, at
        assert pair_rooms(split(at), whole)["R3"] == pair
    middle = split(2.95)
    assert "R3" not in pair_rooms(whole, middle).values() and "R3" not in pair_rooms(middle, whole)


def test_nothing_in_both_readings_agrees():
    a = [replace(x, quantity=0.0) for x in li.lines(one()) if x.what != ALL]
    assert all(r.agrees for r in compare(a, a, {x.room: x.room for x in a if x.room})[1])


# ---- a house with a finding of most kinds on each storey -------------------------------------------------------

def rich(*seen):
    """Two storeys with a finding of most kinds on each, drawn on one origin: what stands above and what stands below have the same places."""
    def storey(a, name, mark):
        a = printed(a, ("Lift", 6.5, 3.0), ("Store", 6.5, 4.0), ("Stair", 12.0, 3.0))
        a["not_held"] = [{"id": "X", "what": "wall", "rule": "x", "message": "Too thin."}] * 3
        a["walls"]["X"] = {**d.wall(((6.0, 0.0), (6.0, 1.0)), ((6.02, 0.0), (6.02, 1.0))), "id": "X"}
        a["questions"] = asked("G1, a wall's end that stands open: what stands there?", "P")
        doors = d.doors(d.door(1, "P", (5.05, 1.0), mark=f"{mark}1", fire="FD30"), d.door(2, "P", (5.05, 3.0), 0.8, mark=None, leaf_w=None, hole_w=[0.8, "scaled"], hole_h=[None, "missing"], doubts=["no tag"]),
                        d.door(3, "Z", (5.05, 5.0), mark=f"{mark}3"), outside=[{"id": "K1", "wall": "S", "at": [2.5, -0.15], "hole": [1.0, 2.1], "mark": f"{mark}4"}], loose=[{"mark": f"{mark}5", "at": [8.9, 3.0], "hole": [2.4, 2.1]}])
        return h.Reading(name, a, doors, 50, "P-1", seen=(*seen, eye.Ceiling(("Garage",), "flat", SEEN) if name == G else eye.Hole("Landing", (3.0, 2.0), SEEN, (0.0, 0.0))))
    return h.hold([storey(d.ground(), G, "G"), storey(d.upper(), F, "F")], (ask(5, ak.CEILING, "flat", "flat", rooms=((G, "Utility"),)), ask(3, ak.APART, "apart", rooms=((F, "Bathroom"),))))


def test_a_doubt_stays_on_its_own_storey():
    held = rich()
    m = held.model
    storey = {i: x.storey for group in (m.rooms, m.walls, m.openings) for i, x in group.items()}
    assert all(storey.get(i, d_.storey) == d_.storey for d_ in held.doubts for i in d_.about)
    by = {st: sorted(x.kind for x in held.doubts if x.storey == st) for st in (G, F)}
    assert [by[G].count(k) for k in ("inside_wall_lost", "inside_door_lost", "door", "open_end", "hole_lost", "words", "open_above")] == [4, 1, 2, 1, 1, 1, 1]
    assert [by[F].count(k) for k in ("inside_wall_lost", "inside_door_lost", "door", "open_end", "hole_lost", "words", "open_above", "floor_hole", "ceiling_hole", "stair_in")] == [4, 1, 2, 1, 1, 1, 0, 0, 0, 0]
    assert len({(x.storey, x.text) for x in held.doubts if x.kind == "inside_wall_lost"}) == 8      # three in the same words are three


def test_the_words_of_each_line():
    got = {(x.storey, x.item, x.what): (round(x.quantity, 2), x.how) for x in li.lines(rich())}
    area, apart, round_ = "area inside the walls, scaled", "; its doors and walls stay in their own counts", "round the room along its walls, less 3 door opening(s)"
    assert {k: v for k, v in got.items() if k[0] == G and k[1] in (li.CEILING, SKIRT) and k[2] != ALL} == {
        (G, li.CEILING, OPEN): (19.59, area + ", less 6.00 m2 for the hole in the floor above, read by eye; taken as flat"),
        (G, li.CEILING, "Utility"): (4.0, area + "; flat: said by the estimator"), (G, li.CEILING, "Garage"): (17.4, area + "; flat: read by eye from a section"),
        (G, SKIRT, OPEN): (19.3, round_), (G, SKIRT, "Utility"): (8.0, "round the room along its walls, less 0 door opening(s)"), (G, SKIRT, "Garage"): (13.7, round_)}
    assert got[F, FLOORS, "Landing"] == (24.0, area + ", less 6.00 m2 for the hole in it, read by eye") and got[F, FLOORS, "Bathroom"] == (17.4, area + apart)
    waits = "question 3: waits, listed apart; not in it, listed apart: Bathroom, 17.40 m2"
    theirs = "the Ground floor total is a question of its own; the First floor total is a question of its own"
    assert got[F, FLOORS, ALL] == (24.0, f"the 1 rooms added up; 24.00 m2 was partly read by eye; {waits}; more may be there")
    assert got[li.HOUSE, FLOORS, ALL] == (70.99, f"the 4 rooms added up; 21.40 m2 is a question; 24.00 m2 was partly read by eye; {waits}; {theirs}")
    assert {k[2]: v for k, v in got.items() if k[0] == F and k[1] in (li.INSIDE_DOOR, li.OUTSIDE_DOOR)} == {
        "opening 800 mm wide, height not read, as drawn: no printed size read": (1, "counted"), "single leaf 826 x 2040 mm, fire rating FD30": (1, "counted: F1"),
        "opening 1000 x 2100 mm, as the schedule prints it": (1, "counted: F4"), "opening 2400 x 2100 mm, as the schedule prints it": (1, "counted: F5")}


@pytest.mark.parametrize(("more", "what", "why"), [
    ({"hole_w": [0.94, "assumed"], "hole_h": [2.2, "assumed"], "mark": "D1", "doubts": ["the column prints a number we do not read"]}, "opening 940 x 2200 mm, as the schedule prints it, in doubt", "the column prints a number we do not read"),
    ({"hole_w": [0.94, "assumed"], "hole_h": [None, "missing"], "mark": "D1", "doubts": ["its height is not read"]}, "opening 940 mm wide, height not read, as the schedule prints it, in doubt", "its height is not read"),
    ({"hole_w": [0.94, "schedule"], "hole_h": [2.2, "schedule"], "mark": "D1"}, "opening 940 x 2200 mm, as the schedule prints it", None),
    ({"hole_w": [0.94, "scaled"], "hole_h": [None, "missing"], "mark": "D1", "doubts": ["the schedule row prints no size that can be read"]}, "opening 940 mm wide, height not read, as drawn: no printed size read", "the schedule row prints no size that can be read"),
    ({"hole_w": [0.94, "scaled"], "hole_h": [None, "missing"], "mark": None, "doubts": ["no size is printed for it"]}, "opening 940 mm wide, height not read, width as drawn, no printed size read", None),
    ({"hole_w": [0.94, "assumed"], "hole_h": [None, "missing"], "mark": None}, "opening 940 mm wide, height not read, as drawn: no printed size read", "its size is our guess"),
    ({"hole_w": [None, "missing"], "hole_h": [None, "missing"], "mark": None}, "opening width not read, no printed size read", "was not read")])
def test_a_doors_line_says_where_its_size_is_from_and_why_it_is_in_doubt(more, what, why):
    x = next(x for x in li.lines(one(doors=d.doors(d.door(1, "P", (5.05, 3.0), leaf_w=None, leaf_h=None, **more)))) if x.item == li.INSIDE_DOOR)
    assert (x.what, x.quantity) == (what, 1) and (why is None) == (not x.questions) and (not why or any(why in q for q in x.questions))


NOT_PRINTED, NO_SWING, NOT_CLEAR = "no size is printed for it", "no swing is drawn and no tag stands by it", "the drawing does not show clearly what stands here"


def drawn(n, y, *why, width=(0.94, "scaled"), wall="P", x=d.P + 0.05):
    return d.door(n, wall, (x, y), leaf_w=None, leaf_h=None, hole_w=list(width), hole_h=[None, "missing"], mark=None, doubts=list(why))


def of(held, *ids):
    return [x for x in held.doubts if set(x.about) & set(ids)]


def test_a_door_whose_only_doubt_is_that_no_size_is_printed_is_in_none_nor_is_anything_beside_it():
    """W1.532: a width scaled off the plan is known as well as a wall's length, and no wall is in doubt for that."""
    held, sure = one(doors=d.doors(drawn(1, 3.0, NOT_PRINTED))), one(doors=d.doors(drawn(1, 3.0)))
    assert [x for x in held.doubts if x.kind == "door"] == [] and held.as_drawn == {"O1"}
    assert [(x.item, x.quantity, x.doubt, x.questions) for x in li.lines(held)] == [(x.item, x.quantity, x.doubt, x.questions) for x in li.lines(sure)]
    asked = one(doors=d.doors(drawn(1, 3.0, NO_SWING)))
    assert [(x.item, x.quantity) for x in li.lines(held)] == [(x.item, x.quantity) for x in li.lines(asked)]                         # no quantity moves


@pytest.mark.parametrize("why", [(NO_SWING,), (NOT_CLEAR,), (NO_SWING, NOT_PRINTED), (NOT_CLEAR, NO_SWING, NOT_PRINTED), (NOT_PRINTED, NO_SWING)])
def test_a_door_with_a_further_reason_stays_in_doubt_with_its_question(why):
    """W1.532: by the reason and not by the kind. Two doors of a known house have these, and are not there."""
    held = one(doors=d.doors(drawn(1, 3.0, *why)))
    x, = (x for x in li.lines(held) if x.item == li.INSIDE_DOOR)
    assert x.doubt and x.what.endswith("as drawn: no printed size read") and len([y for y in of(held, "O1") if y.kind == "door"]) == len(why) and not held.as_drawn


@pytest.mark.parametrize("width", [(0.94, "assumed"), (0.94, "schedule"), (None, "missing")])
def test_a_width_that_is_not_scaled_off_the_drawing_stays_in_doubt(width):
    held = one(doors=d.doors(drawn(1, 3.0, NOT_PRINTED, width=width)))
    assert of(held, "O1") and not held.as_drawn


def test_an_outside_door_and_an_open_way_with_no_printed_size_are_asked_about_as_before():
    way = {**drawn(1, 3.0, NOT_PRINTED), "kind": "opening", "leaf": "not said"}
    assert [x.kind for x in of(one(doors=d.doors(way)), "O1")] == ["way"]
    south = next(i for i, w in d.ground()["walls"].items() if w["external"])
    (ax, ay), (bx, by) = d.ground()["walls"][south]["face_a"]
    out = drawn(1, (ay + by) / 2, NOT_PRINTED, wall=south, x=(ax + bx) / 2)
    held = one(doors=d.doors(out))
    assert [x.kind for x in of(held, "O1")] == ["door"] and not held.as_drawn


def test_a_line_with_two_doors_stays_one_line_in_doubt_while_one_has_a_further_reason():
    held = one(doors=d.doors(drawn(1, 1.5, NOT_PRINTED), drawn(2, 4.0, NO_SWING, NOT_PRINTED)))
    x, = (x for x in li.lines(held) if x.item == li.INSIDE_DOOR)
    assert (x.quantity, x.doubt) == (2, True) and held.as_drawn == {"O1"} and x.what.endswith("as drawn: no printed size read")
    clear = one(doors=d.doors(drawn(1, 1.5, NOT_PRINTED), drawn(2, 4.0, NOT_PRINTED)))
    x, = (x for x in li.lines(clear) if x.item == li.INSIDE_DOOR)
    assert (x.quantity, x.doubt, x.what) == (2, False, "opening 940 mm wide, height not read, width as drawn, no printed size read")


@pytest.mark.parametrize(("first", "second"), [((NOT_PRINTED,), (NO_SWING, NOT_PRINTED)), ((NO_SWING, NOT_PRINTED), (NOT_PRINTED,))])
def test_a_door_as_drawn_in_one_reading_and_in_doubt_in_the_other_is_in_doubt_and_counted_once(first, second):
    """W1.532: its line has other words where it is clear, and the two readings lay the same door beside each other all the same."""
    a, b = (one(doors=d.doors(drawn(1, 3.0, *why))) for why in (first, second))
    got, rows, extra = compare(li.lines(a), li.lines(b), pair_rooms(a.model, b.model))
    x, = (x for x in got if x.item == li.INSIDE_DOOR)
    assert x.quantity == 1 and not x.clear and any("no swing is drawn" in q for q in x.questions)
    assert not [y for y in extra if y.item == li.INSIDE_DOOR] and [r.pair for r in rows if r.line.item == li.INSIDE_DOOR] == [(1, 1)]


def test_each_room_and_door_of_a_reading_pairs_with_itself():
    m = rich().model
    assert pair_rooms(m, m) == {i: i for i in (*m.rooms, *m.openings)}


def test_a_stair_on_the_second_storey_doubts_the_one_under_it_alone():
    top, flat = "Second floor", {"questions": []}
    held = h.hold([h.Reading(st, a | flat, d.doors(), 50, "P-1") for st, a in ((G, stair_below()), (F, stair_upstairs(True)), (top, stair_upstairs(True)))])
    assert [(x.storey, len(x.about)) for x in held.doubts if x.kind == "open_above"] == [(G, 1)]       # over the first floor's own stair there is no ceiling


def test_a_text_in_a_room_with_no_name_is_said_there_and_not_twice():
    a = printed(d.ground(), ("Store", 1.0, 5.0))
    a["rooms"]["R2"]["names"], a["names_read"] = [], [x for x in a["names_read"] if x["name"] != "Utility"]
    held = one(a)
    assert kinds(held) == ["no_name"] and 'Room with no name read (sheet prints "Store")' in {x.what for x in li.lines(held)}


# ---- what always holds, on houses drawn at random ------------------------------------------------------------

def random_storey(by):
    """Columns of rooms between outside walls, drawn at random: the reading, each room as (id, name, x0, x1, y0, y1, on the south wall), its doors and its lift words."""
    wide, long, t = round(by.uniform(8, 14), 2), round(by.uniform(6, 10), 2), 0.1
    o, i = [(-0.3, -0.3), (wide + 0.3, -0.3), (wide + 0.3, long + 0.3), (-0.3, long + 0.3)], [(0, 0), (wide, 0), (wide, long), (0, long)]
    walls = {n: d.wall((o[k], o[(k + 1) % 4]), (i[k], i[(k + 1) % 4]), True) for k, n in enumerate("SENW")}
    cuts, rooms, names, info, x0 = by.randint(1, 3), {}, [], [], 0.0
    for c in range(cuts + 1):
        x1 = wide if c == cuts else round(wide / (cuts + 1) * (c + 1) + by.uniform(-0.4, 0.4), 2)
        west, east = f"V{c - 1}" if c else "W", f"V{c}" if c < cuts else "E"
        if c < cuts:
            walls[east] = d.wall(((x1, 0), (x1, long)), ((x1 + t, 0), (x1 + t, long)))
        y0, south, high = 0.0, "S", by.randint(1, 3)
        for r in range(high):
            y1, north = (long, "N") if r == high - 1 else (round(long * (r + 1) / high + by.uniform(-0.3, 0.3), 2), f"H{c}{r}")
            if north != "N":
                walls[north] = d.wall(((x0, y1), (x1, y1)), ((x0, y1 + t), (x1, y1 + t)))
            rid, name = f"R{len(rooms) + 1}", f"Room {len(rooms) + 1}"
            rooms[rid] = d.room(f"RG{len(rooms) + 1}", [name], d.loop(((x0, y0), "wall", south, "b"), ((x1, y0), "wall", east, "b" if east == "E" else "a"), ((x1, y1), "wall", north, "b" if north == "N" else "a"),
                                                                    ((x0, y1), "wall", west, "b")), (x1 - x0) * (y1 - y0), "corridor" if not rooms else "room")
            names.append((name, ((x0 + x1) / 2, (y0 + y1) / 2)))
            info.append((rid, name, x0, x1, y0, y1, south == "S"))
            y0, south = y1 + t, north
        x0 = x1 + t
    return d.storey(walls, rooms, names), info, wide * long - sum(abs(w["face_a"][1][0] - w["face_a"][0][0] + w["face_a"][1][1] - w["face_a"][0][1]) * t for n, w in walls.items() if n[0] in "VH")


@pytest.mark.parametrize("seed", range(40))
def test_what_always_holds_on_a_house_drawn_at_random(seed):
    by, storeys, drawn = random.Random(seed), [G, F, "Second floor"], []
    for st in storeys[:by.randint(1, 3)]:
        a, info, inside = random_storey(by)
        doors, off, unsure = [], dict.fromkeys((x[1] for x in info), 0.0), {}
        for (_, east, _, x1, y0, y1, _), (_, west, x2, _, y2, y3, _) in ((p, q) for p in info for q in info if abs(p[3] + 0.1 - q[2]) < 1e-6):
            low, high = max(y0, y2), min(y1, y3)
            if high - low > 1.2 and by.random() < 0.6:        # a door 0.9 m wide where two rooms share a wall
                check = by.random() < 0.3
                doors.append(d.door(len(doors) + 1, next(n for n, w in a["walls"].items() if n[0] == "V" and w["face_a"][0][0] == x1), ((x1 + x2) / 2, (low + high) / 2), doubts=["two tags"] * check))
                for name in (east, west):
                    off[name] += 0.9
                    unsure[name, SKIRT] = unsure.get((name, SKIRT), False) or check
        _, name, x0, x1, y0, y1, _ = by.choice([x for x in info if x[6]])
        out = [{"id": "K1", "wall": "S", "at": [(x0 + x1) / 2, -0.15], "hole": [1.0, 2.1], "mark": "X1"}] * by.randint(0, 1)
        off[name] += len(out)
        _, name, x0, x1, y0, y1, _ = by.choice(info)
        if by.random() < 0.5:
            printed(a, ("Lift", (x0 + x1) / 2, (y0 + y1) / 2))
            unsure[name, FLOORS] = unsure[name, SKIRT] = True
        for x in a["rooms"].values():
            x["printed_m2"] = round(x["outline_m2"], 2) if by.random() < 0.3 else None
        a["not_held"] = [{"id": "X", "what": "room", "rule": "x", "message": "It lies over another."}] * (by.random() < 0.2)
        drawn.append((st, a, d.doors(*doors, outside=out), info, off, unsure, inside))
    pick = [(st, x[1]) for st, _, _, info, *_ in drawn for x in info]
    asks = [x for x in (ask(2, ak.SKIRTING, "all", rooms=(by.choice(pick),)), ask(3, ak.APART, "apart", rooms=(by.choice(pick),)), ask(5, ak.CEILING, "flat", rooms=(by.choice(pick),)))
            if by.random() < 0.5]
    asks = ak.answered(asks, {str(x.number): by.choice(ak.CHOICES[x.kind]) for x in asks if by.random() < 0.6})
    held, turned = (h.hold([h.Reading(st, a, doors, 50, "P-1") for st, a, doors, *_ in drawn], x) for x in (asks, asks[::-1]))
    got = li.lines(held)
    assert held.refused == [] and got == li.lines(turned)
    assert lost(held) <= {*NO_LINE, *NEEDS_HEIGHT}
    assert all(x.quantity > 0 for x in got) and li.with_totals(got) == got
    assert not any(x.clear and any(z.moves(x.item) for z in (*x.doubts, *x.own)) for x in got)
    for st, a, doors, info, off, unsure, inside in drawn:
        rooms = {(x.what, x.item): x for x in got if x.storey == st}
        assert sum(x.quantity for (name, item), x in rooms.items() if item == FLOORS and name != ALL) == pytest.approx(inside, abs=0.1)
        assert sum(x.quantity for x in got if x.storey == st and x.unit == "nr") == len(doors["doors"]) + len(doors["outside"])
        for _, name, x0, x1, y0, y1, _ in info:
            if (name, SKIRT) in rooms:
                assert rooms[name, SKIRT].quantity == pytest.approx(2 * (x1 - x0 + y1 - y0) - off[name])
            else:
                assert any(n.name == f"Skirting: {name}" for n in needs.left_out(held))
        assert not any(rooms[k].clear for k, bad in unsure.items() if bad and k in rooms)
        if a["not_held"]:
            assert not any(rooms[ALL, item].clear for item in (FLOORS, li.CEILING, SKIRT) if (ALL, item) in rooms)


def test_a_wall_taken_to_run_on_through_an_opening_is_held_as_assumed_and_asked_about():
    """W1.356: the reading saved it as assumed, with its question. The list holds it so, never as measured."""
    cause, a = "a wall's trace stops at an opening, and the wall is taken to run on through it: does it?", d.ground()
    a["walls"]["V"] |= {"basis": "assumed", "question": "Q1"}
    held = one(changed(walls=a["walls"], questions=asked(cause, "V")))
    wall = held.model.walls[held.ids[G, "V"]]
    assert wall.basis is Basis.ASSUMED and held.model.questions[wall.question].cause.lower() == cause.lower()
    assert [x.about for x in held.doubts if x.text.lower() == cause.lower()] == [(wall.id,)]
    assert {w.basis for w in held.model.walls.values() if w.id != wall.id} == {Basis.SCALED}
