"""W1.572: a person parts a run of inside wall by metres, into types, glazed screen and what stands already (design: architecture/design/wall-types.md, "A wall
that changes kind on its way"). Houses drawn by code, every name and size invented."""
from __future__ import annotations

import json
import random
from collections import Counter
from dataclasses import asdict, replace
from itertools import pairwise

import pytest

from bim.bimmodel import Basis, WallPart
from bim.joblist import held as hh
from bim.joblist import lines as li
from bim.joblist import needs
from bim.joblist import old_walls as ow
from bim.joblist.scope import PartSaid, place
from bim.joblist.wall_types import SCREEN, STANDS, runs_of
from bim.run import by_type, listing
from bim.run.gates import Refused
from tests import joblist_house as d
from tests.test_by_type import job, questions
from tests.test_draft import HIGH
from tests.test_joblist_answers import random_house
from tests.test_joblist_heights import high
from tests.test_part_of_job import three_on_the_right
from tests.test_run_parts import G
from tests.test_shared_sides import AT

INSIDE = (li.INSIDE_WALL, li.WALL_GROSS, li.WALL_NET)
DOOR = d.door(1, "P", (d.P + 0.05, 1.5), hole_w=[0.9, "schedule"], hole_h=[2.1, "schedule"])


def reading(**more):
    return hh.Reading(G, d.ground(), d.doors(DOOR), 50, "P-1", seen=(HIGH,), **more)


def asked_of(r):
    return by_type.asked({"inside_walls": runs_of(hh.hold([r]), r.storey)}, True)


QUESTION = asked_of(reading())
P = next(x["place"] for x in QUESTION["inside_walls"] if x["walls"] == ["P"])
N = next(x["wall"] for x in QUESTION["inside_walls"] if x["place"] == P)


def said(types, question=QUESTION):
    return by_type.taken({**AT, "types": types}, G, question)


def inside(lines):
    return {(x.item, x.what.partition(", ")[0]): x for x in lines if x.item in INSIDE}


PARTS = {"S1": {"parts": {P: [[0, 2.0]]}, "made": "framed"}, SCREEN: {"parts": {P: [[2.0, 3.5]]}}, STANDS: {"parts": {P: [[5.0, "end"]]}}}


def test_metres_count_from_the_marked_end_and_the_door_comes_off_the_part_it_stands_in():
    """P is 6.0 m and stands upright, so the metres count from its upper end, at y = 6.0. The door is at y = 1.5: 4.5 m from there, in what nobody gave."""
    assert next(x["from"][1] for x in QUESTION["inside_walls"] if x["place"] == P) == pytest.approx(6.0)
    got = inside(li.lines(hh.hold([reading(types=said(PARTS))])))
    assert {k: round(x.quantity, 2) for k, x in got.items() if k[0] == li.INSIDE_WALL} == {
        (li.INSIDE_WALL, "type S1"): 2.0, (li.INSIDE_WALL, "type not given"): 5.6, (li.INSIDE_WALL, SCREEN): 1.5, (li.INSIDE_WALL, STANDS): 1.0}
    assert not {(i, w) for i in INSIDE[1:] for w in (SCREEN, STANDS)} & got.keys()
    off = {w: got[li.WALL_GROSS, w].quantity - got[li.WALL_NET, w].quantity for w in ("type S1", "type not given")}
    assert off == pytest.approx({"type S1": 0.0, "type not given": 0.9 * 2.1}) and got[li.WALL_GROSS, "type S1"].quantity == pytest.approx(2.0 * 2.4)
    ((_, ((a, b),)),) = got[li.INSIDE_WALL, "type S1"].spans
    assert b - a == pytest.approx(2.0)


