"""A height a person answers with (design: architecture/design/questions.md, "An answered height"): what it moves, each sum by hand, and what it does not settle."""
from __future__ import annotations

import json
import random
from dataclasses import replace
from pathlib import Path

import pytest

from bim.bimmodel import Basis
from bim.joblist import by_eye as eye
from bim.joblist import held as hd
from bim.joblist import lines as li
from bim.joblist import printed as pr
from bim.joblist import questions as qs
from bim.reader.job.heights.settle import CAUSES, NOT_PRINTED, NOT_SURE, Asked
from tests import joblist_house as d
from tests.test_joblist import F, G, drawn_house, get
from tests.test_joblist_answers import run
from tests.test_joblist_printed import (
    FROM,
    HAND,
    OPEN,
    PLACES,
    asks,
    file,
    ground,
    guess,
    h,
    reading,
    said,
)

ANEW = ("wall_wait", "wall_head", "wall_side", "outside_top")         # where a wall stops: asked in other words once a height beside it is known
ALL_G = tuple(n for n, _ in PLACES[G])


def assumed(metres=2.4):
    """The whole storey on one assumed height, one question."""
    return ground(assumed=[h(metres, *ALL_G, basis=Basis.ASSUMED)], asked=[Asked(NOT_PRINTED, ALL_G, FROM)])


def place(got, kind="height_none", n=0):
    return asks(run(got), kind).spots[n].place


def everywhere(got, key, kind="height_none"):
    """The same answer at each of its places, as the page's "same answer here and in the next places" gives it."""
    return {s.place: key for s in asks(run(got), kind).spots}


def numbers(w):
    return {x.key: x.quantity for x in w.lines}


def test_an_assumed_height_answered_with_another_moves_every_line_on_it_exactly():
    got = reading(assumed())
    before, w = run(got), run(got, said=everywhere(got, "other=2.55"))
    tall = (li.ROOM_WALLS, li.WALL_GROSS, li.OUTSIDE_GROSS)
    was, now = numbers(before), numbers(w)
    first = before.both[0]
    long = {i: li.room_walls(first, i).gross / 2.4 for i in first.model.rooms} | {li.TOTAL: sum(li.room_walls(first, i).gross / 2.4 for i in first.model.rooms)}
    assert was.keys() == now.keys()
    for k, x in now.items():
        if k[1] in (li.WALL_GROSS, li.OUTSIDE_GROSS):
            assert x == pytest.approx(was[k] * 2.55 / 2.4), k
        elif k[1] in (li.WALL_NET, li.ROOM_WALLS, li.OUTSIDE_NET):       # what the doors take off stays: they are lower than both
            gross = {li.WALL_NET: li.WALL_GROSS, li.OUTSIDE_NET: li.OUTSIDE_GROSS}.get(k[1])
            assert x - was[k] == pytest.approx(now[k[0], gross, *k[2:]] - was[k[0], gross, *k[2:]] if gross else 0.15 * long[k[2]]), k
        else:
            assert x == was[k], k
    garage = get(w.lines, G, li.ROOM_WALLS, "Garage")
    assert garage.quantity == pytest.approx(17.8 * 2.55) and "said by the estimator" in garage.how and "2.550 m" in garage.how
    assert all(any(x.item == i for x in w.lines) for i in tall)
    assert {(r.height.number, r.height.basis) for r in w.both[0].model.rooms.values()} == {(2.55, Basis.SAID)}
    assert len([x for x in w.both[0].doubts if x.kind == "height_none"]) == 3            # each room's once, with its answer
    q = w.both[0].model.questions[next(iter(w.both[0].model.rooms.values())).height.question]
    assert q.answer == "Another height: 2.550 m from floor to ceiling" and w.both[0].refused == []


def test_answered_with_the_same_number_the_numbers_stay_and_only_the_question_goes():
    got = reading(assumed())
    before = run(got)
    w = run(got, said=everywhere(got, "other=2.4"))
    assert numbers(w) == numbers(before)
    assert {q.id for q in before.open} - {q.id for q in w.open} == {"height_none"} and not {q.id for q in w.open} - {q.id for q in before.open}
    assert {s.place for q in before.open for s in q.spots} - {s.place for q in w.open for s in q.spots} == set(everywhere(got, ""))
    assert get(before.lines, G, li.ROOM_WALLS, "Garage").basis is Basis.ASSUMED


@pytest.mark.parametrize(("key", "why"), [("other=24", "24.000 m can be no height from floor to ceiling: a room is 1.8 to 6.0 m high"), ("other=2550", "in metres"), ("other=1.79", "1.8 to 6.0"),
                                          ("other=", "is no height"), ("other=high", "is no height"), ("other=-2.4", "is no height"), ("so=2.4", "takes no height"), ("else=2.4", "takes no height")])
