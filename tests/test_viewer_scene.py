"""The viewer's file of houses drawn by code: held to the contract, to the draft and to the BIM model (W1.570; design: architecture/design/viewer.md).
Houses are `joblist_house` and the ones drawn at random; every name and size is invented."""
from __future__ import annotations

import json
import random
from collections import Counter
from dataclasses import replace
from pathlib import Path

import jsonschema
import pytest

from bim.bimmodel import Basis, Source, Value
from bim.bimmodel.elements import (
    CeilingHole,
    Hole,
    LeafSize,
    LoneDoor,
    Opening,
    Room,
)
from bim.draft.takeoff import Group
from bim.joblist import doubts as db
from bim.joblist import held as hh
from bim.joblist import lines as li
from bim.run import listing, work
from bim.viewer import words
from bim.viewer.scene import About, Floor, _told_once, scene
from tests import joblist_house as d
from tests.test_draft import HIGH
from tests.test_joblist_answers import random_house
from tests.test_joblist_no_wall import NO, across, with_false_wall
from tests.test_part_in_draft import storey
from tests.test_space_in_no_room import missing

G, F, S = "Ground floor", "First floor", "Second floor"
SCHEMA = json.loads((Path(__file__).parents[1] / "bim" / "viewer" / "house.schema.json").read_text(encoding="utf-8"))
EXAMPLE = Path(__file__).parent / "data" / "viewer" / "house.json"
ABOUT = About("0000000", "A made-up house", "a1b2", 1, "2027-01-01T14:05")


def read(answers, st=G, doors=None, **more):
    return hh.Reading(st, answers, doors or d.doors(), 50, "P-1", **more)


def made(*of, said=None, about=ABOUT, **more):
    """The file of these floors, held to all that must always be so, and the draft."""
    of = [x if isinstance(x, listing.Storey) else listing.Storey(x.storey, x) for x in of]
    works = listing.works(of, said or {})
    draft = listing.draft(of, works, **more)
    got = scene(about, [Floor(s.name, s.why) for s in of], works, draft)
    fits(got)
    as_the_draft(got, draft)
    as_held(got, works)
    every_question_has_its_place(got, draft, works)
    told_once(got)
    return got, draft, works


def fits(got):
    jsonschema.Draft202012Validator(SCHEMA).validate(json.loads(json.dumps(got, allow_nan=False)))
    floors, things, questions, lines = ({x["id"] for x in got[k]} for k in ("floors", "things", "questions", "lines"))
    assert all(len(of) == len(got[k]) for of, k in ((floors, "floors"), (things, "things"), (questions, "questions"), (lines, "lines")))
    for x in got["things"]:
        assert x["floor"] in floors and set(x["questions"]) <= questions and x.get("main_line") in {*lines, None} and x.get("in_wall") in {*things, None}
        assert sum(x[k] is not None for k in ("outline", "at", "no_place")) == 1, x
        assert (x["sure"] is None) == (x["held"] != "counted"), x
        assert x["held"] == "counted" or x["why"], x                                         # a reason in words, always
    for x in got["lines"]:
        assert x["floor"] in {*floors, None} and set(x["things"]) <= things and x["of"] in {*things, None} and bool(x["things"]) != bool(x["no_place"])


def as_the_draft(got, draft):
    """Every line of the draft once, with its number, its unit, its words and its state; and no other."""
    def key(x):
        return x.ref, x.description, x.line.quantity, x.line.unit, x.state.lower()
    assert [(x["id"], ": ".join(w for w in (x["item"], x["text"]) if w), x["number"], x["unit"], x["sure"]) for x in got["lines"]] == [key(x) for x in draft.lines]
    assert all(x["how"].startswith(y.how) and all(s in x["how"] for s in y.sheets) for x, y in zip(got["lines"], draft.lines, strict=True))
    assert [(x["id"], x["text"]) for x in got["questions"] if x["answer"] is None] == [(c.name, c.text) for c in draft.causes]
    assert [(x["id"], x["answer"]) for x in got["questions"] if x["answer"] is not None] == [(r.name, r.said) for r in draft.replies]
    names = {x["what"] for x in got["not_measured"]}
    assert all(any(n.startswith(x.name) for n in names) for x in draft.not_measured)