def test_a_part_shorter_than_the_door_in_it_loses_its_own_piece_and_is_never_below_zero():
    """The door is 0.9 m wide, its middle 4.5 m from the marked end: it stands from 4.05 to 4.95. S1 is 0.4 m of that, all door; S2 begins in the door."""
    parts = {"S1": {"parts": {P: [[4.3, 4.7]]}}, "S2": {"parts": {P: [[4.7, "end"]]}}}
    got = inside(li.lines(hh.hold([reading(types=said(parts))])))
    gross, net = ({w: got[i, w].quantity for w in ("type S1", "type S2", "type not given")} for i in INSIDE[1:])
    off = {w: gross[w] - net[w] for w in gross}
    assert off == pytest.approx({"type S1": 0.4 * 2.1, "type S2": 0.25 * 2.1, "type not given": 0.25 * 2.1}) and min(net.values()) > 0
    lines = [got[li.WALL_NET, w] for w in gross]              # each names the door that it loses a piece of, with its sheet
    assert all("for 1 opening(s)" in x.how and len(x.doors) == 1 and x.doors[0].id in x.elements for x in lines)
    assert all("1 opening stands across the end of a part: each part loses its own piece of it" in got[li.WALL_NET, w].how for w in gross)


@pytest.mark.parametrize("seed", range(60))
def test_no_area_is_below_zero_wherever_a_wall_is_cut_and_the_parts_add_up(seed):
    """Also a door as high as its wall, and one as wide as it: what is left of a part that is all door is nothing, never less."""
    by = random.Random(seed)
    doors = [d.door(1, "P", (d.P + 0.05, by.uniform(1.0, 2.4)), hole_w=[by.choice([0.9, 1.6]), "schedule"], hole_h=[by.choice([2.1, 2.4]), "schedule"]),
             d.door(2, "P", (d.P + 0.05, by.uniform(4.0, 5.0)), hole_w=[0.9, "schedule"], hole_h=[2.1, "schedule"])]
    r = hh.Reading(G, d.ground(), d.doors(*doors), 50, "P-1", seen=(HIGH,))
    whole_, cuts = inside(li.lines(hh.hold([r]))), [0, *sorted(by.uniform(0.01, 5.98) for _ in range(by.randint(1, 8))), "end"]
    types = {f"S{n}": {"parts": {P: [[a, b]]}} for n, (a, b) in enumerate(pairwise(cuts)) if b == "end" or b > a}
    got = inside(li.lines(hh.hold([replace(r, types=said(types))])))
    for item in INSIDE:
        assert sum(x.quantity for (i, _), x in got.items() if i == item) == pytest.approx(sum(x.quantity for (i, _), x in whole_.items() if i == item), abs=1e-6)
    assert all(x.quantity >= 0 for x in got.values())


def test_each_line_says_what_it_is_and_what_is_in_no_area():
    got = inside(li.lines(hh.hold([reading(types=said(PARTS))])))
    assert "2.00 m of it is a part of a wall, as you gave it" in got[li.INSIDE_WALL, "type S1"].how
    assert "the walls of the rooms beside it still hold it" in got[li.INSIDE_WALL, SCREEN].how and "no work of yours" in got[li.INSIDE_WALL, STANDS].how
    assert all("not in any area, as you said: 1.50 m of glazed screen and 1.00 m that stand already" in got[i, w].how for i in INSIDE[1:] for w in ("type S1", "type not given"))
    assert all(x.basis is Basis.SAID for (item, _), x in got.items() if item == li.INSIDE_WALL)
    assert {w for (_, w), x in got.items() if any(y.kind == "type" for y in x.doubts)} == {"type not given"}
    assert "1.50 m of it is what you left of walls that you parted" in got[li.INSIDE_WALL, "type not given"].how
    assert not any("part it by metres" in x.how for x in got.values())


def test_a_wall_typed_as_a_whole_says_that_it_may_change_kind_and_one_with_no_type_does_not():
    got = inside(li.lines(hh.hold([reading(types=said({"S1": {"walls": [P]}}))])))
    assert {w for (_, w), x in got.items() if "a wall may change kind on its way: part it by metres" in x.how} == {"type S1"}
    assert not any("part it by metres" in x.how for x in li.lines(hh.hold([reading()])))