def test_a_number_that_can_be_no_height_is_refused_with_its_reason(key, why):
    got = reading(assumed())
    with pytest.raises(ValueError, match=why):
        run(got, said={place(got): key})


def test_an_answer_without_a_number_does_what_it_did():
    got = reading(assumed())
    before, w = run(got), run(got, said={place(got): "other"})
    assert numbers(w) == numbers(before) and get(w.lines, G, li.ROOM_WALLS, "Garage").basis is Basis.ASSUMED


def test_one_room_answered_moves_its_own_walls_and_leaves_the_next_rooms():
    got = reading(ground(heights=[h(2.4, "Kitchen", "Dining Room", "Utility")], asked=[Asked(NOT_SURE, ("Garage",), "2.400 m or 2.700 m")]))
    before, w = run(got), run(got, said={place(got, "height_unsure"): "one=2.7"})
    assert not [x for x in before.lines if x.item == li.ROOM_WALLS and x.what == "Garage"]
    assert get(w.lines, G, li.ROOM_WALLS, "Garage").quantity == pytest.approx(17.8 * 2.7)
    for room in ("Utility", OPEN):
        assert get(w.lines, G, li.ROOM_WALLS, room) == get(before.lines, G, li.ROOM_WALLS, room)


def test_two_rooms_of_one_question_take_two_answers():
    # the words of their questions are the same; each answer is its own room's, and the walls beside the third room still wait for its own
    got = reading(assumed())
    at = {s.place.split("|")[2]: s.place for s in asks(run(got), "height_none").spots}
    w = run(got, said={at["Utility"]: "other=2.3", at["Garage"]: "other=2.7"})
    m = w.both[0].model
    assert {r.names: (r.height.number, r.height.basis) for r in m.rooms.values()} == {("Kitchen", "Dining Room"): (2.4, Basis.ASSUMED), ("Utility",): (2.3, Basis.SAID), ("Garage",): (2.7, Basis.SAID)}
    assert {r.names: m.questions[r.height.question].answer for r in m.rooms.values()} == {
        ("Kitchen", "Dining Room"): None, ("Utility",): "Another height: 2.300 m from floor to ceiling", ("Garage",): "Another height: 2.700 m from floor to ceiling"}
    assert [s.place for s in asks(w, "height_none").spots] == [at["Kitchen+Dining Room"]] and w.both[0].refused == []
    for name in ("Utility", "Garage"):
        room, = (i for i, r in m.rooms.items() if r.names == (name,))
        d_, = (x for x in w.both[0].doubts if x.kind == "height_none" and room in x.about)
        assert not [i for i in d_.about if i in m.rooms and i != room] and d_.settled


def test_a_space_of_two_names_takes_the_one_height_answered():
    got = reading(ground(heights=[h(2.4, "Kitchen"), h(2.6, "Dining Room")]))
    w = run(got, said={place(got, "height_parts"): "one=2.5"})
    x = get(w.lines, G, li.ROOM_WALLS, OPEN)
    assert "2.500 m from floor to ceiling, said by the estimator" in x.how and "height_parts" not in {q.id for q in w.open}
    assert [s.answer for q in w.questions if q.id == "height_parts" for s in q.spots] == ["Yes, one height: 2.500 m from floor to ceiling"]


def test_the_storeys_height_from_floor_to_floor():
    got = reading(ground(asked=[Asked(NOT_SURE, (), "its floor level")]))
    spot, = asks(run(got), "level_unsure").spots              # the top storey: that height would go into no number, so none is taken
    assert "goes into no number" in spot.text and not any(c.takes for c in spot.choices)
    with pytest.raises(ValueError, match="takes no height"):
        run(got, said={spot.place: "yes=2.7"})
    of = pr.storeys(file((G, PLACES[G], {"asked": [Asked(NOT_SURE, (), "its floor level")]})), [G, F])
    two = [hd.Reading(st, a, d.doors(), 50, "P-1", printed=of[st]) for st, a in ((G, d.ground()), (F, d.upper()))]
    with pytest.raises(ValueError, match="a storey is 2.0 to 6.0"):
        run(two, said={place(two, "level_unsure"): "yes=1.9"})
    before, w = run(two), run(two, said={place(two, "level_unsure"): "yes=2.7"})
    assert not [x for x in before.lines if x.item == li.OUTSIDE_GROSS] and "level_unsure" not in {q.id for q in w.open}
    gross = get(w.lines, G, li.OUTSIDE_GROSS)
    girth = get(w.lines, G, li.ROUND).quantity
    assert gross.quantity == pytest.approx(girth * 2.7) and "said by the estimator" in gross.how and w.both[0].refused == []