def every_question_has_its_place(got, draft, works):
    """A question that bears on the rooms, or on the walls, of a floor is named by one of them at least: else nobody can see where it is."""
    at = {f["name"]: f["id"] for f in got["floors"]}
    named = {(x["floor"], "room" if x["kind"] in ("room", "space") else x["kind"], q) for x in got["things"] for q in x["questions"]}
    there = {(f, k) for f, k, _ in ((x["floor"], "room" if x["kind"] in ("room", "space") else x["kind"], 0) for x in got["things"])}
    for c in draft.causes:
        for d in c.doubts:
            k = db.KINDS[d.kind]
            for kind, items in (("room", db.ROOM), ("inside wall", (li.INSIDE_WALL, *db.AREAS)), ("outside wall", (li.OUTSIDE_WALL, li.ROUND))):
                if {*k.changes, *k.adds} & set(items) and d.storey in at and (at[d.storey], kind) in there and not d.about:
                    assert (at[d.storey], kind, c.name) in named, (c.name, d.kind, kind)


def told_once(got):
    """Each question of a thing is its own, or stands on its floor for that kind of thing; never on neither, and no counted thing of such a floor has it as its own."""
    whole = {(w["floor"], w["kind"], q["id"]) for q in got["questions"] for w in q["whole"]}
    for x in got["things"]:
        own = {a["question"] for a in x["doubts"]}
        assert not x["floor_only"] or x["sure"] == "in doubt" and set(x["questions"]) - own, x
        assert own <= set(x["questions"]) and len(own) == len(x["doubts"]) and all(a["text"] for a in x["doubts"]), x
        assert all((x["floor"], x["kind"], q) in whole for q in set(x["questions"]) - own), x


def as_held(got, works):
    """Every room, wall, opening, lone door and hole of the BIM model is one thing, where the BIM model has it."""
    at, want = {f["name"]: f["id"] for f in got["floors"]}, {}
    for m in (w.both[0].model for w in works):
        for i, r in m.rooms.items():
            want[f"{at[r.storey]}-{i}"] = [list(map(list, loop)) for loop in r.points] or None
        for i, w in m.walls.items():
            want[f"{at[w.storey]}-{i}"] = [[*map(list, w.face_a), *map(list, reversed(w.face_b))]]
        for i, h in m.holes.items():
            want[f"{at[h.storey]}-{i}"] = [list(map(list, h.outline))]
        want |= {f"{at[m.rooms[h.room].storey]}-{i}": [list(map(list, h.outline))] for i, h in m.ceiling_holes.items()}
        want |= {f"{at[o.storey]}-{i}": ... for i, o in (*m.openings.items(), *m.lone_doors.items())}
    things = {x["id"]: x for x in got["things"]}
    assert set(want) <= set(things) and all(x["held"] != "counted" for i, x in things.items() if i not in want)
    for i, outline in want.items():
        if outline is not ...:
            assert outline is None and things[i]["outline"] is None or [[pytest.approx(p, abs=0.0006) for p in ring] for ring in outline] == things[i]["outline"]


def called(got, name, kind="room"):
    x, = (x for x in got["things"] if x["name"] == name and x["kind"] == kind)
    return x


# ---- the marks, on every kind of house -------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("seed", range(40))
def test_on_a_house_drawn_at_random_the_file_is_the_draft_and_the_bim_model(seed):
    made(*random_house(random.Random(seed))[0][0])


@pytest.mark.parametrize("seed", range(40))
def test_on_a_house_that_was_read_badly_too(seed):
    """Walls held on the wrong side, rooms that the checks refuse, that have no name or no floor; and kinds of work ruled out. One in four of these houses stopped the writer before (W1.570)."""
    by = random.Random(seed)
    of = random_house(by)[0][0]
    for r in of:
        wall, room = by.choice(list(r.answers["walls"].values())), by.choice(list(r.answers["rooms"].values()))
        if by.random() < 0.5:
            wall["external"] ^= True
        what = by.choice(("none", "sloping or stepped", "no name", "another wall", "as it was"))
        if what in ("none", "sloping or stepped"):
            room["ceiling"] = what
        elif what == "no name":
            room["names"] = []
        elif what == "another wall":
            room["loops"][0][0]["id"] = "nowhere"
    made(*of, not_yours=by.sample([w.name for w in work.WORKS], by.randint(0, 6)))


