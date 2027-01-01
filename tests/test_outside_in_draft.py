"""The length of the outside walls stands in the draft (W1.516; design: architecture/design/run.md, "Outside walls in the draft"). Every house is drawn by code, every value made up."""
from __future__ import annotations

import random
import re

import pytest

from bim.bimmodel import rules
from bim.joblist import held as hh
from bim.joblist import lines as li
from bim.joblist.held import Reading
from bim.run import listing, money, work
from bim.run.listing import Storey
from tests import joblist_house as h
from tests.test_joblist_answers import random_house
from tests.test_run_parts import F, G, tagged

OUTSIDE = (li.OUTSIDE_WALL, li.ROUND)


def short(a, wall="E", by=1.0, end=1):
    """The same storey with one outside wall read too short at one end by so many metres."""
    w = a["walls"][wall]
    for f in ("face_a", "face_b"):
        p, q = w[f][end], w[f][1 - end]
        far = sum((x - y) ** 2 for x, y in zip(p, q, strict=True)) ** 0.5
        w[f][end] = [x + (y - x) * by / far for x, y in zip(p, q, strict=True)]
    return a


def storeys(*up):
    return [Storey(n, Reading(n, a, tagged(1 + 10 * k, 1.5), 50, "P")) for k, (n, a) in enumerate(zip((G, F), (h.ground(), *(up or (h.upper(),))), strict=True))]


def drafted(of, **more):
    return listing.draft(of, listing.works(of, {}), **more)


def outside(d):
    return {(x.line.storey, x.line.item): x for x in d.lines if x.line.item in OUTSIDE}


# ---- (a) and (b): only new lines, each as the list has it ------------------------------------------------------------------------------------

def told(d):
    """Every old line, its questions by their words and not by their numbers, so that a wrong number does not hide."""
    of = {c.name: c.text for c in d.causes} | {r.name: r.about for r in d.replies}
    def say(x):
        x = re.sub(r"\b([QA])(\d+) to [QA](\d+)\b", lambda m: ", ".join(f"{m[1]}{n}" for n in range(int(m[2]), int(m[3]) + 1)), x)             # "Q1 to Q3" is each of them
        return re.sub(r"\b[QA]\d+\b", lambda m: f"<{of[m[0]]}>", x)
    return [(x.ref, x.line.storey, x.line.item, x.line.what, x.line.quantity, x.state, say(x.how), tuple(map(say, x.words))) for x in d.lines if x.line.item not in OUTSIDE]


@pytest.mark.parametrize("of", [storeys(), storeys(short(h.upper()))], ids=["closed", "open"])
def test_every_line_the_draft_had_stays_and_only_the_outside_walls_come(of, monkeypatch):
    now = drafted(of)
    monkeypatch.setattr(work, "WORKS", tuple(w if w.name != "Outside walls" else work.Work(w.name, w.needs) for w in work.WORKS))
    was = drafted(of)
    assert told(now) == told(was) and not outside(was) and outside(now)


def test_each_length_is_the_lists_to_the_last_digit():
    of = storeys(short(h.upper()))
    done = listing.works(of, {})
    lists = {(x.storey, x.item): x.quantity for w in done for x in w.lines if x.item in OUTSIDE}
    assert {k: x.line.quantity for k, x in outside(listing.draft(of, done)).items()} == lists and len(lists) == 3


# ---- (c): an open ring is in doubt, and says what is missing ----------------------------------------------------------------------------------

def test_a_ring_that_closes_is_sure_and_one_that_does_not_is_in_doubt_and_says_how_many_ends_are_loose():
    got = outside(drafted(storeys(short(h.upper()))))
    assert {k: x.state for k, x in got.items()} == {(G, li.OUTSIDE_WALL): "No doubt found", (G, li.ROUND): "No doubt found", (F, li.OUTSIDE_WALL): "In doubt"}
    how = got[F, li.OUTSIDE_WALL].how
    assert "added up as read: they do not all meet" in how and "2 of their ends meet no other, the widest 1.00 m from the next" in how and "too short or too long" in how
    assert "at least" not in how


def test_the_question_marks_each_loose_end_and_is_one():
    w, = listing.works(storeys(short(h.upper())), {})
    spot, = (s for q in w.open if q.id == "no_ring" for s in q.spots)
    assert {tuple(round(c, 2) for c in p) for p in spot.at} == {(8.15, 5.15), (8.15, 6.15), (5.05, 5.65)} and spot.storey == F
    # the third: the room there is refused with its wall too short, so the partition behind it looks out of the house (W1.511, a known limit of that look)


def test_an_outside_wall_held_as_an_inside_wall_leaves_the_ring_open():
    """As on the four known floors of ticket 479."""
    a = h.upper()
    a["walls"]["E"]["external"] = False
    assert outside(drafted(storeys(a)))[F, li.OUTSIDE_WALL].state == "In doubt"