def test_a_whole_wall_may_be_a_screen_or_stand_already():
    got = inside(li.lines(hh.hold([reading(types=said({"Glazed  Screen": {"walls": [P]}}))])))
    assert got[li.INSIDE_WALL, SCREEN].quantity == pytest.approx(6.0) and {w for _, w in got} == {SCREEN, "type not given"}


@pytest.mark.parametrize(("bad", "words"), [
    ({"S1": {"parts": {P: [[0, 7.0]]}}}, f"wall {N}: it is 6.00 m long, and a part of it can not end at 7 m"),
    ({"S1": {"parts": {P: [[3.0, 3.0]]}}}, "can not go from 3 m to 3 m"), ({"S1": {"parts": {P: [[-1, 3.0]]}}}, "can not go from -1 m"),
    ({"S1": {"parts": {P: [[0, 3.0]]}}, SCREEN: {"parts": {P: [[2.0, "end"]]}}}, "two of its parts lie over each other, from 2 m to 3 m"),
    ({"S1": {"parts": {P: [[0, 3.0]], }, "walls": [P]}}, "it has type 1 as a whole, and a part of it is given too"),
    ({"S1": {"walls": [P]}, STANDS: {"parts": {P: [[0, "end"]]}}}, "it has type 1 as a whole"),
    ({SCREEN: {"walls": [P]}, "S1": {"parts": {P: [[0, 1.0]]}}}, "two of its parts lie over each other"),
    ({SCREEN: {"walls": [P]}, "S1": {"walls": [P]}}, "has type 1 already"), ({SCREEN: {"walls": [P], "made": "framed"}}, "or what is new and of no known type, has none"),
    ({"S1": {"parts": {"3": [[0, 1.0]]}}}, "not by its number"), ({"S1": {"parts": {P: []}}}, "that is no answer"), ({"S1": {"parts": [P]}}, "that is no answer"),
    *(({"S1": {"parts": {P: [x]}}}, "two numbers of metres") for x in (3.0, [0], [0, "rest"], ["0", 1.0], [0, True], [0, float("nan")]))])
def test_parts_that_cannot_be_are_refused_in_a_plain_sentence(bad, words):
    with pytest.raises(Refused, match=words) as e:
        said(bad)
    assert "S1" not in str(e.value)                           # a refusal goes into the status file


def test_the_first_sheet_says_the_parts():
    told = by_type.typed(said(PARTS), QUESTION)
    assert told == (f" You typed the types of its inside walls: S1, framed. Wall {N}: 1.00 m stands already, 1.50 m glazed screen, 2.00 m S1, 1.50 m with no type given."
                    " New by that: 7.60 m, on 3 of its 3 inside walls, 5.60 m of it with no type given. 2 of its 3 inside walls have no type given at all.")


def test_the_answer_comes_back_out_of_the_file_as_it_was():
    x = said(PARTS)
    assert by_type.QUESTION.read(json.loads(json.dumps(asdict(x)))) == x
    old = {k: v for k, v in json.loads(json.dumps(asdict(x))).items() if k != "parts"}
    assert by_type.QUESTION.read(old) == replace(x, parts=())           # a run answered before this


def test_the_question_which_type_stays_for_a_wall_that_is_not_parted_to_its_end():
    def about(types):
        h = hh.hold([reading(types=said(types))])
        return {i for x in h.doubts if x.kind == "type" for i in x.about} & {h.ids[G, "P"]}
    assert about(PARTS) and not about({"S1": {"parts": {P: [[0, 2.0]]}}, STANDS: {"parts": {P: [[2.0, "end"]]}}})


