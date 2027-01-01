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

from bim.bimmodel import Basis
from bim.joblist import doubts as db
from bim.joblist import held as hh
from bim.joblist import lines as li
from bim.run import listing
from bim.viewer import words
from bim.viewer.scene import About, Floor, scene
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
    assert (garage["held"], garage["why"], garage["sizes"][0]["number"], garage["main_line"]) == ("not counted", "You said that it is not your work.", 17.4, None) and draft.not_theirs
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


def test_a_later_edition_says_that_its_changes_are_not_worked_out():
    assert made(read(d.ground()))[0]["changed"] == [] and made(read(d.ground()), about=replace(ABOUT, number=2))[0]["changed"] is None


def test_what_is_not_worked_out_is_said():
    got, _, _ = made(read(d.ground()))
    assert got["gaps"] is None and got["why_no_gaps"] and all(x["first_seen"] is None for x in got["things"])
    assert {"Glass screens", "What our checks threw out, but for rooms"} <= {x["what"] for x in got["not_measured"]}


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
