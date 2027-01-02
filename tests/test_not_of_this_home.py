"""W1.571: a side or a room that is not of this home, as a porch, a terrace or a garden wall, goes off the draft onto the sheet "Not in this draft" (design:
architecture/design/run-questions.md, "What is not of this home"). The house is `joblist_house`; every name and size is invented."""
from __future__ import annotations

import json
import random
from collections import Counter
from dataclasses import replace

import pytest

from bim.joblist import held as hh
from bim.joblist import lines as li
from bim.joblist import scope
from bim.joblist.held import Reading
from bim.joblist.scope import PartSaid, place
from bim.joblist.sides import SharedSaid, sides_of
from bim.run import listing, part, shared, theirs
from bim.run.gates import Refused
from bim.run.listing import Storey
from bim.viewer.scene import About, Floor, scene
from tests import joblist_house as d
from tests.test_draft import HIGH
from tests.test_joblist_answers import random_house
from tests.test_outside_in_draft import short
from tests.test_part_of_job import DOORS, three_on_the_right
from tests.test_run_parts import F, Fake, G
from tests.test_shared_sides import (
    AT,
    OUT,
    ROUND,
    SHARED,
    SHARED_ROUND,
    WHEN,
    Job,
    side,
)

OUTSIDE = (OUT, ROUND, SHARED, SHARED_ROUND)
ALL = "not of this home"


def read(ground, st=G, doors=DOORS):
    return Reading(st, ground, d.doors(*doors), 50, "P-1", seen=(HIGH,))


def asked_of(r, not_yours=()):
    h = hh.hold([r])
    return shared.asked({"sides": shared.seen(h.model, r.storey), "rooms": part.seen(h, r.storey)}, not_yours)


def drafted(r, answer, **more):
    q = asked_of(r)
    of = [Storey(r.storey, r, told={"shared": shared.taken({**AT, "shared": answer}, r.storey, q) if answer else None, **more})]
    return listing.draft(of, listing.works(of, {}))


def room(r, name):
    return next(x["place"] for x in asked_of(r)["rooms"] if x["called"].startswith(name))


def metres(lines, *items):
    return {x.line.item: round(x.line.quantity, 2) for x in lines if x.line.item in items and not x.is_total}


def test_a_side_comes_off_both_lengths_onto_the_sheet_and_no_other_line_moves():
    r = read(d.ground())
    was, got = drafted(r, None), drafted(r, {side(d.ground(), "E").place: ALL})
    assert metres(was.lines, *OUTSIDE) == {OUT: 29.2, ROUND: 30.4} and metres(got.lines, *OUTSIDE) == {OUT: 22.9, ROUND: 23.8} and metres(got.aside, *OUTSIDE) == {OUT: 6.3, ROUND: 6.6}
    assert {x.reason for x in got.aside} == {scope.NOT_HOME} and len(got.aside) == 2
    line = next(x for x in got.lines if x.line.item == OUT)
    assert "6.30 m that is not of this home" in line.how and "may stand behind it, and was not looked for" in line.how
    assert "a wall shared with a neighbour is counted in" in line.how      # nobody spoke of a neighbour
    mine, before = ([(x.line, x.how) for x in y.lines if x.line.item not in OUTSIDE] for y in (got, was))
    assert mine == before


def test_a_part_of_a_side_and_a_shared_one_beside_it_make_up_the_length_as_it_was():
    e, w = (side(d.ground(), x).place for x in "EW")
    got = drafted(read(d.ground()), {e: {ALL: 2.5}, w: "all"})
    assert metres(got.lines, *OUTSIDE) == {OUT: 20.4, SHARED: 6.3, ROUND: 21.3, SHARED_ROUND: 6.6} and metres(got.aside, *OUTSIDE) == {OUT: 2.5, ROUND: 2.5}
    assert not any("is counted in, if this floor has one" in x.how for x in got.lines if x.line.item in OUTSIDE)


def test_the_wall_behind_it_stands_on_not_measured_too():
    """A wall that nobody looked for is money, so it is among what is missing, with its metres, and not on the line alone."""
    r, e = read(d.ground()), side(d.ground(), "E").place
    def behind(x):
        return [(y.storey, y.why) for y in x.not_measured if y.name == theirs.BEHIND]
    assert behind(drafted(r, None)) == behind(drafted(r, "none")) == behind(drafted(r, {e: "all"})) == []
    ((st, why),) = behind(drafted(r, {e: {ALL: 2.5}}))
    assert st == G and why == ("You said that 2.50 m of the outside walls are not of this home. The house's own wall may stand behind them. It was not looked for, "
                               "so it is in no number.")
    terrace = read(three_on_the_right())
    assert behind(drafted(terrace, {room(terrace, "Store"): ALL})) == []                            # a room alone: the lengths did not move
    of = [Storey(G, r, told={"shared": shared.taken({**AT, "shared": {e: ALL}}, G, asked_of(r))})]
    assert behind(listing.draft(of, listing.works(of, {}), ("Outside walls",))) == []