def some_types(by, question):
    """Each run whole, or parted anywhere, or left."""
    types = {name: {"walls": [], "parts": {}} for name in ("S1", "S2", SCREEN, STANDS)}
    for x in question["inside_walls"]:
        if (how := by.random()) < 0.2:
            continue
        if how < 0.4:
            types[by.choice([*types])]["walls"].append(x["place"])
            continue
        long = x["along"][-1][2]
        cuts = [0.0, *sorted(by.uniform(0.01, long - 0.02) for _ in range(by.randint(1, 3))), "end"]
        for a, b in pairwise(cuts):
            if by.random() < 0.8 and (b == "end" or b > a):
                types[by.choice([*types])]["parts"].setdefault(x["place"], []).append([a, b])
    return {n: {k: v for k, v in x.items() if v} for n, x in types.items() if x["walls"] or x["parts"]}


@pytest.mark.parametrize("seed", range(40))
def test_the_parts_make_up_every_run_with_a_part_of_the_job_and_an_old_plan_at_once(seed):
    """Random houses. Each length, area and door is once in the two lists together, whatever is typed, whosever the rooms are; and what stands, is new or is not
    clear makes up each length to the millimetre."""
    by = random.Random(seed)
    (readings, _), _ = random_house(by)
    of = []
    for r in readings:
        r = replace(r, seen=(HIGH,))
        h = hh.hold([r])
        cut = [(w, sorted((by.uniform(0, w.length), by.uniform(0, w.length)))) for w in h.model.walls.values()]
        r = replace(r, old=ow.OldWalls(ow.Source("old.pdf", 1, "the old plan"), "", tuple(
            (w.face_a, w.face_b, (WallPart(0.0, a, "stands"), WallPart(a, b, "not clear"), WallPart(b, w.length, "new"))) for w, (a, b) in cut)))
        rooms = [x for x in h.model.rooms.values() if hh.is_listed(x)]
        gone = {x.id for x in rooms if by.random() < 0.4}
        part = PartSaid(tuple(place(x) for x in rooms if x.id in gone), tuple(place(x) for x in rooms if x.id not in gone))
        types = some_types(by, asked_of(r))
        of.append((listing.Storey(r.storey, r), listing.Storey(r.storey, replace(r, types=by_type.taken({**AT, "types": types}, r.storey, asked_of(r)) if types else None), told={"not_mine": part})))

    def sums(storeys):
        got = listing.draft(storeys, listing.works(storeys, {}), all_new=False)
        return [x.line for x in (*got.lines, *got.aside) if x.line.item in INSIDE]
    before, after = (sums(x) for x in zip(*of, strict=True))
    lengths = [Counter(), Counter()]
    for to, lines in zip(lengths, (before, after), strict=True):
        for x in lines:
            if x.item == li.INSIDE_WALL:
                to[x.storey] += x.quantity
    assert lengths[0] == pytest.approx(lengths[1], abs=0.001)
    for x in after:
        if x.item == li.INSIDE_WALL and not x.what.startswith(STANDS):
            assert x.of_it.stands + x.of_it.new + x.of_it.unclear == pytest.approx(x.quantity, abs=0.001)
    assert not any("for 0 opening(s)" in x.how and "less 0.00 m2" not in x.how for x in after)
    # the areas: with nothing given to a word, both lists hold all of them
    words = any(x.what.startswith((SCREEN, STANDS)) for x in after)
    for item in INSIDE[1:]:
        one, other = (sum(x.quantity for x in lines if x.item == item) for lines in (before, after))
        assert other <= one + 0.001 if words else other == pytest.approx(one, abs=0.001)


def test_what_a_person_says_stands_holds_over_the_old_plan_and_is_not_doubted_for_it():
    """By the old plan all of P is new. 1.0 m of it stands, by a person: that line is told so, and no more asked whether it may be there already."""
    r = reading(types=said(PARTS))
    walls = hh.hold([r]).model.walls.values()
    r = replace(r, old=ow.OldWalls(ow.Source("old.pdf", 1, "the old plan"), "", tuple((w.face_a, w.face_b, (WallPart(0.0, w.length, "new"),)) for w in walls)))
    got = listing.draft(of := [listing.Storey(G, r)], listing.works(of, {}), all_new=False)
    x = next(x.line for x in got.lines if x.line.item == li.INSIDE_WALL and x.line.what.startswith(STANDS))
    assert "by the old plan 1.00 m of it is new: your word holds" in x.how and x.of_it is None and not any(y.kind == "some_there" for y in x.doubts)