@pytest.mark.parametrize("seed", range(12))
def test_after_a_wall_said_to_be_none_it_stands_there_as_thrown_out(seed):
    by, a = random.Random(seed), None
    while a is None:
        of = random_house(by)[0][0]
        a = with_false_wall(of[0].answers, random.Random(seed))
    got, _, _ = made(replace(of[0], answers=a), *of[1:], said=NO)
    gone, = (x for x in got["things"] if x["kind"] == "inside wall" and x["held"] == "thrown out")
    assert gone["no_place"] and "You said that this is no wall" in gone["why"]


def test_a_door_that_went_with_its_wall_stands_at_its_place():
    got, _, _ = made(read(across(), st=F, doors=d.doors(d.door(1, "P", (5.05, 1.0))), seen=(HIGH,)), said=NO)
    assert {x["held"] for x in got["things"] if x["kind"] == "inside door"} == {"counted"} and got["things"]


def test_a_floor_that_is_not_measured_parts_the_house_and_says_why():
    """Two parts of the list, each with an R1: no thing of one passes for the other's, and nobody knows how the top floor lies over the ground."""
    got, _, _ = made(read(d.ground()), listing.Storey(F, None, "The drawing is too faint to read."), read(d.upper(), S))
    first, second, third = got["floors"]
    assert (second["measured"], second["why_not"]) == (False, "The drawing is too faint to read.") and third["why_beside"] == "The First floor is not measured." and third["over"] is None
    assert Counter(x["floor"] for x in got["things"] if x["kind"] == "room") == {"f0": 3, "f2": 2} and {x["id"] for x in got["things"]} >= {"f0-R1", "f2-R1"}
    assert first["main_line"] != third["main_line"] and second["main_line"] is None


def test_how_a_floor_lies_over_the_one_below():
    """Drawn 3 m further east on its sheet, it goes 3 m west to stand over the other. A smaller one, with no corner over another, is not placed."""
    got, _, _ = made(read(d.ground()), read(d.moved(d.upper(), 3.0), F))
    assert got["floors"][0]["over"] is None and got["floors"][0]["why_beside"] is None and got["floors"][1]["over"] == [-3.0, 0.0] and got["floors"][1]["why_beside"] is None


# ---- each thing ------------------------------------------------------------------------------------------------------------------------------------

def test_rooms_walls_and_doors_say_what_is_known_and_no_more():
    got, draft, _ = made(read(d.ground(), doors=d.doors(d.door(1, "P", (5.05, 3.0))), seen=(HIGH,)))
    kitchen, garage = called(got, "Kitchen + Dining Room"), called(got, "Garage")
    assert kitchen["use"] == "kitchen" and garage["use"] == "storage" and garage["top"]["m"] == 2.4 and garage["top"]["from"] == "read by eye on S-1, page 1"
    line, = (x for x in got["lines"] if x["id"] == garage["main_line"])
    assert (line["text"], line["number"], line["of"]) == ("Garage", pytest.approx(17.4), garage["id"])
    door, = (x for x in got["things"] if x["kind"] == "inside door")
    wall, = (x for x in got["things"] if x["id"] == door["in_wall"])
    assert wall["middle"] == [[5.05, 0.0], [5.05, 6.0]] and door["along"] == [2.55, 3.45] and door["name"] == "D1"
    assert sorted(map(tuple, door["outline"][0])) == [(5.0, 2.55), (5.0, 3.45), (5.1, 2.55), (5.1, 3.45)]
    assert [(x["what"], x["number"], x["from"]) for x in door["sizes"]] == [
        ("width of the hole", 0.9, "printed in the schedule"), ("height of the hole", 2.1, "printed in the schedule"),
        ("width of the leaf", 0.826, "printed in the schedule"), ("height of the leaf", 2.04, "printed in the schedule")]
    assert [(x["what"], x["number"]) for x in wall["sizes"]] == [("length along the middle", 6.0), ("thickness", 0.1)] and draft.lines


def test_a_height_nobody_read_is_null_and_so_is_that_of_a_ceiling_that_slopes():
    got, _, _ = made(read(d.ground()))
    assert all(x["top"] is None for x in got["things"] if "wall" in x["kind"] or x["kind"] == "room")
    a = d.ground()
    a["rooms"]["R3"]["ceiling"] = "sloping or stepped"
    got, _, _ = made(read(a, seen=(HIGH,)))
    assert called(got, "Garage")["top"] is None and called(got, "Utility")["top"]["m"] == 2.4