def test_a_height_from_floor_to_floor_on_the_top_storey_changes_nothing_and_does_not_stop_the_run():
    top = [hd.Reading(G, d.ground(), d.doors(), 50, "P-1", seen=(eye.Height(2.4, HAND), eye.Rise(2.7, HAND)))]
    bare = [hd.Reading(G, d.ground(), d.doors(), 50, "P-1", seen=(eye.Height(2.4, HAND),))]
    assert numbers(run(top)) == numbers(run(bare)) and "No storey stands over them" in said(run(top).both[0], "outside_top")[0][1]


def test_the_state_of_a_line_is_no_better_than_its_weakest_height():
    got = reading(ground(heights=[h(2.4, "Kitchen", "Dining Room", "Utility")], **guess(2.4, "Garage")))
    w0 = run(got)
    heads = {s.place: "yes" for s in asks(w0, "wall_head").spots} | {s.place: "so" for s in asks(w0, "outside_top").spots}
    w = run(got, said=heads | {place(got): "other=2.4"})
    flat = {s.place: "flat" for s in asks(w, "ceiling").spots}
    w = run(got, said=heads | flat | {place(got): "other=2.4"})
    assert get(w.lines, G, li.ROOM_WALLS, "Garage").known is Basis.SAID
    mixed = get(w.lines, G, li.WALL_GROSS)
    assert mixed.known is Basis.BY_EYE and not mixed.clear and "read by code or said by the estimator" in mixed.how
    assert get(w.lines, G, li.OUTSIDE_GROSS).known is Basis.BY_EYE


def test_a_room_whose_walls_stop_lower_rests_on_their_height_too():
    got = reading(ground(**guess(2.4, "Garage")), seen=[eye.Height(2.2, HAND, of_walls=True)])
    w = run(got, said={place(got): "other=2.55"})
    x = get(w.lines, G, li.ROOM_WALLS, "Garage")
    assert x.known is Basis.BY_EYE and x.quantity == pytest.approx(17.8 * 2.55 - 0.35 * 6.0)          # the side it shares, 6 m long, stops at 2.2 m


def test_two_readings_take_the_one_answer_also_where_only_one_of_them_asked():
    other = d.ground()
    other["walls"]["P"]["face_a"][1][1] -= 0.01
    got = assumed()
    w = run(reading(got), reading(got, other), said=everywhere(reading(got), "other=2.55"))
    for held in w.both:
        assert {r.height.number for r in held.model.rooms.values()} == {2.55} and said(held, "level") == []
    assert "height_none" not in {q.id for q in w.open} and "differ" not in {q.id for q in w.open}


def test_an_answered_height_stays_when_a_wall_is_said_to_be_none():
    a = d.ground()
    a["walls"]["P"]["face_b"] = [[5.7, 0], [5.7, 6.0]]        # 700 mm: is it a wall?
    a["rooms"]["R3"]["loops"][0][0]["from"] = a["rooms"]["R3"]["loops"][0][3]["to"] = [5.7, 0]
    a["rooms"]["R3"]["loops"][0][3]["from"] = a["rooms"]["R3"]["loops"][0][2]["to"] = [5.7, 6.0]
    a["rooms"]["R3"]["outline_m2"] = 2.3 * 6
    got = reading(assumed(), a)
    first = run(got)
    w = run(got, said={asks(first, "not_new").spots[0].place: "no"} | everywhere(got, "other=2.55"))
    assert w.both[0].refused == [] and len(w.both[0].model.rooms) == 2 and {r.height.number for r in w.both[0].model.rooms.values()} == {2.55}
    assert "height_none" not in {q.id for q in w.open} and any(x.kind == "wall_out" for x in w.both[0].doubts)


def test_the_answer_wins_over_a_height_by_hand_for_other_rooms_and_never_touches_them():
    got = reading(ground(**guess(2.4, "Garage")), seen=[eye.Height(2.6, HAND, ("Utility",))])
    w = run(got, said={place(got): "other=2.55"})
    assert {r.names: r.height.number for r in w.both[0].model.rooms.values()} == {("Kitchen", "Dining Room"): None, ("Utility",): 2.6, ("Garage",): 2.55}