def test_a_job_that_is_not_all_new_says_so_on_each():
    got = outside(drafted(storeys(), all_new=False))
    assert len(got) == 4 and {x.state for x in got.values()} == {"In doubt"} and all(listing.SOME_STAYS in x.how for x in got.values())


def test_a_house_with_two_open_floors_is_asked_once_with_a_place_for_each():
    low = h.ground()
    low["walls"]["E"]["external"] = False
    of = [Storey(G, Reading(G, low, tagged(1, 1.5), 50, "P")), Storey(F, Reading(F, short(h.upper()), tagged(11, 1.5), 50, "P"))]
    one, = (x for x in money.doubts(listing.works(of, {}), work.kept(())) if x.question == "no_ring")
    assert one.storeys == (G, F) and one.places == (f"no_ring|{G}|", f"no_ring|{F}|") and one.text.endswith(money.EACH_FLOOR)


def test_no_answer_makes_an_open_ring_sure_and_each_is_said_once_however_many_ends_are_marked():
    of = storeys(short(h.upper()))
    place, = (s.place for w in listing.works(of, {}) for q in w.open if q.id == "no_ring" for s in q.spots)
    for key, said in (("gap", "no, there is a real gap"), ("meet", "yes, they meet all round")):
        x = outside(listing.draft(of, listing.works(of, {place: key})))[F, li.OUTSIDE_WALL]
        assert x.state == "In doubt" and x.how.count(said) == 1


# ---- (f): only what is about an outside wall is a doubt of its length -------------------------------------------------------------------------

ROUND_A_ROOM = ("R1", "S", "P", "N", "W")                       # P is inside
A_ROOM = [
    ("R1 is 30.00 m2 between its walls and 33.00 m2 printed: a wall that is none, or in the wrong place?", ROUND_A_ROOM),
    ("a name is printed at (2.00, 3.00) inside R1, which has another name: an inside wall missed, or open plan?", ROUND_A_ROOM),
    ("RG1 (Landing), 30.00 m2, is held as one space: no wall is read where a line of ours stood (1 place(s)). Is it one room?", ("RG1",)),
    ("code reads these as rooms' names and the AI says they are none; no room is named by them: Store", (F,)),
    ("the 2 rooms along P are all larger than printed: is P in the right place?", ("P", "R1", "R2"))]
A_WALL = [
    ("the homes or the storey print 60 = 60 m2 and this floor's spaces come to 47.4 m2: do they hold more than this floor?", (F,)),
    ("the 2 rooms along S are all smaller than printed: is S in the right place?", ("S", "R1", "R2")),
    ("3.00 m2 of R1 lies outside the outside walls: a room of another building, or an outside wall in the wrong place?", ROUND_A_ROOM),
    ("T9, a wall that was read and is not held (too thick): the next wall's end stands open at it. Is it a wall, and how thick?", ("T9", "RG1")),
    ("words that nobody has thought of yet?", ROUND_A_ROOM), ("words that nobody has thought of yet?", (F,))]


def asked(cause, on):
    a = h.upper()
    a["questions"] = [{"id": "Q1", "cause": cause, "elements": list(on)}]
    return storeys(a)


@pytest.mark.parametrize(("cause", "on"), A_ROOM)
def test_a_question_about_a_room_is_no_doubt_of_the_outside_length_and_stays_on_every_other_line(cause, on, monkeypatch):
    of = asked(cause, on)
    now = listing.works(of, {})
    assert {x.state for (st, _), x in outside(listing.draft(of, now)).items() if st == F} == {"No doubt found"}
    monkeypatch.setattr(li, "on_the_outside", lambda d, walls: True)
    was = listing.works(of, {})
    assert [x for w in now for x in w.lines if x.item not in OUTSIDE] == [x for w in was for x in w.lines if x.item not in OUTSIDE]
    assert "In doubt" in {x.state for x in outside(listing.draft(of, was)).values()} or on[0] == "P"


@pytest.mark.parametrize(("cause", "on"), A_WALL)
def test_a_question_that_names_an_outside_wall_or_that_nobody_knows_stays_on_its_length(cause, on):
    assert {x.state for (st, _), x in outside(drafted(asked(cause, on))).items() if st == F} == {"In doubt"}


def test_a_no_about_a_room_that_names_an_outside_wall_reaches_its_length_and_one_that_names_none_does_not():
    for (cause, on), state in ((A_ROOM[0], "In doubt"), (A_ROOM[2], "No doubt found")):
        of = asked(cause, on)
        place, = (s.place for w in listing.works(of, {}) for q in w.open if q.id == "reader" for s in q.spots)
        assert {x.state for (st, _), x in outside(listing.draft(of, listing.works(of, {place: "no"}))).items() if st == F} == {state}