def test_a_room_that_is_not_their_work_and_a_stair_say_why_and_keep_their_m2():
    got, draft, _ = made(storey(d.ground(), out=("Garage",)))
    garage = called(got, "Garage")
    assert (garage["held"], garage["why"], garage["sizes"][0]["number"], garage["main_line"]) == ("not counted", "You said that it is not your work.", 17.4, None) and draft.aside
    a = d.ground()
    a["rooms"]["R2"] |= {"is": "stair", "ceiling": "none", "names": []}
    a["names_read"] = [x for x in a["names_read"] if x["name"] != "Utility"]
    got, _, _ = made(read(a))
    stair = called(got, None, "space")
    assert stair["held"] == "not counted" and "We took it for a stair" in stair["why"] and stair["sizes"][0]["number"] == 4.0


def test_a_space_in_no_room_and_a_room_the_checks_refused_stand_there_uncounted():
    got, _, _ = made(read(missing()), read(d.upper(), F))
    space, = (x for x in got["things"] if x["kind"] == "space" and x["floor"] == "f0")
    assert space["held"] == "not counted" and space["at"] and space["questions"] and space["sizes"][0]["from"] == "what the walls round it leave"
    a = d.ground()
    a["rooms"]["R3"]["loops"][0][0]["id"] = "N"               # a side that stands on another wall than it says
    got, _, _ = made(read(a))
    lost, = (x for x in got["things"] if x["held"] == "thrown out")
    assert lost["name"] == "Garage" and lost["sizes"][0]["number"] == 17.4 and "does not stand on the wall" in lost["why"] and lost["questions"]


def test_a_wall_in_doubt_leaves_the_others_of_its_line_as_they_are():
    """Three inside walls are one line; what is asked is about one of them."""
    a = d.ground()
    a["questions"] = [{"id": "Q1", "cause": "a wall with no line drawn on one side", "elements": ["U"]}]
    got, _, works = made(read(a))
    m = works[0].both[0]
    sure = {x["id"]: x["sure"] for x in got["things"] if x["kind"] == "inside wall"}
    doubted = f"f0-{m.ids[G, 'U']}"
    line, = (x for x in got["lines"] if x["item"].startswith("Inside walls, length"))
    assert line["sure"] == "in doubt" and set(line["things"]) == set(sure) and len(sure) == 3
    assert [i for i, x in sure.items() if x == "in doubt"] == [doubted]


def test_a_question_about_a_whole_floor_is_named_by_the_rooms_of_that_floor_and_makes_none_less_sure():
    """No stair was found on the ground floor of two: nobody knows in which room it is, so each of them names the question."""
    low, up = d.ground(), d.upper()
    for x in (*low["rooms"].values(), *up["rooms"].values()):
        x["is"] = "room"                                      # no corridor, where a stair might be taken to stand
    got, draft, _ = made(read(low), read(up, F))
    q, = (c.name for c in draft.causes if c.text.startswith("No stair was found on this storey"))
    its = [x for x in got["things"] if x["kind"] == "room"]
    assert [q in x["questions"] for x in its] == [x["floor"] == "f0" for x in its]
    assert not any(q in x["questions"] for x in got["things"] if x["kind"] != "room")


def test_what_every_room_of_a_floor_is_asked_about_stands_on_the_floor_and_not_on_each():
    got, _, _ = made(read(d.ground()), read(d.upper(), F))
    whole = {q["id"]: [(w["floor"], w["kind"]) for w in q["whole"]] for q in got["questions"]}
    finish = next(q["id"] for q in got["questions"] if q["text"].startswith("What floor, wall and ceiling finish"))
    assert whole[finish] == [("f0", "room")]                  # three rooms there; the two of the first floor are fewer than `MANY`, and keep it each
    rooms = [x for x in got["things"] if x["kind"] == "room"]
    assert [finish in {a["question"] for a in x["doubts"]} for x in rooms] == [x["floor"] == "f1" for x in rooms] and all(finish in x["questions"] for x in rooms)


def test_a_doubt_about_some_rooms_of_a_floor_stays_on_each_with_its_own_case():
    got, _, _ = made(read(d.ground()), read(d.upper(), F))
    names = next(q["id"] for q in got["questions"] if q["text"].startswith("One open space has more than one name"))
    assert {x["name"]: x["doubts"] for x in got["things"] if names in x["questions"]}["Kitchen + Dining Room"][-1] == {"question": names, "text": "more than one name in one open space"}
    assert next(q["whole"] for q in got["questions"] if q["id"] == names) == []