def test_the_viewer_says_it_of_the_walls_of_that_side():
    r, e = read(d.ground()), side(d.ground(), "E")
    of = [Storey(G, r, told={"shared": shared.taken({**AT, "shared": {e.place: ALL}}, G, asked_of(r))})]
    works = listing.works(of, {})
    x = scene(About("0", "a job", "r", 1, "2027-01-02T09:00"), [Floor(G)], works, listing.draft(of, works))
    why = {y["id"]: y["why"] for y in x["things"] if y["kind"] == "outside wall"}
    assert {i.partition("-")[2] for i, w in why.items() if w} == set(e.walls) and {w for w in why.values() if w} == {"You said that it is not of this home."}


def test_an_open_floor_gives_the_metres_off_its_one_length():
    a = short(d.ground()) if callable(short) else d.ground()
    r = read(a)
    (x, *_), was = [s for s in sides_of(hh.hold([r]).model, G) if s.middle], drafted(r, None)
    got = drafted(r, {x.place: ALL})
    assert set(metres(got.aside, *OUTSIDE)) == {OUT}
    assert metres(got.aside, OUT)[OUT] + metres(got.lines, OUT)[OUT] == pytest.approx(metres(was.lines, OUT)[OUT], abs=0.011)


def test_a_terrace_held_as_a_room_goes_with_all_its_lines_and_the_totals_say_it():
    r = read(three_on_the_right())
    was, got = drafted(r, None), drafted(r, {room(r, "Store"): ALL})
    assert {x.line.item for x in got.aside if x.line.what == "Store"} == {li.FLOOR, li.CEILING, li.PERIMETER, li.ROOM_WALLS, li.LINING} & {x.line.item for x in was.lines}
    assert not any(x.line.what == "Store" for x in got.lines) and {x.reason for x in got.aside} == {scope.NOT_HOME}
    total = next(x for x in got.lines if x.is_total and x.line.item == li.FLOOR)
    assert total.description == "Floor, area to finish: total of the storey" and "what is not of this home is not in it" in total.how      # no word of "your part"
    wall = next(x for x in got.aside if x.line.item == li.INSIDE_WALL) if any(x.line.item == li.INSIDE_WALL for x in got.aside) else None
    assert wall is None or "a wall with a room of the home on one side is not here but in the draft" in wall.how