@pytest.mark.parametrize("word", [SCREEN, STANDS])
def test_where_no_partition_is_left_the_draft_gives_that_as_the_reason_and_no_missing_height(word):
    of = [listing.Storey(G, reading(types=said({word: {"walls": [x["place"] for x in QUESTION["inside_walls"]]}})))]
    why, = (x.why for x in listing.draft(of, listing.works(of, {})).not_measured if x.name == "Inside walls, area")
    assert "By your answer all of it is glazed screen, or stands already" in why and "height" not in why


def test_only_what_is_a_partition_waits_for_a_height():
    """A height is read for the store alone, so the walls beside other rooms wait, those of the utility among them. Of one of these 0.5 m are a screen and 0.55 m stand already."""
    r = hh.Reading(G, three_on_the_right(), d.doors(), 50, "P-1", seen=(high(2.4, "Store"),))
    q = asked_of(r)
    u, v = (next(x for x in q["inside_walls"] if x["walls"] == [i]) for i in ("U", "V"))

    def waits(types):
        of = [listing.Storey(G, replace(r, types=said(types, q) if types else None))]
        got = [x.why for x in listing.draft(of, listing.works(of, {})).not_measured if x.name.startswith("Inside walls that wait")]
        return sum(float(x.rsplit(", ", 1)[1].removesuffix(" m")) for why in got for x in why.partition(":")[0].split("; "))
    all_, both = waits({}), u["long_m"] + v["long_m"]
    assert all_ >= both > 4
    assert waits({SCREEN: {"parts": {u["place"]: [[0, 0.5]]}}, STANDS: {"parts": {u["place"]: [[1.5, "end"]]}}}) == pytest.approx(all_ - 0.5 - (u["long_m"] - 1.5), abs=0.01)
    assert waits({STANDS: {"walls": [u["place"], v["place"]]}}) == pytest.approx(all_ - both, abs=0.01)


@pytest.mark.parametrize("name", [SCREEN, STANDS])
def test_the_last_decimal_of_a_run_waits_for_no_height(name):
    """A wall in a run is given by two sums, so its part can end a hair before the wall does, or after it."""
    h = hh.hold([hh.Reading(G, three_on_the_right(), d.doors(), 50, "P-1", seen=(high(2.4, "Store"),))])
    wait = [i for x in h.doubts if x.kind == "wall_wait" for i in x.about if h.model.walls[i].height.number is None]
    assert wait and needs._waiting(h)
    for hair in (1e-12, -1e-12):
        long = {i: h.model.walls[i].length for i in wait}
        assert all(x - hair != x for x in long.values())
        assert needs._waiting(replace(h, typed={i: ((0.0, x - hair, name, ""),) for i, x in long.items()})) == {}


def test_from_the_stop_to_the_draft(tmp_path):
    run = job(tmp_path, by_type=True)
    run.go()
    asked = questions(tmp_path)[G]
    assert "give each part in metres, from the end with the dot" in asked["text"] and '"parts"' in asked["how_to_answer"]
    run.look(Ground={"says": "yes", "types": PARTS})
    done = run.end()
    on = {x.line.what.partition(",")[0]: (g.section, x) for g in done.draft.groups for x in g.lines if x.line.storey == G and x.line.item == li.INSIDE_WALL}
    assert {k: (n, round(x.line.quantity, 2)) for k, (n, x) in on.items()} == {"type S1": (20, 2.0), "type not given": (None, 5.6), SCREEN: (None, 1.5), STANDS: (None, 1.0)}
    assert f"Wall {N}: 1.00 m stands already" in "\n".join(done.notes)