def test_where_each_of_them_has_a_case_of_its_own_each_keeps_its_line():
    """Three things that one question is about: with one and the same words it stands on the floor, with other words on each."""
    def things(*texts):
        return [{"id": "x", "sure": "in doubt", "floor": "f0", "kind": "inside door", "held": "counted", "questions": ["Q1"], "doubts": [{"question": "Q1", "text": x}]} for x in texts]
    state = {"x": lambda _: "No doubt found"}
    same, other = things("a door to check: no swing", *["a door to check: no swing"] * 2), things("a door to check: no swing", "a door to check: two tags", "a door to check: no swing")
    assert _told_once(same, state) == {"Q1": [{"floor": "f0", "kind": "inside door", "text": "a door to check: no swing"}]} and not any(x["doubts"] for x in same)
    assert _told_once(other, state) == {} and all(x["doubts"] for x in other)
    assert _told_once(things("the same", "the same"), state) == {}


def test_in_doubt_with_its_floor_alone_is_what_the_draft_would_say_without_the_floors_questions():
    """The garage has nothing of its own. The same garage with a side that our code drew is in doubt by itself, whatever the floor is asked."""
    got, _, _ = made(read(d.ground()), read(d.upper(), F))
    assert {x["name"]: x["floor_only"] for x in got["things"] if x["kind"] == "room" and x["floor"] == "f0"} == {"Kitchen + Dining Room": False, "Utility": False, "Garage": True}
    a = d.ground()
    a["rooms"]["R3"]["outline_basis"] = "assumed"
    got, _, _ = made(read(a), read(d.upper(), F))
    garage = called(got, "Garage")
    assert (garage["sure"], garage["floor_only"]) == ("in doubt", False)


def test_a_wall_in_doubt_by_how_its_line_was_measured_is_not_laid_on_the_floor():
    """Two walls on one line that is assumed, for a doubt that names one of them: the other has no doubt to tell, and is in doubt all the same."""
    a = d.ground()
    a["questions"] = [{"id": "Q1", "cause": "a wall with no line drawn on one side", "elements": ["U"]}]
    got, _, _ = made(read(a))
    for x in (x for x in got["things"] if x["kind"] == "inside wall" and x["sure"] == "in doubt"):
        assert not x["floor_only"]


def test_a_glass_screen_stands_where_the_rooms_beside_it_end_and_is_not_counted():
    """A line across the garage: two rooms of it, and a screen between them. One beside no room that is held has no place, and says so."""
    def side(p, q, of):
        return {"from": list(p), "to": list(q), "kind": "other" if of == "S1" else "wall", "id": of, "face": None if of == "S1" else "b"}
    a = d.ground()
    garage = a["rooms"].pop("R3")
    for n, (lo, hi) in enumerate(((0.0, 3.0), (3.0, 6.0))):
        sides = [side((5.1, lo), (8.0, lo), "S1" if n else "S"), side((8.0, lo), (8.0, hi), "E"), side((8.0, hi), (5.1, hi), "N" if n else "S1"), side((5.1, hi), (5.1, lo), "P")]
        a["rooms"][f"R3{n}"] = {**garage, "region": f"RG3{n}", "names": [f"Garage {n}"], "outline_m2": 8.7, "loops": [sides]}
    a["glass"] = [{"id": i, "start": [0, 0], "end": [0, 0], "what": "glass screen", "space": "RG3"} for i in ("S1", "S2")]
    got, _, _ = made(read(a))
    one, other = sorted((x for x in got["things"] if x["kind"] == "glass screen"), key=lambda x: x["id"])
    assert sorted(one["middle"]) == [[5.1, 3.0], [8.0, 3.0]] and one["at"] == [6.55, 3.0] and one["sizes"][0]["number"] == pytest.approx(2.9)
    assert (one["held"], one["sure"]) == ("not counted", None) and one["questions"] and "it is in no length of walls" in one["why"]
    assert "middle" not in other and other["no_place"] == "No room that we hold lies beside it."


