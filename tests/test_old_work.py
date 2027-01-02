"""W1.569: on an altered house a person says what their work is on each floor and ceiling (design: architecture/design/old-work.md). Houses drawn by code, every
name and size invented."""
from __future__ import annotations

import json
import random
from collections import Counter
from dataclasses import replace

import pytest

from bim.draft import takeoff as dr
from bim.joblist import held as hh
from bim.joblist import lines as li
from bim.joblist import scope
from bim.joblist.held import Reading
from bim.joblist.old_work import FINISH, NEW, STAYS, WorkSaid
from bim.joblist.scope import PartSaid, place
from bim.run import listing, money, old_work, part, shared, work
from bim.run.gates import Refused
from bim.run.listing import SOME_STAYS, Storey
from bim.run.question import AtFloor
from bim.viewer.scene import About, Floor, scene
from tests import joblist_house as d
from tests.test_draft import HIGH
from tests.test_joblist_answers import random_house
from tests.test_not_of_this_home import ALL
from tests.test_part_of_job import DOORS, three_on_the_right
from tests.test_run_parts import F, Fake, G
from tests.test_shared_sides import AT, WHEN, Job

BOTH = (li.FLOOR, li.CEILING)
OLD = AtFloor(G, all_new=False)


def read(ground=None, st=G, doors=DOORS, seen=(HIGH,)):
    return Reading(st, ground or three_on_the_right(), d.doors(*doors), 50, "P-1", seen=seen)


def asked_of(r, at=OLD):
    return old_work.asked({"rooms": part.seen(hh.hold([r]), r.storey)}, at)


def said(r, answer):
    return old_work.taken({**AT, "old_work": answer}, r.storey, asked_of(r)) if answer else None


def drafted(r, answer, all_new=False, **more):
    of = [Storey(r.storey, r, told={"old_work": said(r, answer), **more})]
    return listing.draft(of, listing.works(of, {}), all_new=all_new)


def room(r, name):
    return next(x["place"] for x in asked_of(r)["rooms"] if x["called"].startswith(name))


def of(lines, *items, total=False):
    return [x for x in lines if x.line.item in items and x.is_total is total]


def m2(lines, item):
    return round(sum(x.line.quantity for x in of(lines, item)), 6)


def may_stand(x):
    return SOME_STAYS in x.line.how


# ---- the question ----------------------------------------------------------------------------------------------------------------------------

def test_it_is_asked_only_where_an_old_house_is_altered_and_only_of_their_work():
    r = read()
    assert asked_of(r, AtFloor(G)) == {} and old_work.QUESTION.words({}, OLD) == ""
    q = asked_of(r)
    assert q["work_on"] == ["ceiling", "floor"] and [x["room"] for x in q["rooms"]] == [1, 2, 3, 4]
    words = old_work.QUESTION.words(q, OLD)
    assert words.startswith(" What is your work here, where the old house stands?") and words.index("ceiling") < words.index("Of the floor") and "hung or fixed under the old one" in words
    only = asked_of(r, replace(OLD, not_yours=("Floors",)))
    assert only["work_on"] == ["ceiling"] and "floor:" not in old_work.QUESTION.words(only, OLD).replace("old floor", "")
    assert asked_of(r, replace(OLD, not_yours=("Floors", "Ceilings"))) == {} and old_work.asked({"rooms": []}, OLD) == {}


def test_what_an_answer_says():
    r = read()
    a, b = room(r, "Store"), room(r, "Garage")
    got = said(r, {"ceiling": "finish", "floor": {a: "stays", b: "unknown"}})
    rooms = {x.names[0]: x for x in hh.hold([r]).model.rooms.values()}
    assert got.when == WHEN and [got.of(li.CEILING, x) for x in rooms.values()] == [FINISH] * 4
    assert {n: got.of(li.FLOOR, x) for n, x in rooms.items() if got.of(li.FLOOR, x)} == {"Store": STAYS}
    assert said(r, {"ceiling": "unknown"}) is None and old_work.taken(AT, G, asked_of(r)) is None
    told = old_work.typed(got, asked_of(r))
    assert "its ceiling: a new finish on what is there" in told and "its floor, by room: it stays as it is in Store" in told
    assert told.count("Garage") == 1 and told.count("Store") == 1
    left = told.partition("nobody said of ")[2]
    assert all(n in left for n in ("Garage", "Utility", "Kitchen")) and "Store" not in left and left.endswith(": what this draft counts of them is counted as new work, in doubt.")
    full = {x["place"]: "stays" for x in asked_of(r)["rooms"]}
    assert "nobody said of" not in old_work.typed(said(r, {"floor": full}), asked_of(r))
    assert "Nobody said what your work is on its ceiling and its floor" in old_work.typed(None, asked_of(r)) and old_work.typed(None, {}) == ""
    assert "Nobody said what your work is on its floor" in old_work.typed(said(r, {"ceiling": "new"}), asked_of(r))