@pytest.mark.parametrize(("key", "state"), [("yes", "No doubt found"), ("no", "In doubt")])
def test_a_yes_about_a_room_brings_no_doubt_to_the_length_and_a_no_about_its_walls_does(key, state):
    of = asked(*A_ROOM[0])
    place, = (s.place for w in listing.works(of, {}) for q in w.open if q.id == "reader" for s in q.spots)
    now = listing.works(of, {place: "yes"})
    walls, = (s.place for w in now for q in w.open if q.id == "size_walls" for s in q.spots)
    at = lambda done: {x.state for (st, _), x in outside(listing.draft(of, done)).items() if st == F}
    assert at(now) == {"No doubt found"}
    assert at(listing.works(of, {place: "yes", walls: key})) == {state}


# ---- (d): none read, and what is not covered --------------------------------------------------------------------------------------------------

def test_a_floor_with_no_outside_wall_is_named_and_never_nought():
    a = h.upper()
    a["walls"] = {k: w for k, w in a["walls"].items() if not w["external"]}
    a["rooms"] = {}
    d = drafted(storeys(a))
    assert {k[0] for k in outside(d)} == {G}
    assert {(x.name, x.storey) for x in d.not_measured if x.name.startswith("Outside walls, length")} == {("Outside walls, length", F), ("Outside walls, length round the outside face", F)}


def test_the_area_stands_as_not_covered():
    one, = (x for x in drafted(storeys()).not_measured if "area of the outside walls" in x.name)
    assert one.why == work.NOT_COVERED and one.storey is None
    ruled = drafted(storeys(), not_yours=("Outside walls",))
    assert not outside(ruled) and [x.why for x in ruled.not_measured if "area of the outside walls" in x.name] == [work.RULED_OUT]


# ---- the loose ends, beside the check of the ring ---------------------------------------------------------------------------------------------

def walls_of(a):
    m = hh.hold([Reading(F, a, h.doors(), 50, "P")]).model
    return [w for w in m.walls.values() if w.external]


def test_a_closed_ring_has_no_loose_end_and_a_refused_one_has_the_end_it_is_refused_for():
    near = lambda p: ()
    for a in (h.upper(), h.ground()):
        assert rules.loose_ends(walls_of(a)) == [] and isinstance(rules.walls_close(F, walls_of(a), near), list)
    for wall in "SENW":
        for end in (0, 1):
            ws = walls_of(short(h.upper(), wall, 0.8, end))
            no = rules.walls_close(F, ws, near)
            ends = rules.loose_ends(ws)
            assert "gap" in no.numbers and (no.numbers["x"], no.numbers["y"]) in [p for p, _ in ends]
            assert len(ends) == 2 and [far for _, far in ends] == [pytest.approx(0.8)] * 2


def test_the_two_agree_on_random_houses():
    seen = set()
    for seed in range(30):
        for r in random_house(random.Random(seed))[0][0]:
            m = hh.hold([r]).model
            ws = [w for w in m.walls.values() if w.external]
            no, ends = rules.walls_close(r.storey, ws, lambda p: ()), rules.loose_ends(ws)
            seen.add(isinstance(no, list))
            assert not (isinstance(no, list) and ends)
            if not isinstance(no, list) and "gap" in no.numbers:
                assert (no.numbers["x"], no.numbers["y"]) in [p for p, _ in ends]
    assert True in seen


def test_two_rings_have_no_loose_end_and_say_that_they_are_no_one_line():
    a = h.upper()
    far = {f"{k}2": {**h.copy(w), "id": f"{k}2"} for k, w in a["walls"].items() if w["external"]}
    for w in far.values():
        for f in ("face_a", "face_b"):
            w[f] = [[x + 20, y] for x, y in w[f]]
    a["walls"] |= far
    assert rules.loose_ends(walls_of(a)) == []
    how = outside(drafted(storeys(a)))[F, li.OUTSIDE_WALL].how
    assert "do not make one line round the house" in how and "meet no other" not in how


def test_one_loose_end_alone_has_no_distance():
    ws = walls_of(short(h.upper()))
    lone = [ws[0]]
    assert [far for _, far in rules.loose_ends(lone)] == [None, None]


def test_the_question_is_the_same_place_when_an_answer_changes_the_ends():
    of = storeys(short(h.upper()))
    place, = (s.place for w in listing.works(of, {}) for q in w.open if q.id == "no_ring" for s in q.spots)
    now, = listing.works(of, {place: "gap"})
    assert place == f"no_ring|{F}|" and not [q for q in now.open if q.id == "no_ring"]