@pytest.mark.parametrize("seed", range(12))
def test_whatever_is_asked_a_number_settles_its_own_question_and_no_other(seed):
    by = random.Random(seed)
    s = {"heights": [], "assumed": [], "asked": []}
    for name in ALL_G:
        m, what = by.choice((2.4, 2.5)), by.choice(("height", "assumed", *CAUSES))
        if what in ("height", "assumed"):
            s["heights" if what == "height" else "assumed"].append(h(m, name, basis=Basis.DIMENSIONED if what == "height" else Basis.ASSUMED))
        if what != "height":
            s["asked"].append(Asked(NOT_PRINTED if what == "assumed" else what, (name,), f"{m:.3f} m is assumed, for {name}" if what == "assumed" else "2.4 or 2.6"))
    got = reading(ground(**s))
    before = run(got)
    for q in before.open:
        for spot in q.spots:
            c = next((c for c in spot.choices if c.takes), None)
            if not c:
                continue
            w = run(got, said={spot.place: f"{c.key}=2.45"})
            left = {x.place for y in w.open for x in y.spots if y.id in qs.ASKED}
            gone = {x.place for y in before.open for x in y.spots} - left - {spot.place}
            assert spot.place not in left and not [p for p in gone if not p.startswith(ANEW)]      # those are asked anew, in other words
            assert not gone or {p.split("|")[0] for p in left} & set(ANEW)
            assert w.both[0].refused == [] and not any(x.kind == "ceiling" and x.settled for x in w.both[0].doubts)


def tall_door(m):
    return d.doors(d.door(1, "P", (5.05, 3.0), hole_h=[m, "schedule"], leaf_h=[m - 0.05, "schedule"]))


def test_a_wall_up_to_a_taller_door_is_no_area_a_person_said():
    # every room said 2.55 m; a door of 2.8 m is printed in the 6.0 m wall P, which goes up to it (W1.380): that height is the sheet's, not the person's
    got = [replace(reading(assumed())[0], doors=tall_door(2.8))]
    w = run(got, said=everywhere(got, "other=2.55"))
    said_all = run(reading(assumed()), said=everywhere(reading(assumed()), "other=2.55"))
    assert get(w.lines, G, li.WALL_GROSS).known is Basis.BY_EYE and get(said_all.lines, G, li.WALL_GROSS).known is Basis.SAID
    assert get(w.lines, G, li.WALL_GROSS).quantity - get(said_all.lines, G, li.WALL_GROSS).quantity == pytest.approx(6.0 * (2.8 - 2.55))


def test_a_storey_said_from_floor_to_floor_is_the_most_a_door_in_a_wall_can_be():
    of = pr.storeys(file((G, PLACES[G], {"asked": [Asked(NOT_PRINTED, ALL_G, "none printed"), Asked(NOT_SURE, (), "its floor level")]}), (F, PLACES[F], {})), [G, F])
    got = [hd.Reading(st, a, x, 50, "P-1", printed=of[st]) for st, a, x in ((G, d.ground(), tall_door(2.9)), (F, d.upper(), d.doors()))]
    rooms, storey = {place(got, "level"): "one=2.4"}, {place(got, "level_unsure"): "yes=2.7"}

    def wall(said):
        first = run(got, said=said).both[0]
        return first.model.walls[first.ids[G, "P"]].height.number
    assert wall(rooms) == 2.9 and wall(rooms | storey) is None


def test_the_command_takes_the_number_and_says_it_and_refuses_a_wrong_one(tmp_path: Path):
    house, setting, saved = drawn_house(tmp_path)
    setting["heights"] = saved("heights.json", file((G, PLACES[G], {"assumed": [h(2.4, *ALL_G, basis=Basis.ASSUMED)], "asked": [Asked(NOT_PRINTED, ALL_G, FROM)]})) | {"job": "drawn"})
    path = Path(saved("house.json", setting))
    house.main(path, tmp_path / "one")
    q = next(x for x in json.loads((tmp_path / "one" / "list.json").read_text())["questions"] if x["id"] == "height_none")

    def answer(key):
        return Path(saved("answers.json", {"answers": [{"question": "height_none", "spots": dict.fromkeys(q["spots"], key), "seconds": 3, "date": "2026-01-05"}]}))
    house.main(path, tmp_path / "two", answer("other=2.55"))
    out = json.loads((tmp_path / "two" / "list.json").read_text())
    line = next(x for x in out["lines"] if (x["storey"], x["item"], x["what"]) == (G, li.ROOM_WALLS, "Garage"))
    assert out["missed_marks"] == [] and line["quantity"] == pytest.approx(17.8 * 2.55)
    assert any(x["by"] == "your answers" and x["what"] == "Garage" and x["item"] == li.ROOM_WALLS for x in out["changes"])
    with pytest.raises(ValueError, match="24.000 m can be no height"):
        house.main(path, tmp_path / "three", answer("other=24"))