def test_a_room_left_out_that_is_not_their_work_is_not_said_to_be_counted():
    """The Garage is not theirs, and nobody spoke of it here. It is on the sheet "Not in this draft", so no word may say that the draft counts it."""
    r = read()
    q = asked_of(r)
    its = said(r, {"floor": {room(r, "Store"): "stays"}})
    got = drafted(r, {"floor": {room(r, "Store"): "stays"}}, not_mine=part.taken({**AT, "not_mine": [room(r, "Garage")]}, G, {"rooms": q["rooms"]}))
    assert [x.reason for x in of(got.aside, li.FLOOR) if x.line.what == "Garage"] == [scope.NOT_YOURS]
    told = old_work.typed(its, q)
    assert "Garage" in told and ": what this draft counts of them is counted as new work, in doubt" in told


@pytest.mark.parametrize(("bad", "words"), [
    ("new", "'new' is no answer"), ({}, "is no answer"), ({"walls": "new"}, "it speaks of the ceiling and the floor alone"), ({"floor": "old"}, "floor: what stands there is no answer"),
    ({"floor": {}}, "floor: .* is no answer"), ({"floor": {"3": "new"}}, "'3' is no room of this floor"), ({"floor": {"R": "Hall"}}, "floor, room 1: what stands there is no answer"), ({"floor": ["new"]}, "is no answer")])
def test_what_cannot_be_is_refused_in_a_plain_sentence(bad, words):
    q = {"rooms": [{"room": 1, "place": "R", "called": "Hall, 9.00 m2", "at": [1, 1]}], "work_on": ["ceiling", "floor"]}
    with pytest.raises(Refused, match=words) as e:
        old_work.taken({**AT, "old_work": bad}, G, q)
    assert "Hall" not in str(e.value)                         # a refusal goes into the status file, and a room's name does not


def test_the_whole_answer_that_the_words_show_is_one_that_is_taken():
    shown = json.loads(old_work.HOW.partition("A whole answer: ")[2].removesuffix("."))
    (place_,) = shown["old_work"]["floor"]
    q = {"rooms": [{"room": 1, "place": place_, "called": "Hall, 12.40 m2", "at": [1, 1]}], "work_on": ["ceiling", "floor"]}
    assert old_work.taken({**shown, **AT}, G, q) == WorkSaid(WHEN, {li.CEILING: FINISH, li.FLOOR: (((1, 1), STAYS),)})


def test_an_answer_where_it_was_not_asked_is_refused():
    with pytest.raises(Refused, match="it was not asked here"):
        old_work.taken({**AT, "old_work": {"floor": "new"}}, G, {})
    with pytest.raises(Refused, match="the ceiling was not asked about"):
        old_work.taken({**AT, "old_work": {"ceiling": "new"}}, G, asked_of(read(), replace(OLD, not_yours=("Ceilings",))))


# ---- where each line goes ----------------------------------------------------------------------------------------------------------------------

def test_not_answered_the_draft_is_the_one_of_before():
    r = read()
    of_ = [Storey(G, r)]
    assert drafted(r, None) == listing.draft(of_, listing.works(of_, {}), all_new=False)
    assert all(may_stand(x) for x in drafted(r, None).lines)


def test_all_new_is_by_your_answer_and_no_number_moves():
    r = read()
    was, got = drafted(r, None), drafted(r, {"ceiling": "new", "floor": "new"})
    assert [(x.description, x.line.quantity) for x in got.lines] == [(x.description, x.line.quantity) for x in was.lines] and not got.aside
    for x in got.lines:
        assert may_stand(x) is (x.line.item not in BOTH), x.description
    assert all("new work, as you said" in x.how and x.state == dr.SAID for x in of(got.lines, li.FLOOR))
    (q,), (before,) = ([c for c in x.causes if c.short == "all new work or not"] for x in (got, was))
    assert set(q.refs) < set(before.refs) and len(got.causes) <= len(was.causes)