# ---- glass that nobody spoke of (W1.589) --------------------------------------------------------------------------------------------------------------

GLASS = "glass may be in it: nobody said whether one of these walls is a glazed screen"


def has_glass(types):
    """The groups whose lines say it, for each of the three lines alike."""
    got = inside(li.lines(hh.hold([reading(types=types)])))
    out = {i: {w for (item, w), x in got.items() if item == i and GLASS in x.how} for i in INSIDE}
    assert out[li.WALL_GROSS] == out[li.WALL_NET] == out[li.INSIDE_WALL]
    return out[li.INSIDE_WALL]


def test_each_line_of_new_walls_says_that_glass_may_be_in_it_until_somebody_spoke_of_glass():
    assert has_glass(said({"S1": {"walls": [P]}})) == {"type S1", "type not given"}
    assert has_glass(said({STANDS: {"walls": [P]}})) == {"type not given"}                     # what stands is no new wall
    for spoken in ("none", {"parts": {P: [[0, 1.5]]}}):
        assert has_glass(said({"S1": {"parts": {P: [[2.0, 3.0]]}}, SCREEN: spoken})) == set()


def test_no_word_of_glass_where_no_type_was_given_or_asked_for():
    assert has_glass(None) == set()


def test_that_there_is_no_glass_is_an_answer_by_itself_and_moves_no_line():
    """It comes back out of the file of the house, and the first sheet says it."""
    only = said({SCREEN: "none"})
    assert only.none_of == (SCREEN,) and not only.types and not only.parts and by_type.QUESTION.read(json.loads(json.dumps(asdict(only)))) == only
    was, now = (li.lines(hh.hold([reading(types=x)])) for x in (None, only))
    assert was == now and by_type.typed(only, QUESTION) == " You said that none of its inside walls is a glazed screen. 3 of its 3 inside walls have no type given."


def test_no_other_type_can_be_none_and_the_stop_asks_for_glass_in_the_sentence_on_types():
    for bad in ({"S1": "none"}, {STANDS: "no"}, {SCREEN: "no"}):
        with pytest.raises(Refused, match="it has no walls"):
            said(bad)
    assert "Which are glazed screens, or none? Which stand already, or none, or all others?" in by_type.words(QUESTION) and 'that word is "none"' in by_type.HOW and len(by_type.ASK) < 560


# ---- all others stand, as one answer (W1.589) ---------------------------------------------------------------------------------------------------------

OTHERS = {"walls": "all others"}


@pytest.mark.parametrize("seed", range(40))
def test_all_others_is_the_very_answer_that_naming_each_of_them_is(seed):
    """Random types, screens and parts on random houses; every run that none of them names stands."""
    by = random.Random(seed)
    (readings, _), _ = random_house(by)
    for r in readings:
        q = asked_of(r)
        types = {k: v for k, v in some_types(by, q).items() if k != STANDS}
        named = {p for x in types.values() for k in ("walls", "parts") for p in x.get(k, ())}
        rest = [x["place"] for x in q["inside_walls"] if x["place"] not in named]
        one = said({**types, STANDS: OTHERS}, q)
        if rest:
            assert one == said({**types, STANDS: {"walls": rest}}, q)
            was, now = (li.lines(hh.hold([replace(r, types=x)])) for x in (said({STANDS: {"walls": rest}, **types}, q), one))
            assert [(x.key, x.quantity) for x in was] == [(x.key, x.quantity) for x in now]
        else:
            h = hh.hold([replace(r, types=one)])                                              # nothing is left that could stand, but for the rest of a parted wall
            has_rest = any(x.item == li.INSIDE_WALL and not x.typed for x in li.lines(h))
            assert one == replace(said(types, q), none_of=() if has_rest else (STANDS,))