def with_every_kind(held):
    """Of each kind of thing one that is known whole, and beside it one of which as little is known as the BIM model lets through: no size, no place, no mark, no outline.
    Put in by hand: a drawn house has none of most of them."""
    m, src = held.model, Source("P-1", 1, "made by the test")

    def value(n, basis=Basis.SCALED):
        return Value(n, basis if n is not None else Basis.MISSING)
    none, wall = value(None), next(i for i, w in m.walls.items() if not w.external)
    out = next(i for i, w in m.walls.items() if w.external)
    for n, (on, kind) in enumerate(((out, "window"), (out, "door"), (wall, "door"), (wall, "opening"))):
        m._openings[f"O{n}a"] = Opening(f"O{n}a", G, on, kind, value(1.0), value(0.0), value(0.9), value(2.1), src, mark=f"X{n}", leaf_size=LeafSize(value(0.8), none))
        m._openings[f"O{n}b"] = Opening(f"O{n}b", G, on, kind, none, none, none, none, src)
        m._openings[f"O{n}c"] = Opening(f"O{n}c", G, on, kind, value(3.0), value(0.9), none, value(2.1, Basis.ASSUMED), src)
    m._walls["W90"] = replace(m.walls[wall], id="W90", thickness_value=None, height=none, foot_below=none)
    m._walls["W91"] = replace(m.walls[out], id="W91", height=value(2.5), foot_below=value(0.3))
    m._lone_doors["L1"] = LoneDoor(G, ((1, 1), (1.9, 1)), value(0.9, Basis.ASSUMED), src, id="L1")
    m._lone_doors["L2"] = LoneDoor(G, ((1, 1), (1.9, 1)), none, src, id="L2")
    m._holes["H1"] = Hole(G, ((1, 1), (2, 1), (2, 2), (1, 2)), src, Basis.BY_EYE, id="H1")
    m._rooms["R90"] = Room(G, src, (), Basis.MISSING, none, ("Store",), id="R90")
    m._rooms["R91"] = Room(G, src, (), Basis.MISSING, none, (), ((1, 1),), id="R91")
    first = next(iter(m.rooms))
    m._ceiling_holes["C1"] = CeilingHole(first, ((1, 1), (2, 1), (2, 2), (1, 2)), src, Basis.ASSUMED, id="C1")
    return {"room", "space", "outside wall", "inside wall", "window", "outside door", "inside door", "open way", "door with no wall held", "hole in a floor", "hole in a ceiling"}


@pytest.mark.parametrize("counts", ["all lines", "no line", "lines of every thing"])
def test_a_thing_of_every_kind_whether_a_line_counts_it_or_not_and_however_little_is_known_of_it(counts):
    """Found on real houses: the whole file failed at a wall that no line counts. `lines of every thing`: one that names them all, so each is counted."""
    of = [listing.Storey(G, read(d.ground(), seen=(HIGH,)))]
    works = listing.works(of, {})
    draft, held = listing.draft(of, works), works[0].both[0]
    kinds = with_every_kind(held)
    m = held.model
    if counts != "all lines":
        lines = () if counts == "no line" else tuple(replace(x, line=replace(x.line, elements=(*x.line.elements, *m.walls, *m.openings, *m.lone_doors, *m.holes, *m.ceiling_holes))) for x in draft.lines if not x.is_total)
        more = tuple(replace(lines[0], ref=f"Z.{n}", line=replace(lines[0].line, item=item, room=None)) for n, item in enumerate((li.INSIDE_WALL, li.OUTSIDE_WALL, li.INSIDE_DOOR, li.OUTSIDE_DOOR, li.WINDOW))) if lines else ()
        draft = replace(draft, groups=(Group(None, (*lines, *more)),))
    got = scene(ABOUT, [Floor(G)], works, draft)
    fits(got)
    as_held(got, works)
    assert {x["kind"] for x in got["things"]} == kinds
    state = {k: {x["held"] for x in got["things"] if x["kind"] == k} for k in kinds - {"room", "space"}}
    assert counts == "all lines" or set(map(frozenset, state.values())) == {frozenset({"not counted" if counts == "no line" else "counted"})}, state
    at = {x["id"]: x for x in got["things"]}
    assert at["f0-R90"]["why"].startswith("Its name was read, and no line round it") and at["f0-R90"]["no_place"] and at["f0-R91"]["at"] == [1, 1]
    assert at["f0-O2b"]["no_place"] and at["f0-O2c"]["at"] and at["f0-O2c"]["top"] is None and at["f0-O2a"]["top"]["m"] == 2.1
    assert at["f0-W90"]["foot"] is at["f0-W90"]["top"] is None and at["f0-W91"]["foot"]["m"] == -0.3 and at["f0-W91"]["top"]["m"] == 2.5
    assert [x["number"] for x in at["f0-L2"]["sizes"]] == [None] and at["f0-L2"]["sizes"][0]["from"] == "not known"