def test_with_two_reasons_it_is_not_of_this_home_and_each_reason_has_its_heading(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from bim.draft import workbook
    r = read(three_on_the_right())
    rooms = {n: room(r, n) for n in ("Store", "Garage")}
    mine = part.taken({**AT, "not_mine": [*rooms.values()]}, G, part.numbered({"rooms": part.seen(hh.hold([r]), G)}))
    got = drafted(r, {rooms["Store"]: ALL}, not_mine=mine)
    assert {(x.line.what, x.reason) for x in got.aside if x.line.item == li.FLOOR and not x.is_total} == {("Store", scope.NOT_HOME), ("Garage", scope.NOT_YOURS)}
    book = openpyxl.load_workbook(workbook.write(got, "a job", tmp_path / "a.xlsx"))
    first = [r[0].value for r in book["Not in this draft"].iter_rows(min_row=4)]
    assert first.index("Not your work") < first.index("Not of this home") and book["Not in this draft"]["A1"].value == "Not in this draft"


P = {"sides": [{"side": 1, "place": "S", "long_m": 6.3}, {"side": 2, "place": "E", "long_m": 4.0}], "rooms": [{"room": 1, "place": "R", "called": "Terrace, 8.10 m2", "at": [1, 1]},
     {"room": 2, "place": "K", "called": "Kitchen, 9.00 m2", "at": [5, 1]}]}


def test_what_an_answer_says():
    def of(x):
        return shared.taken({**AT, "shared": x}, G, P)
    assert of({"S": ALL, "R": ALL}) == SharedSaid(WHEN, None, (("S", 1, None),), PartSaid(((1, 1),), ((5, 1),)))
    assert of({"S": {ALL: 2.5}, "E": "all"}) == SharedSaid(WHEN, (("E", 2, None),), (("S", 1, 2.5),)) and of({"joins": "none", "R": ALL}).sides == ()
    assert shared.typed({"shared": {"S": {ALL: 2.5}, "R": ALL}}, of({"S": {ALL: 2.5}, "R": ALL}), P) == (
        " Not of this home, as you said: side 1, 2.5 m of it; Terrace, 8.10 m2. It is on the sheet 'Not in this draft'.")
    assert shared.typed({"shared": "none"}, of("none"), P) == " You typed which sides join a neighbour's house: none."


def test_the_whole_answer_that_the_words_show_is_one_that_is_taken():
    """A session wrote "joins" beside "shared", and the run refused it. So the example in the words is read here, and given to the run's own code."""
    shown = json.loads(shared.HOW.partition("A whole answer: ")[2].removesuffix(".").replace("6.30 m at 8.15;3.00", "S"))
    assert "inside" in shared.HOW and [*shown] == ["says", "shared", "shown", "answered"]
    assert shared.taken({**shown, **AT}, G, P) == SharedSaid(WHEN, (), (("S", 1, None),))


@pytest.mark.parametrize(("bad", "words"), [
    ({"R": "all"}, "room 1: of a room it can only be said"), ({"X": ALL}, "'X' is no side of this floor"), ({"S": {ALL: 9}}, "9 m is not a part of its 6.30 m"),
    ({"joins": "none", "S": "all"}, "no side joins a neighbour's, and side 1 that it does"), ({"joins": "S"}, "joins: it is 'none', or left out"), ({"S": {"x": 2}}, "is not 'all' or a number")])
def test_what_cannot_be_is_refused_in_a_plain_sentence(bad, words):
    with pytest.raises(Refused, match=words):
        shared.taken({**AT, "shared": bad}, G, P)


def test_the_words_speak_of_what_there_is():
    assert "or a room, not of this home" in shared.words(P) and "Does a side" in shared.words(P)
    assert shared.words({"rooms": P["rooms"]}) == " Is a room not of this home, as a terrace?" and shared.words({}) == ""
    assert shared.asked({"sides": P["sides"], "rooms": [{"place": "R"}]}, ("Outside walls",)) == {"rooms": [{"room": 1, "place": "R"}]}


@pytest.mark.parametrize("seed", range(40))
def test_all_lists_together_are_the_whole_with_every_reason_at_once(seed):
    """Random houses: sides and rooms not of this home, sides shared, rooms not theirs. Each item adds up to the draft with nothing said, and every room is once."""
    by = random.Random(seed)
    (readings, _), _ = random_house(by)
    one, two = [], []
    for r in (replace(r, seen=(HIGH,)) for r in readings):
        q, h = asked_of(r), hh.hold([r])
        says = {s["place"]: by.choice(["all", ALL, {ALL: round(s["long_m"] / 3, 2)}]) for s in q.get("sides", ()) if by.random() < 0.5}
        says |= {x["place"]: ALL for x in q.get("rooms", ()) if by.random() < 0.3}
        rooms = [x for x in h.model.rooms.values() if hh.is_listed(x)]
        gone = {x.id for x in rooms if by.random() < 0.3}
        mine = PartSaid(tuple(place(x) for x in rooms if x.id in gone), tuple(place(x) for x in rooms if x.id not in gone))
        one.append(Storey(r.storey, r))
        two.append(Storey(r.storey, r, told={"shared": shared.taken({**AT, "shared": says}, r.storey, q) if says else None, "not_mine": mine}))

    def sums(of):
        got, out = listing.draft(of, listing.works(of, {})), Counter()
        for x in (*got.lines, *got.aside):
            if not x.is_total:
                out[x.line.storey, {SHARED: OUT, SHARED_ROUND: ROUND}.get(x.line.item, x.line.item)] += x.line.quantity
        return out, Counter((x.line.storey, x.line.item, x.line.room) for x in (*got.lines, *got.aside) if x.line.room)
    (a, ra), (b, rb) = sums(one), sums(two)
    assert b == pytest.approx(a, abs=1e-6) and ra == rb and set(rb.values()) <= {1}


class Real(Fake):
    """As the real steps do: the question holds the sides and the rooms as they are held."""
    def read(self, f, at, tell):
        got = super().read(f, at, tell)
        h = hh.hold([super().reading(f, at)])
        return replace(got, seen={**got.seen, "sides": shared.seen(h.model, f.name), "rooms": part.seen(h, f.name)})


def test_from_the_second_stop_to_the_sheet(tmp_path):
    job = Job(tmp_path, Real({G: (three_on_the_right(), d.doors()), F: (d.upper(), d.doors())}))
    job.go()
    q = next(x for p in tmp_path.rglob("gate2/*/question.json") for x in [json.loads(p.read_text())] if x["floor"] == G)
    assert "or a room, not of this home" in q["text"] and len(q["rooms"]) == 4 and '"joins"' in q["how_to_answer"]
    store = next(x["place"] for x in q["rooms"] if x["called"].startswith("Store"))
    job.look(Ground={"says": "yes", "shared": {store: ALL, q["sides"][0]["place"]: ALL}})
    done = job.end()
    assert {x.line.what for x in done.draft.aside if x.line.item == li.FLOOR} == {"Store", li.TOTAL} and {x.line.item for x in done.draft.aside} >= {OUT, ROUND}
    assert "Not of this home, as you said: side 1; Store, " in "\n".join(done.notes) and "ONLY YOUR PART" not in "\n".join(done.notes)