def test_what_is_left_of_a_parted_wall_is_not_among_all_others():
    """P is parted and 4.0 m of it have no word: no silence on a part says that it stands. The stop says so."""
    got = inside(li.lines(hh.hold([reading(types=said({"S1": {"parts": {P: [[0, 2.0]]}}, STANDS: OTHERS}))])))
    assert got[li.INSIDE_WALL, "type not given"].quantity == pytest.approx(4.0)
    assert "what you leave of it has no type" in by_type.words(QUESTION) and '"all others"' in by_type.HOW


def test_what_stands_may_be_parted_too_and_all_others_besides():
    got = inside(li.lines(hh.hold([reading(types=said({STANDS: {"parts": {P: [[0, 2.0]]}, **OTHERS}}))])))
    others = sum(x["long_m"] for x in QUESTION["inside_walls"] if x["place"] != P)
    assert got[li.INSIDE_WALL, STANDS].quantity == pytest.approx(2.0 + others, abs=0.01) and got[li.INSIDE_WALL, "type not given"].quantity == pytest.approx(4.0)


def test_nothing_else_can_be_all_others():
    for bad in ({"S1": OTHERS}, {SCREEN: OTHERS}):
        with pytest.raises(Refused, match='only what stands already can be "all others"') as e:
            said(bad)
        assert "S1" not in str(e.value)


def test_the_first_sheet_says_what_stands_once_with_a_number():
    """Whole walls together; one that is truly parted by itself."""
    long = {x["place"]: x["long_m"] for x in QUESTION["inside_walls"]}
    told = by_type.typed(said({STANDS: OTHERS}), QUESTION)
    assert told == f" Stands already, as you said: 3 of its 3 inside walls, {sum(long.values()):.2f} m. No inside wall is new by that."
    told = by_type.typed(said({SCREEN: {"parts": {P: [[0, 1.5]]}}, STANDS: OTHERS}), QUESTION)
    assert told == f" Wall {N}: 1.50 m glazed screen, 4.50 m with no type given. Stands already, as you said: 2 of its 3 inside walls, {sum(long.values()) - 6:.2f} m." \
        " New by that: 4.50 m, on 1 of its 3 inside walls, 4.50 m of it with no type given."
    assert by_type.typed(said({SCREEN: {"walls": [P]}}), QUESTION).startswith(" Glazed screen, as you said: 1 of its 3 inside walls, 6.00 m.")


def test_what_stands_has_one_figure_with_the_parts_of_walls_in_it():
    """W1.592: the lines of the draft had 5.18 m more than the sentence, as parts of two walls."""
    others = {x["place"]: x["long_m"] for x in QUESTION["inside_walls"] if x["place"] != P}
    (one, long), (two, _) = others.items()
    both = {STANDS: {"walls": [one], "parts": {P: [[5.0, "end"]], two: [[0, 1.0]]}}}
    assert f" Stands already, as you said: 1 of its 3 inside walls and parts of 2 more, {long + 2:.2f} m." in by_type.typed(said(both), QUESTION)
    parts = {STANDS: {"parts": {P: [[5.0, "end"]], two: [[0, 1.0]]}}}
    assert " Stands already, as you said: parts of 2 of its 3 inside walls, 2.00 m." in by_type.typed(said(parts), QUESTION)
    lines = [x for x in listing.works([listing.Storey(G, reading(types=said(both)))], {})[0].lines
             if x.item == li.INSIDE_WALL and x.made == STANDS]
    assert sum(x.quantity for x in lines) == pytest.approx(long + 2, abs=0.01)