@pytest.mark.parametrize("out", [(w.name,) for w in work.WORKS if w.items] + [tuple(w.name for w in work.WORKS)], ids=lambda x: x[0] if len(x) == 1 else "all")
def test_a_kind_of_work_that_is_ruled_out_leaves_its_things_uncounted_and_in_the_file(out):
    of = [read(d.ground(), doors=d.doors(d.door(1, "P", (5.05, 3.0))), seen=(HIGH,)), read(d.upper(), F)]
    got, _, _ = made(*of, not_yours=out)
    for name, kind in (("Inside walls", "inside wall"), ("Outside walls", "outside wall"), ("Inside doors", "inside door")):
        assert {x["held"] for x in got["things"] if x["kind"] == kind} == {"not counted" if name in out else "counted"}


def test_a_later_edition_says_that_its_changes_are_not_worked_out():
    assert made(read(d.ground()))[0]["changed"] == [] and made(read(d.ground()), about=replace(ABOUT, number=2))[0]["changed"] is None


def test_what_is_not_worked_out_is_said():
    got, _, _ = made(read(d.ground()))
    assert got["gaps"] is None and got["why_no_gaps"] and all(x["first_seen"] is None for x in got["things"])
    assert {"What our checks threw out, but for rooms"} <= {x["what"] for x in got["not_measured"]}


# ---- words -----------------------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("names", "want"), [
    (["Kitchen"], "kitchen"), (["Kitchen / Dining"], "kitchen"), (["Living Room", "Kitchen"], "kitchen"), (["Bedroom 2"], "sleeping"), (["MASTER BEDROOM"], "sleeping"), (["En-suite"], "wet"), (["WC"], "wet"),
    (["Landing"], "hall"), (["Store"], "storage"), (["Bedroom", "Bathroom"], None), (["Kitchen", "Bedroom"], None), (["Observatory"], None), (["Kitchen Observatory"], None), (["Room"], None), ([], None),
    (["Storeroom"], None), (["Sittingbourne"], None),
])
def test_the_use_of_a_room_by_whole_words_alone(names, want):
    assert words.use(names) == want


def test_every_basis_of_the_bim_model_has_its_words():
    assert set(words.FROM) == set(Basis)


# ---- the contract ----------------------------------------------------------------------------------------------------------------------------------

def test_the_made_up_example_of_the_contract_fits_the_schema():
    """As long as the first number is 1, this very file must fit. Red: the first number goes up, the viewer is mended in the same PR, and the example is made anew."""
    got = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    fits(got)
    assert got["contract"].startswith("1.")


@pytest.mark.parametrize("where", ["", "floors", "things", "questions", "lines", "not_measured"])
def test_a_field_the_schema_does_not_know_and_one_that_is_gone_are_red(where):
    got = made(read(d.ground()))[0]
    of = got[where][0] if where else got
    with pytest.raises(jsonschema.ValidationError, match="made_up"):
        of["made_up"] = 1
        fits(got)
    del of["made_up"], of[next(iter(of))]
    with pytest.raises(jsonschema.ValidationError, match="required"):
        fits(got)


def test_each_field_of_the_contract_says_what_it_means():
    def bare(x, at=""):
        for k, v in x.get("properties", {}).items():
            inner = v.get("items", v)
            if "description" not in v and "description" not in inner and v.get("type") != "object":
                yield f"{at}{k}"
            for of in (v, inner, *v.get("anyOf", ())):
                yield from bare(of, f"{at}{k}.")
    assert list(bare(SCHEMA)) == []


def test_no_total_is_an_item_of_its_own_things():
    got, _, _ = made(read(d.ground()), read(d.upper(), F))
    house, = (x for x in got["lines"] if x["floor"] is None and x["item"].startswith("Floor"))
    assert set(house["things"]) == {x["id"] for x in got["things"] if x["kind"] == "room"} and li.HOUSE.lower() in house["text"]