def test_an_answer_for_the_whole_floor_says_that_it_counts_for_a_new_room_too_and_by_room_it_does_not():
    """An extension: the Garage is new, the rest is the old house. "The ceiling stays", meant of the old house, would take the new room's ceiling off the draft
    with no word. So the question says what one answer for all counts for, and each such line says that it was said of the whole floor."""
    r = read()
    words = old_work.words(asked_of(r))
    assert "One answer for all of it counts for every room on the picture, a new room too" in words and "where any room is new, answer room by room" in words
    assert "every room, a new one too" in old_work.HOW
    whole = drafted(r, {"ceiling": "stays", "floor": "finish"})
    lines = [*of(whole.aside, li.CEILING), *(x for x in whole.lines if x.line.work == FINISH and not x.is_total)]
    assert len(lines) == 8 and all("as you said of the whole floor, a new room too if it has one" in x.how for x in lines)
    old = {room(r, n): "stays" for n in ("Kitchen", "Utility", "Store")}
    by_room = drafted(r, {"ceiling": {**old, room(r, "Garage"): "new"}})
    assert [x.line.what for x in of(by_room.lines, li.CEILING)] == ["Garage"] and not any("whole floor" in x.how for x in by_room.aside)
    assert "every room of it, a new one too" in old_work.typed(said(r, {"ceiling": "stays"}), asked_of(r)) and "new one" not in old_work.typed(said(r, {"ceiling": "new"}), asked_of(r))


def test_a_new_finish_has_lines_and_a_total_of_its_own():
    r = read()
    was, got = drafted(r, None), drafted(r, {"ceiling": {room(r, "Store"): "finish", room(r, "Garage"): "new"}})
    mine = [x for x in got.lines if x.line.work == FINISH]
    assert [x.line.what for x in mine] == ["Store", li.TOTAL] and {x.ref.split(".")[0] for x in mine} == {"28"}
    assert mine[0].description == "Ceiling, a new finish on what is there: Store" and mine[1].description == "Ceiling, a new finish on what is there: total of the storey"
    assert mine[0].line.quantity == mine[1].line.quantity > 0 and "was not told apart" in mine[0].how and not any(map(may_stand, mine))
    rest = next(x for x in of(got.lines, li.CEILING, total=True) if x.line.work != FINISH)
    assert rest.line.quantity + mine[1].line.quantity == pytest.approx(of(was.lines, li.CEILING, total=True)[0].line.quantity)
    assert "has a total of its own" in rest.how and may_stand(rest)                                   # two rooms were not spoken of
    assert {x.line.what for x in of(got.lines, li.CEILING) if may_stand(x)} == {x.line.what for x in of(was.lines, li.CEILING)} - {"Store", "Garage"}