def test_all_others_stand_says_nothing_of_the_metres_that_a_parted_wall_has_left():
    """Every wall is named, and of P 4.0 m have no word. That "all others" are none does not say that none stands: the lines stay in doubt."""
    others = [x["place"] for x in QUESTION["inside_walls"] if x["place"] != P]
    half = said({SCREEN: {"parts": {P: [[0, 2.0]]}}, "S1": {"walls": others}, STANDS: OTHERS})
    assert half.none_of == () and "none of its inside walls stands" not in by_type.typed(half, QUESTION)
    got = listing.draft(of := [listing.Storey(G, reading(types=half))], listing.works(of, {}), all_new=False)
    assert all(any(y.kind == "some_there" for y in x.line.doubts) for x in got.lines if x.line.item == li.INSIDE_WALL and x.line.made != SCREEN)
    whole = said({SCREEN: {"parts": {P: [[0, 2.0]]}}, "S2": {"parts": {P: [[2.0, "end"]]}}, "S1": {"walls": others}, STANDS: OTHERS})
    assert whole.none_of == (STANDS,)


# ---- "new", for a wall whose type is not known (W1.589) ------------------------------------------------------------------------------------------------

def test_a_new_wall_of_no_known_type_is_not_lost_among_all_others():
    """The case of the play: a type on one wall, a second new wall whose type the person does not know, and all others stand."""
    q = {x["place"]: x["long_m"] for x in QUESTION["inside_walls"]}
    other = next(p for p in q if p != P)
    lost, kept = (said({"S1": {"walls": [P]}, **more, STANDS: OTHERS}) for more in ({}, {"New": {"walls": [other]}}))
    for got, new in ((lost, 6.0), (kept, 6.0 + q[other])):
        of = [listing.Storey(G, reading(types=got))]
        total = next(x for x in listing.draft(of, listing.works(of, {})).lines if x.line.item == li.NEW_LENGTH)
        assert total.line.quantity == pytest.approx(new, abs=0.01)
        assert (f"{q[other]:.2f} m of it have no type given" in total.how) is (got is kept)
        stand = sum(q.values()) - new
        assert f"{stand:.2f} m." in by_type.typed(got, QUESTION) and f"New by that: {new:.2f} m, on {1 + (got is kept)} of its 3 inside walls" in by_type.typed(got, QUESTION)
    assert f"{q[other]:.2f} m of it with no type given" in by_type.typed(kept, QUESTION) and "no type given" not in by_type.typed(lost, QUESTION)


@pytest.mark.parametrize("seed", range(40))
def test_new_is_the_very_answer_that_leaving_it_out_is(seed):
    """Random answers, with what stands named wall by wall: a wall or a part said to be new changes no line, and none of what stands."""
    by = random.Random(seed)
    (readings, _), _ = random_house(by)
    for r in readings:
        q = asked_of(r)
        types = some_types(by, q)
        named = {p for x in types.values() for k in ("walls", "parts") for p in x.get(k, ())}
        rest = [x for x in q["inside_walls"] if x["place"] not in named]
        new = {"walls": [x["place"] for x in rest[::2]], "parts": {x["place"]: [[0, round(x["long_m"] / 2, 2)]] for x in rest[1::2]}}
        if rest:
            assert said({**types, "new": {k: v for k, v in new.items() if v}}, q) == (said(types, q) if types else replace(said({"S": {"walls": [rest[0]["place"]]}}, q), types=()))


def test_new_is_refused_as_every_type_is_and_has_no_make():
    for bad, why in (({"S1": {"walls": [P]}, "new": {"walls": [P]}}, "has type 1 already"), ({"new": {"walls": [P], "made": "framed"}}, "has none"),
                     ({"new": OTHERS}, 'only what stands already can be "all others"'), ({"new": "none"}, "it has no walls"),
                     ({STANDS: {"parts": {P: [[0, 3]]}}, "new": {"parts": {P: [[2, 4]]}}}, "lie over each other")):
        with pytest.raises(Refused, match=why):
            said(bad)


def test_every_wall_named_and_some_as_new_says_that_none_stands():
    q = [x["place"] for x in QUESTION["inside_walls"]]
    assert said({"S1": {"walls": q[:1]}, "new": {"walls": q[1:]}, STANDS: OTHERS}).none_of == (STANDS,)
    assert "With all others, name every new wall" in by_type.words(QUESTION) and 'under "new"' in by_type.HOW and "say back how many walls stand" in by_type.HOW