def test_what_stays_is_on_the_sheet_with_its_m2_and_is_no_gap(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from bim.draft import workbook
    r = read()
    was, got = drafted(r, None), drafted(r, {"ceiling": "stays", "floor": {room(r, "Store"): "stays"}})
    assert not [x for x in got.lines if x.line.item == li.CEILING] and m2(got.aside, li.CEILING) == m2(was.lines, li.CEILING)
    assert {x.reason for x in got.aside} == {scope.STAYS} and [x.line.what for x in of(got.aside, li.FLOOR)] == ["Store"]
    assert [x.description for x in of(got.aside, li.CEILING, total=True)] == ["Ceiling, area: total of these rooms"] and not any(map(may_stand, got.aside))
    assert "what stays as it is, as you said, is not in it" in of(got.lines, li.FLOOR, total=True)[0].how
    assert {x.name for x in got.not_measured} == {x.name for x in was.not_measured}                   # no "Ceiling area" among them
    sheet = openpyxl.load_workbook(workbook.write(got, "a job", tmp_path / "a.xlsx"))["Not in this draft"]
    assert sheet["A4"].value == "It stays as it is"


def test_the_total_of_the_house_names_the_floor_it_has_nothing_of():
    g, f = read(), Reading(F, d.upper(), d.doors(), 50, "P-2")
    def got(answer):
        two = [Storey(G, g, told={"old_work": said(g, {"floor": answer})}), Storey(F, f)]
        return next(x for x in listing.draft(two, listing.works(two, {}), all_new=False).lines if x.line.storey == li.HOUSE and x.line.item == li.FLOOR and x.line.work != FINISH)
    assert got("stays").description.endswith(", without Ground floor") and "the Ground floor is not in it: all of it stays as it is, as you said" in got("stays").how
    assert "the Ground floor is not in it: all of it is a new finish, in a total of its own" in got("finish").how
    assert "without" not in got("new").description


def test_a_total_of_the_house_says_all_of_it_only_where_it_is():
    """One room is not their work and the others stay: then not all of the floor stays."""
    g, f = read(), Reading(F, d.upper(), d.doors(), 50, "P-2")
    mine = part.taken({**AT, "not_mine": [room(g, "Garage")]}, G, {"rooms": asked_of(g)["rooms"]})
    for answer, words in (("stays", "what you said of it stays as it is"), ("finish", "what you said of it is a new finish, in a total of its own")):
        two = [Storey(G, g, told={"old_work": said(g, {"floor": answer}), "not_mine": mine}), Storey(F, f)]
        total = next(x for x in listing.draft(two, listing.works(two, {}), all_new=False).lines if x.line.storey == li.HOUSE and x.line.item == li.FLOOR and x.line.work != FINISH)
        assert f"the Ground floor is not in it: {words}" in total.how and "all of it stays" not in total.how and "all of it is" not in total.how.replace("all of it is counted as new", "")


def test_two_reasons_for_one_room_go_by_their_order():
    r = read()
    a, b = room(r, "Store"), room(r, "Garage")
    q = {"rooms": asked_of(r)["rooms"]}
    got = drafted(r, {"floor": "stays"}, shared=shared.taken({**AT, "shared": {a: ALL}}, G, q), not_mine=part.taken({**AT, "not_mine": [b]}, G, q))
    why = {x.line.what: x.reason for x in of(got.aside, li.FLOOR)}
    assert why.pop("Store") == scope.NOT_HOME and why.pop("Garage") == scope.NOT_YOURS and set(why.values()) == {scope.STAYS} and len(why) == 2


def test_a_room_of_two_answers_and_one_nobody_was_shown_are_not_answered():
    r = read()
    rooms = {x.names[0]: x for x in hh.hold([r]).model.rooms.values()}
    a, b = place(rooms["Store"]), place(rooms["Garage"])
    two = WorkSaid(WHEN, {li.FLOOR: ((a, NEW), (a, STAYS), (b, NEW), (b, NEW))})
    assert [two.of(li.FLOOR, rooms[n]) for n in ("Store", "Garage")] == ["", NEW] and not any(two.of(li.FLOOR, rooms[n]) for n in rooms if n not in ("Store", "Garage"))
    assert WorkSaid(WHEN, {li.FLOOR: ((a, NEW), (a, ""))}).of(li.FLOOR, rooms["Store"]) == ""          # one of the two was left out


# ---- the questions ------------------------------------------------------------------------------------------------------------------------------

def test_a_question_about_nothing_but_what_stays_is_not_asked_and_every_other_is():
    r = replace(read(), seen=())                              # no height: each ceiling asks if it is flat
    was = [Storey(G, r)]
    now = [Storey(G, r, told={"old_work": said(r, {"ceiling": "stays"})})]
    works, items = listing.works(was, {}), work.kept(("Inside walls", "Wall finishes"))
    before, after = (money.doubts(works, items, listing.parts(x, works), listing.staying(x, works)) for x in (was, now))
    assert {x.question for x in after} < {x.question for x in before}
    a, b = (listing.draft(x, works, ("Inside walls", "Wall finishes"), all_new=False) for x in (was, now))
    assert {c.text for c in b.causes} < {c.text for c in a.causes}


@pytest.mark.parametrize("seed", range(60))
def test_all_lists_together_are_the_whole_with_every_reason_at_once(seed):
    """Random houses: rooms not of this home, rooms not theirs, and each floor and ceiling new, a new finish, as it is, or not spoken of. Each item adds up to
    the draft with nothing said, every room is once, and no question is new."""
    by = random.Random(seed)
    (readings, _), _ = random_house(by)
    one, two, answered = [], [], 0
    for r in (replace(r, seen=(HIGH,)) for r in readings):
        q, h = asked_of(r), hh.hold([r])
        rooms = [x for x in h.model.rooms.values() if hh.is_listed(x)]
        gone = {x.id for x in rooms if by.random() < 0.2}
        mine = PartSaid(tuple(place(x) for x in rooms if x.id in gone), tuple(place(x) for x in rooms if x.id not in gone))
        home = {x["place"]: ALL for x in q["rooms"] if by.random() < 0.2}
        words = ("new", "finish", "stays", "unknown")
        says = {k: by.choice([by.choice(words), {x["place"]: by.choice(words) for x in q["rooms"] if by.random() < 0.8} or "new"]) for k in ("ceiling", "floor")}
        one.append(Storey(r.storey, r))
        told = {"old_work": said(r, says), "not_mine": mine, "shared": shared.taken({**AT, "shared": home}, r.storey, {"rooms": q["rooms"]}) if home else None}
        answered += told["old_work"] is not None
        two.append(Storey(r.storey, r, told=told))

    def sums(storeys):
        got = listing.draft(storeys, listing.works(storeys, {}), all_new=False)
        lines = [x for x in (*got.lines, *got.aside) if not x.is_total]
        out = Counter()
        for x in lines:
            out[x.line.storey, x.line.item] += x.line.quantity
        for x in (x for x in got.lines if x.is_total):        # each total is its own lines added up
            its = [y.line.quantity for y in got.lines if not y.is_total and not y.line.apart and (y.line.item, y.line.is_finish) == (x.line.item, x.line.is_finish)
                   and x.line.storey in (y.line.storey, li.HOUSE)]
            assert x.line.quantity == pytest.approx(sum(its))
        return out, Counter((x.line.storey, x.line.item, x.line.room) for x in lines if x.line.room), got
    (a, ra, was), (b, rb, now) = sums(one), sums(two)
    assert answered or all(s.told["old_work"] is None for s in two)
    assert b == pytest.approx(a, abs=1e-6) and ra == rb and set(rb.values()) <= {1}
    def kinds(got):
        return {(d.asks, d.storey, d.place) for c in got.causes for d in c.doubts}
    assert kinds(now) <= kinds(was) and len(now.causes) <= len(was.causes)


# ---- through the run, and in the viewer -------------------------------------------------------------------------------------------------------------

class Real(Fake):
    """As the real steps do: the question holds the rooms as they are held."""
    def read(self, f, at, tell):
        got = super().read(f, at, tell)
        return replace(got, seen={**got.seen, "rooms": part.seen(hh.hold([super().reading(f, at)]), f.name)})


def questions(tmp_path):
    return {x["floor"]: x for p in tmp_path.rglob("gate2/*/question.json") for x in [json.loads(p.read_text())]}


def test_from_the_second_stop_to_the_draft(tmp_path):
    job = Job(tmp_path, Real({G: (three_on_the_right(), d.doors()), F: (d.upper(), d.doors())}), kind="extension")
    job.go()
    q = questions(tmp_path)[G]
    assert "where the old house stands?" in q["text"] and '"old_work"' in q["how_to_answer"] and q["work_on"] == ["ceiling", "floor"]
    store = next(x["place"] for x in q["rooms"] if x["called"].startswith("Store"))
    job.look(Ground={"says": "yes", "old_work": {"ceiling": "finish", "floor": {store: "stays"}}})
    _, done = job.doubts()
    assert {x.line.what for x in of(done.draft.aside, li.FLOOR)} == {"Store"} and {x.line.storey for x in done.draft.lines if x.line.work == FINISH} == {G, li.HOUSE}
    notes = "\n".join(done.notes)
    assert "Your work where the old house stands, as you said: its ceiling: a new finish on what is there" in notes and "Nobody said what your work is on its ceiling and its floor" in notes
    assert "Old and new are told apart only where you said so: the floors and ceilings whose work you named" in notes and "No old plan was named for these floors." in notes
    assert "On the sheet 'Not in this draft', and in no number here, as you said that it stays as it is: 5.80 m2 of floor." in notes
    assert "Finishes (but for the m2 of the new finish that you named on a floor or a ceiling, which are in it)" in notes


def test_a_new_house_is_asked_nothing(tmp_path):
    job = Job(tmp_path, Real({G: (three_on_the_right(), d.doors())}))
    job.go()
    assert "old house" not in questions(tmp_path)[G]["text"] and "work_on" not in questions(tmp_path)[G]


def test_a_floor_that_is_all_a_new_finish_has_that_total_as_its_main_line_in_the_viewer():
    r = read()
    its = [Storey(G, r, told={"old_work": said(r, {"floor": "finish"})})]
    works = listing.works(its, {})
    x = scene(About("0", "a job", "r", 1, "2027-01-02T09:00"), [Floor(G)], works, listing.draft(its, works, all_new=False))
    assert next(y for y in x["lines"] if y["id"] == x["floors"][0]["main_line"])["item"] == "Floor, a new finish on what is there"


def test_the_viewer_says_it_of_a_room_and_has_one_main_line_for_a_floor():
    r = read()
    its = [Storey(G, r, told={"old_work": said(r, {"ceiling": "stays", "floor": {room(r, "Store"): "stays", room(r, "Garage"): "finish"}})})]
    works = listing.works(its, {})
    got = listing.draft(its, works, ("Wall finishes",), all_new=False)
    x = scene(About("0", "a job", "r", 1, "2027-01-02T09:00"), [Floor(G)], works, got)
    main = next(y for y in x["lines"] if y["id"] == x["floors"][0]["main_line"])
    assert main["item"] == "Floor, area to finish" and len(main["things"]) == 2
    store = next(y for y in x["things"] if y["kind"] == "room" and y["name"] == "Store")
    assert store["held"] == "not counted" and store["why"] == "You said that it stays as it is."
