"""A yes about a room settles the room, and no wall beside it (W1.474; design: architecture/design/questions.md, "What an answer does"). Every value is invented."""
from __future__ import annotations

import json

import pytest

from bim.bimmodel import Basis
from bim.draft import takeoff as dr
from bim.joblist import answers as an
from bim.joblist import by_eye as eye
from bim.joblist import held as h
from bim.joblist import lines as li
from bim.joblist import needs
from bim.joblist import questions as qs
from bim.joblist.held import Reading
from bim.run import listing, money
from bim.run.job import NOT_APART
from bim.run.listing import Storey
from bim.run.run import Stop
from tests import joblist_house as d
from tests.test_joblist_answers import read, run
from tests.test_joblist_doubts import SEEN, G, asked, get, printed
from tests.test_joblist_no_wall import in_the_landing
from tests.test_run_parts import F, Fake, Job, tagged, wrong_size

SIZE = "R1 is 30.00 m2 between its walls and 25.00 m2 printed: a wall that is none, or in the wrong place?"
WALLS = (li.INSIDE_WALL, li.OUTSIDE_WALL, li.ROUND)


def landing(cause=SIZE, *on):
    """The upper floor, its landing of 30.00 m2 asked about. `on`: what the question names, as the reading saved it."""
    a = d.upper()
    a["questions"] = asked(cause, *(on or ("R1", "S", "P", "N", "W")))
    return a


# ---- a yes about a room is no word on a wall (W1.474) -------------------------------------------------------------

@pytest.mark.parametrize(("cause", "on"), [
    (SIZE, ("R1", "S", "P", "N", "W")), (SIZE, ("R1",)), ("outline 30.00 m2, the sheet gives 25 m2 (printed: beside its name)", ("RG1",)),
    ("RG1 (Landing), 30.00 m2, is held as one space: no wall is read where a line of ours stood (1 place(s)). Is it one room?", ("RG1",)),
    ("the homes or the storey print 60 = 60 m2 and this floor's spaces come to 47.4 m2: do they hold more than this floor?", (G,))])
def test_a_yes_about_a_room_settles_the_room_and_leaves_its_walls_in_doubt(cause, on):
    r = read(landing(cause, *on))
    was = run(r)
    place, = (s.place for q in was.open if q.id == "reader" for s in q.spots)
    now = run(r, said={place: "yes"})
    floor = get(now.lines, G, li.FLOOR, li.TOTAL if on == (G,) else "Landing")
    assert any(d.settled for d in (*floor.doubts, *floor.own)) and not any(d.moves(li.FLOOR) for d in (*floor.doubts, *floor.own))
    for x in (x for x in now.lines if x.item in WALLS):           # the length round the house was in no doubt: a room was asked about (W1.516)
        assert x.basis is (Basis.ASSUMED if x.item == li.INSIDE_WALL or on == (G,) else Basis.CALCULATED) and "you said" not in x.how and x.quantity == get(was.lines, G, x.item, x.what).quantity
    assert place not in {s.place for q in now.open for s in q.spots}


def test_a_yes_about_a_wall_still_settles_the_wall():
    r = read(landing("a wall's trace stops at an opening, and the wall is taken to run on through it: does it?", "P", "R1"))
    place, = (s.place for q in run(r).open if q.id == "reader" for s in q.spots)
    now = run(r, said={place: "yes"})
    assert [x.basis for x in now.lines if x.item == li.INSIDE_WALL] == [Basis.SAID] and "size_walls" not in {q.id for q in now.questions}


def test_the_walls_have_a_question_of_their_own_once_for_two_wordings_of_the_room_and_its_answer_settles_them():
    a = landing()
    a["questions"] += [{"id": "Q9", "cause": "outline 30.00 m2, the sheet gives 25 m2 (printed: beside its name)", "elements": ["RG1"]}]
    r = read(a)
    said = {s.place: "yes" for q in run(r).open if q.id == "reader" for s in q.spots}
    now = run(r, said=said)
    walls, = (s for q in now.open if q.id == "size_walls" for s in q.spots)
    assert len(said) == 2 and "size_walls" not in {q.id for q in run(r).questions}
    after = run(r, said=said | {walls.place: "yes"})
    assert all(x.basis is (Basis.SAID if x.item == li.INSIDE_WALL else Basis.CALCULATED) for x in after.lines if x.item in WALLS)
    assert "size_walls" not in {q.id for q in after.open}


@pytest.mark.parametrize("house", [{F: (landing(), tagged(1, 1.5))}, {G: (d.ground(), tagged(1, 1.5)), F: (wrong_size(), tagged(11, 1.5))}])
def test_the_run_asks_the_same_questions_in_the_same_order_whatever_is_said_of_the_room(tmp_path, house):
    """The walls' half of the doubt is none of the ten: a yes brings no question more, and moves none."""
    put = {}
    for key in ("yes", "no", "unknown"):
        (home := tmp_path / key).mkdir()
        got, _ = through(home, house, lambda q, key=key: {"choice": key if q["question"] == "reader" else "unknown"})
        put[key] = [(q["question"], q["places"]) for q in got]
    assert put["yes"] == put["no"] == put["unknown"] and [k for k, _ in put["yes"]].count("reader") == 1 and "status" not in dict(put["yes"])           # what the job is answers that before any floor


def test_in_the_run_the_wall_is_a_mark_and_no_question_of_the_ten(tmp_path):
    """Mark (a): the landing is asked about, one wall of it may be wrong. From gate 3 to the draft."""
    job = Job(tmp_path, Fake({F: (landing(), tagged(1, 1.5))}))
    job.look()
    put = []
    while isinstance(got := job.go(), Stop):
        put.append(json.loads((got.folders[0] / "question.json").read_text())["question"])
        job.say(got.folders[0], choice="yes" if put[-1] == "reader" else "unknown")
    state = {x.line.item: x.state for x in got.draft.lines if x.line.item == li.INSIDE_WALL or x.line.what == "Landing"}
    assert put.count("reader") == 1 and "size_walls" not in put
    assert state[li.FLOOR] == "By your answer" and state[li.INSIDE_WALL] == "In doubt"
    wall, = (x for x in got.draft.lines if x.line.item == li.INSIDE_WALL)
    assert any("not about the wall" in w for w in wall.words)
    assert money.SIZE["size_walls"] == money.SMALL


# ---- each choice of the questions this was built on (W1.478) --------------------------------------------------------------------------

def parted(first="Bedroom", second="Study"):
    """The landing's 5.0 x 6.0 m as two spaces with no wall between them, a line of ours at x = 2.0: 12.00 and 18.00 m2, 30.00 together."""
    a = d.upper()
    a["rooms"]["R1"] = d.room("RG1", [first] if first else [], d.loop(((0, 0), "wall", "S", "b"), ((2, 0), "open", "G1", None), ((2, 6), "wall", "N", "b"), ((0, 6), "wall", "W", "b")), 12.0)
    a["rooms"]["R4"] = d.room("RG4", [second] if second else [], d.loop(((2, 0), "wall", "S", "b"), ((5, 0), "wall", "P", "a"), ((5, 6), "wall", "N", "b"), ((2, 6), "open", "G1", None)), 18.0)
    for i in ("R1", "R4"):
        a["rooms"][i]["outline_basis"] = "assumed"
    a["names_read"] = [*([{"name": first, "at": d.at(1.0, 3.0)}] if first else []), *([{"name": second, "at": d.at(4.0, 3.0)}] if second else []), a["names_read"][1]]
    a["questions"] = asked("G1, an open line: where does it stand? Nothing printed checks RG1 or RG4.", "RG1", "RG4")
    return a


def rooms_of(a, i, **more):
    a["rooms"][i] |= more
    return a


def one_floor(a=None, doors=None, seen=(), **more):
    return [h.Reading(G, a or d.ground(), doors or d.doors(), 50, "P-1", seen=tuple(seen), **more)]


DOOR = d.doors(d.door(1, "P", (5.05, 3.0)))


def high(m, *rooms, **more):
    return eye.Height(m, SEEN, rooms, **more)


# One drawn case for each kind of question this was built on
CASES = {
    "status": lambda: one_floor(), "ceiling": lambda: one_floor(), "joined": lambda: one_floor(parted()), "not_new": lambda: one_floor(in_the_landing(0)),
    "drop": lambda: one_floor(rooms_of(d.ground(), "R3", ceiling="sloping or stepped"), DOOR, [high(2.4, "Garage", printed=("Garage",)), high(2.4, "Kitchen", "Utility")]),
    "reader": lambda: one_floor(landing()), "size_walls": lambda: one_floor(landing()),
}


def case(kind):
    """The two readings, the answers given before, the list so far, and every place of the kind it asks about, of its drawn case."""
    got, said = CASES[kind](), {}
    if kind == "size_walls":
        said = {s.place: "yes" for q in an.work((got, got)).open if q.id == "reader" for s in q.spots}
    w = an.work((got, got), (), (), said)
    return (got, got), said, w, [s for q in w.open if q.id == kind for s in q.spots]


def draft_of(w):
    return dr.draft(w.lines, needs.not_measured(w.lines, w.both[0].model.storeys) + needs.left_out(w.both[0]), w.both[0].doubts)


NEW_AFTER = {                             # what an answer brings up that was not asked before: another fact, that hung on the first; or, of two spaces that are one, one question for their two
    ("not_new", "no"): {"open_end"}, ("joined", "one"): {"open_plan", "ceiling"}, ("reader", "yes"): {"size_walls"}, ("ceiling", "slopes"): {"roof_behind"}, ("ceiling", "part"): {"roof_behind"}, ("drop", "no"): {"roof_behind", "wall_two", "wall_wait"}}


@pytest.mark.parametrize(("kind", "key"), [(k, c.key) for k in CASES for c in (qs.ASKED[k][1])])
def test_each_choice_of_each_question_ends_in_the_draft_and_is_never_asked_again(kind, key):
    """Mark (b). The one answer is given at every place of the question."""
    pair, said, was, spots = case(kind)
    places, choice = {s.place for s in spots}, qs.pick(spots[0].choices, key)
    now = an.work(pair, (), (), said | dict.fromkeys(places, key))
    before, after = ({(q.id, s.place) for q in w.open for s in q.spots} for w in (was, now))
    assert places and not places & {p for _, p in after} and {k for k, _ in after - before} <= NEW_AFTER.get((kind, key), set())
    d_now = draft_of(now)
    reply, = (r for r in d_now.replies if r.said == choice.words)
    assert reply.did == choice.then and (choice.does == qs.KEPT) == reply.did.startswith("We write it down.")
    asked_open = "\n".join(c.text for c in d_now.causes)       # its words are on the sheet of open questions no more
    assert not [s.text for s in spots if s.text in asked_open] and qs.ASKED[kind][0] not in asked_open
    moved = {x.key for x in was.lines if any(y.asks == kind and y.place in places and y.moves(x.item) for y in (x.own if x.what == li.TOTAL else x.doubts))}
    lines, numbers = {x.key: x for x in now.lines}, [{x.key: x.quantity for x in w.lines} for w in (was, now)]
    if choice.does == qs.KEPT:                                # the number stays in doubt, and its line says what became of the answer
        assert numbers[0] == numbers[1]
        assert all(lines[k].basis is Basis.ASSUMED and f"you said: {choice.words[0].lower()}{choice.words[1:]} (written down" in lines[k].how for k in moved)
        assert all(any(reply.name in w and choice.words in w for w in x.words) for x in d_now.lines if x.line.key in moved)
    else:
        assert not [y for x in now.lines for y in (*x.doubts, *x.own) if y.place in places and not y.settled]
        assert (numbers[0] == numbers[1]) == (choice.does == qs.SETTLES or kind == "ceiling")              # else a number or a line moved, as the choice says; of a slope the words do, and a drop's room loses its walls (W1.522)
        assert choice.does not in qs.SLOPING or any("which adds to this" in x.how and x.state == "In doubt" for x in d_now.lines)


# ---- they are one space (W1.478) ----------------------------------------------------------------------------------------

JOINED = f"joined|{G}|R1,R4"


def floors(w):
    return {x.what: round(x.quantity, 2) for x in w.lines if x.item == li.FLOOR}


def ceilings(w):
    return {s.place for q in w.open if q.id == "ceiling" for s in q.spots}


@pytest.mark.parametrize("names", [("Bedroom", "Study"), ("Bedroom", ""), ("", "")])
def test_two_spaces_said_to_be_one_are_one_line_with_the_m2_once(names):
    """12.00 + 18.00 = 30.00 m2; round it 5 + 6 + 5 + 6 = 22.00 m; with the bathroom's 17.40 the floor is 47.40 before and after."""
    r = read(parted(*names))
    was, now = run(r), run(r, said={JOINED: "one"})
    called = "Bedroom + Study (one open space)" if all(names) else "Bedroom" if names[0] else "Room with no name read"
    assert sorted(round(x.quantity, 2) for x in was.lines if x.item == li.FLOOR) == [12.0, 17.4, 18.0, 47.4] and floors(now) == {called: 30.0, "Bathroom": 17.4, li.TOTAL: 47.4}
    assert get(now.lines, G, li.PERIMETER, called).quantity == pytest.approx(22.0)
    x = get(now.lines, G, li.FLOOR, called)
    assert x.basis is Basis.SAID and "they are one space" in x.how and "joined" not in {q.id for q in now.open} and not now.both[0].refused
    assert ("no_name" in {q.id for q in now.open}) == (not any(names))


def test_what_was_answered_of_both_parts_holds_for_the_whole_and_is_not_asked_again():
    one, two, whole = f"ceiling|{G}|R1", f"ceiling|{G}|R4", f"ceiling|{G}|R1+R4"
    r = read(parted())
    both = run(r, said={one: "flat", two: "flat", JOINED: "one"})
    assert whole not in ceilings(both) and get(both.lines, G, li.CEILING, "Bedroom + Study (one open space)").basis is Basis.SAID
    assert whole in ceilings(run(r, said={one: "flat", JOINED: "one"}))             # nobody spoke of the other part
    for keys in (("flat", "slopes"), ("slopes", "slopes")):
        w = run(r, said={one: keys[0], two: keys[1], JOINED: "one"})
        whole_ = get(w.lines, G, li.CEILING, "Bedroom + Study (one open space)")
        assert ceilings(w) == {f"ceiling|{G}|R2"} and whole_.quantity == pytest.approx(30.0)
        assert (li.PART_MORE in whole_.how, li.ALL_MORE in whole_.how) == ((True, False) if "flat" in keys else (False, True))             # W1.522
    unsure = run(r, said={one: "flat", two: "unknown", JOINED: "one"})
    assert whole not in ceilings(unsure) and get(unsure.lines, G, li.CEILING, "Bedroom + Study (one open space)").basis is Basis.ASSUMED


def test_a_question_of_the_reading_on_a_part_keeps_its_answer_and_whether_they_are_two_is_asked_no_more():
    a = parted()
    a["questions"] += [{"id": "Q2", "cause": "A flight of stairs is drawn across RG4: is it one room?", "elements": ["RG4"]},
                       {"id": "Q3", "cause": "RG1 and RG4: no wall is held between them, but a door is drawn there. Is it open there, or do they stay two?", "elements": ["RG1", "RG4"]}]
    r = read(a)
    stairs, = (s.place for q in run(r).open if q.id == "reader" for s in q.spots if "flight" in s.text)
    now = run(r, said={stairs: "no", JOINED: "one"})
    assert "reader" not in {q.id for q in now.open} and not any("stay two" in s.text for q in now.questions for s in q.spots)
    x = get(now.lines, G, li.FLOOR, "Bedroom + Study (one open space)")
    assert x.quantity == 30.0 and x.basis is Basis.ASSUMED and "something is wrong (written down" in x.how
    assert [s.text for q in run(r, said={JOINED: "one"}).open if q.id == "reader" for s in q.spots] == ["A flight of stairs is drawn across Study: is it one room?"]


@pytest.mark.parametrize(("print_", "asked_"), [(12.0, False), (30.0, False), (20.0, True)])
def test_an_area_printed_for_one_part_says_nothing_of_the_whole(print_, asked_):
    """12.00 fits the part it stands in; 30.00 the whole; 20.00 neither, and that is still asked."""
    a = parted("Bedroom", "")
    a["rooms"]["R1"]["printed_m2"] = print_
    now = run(read(a), said={JOINED: "one"})
    assert floors(now)["Bedroom"] == 30.0 and ("reader" in {q.id for q in now.open}) == asked_


def printed_two(first, second, on=("R1", "R4")):
    """Bedroom 12.00 and Study 18.00 m2 drawn, with these areas printed at their names; the reading asks of each that does not fit, with the walls round it."""
    a = parted()
    for i, m2, walls, name in (("R1", 12.0, ("S", "N", "W"), first), ("R4", 18.0, ("S", "P", "N"), second)):
        a["rooms"][i]["printed_m2"] = name
        if name and abs(m2 - name) > 1 and i in on:
            a["questions"].append({"id": f"Q{i}", "cause": f"{i} is {m2:.2f} m2 between its walls and {name:.2f} m2 printed: a wall that is none, or in the wrong place?", "elements": [i, *walls]})
    return read(a)


WHOLE, WALL_P = "Bedroom + Study (one open space)", "60 to 120 mm thick"


@pytest.mark.parametrize(("first", "second", "said"), [
    (20.0, 18.0, "30.00 m2 between its walls and 38.00 m2 printed (20.00 + 18.00)"), (20.0, 30.0, "30.00 m2 between its walls and 50.00 m2 printed (20.00 + 30.00)"),
    (20.0, None, "Bedroom is 12.00 m2 between its walls and 20.00 m2 printed"), (38.0, None, "Bedroom is 12.00 m2 between its walls and 38.00 m2 printed"),
    (None, 25.0, "Study is 18.00 m2 between its walls and 25.00 m2 printed")])
def test_a_print_that_does_not_fit_keeps_two_named_rooms_in_doubt_once_they_are_one(first, second, said):
    r = printed_two(first, second)
    now = run(r, said={JOINED: "one"})
    x = get(now.lines, G, li.FLOOR, WHOLE)
    assert x.quantity == 30.0 and x.basis is Basis.ASSUMED and any(said in q for q in x.questions)
    assert not get(now.lines, G, li.FLOOR, li.TOTAL).clear and "reader" in {q.id for q in now.open}
    was = run(r)
    for item, what in ((li.INSIDE_WALL, WALL_P), (li.OUTSIDE_WALL, "all")):               # and the walls the question reached
        assert get(was.lines, G, item, what).basis is not Basis.ASSUMED or get(now.lines, G, item, what).basis is Basis.ASSUMED


def test_prints_that_add_up_to_the_whole_settle_the_doubt_of_each_part():
    """20.00 and 10.00 printed, 12.00 and 18.00 drawn: our line stood in the wrong place, and there is none now."""
    now = run(printed_two(20.0, 10.0), said={JOINED: "one"})
    assert get(now.lines, G, li.FLOOR, WHOLE).basis is Basis.SAID and "reader" not in {q.id for q in now.questions}


def test_what_was_said_of_a_parts_size_and_of_its_walls_goes_with_it():
    r = printed_two(None, 25.0)
    size, = (s.place for q in run(r).open if q.id == "reader" for s in q.spots)
    no = run(r, said={size: "no", JOINED: "one"})
    assert "something is wrong" in get(no.lines, G, li.FLOOR, WHOLE).how and get(no.lines, G, li.FLOOR, WHOLE).basis is Basis.ASSUMED and "reader" not in {q.id for q in no.open}
    walls, = (s.place for q in run(r, said={size: "yes"}).open if q.id == "size_walls" for s in q.spots)
    now = run(r, said={size: "yes", walls: "no", JOINED: "one"})
    assert get(now.lines, G, li.INSIDE_WALL, WALL_P).basis is Basis.ASSUMED and "something is wrong" in get(now.lines, G, li.INSIDE_WALL, WALL_P).how and "size_walls" not in {q.id for q in now.open}
    fits = printed_two(20.0, 10.0)                            # the question on the size is gone with its reason; a "no" on the walls stays on them, a yes is told as not used
    places = [s.place for q in run(fits).open if q.id == "reader" for s in q.spots]
    asked_ = [s.place for q in run(fits, said=dict.fromkeys(places, "yes")).open if q.id == "size_walls" for s in q.spots]
    kept = run(fits, said=dict.fromkeys(places, "yes") | dict.fromkeys(asked_, "no") | {JOINED: "one"})
    wall = get(kept.lines, G, li.INSIDE_WALL, WALL_P)
    assert wall.basis is Basis.ASSUMED and wall.how.count("something is wrong") == 1 and get(kept.lines, G, li.OUTSIDE_WALL, "all").basis is Basis.ASSUMED
    assert set(told_needless(kept)) == {"Yes, it looks right"} and "size_walls" not in {q.id for q in kept.open} and len([x for x in draft_of(kept).replies if x.said.startswith("No, something")]) == 1
    assert "something is wrong" not in get(kept.lines, G, li.FLOOR, WHOLE).how
    gone = run(fits, said=dict.fromkeys((*places, *asked_), "yes") | {JOINED: "one"})
    assert "Yes, they look right" in told_needless(gone)


def test_a_yes_on_the_walls_of_one_part_is_none_on_those_of_the_other():
    r = printed_two(20.0, 30.0)
    for q in (q for x in r for q in x.answers["questions"] if "between its walls" in q["cause"]):              # of a kind that asks about the outside walls too, as only they stand round the first part
        q["cause"] = f"3.00 m2 of {q['elements'][0]} lies outside the outside walls: a room of another building, or an outside wall in the wrong place?"
    first, second = (s.place for q in run(r).open if q.id == "reader" for s in q.spots)
    sizes = {first: "yes", second: "yes"}
    walls = [s.place for q in run(r, said=sizes).open if q.id == "size_walls" for s in q.spots]
    now = run(r, said={**sizes, walls[0]: "yes", JOINED: "one"})
    assert len(walls) == 2 and get(now.lines, G, li.OUTSIDE_WALL, "all").basis is Basis.ASSUMED


def told_needless(w):
    return [x.said for x in draft_of(w).replies if x.did == an.NEEDLESS]


def test_what_was_said_of_the_walls_after_a_look_is_not_told_as_unused_when_two_spaces_elsewhere_are_one():
    look = an.Seen(G, "Is this drawn right?", (li.FLOOR, li.INSIDE_WALL), ("R2", "P"))
    said = {look.place: "yes", f"size_walls|{look.place}": "no", JOINED: "one"}
    now = run(read(parted()), said=said, seen=[look])
    assert "something is wrong" in get(now.lines, G, li.INSIDE_WALL, WALL_P).how and told_needless(now) == []


def test_what_was_said_of_walls_that_only_the_second_reading_asks_about_is_not_told_as_unused():
    a = parted()
    a["questions"].append({"id": "Q9", "cause": "R2 is 17.40 m2 between its walls and 25.00 m2 printed: a wall that is none, or in the wrong place?", "elements": ["R2", "P"]})
    pair = read(parted()), read(a)
    size, = (s.place for q in run(*pair).open if q.id == "reader" for s in q.spots)
    walls, = (s.place for q in run(*pair, said={size: "yes"}).open if q.id == "size_walls" for s in q.spots)
    now = run(*pair, said={size: "yes", walls: "no", JOINED: "one"})
    assert walls in {d.place for d in now.both[1].doubts} and told_needless(now) == []


def three():
    """The landing in three: 0 to 2, 2 to 3.5, 3.5 to 5 m; a line of ours at each step."""
    a = parted()
    a["rooms"]["R4"] = d.room("RG4", ["Study"], d.loop(((2, 0), "wall", "S", "b"), ((3.5, 0), "open", "G2", None), ((3.5, 6), "wall", "N", "b"), ((2, 6), "open", "G1", None)), 9.0)
    a["rooms"]["R5"] = d.room("RG5", ["Hall"], d.loop(((3.5, 0), "wall", "S", "b"), ((5, 0), "wall", "P", "a"), ((5, 6), "wall", "N", "b"), ((3.5, 6), "open", "G2", None)), 9.0)
    a["names_read"] = [{"name": "Bedroom", "at": d.at(1, 3)}, {"name": "Study", "at": d.at(2.7, 3)}, {"name": "Hall", "at": d.at(4.2, 3)}, a["names_read"][-1]]
    a["questions"].append({"id": "Q2", "cause": "G2, an open line: where does it stand?", "elements": ["RG4", "RG5"]})
    return read(a)


def test_of_three_spaces_in_a_row_each_answer_joins_the_two_it_named():
    first, second = JOINED, f"joined|{G}|R4,R5"
    assert floors(run(three(), said={first: "one"})) == {"Bedroom + Study (one open space)": 21.0, "Hall": 9.0, "Bathroom": 17.4, li.TOTAL: 47.4}
    assert floors(run(three(), said={first: "one", second: "one"})) == {"Bedroom + Study + Hall (one open space)": 30.0, "Bathroom": 17.4, li.TOTAL: 47.4}
    w = run(three(), said={first: "one", second: "yes"})      # the same line, now beside a space of two parts: not asked in other words
    assert "joined" not in {q.id for q in w.open} and get(w.lines, G, li.FLOOR, "Hall").basis is Basis.SAID
    after = run(three(), said={first: "one"})                 # or asked, and then answered by the name it has now
    place, = (s.place for q in after.open if q.id == "joined" for s in q.spots)
    assert floors(run(three(), said={first: "one", place: "one"})) == {"Bedroom + Study + Hall (one open space)": 30.0, "Bathroom": 17.4, li.TOTAL: 47.4}


def test_where_no_line_of_ours_parts_them_nothing_is_joined_and_the_line_says_so():
    a = d.ground()                                            # the utility stands in walls of its own
    a["questions"] = asked("G1, an open line: where does it stand?", "RG1", "RG2")
    r = read(a)
    was, now = run(r), run(r, said={f"joined|{G}|R1,R2": "one"})
    assert floors(was) == floors(now) and "joined" not in {q.id for q in now.open} and get(now.lines, G, li.FLOOR, "Utility").basis is Basis.ASSUMED
    assert "(written down" in get(now.lines, G, li.FLOOR, "Utility").how and [x.did for x in draft_of(now).replies] == [an.NO_LINE]


@pytest.mark.parametrize("first_can", [True, False])
def test_the_first_reading_says_whether_an_answer_was_worked_in(first_can):
    """Both ask if the two are one. In one of them a wall stands there, and only our line can go: 12.00 + 18.00 m2, or 11.70 + 18.00 beside a wall 50 mm thick on each side of x = 2.0."""
    walled = parted()
    walled["walls"]["Q"] = {**d.wall(((1.95, 0), (1.95, 6.0)), ((2.0, 0), (2.0, 6.0))), "id": "Q"}
    west, east_ = walled["rooms"]["R1"], walled["rooms"]["R4"]
    west["loops"], west["outline_m2"] = [d.loop(((0, 0), "wall", "S", "b"), ((1.95, 0), "wall", "Q", "a"), ((1.95, 6), "wall", "N", "b"), ((0, 6), "wall", "W", "b"))], 11.7
    east_["loops"][0][3].update(kind="wall", id="Q", face="b")
    pair = (read(parted()), read(walled))[::1 if first_can else -1]
    now = an.work(pair, said={JOINED: "one"})
    whole = "Bedroom + Study (one open space)"
    if first_can:
        assert floors(now)[whole] == 30.0 and get(now.lines, G, li.FLOOR, whole).how.count("they are one space") == 1
        return
    assert {k: floors(now)[k] for k in ("Bedroom", "Study")} == {"Bedroom": 11.7, "Study": 18.0} and whole not in floors(now)
    assert all(get(now.lines, G, li.FLOOR, x).basis is Basis.ASSUMED for x in ("Bedroom", "Study")) and an.NO_LINE in {x.did for x in draft_of(now).replies}
    assert not {qs.THEN[qs.ONE_SPACE]} & {x.did for x in draft_of(now).replies}


def test_an_answer_that_joined_nothing_closes_no_other_question_of_these_rooms():
    a = d.ground()
    a["rooms"]["R2"]["names"], a["names_read"] = [], [x for x in a["names_read"] if x["name"] != "Utility"]
    a["questions"] = asked("G1, an open line: where does it stand?", "RG1", "RG2")
    now = run(read(a), said={f"joined|{G}|R1,R2": "one"})
    assert "no_name" in {q.id for q in now.open} and get(now.lines, G, li.FLOOR, "Room with no name read").basis is Basis.ASSUMED


def test_a_slope_said_of_one_part_is_one_of_the_whole_though_nobody_spoke_of_the_other():
    w = run(read(parted()), said={f"ceiling|{G}|R1": "slopes", JOINED: "one"})
    assert ceilings(w) == {f"ceiling|{G}|R2"} and li.PART_MORE in get(w.lines, G, li.CEILING, "Bedroom + Study (one open space)").how


def test_of_three_spaces_named_together_all_are_joined_or_none():
    r = three()
    r[0].answers["questions"] = asked("G1, an open line: where does it stand?", "RG1", "RG4", "RG5")
    assert floors(run(r, said={f"joined|{G}|R1,R4,R5": "one"})) == {"Bedroom + Study + Hall (one open space)": 30.0, "Bathroom": 17.4, li.TOTAL: 47.4}
    r[0].answers["questions"] = asked("G1, an open line: where does it stand?", "RG1", "RG4", "RG2")              # the bathroom stands behind a wall
    now = run(r, said={f"joined|{G}|R1,R2,R4": "one"})
    assert floors(now) == floors(run(r)) and [x.did for x in draft_of(now).replies] == [an.NO_LINE]


def test_where_an_answer_changes_a_room_the_question_says_that_each_place_may_have_its_own(tmp_path):
    """One floor, two ceilings: only the bathroom's slopes."""
    put, got = through(tmp_path, {F: (d.upper(), tagged(1, 1.5))}, lambda q: {"places": {p: "slopes" if p.endswith("R2") else "flat" for p in q["places"]}} if q["question"] == "ceiling" else {"choice": "unknown"})
    asked_, = (q for q in put if q["question"] == "ceiling")
    assert len(asked_["places"]) == 2 and asked_["text"].endswith(money.EACH_PLACE)
    assert {x.line.what: (pytest.approx(x.line.quantity), x.state) for x in got.draft.lines if x.line.item == li.CEILING} == {
        "Landing": (30.0, "In doubt"), "Bathroom": (17.4, "In doubt"), li.TOTAL: (47.4, "In doubt")}                                 # a stair may open the landing's
    assert [x.line.what for x in got.draft.lines if li.ALL_MORE in x.line.how] == ["Bathroom"]


def test_two_readings_of_which_one_alone_parts_the_space_agree_once_it_is_one():
    pair = read(parted("Landing", "")), read(d.upper())
    now = an.work(pair, said={JOINED: "one"})
    assert floors(now) == {"Landing": 30.0, "Bathroom": 17.4, li.TOTAL: 47.4} and not {"differ", "only_second"} & {q.id for q in now.questions}


def test_a_total_with_a_ceiling_that_slopes_says_so_the_house_too():
    """The garage's 17.40 m2 stands in both totals: 25.59 + 4.00 + 17.40 on the ground floor, and 47.40 upstairs (W1.522)."""
    w = run([h.Reading(G, d.ground(), d.doors(), 50, "P-1"), h.Reading(F, d.upper(), d.doors(), 50, "P-2")], said={f"ceiling|{G}|R3": "slopes"})
    totals = {x.storey: x for x in w.lines if (x.item, x.what) == (li.CEILING, li.TOTAL)}
    assert {k: round(x.quantity, 2) for k, x in totals.items()} == {G: 46.99, F: 47.4, li.HOUSE: 94.39}
    assert ["a ceiling in it slopes or steps, which adds to it" in totals[k].how for k in (G, F, li.HOUSE)] == [True, False, True] and totals[li.HOUSE].basis is Basis.ASSUMED


@pytest.mark.parametrize(("key", "words"), [("part", "PART_MORE"), ("slopes", "ALL_MORE")])
def test_a_slope_keeps_the_area_of_the_plan_as_at_least_that_and_nothing_else_moves(key, words):
    """W1.522: a sloping ceiling is never smaller than the plan under it. The garage: 17.40 m2, said to slope in a part or all over."""
    place = f"ceiling|{G}|R3"
    r = read(d.ground())
    was, now, flat = run(r), run(r, said={place: key}), run(r, said={place: "flat"})
    x = get(now.lines, G, li.CEILING, "Garage")
    assert x.quantity == pytest.approx(17.4) and getattr(li, words) in x.how and "slopes" in {y.kind for y in x.doubts if not y.settled}
    def numbers(w):
        return {(y.storey, y.item, y.what): y.quantity for y in w.lines}
    assert numbers(now) == numbers(was) == numbers(flat) and place not in ceilings(now)
    assert "slopes or steps, which adds to it" in get(now.lines, G, li.CEILING, li.TOTAL).how and not any(y.is_least or "adds to" in y.how for w in (was, flat) for y in w.lines)
    assert x.is_least and any(y.line.what == "Garage" and y.how.endswith("at least this much.") for y in draft_of(now).lines)


def test_a_total_says_at_least_too_where_nothing_may_make_it_smaller():
    from dataclasses import replace
    now = run(read(d.ground()), said={f"ceiling|{G}|R3": "slopes"})
    only = [replace(x, doubts=tuple(y for y in x.doubts if y.kind in li.ONLY_MORE), own=()) for x in now.lines]
    total = get(li.with_totals(only), G, li.CEILING, li.TOTAL)
    assert total.is_least and dr._how(total, {}).endswith("at least this much.")
    assert not get(li.with_totals(only), G, li.FLOOR, li.TOTAL).is_least


def test_at_least_is_not_said_where_a_hole_may_come_off():
    """The floor above may be open over the same ceiling: the slope adds to it and the hole takes away."""
    from dataclasses import replace
    from bim.joblist.doubts import Doubt, text
    now = run(read(d.ground()), said={f"ceiling|{G}|R3": "slopes"})
    x = get(now.lines, G, li.CEILING, "Garage")
    assert x.is_least and not replace(x, doubts=(*x.doubts, Doubt("open_above", G, text("open_above"), x.elements))).is_least
    assert replace(x, doubts=(*x.doubts, Doubt("ceiling", G, text("ceiling"), x.elements))).is_least


def test_a_slope_read_off_the_sheet_says_the_same_as_one_a_person_gives():
    a = d.ground()
    a["rooms"]["R3"]["ceiling"] = "sloping or stepped"
    read_, said = run(read(a)), run(read(d.ground()), said={f"ceiling|{G}|R3": "slopes"})
    one, two = (get(w.lines, G, li.CEILING, "Garage") for w in (read_, said))
    assert one.quantity == two.quantity and li.ALL_MORE in one.how and li.ALL_MORE in two.how
    assert all("slopes or steps, which adds to it" in get(w.lines, G, li.CEILING, li.TOTAL).how for w in (read_, said))


def test_an_answer_that_another_one_made_needless_is_said_and_not_lost():
    now = run(read(parted("Bedroom", "")), said={f"no_name|{G}|R4": "cupboard", JOINED: "one"})
    assert floors(now) == {"Bedroom": 30.0, "Bathroom": 17.4, li.TOTAL: 47.4} and "no_name" not in {q.id for q in now.open}
    assert ("A cupboard", an.NEEDLESS) in {(x.said, x.did) for x in draft_of(now).replies}


@pytest.mark.parametrize("kind", ["ceiling", "lift_in"])
def test_an_answer_about_one_part_alone_is_said_and_the_whole_is_asked(kind):
    """A lift printed in each part, or a ceiling over each: one is answered, then the two are one space."""
    a = printed(parted(), ("Lift", 1.0, 1.0), ("Lift", 4.0, 1.0))
    key = {"ceiling": "flat", "lift_in": "on"}[kind]
    now = run(read(a), said={f"{kind}|{G}|R1": key, JOINED: "one"})
    assert f"{kind}|{G}|R1+R4" in {s.place for q in now.open for s in q.spots}
    assert (qs.pick(qs.ASKED[kind][1], key).words, an.NEEDLESS) in {(x.said, x.did) for x in draft_of(now).replies}
    both = run(read(a), said={f"{kind}|{G}|R1": key, f"{kind}|{G}|R4": key, JOINED: "one"})
    assert kind not in {q.id for q in both.open if any("R1" in s.place for s in q.spots)} and an.NEEDLESS not in {x.did for x in draft_of(both).replies}


def test_an_answer_taken_back_gives_the_first_list_again():
    r = read(parted())
    assert run(r).lines == an.play((r, r), (), (), [an.Answer("joined", {JOINED: "one"})])[0].lines


# ---- the three answers of the trial, through the run (W1.478) ---------------------------------------------------------------

def through(tmp_path, floors_, choose, kind="mix"):
    """The run from gate 2 to the draft, with what is chosen at each doubt; every question it put. `kind`: what a person said the job is."""
    job = Job(tmp_path, Fake(floors_))
    job.say(tmp_path / "job" / "all", says="put right", kind=kind)
    job.look()
    put = []
    while isinstance(got := job.go(), Stop):
        put.append(json.loads((got.folders[0] / "question.json").read_text()))
        job.say(got.folders[0], **choose(put[-1]))
    return put, got


def test_the_three_answers_of_the_trial_end_in_the_draft(tmp_path):
    """Mark (c), with the walls held: 30.00 m2 in one line, all of it new, and two ceilings upstairs that slope: at least the plan under them (W1.522)."""
    def choose(q):
        if q["question"] == "ceiling":
            return {"places": {p: "slopes" if p.startswith(f"ceiling|{F}") else "flat" for p in q["places"]}}
        return {"choice": {"joined": "one"}.get(q["question"], "unknown")}
    put, got = through(tmp_path, {G: (parted(), tagged(1, 1.5)), F: (d.upper(), tagged(11, 1.5))}, choose, kind="in place of old")          # "all new" is said of the job, before any floor
    assert [q["question"] for q in put].count("ceiling") == [q["question"] for q in put].count("joined") == 1 and "status" not in [q["question"] for q in put]
    lines = {(x.line.storey, x.line.item, x.line.what): x for x in got.draft.lines}
    one = lines[G, li.FLOOR, "Bedroom + Study (one open space)"]
    assert (one.line.quantity, one.state, lines[G, li.FLOOR, li.TOTAL].line.quantity) == (30.0, "By your answer", pytest.approx(47.4))
    up = {k[2]: (round(x.line.quantity, 2), x.state, li.ALL_MORE in x.line.how) for k, x in lines.items() if k[:2] == (F, li.CEILING) and k[2] != li.TOTAL}
    assert up == {"Landing": (30.0, "In doubt", True), "Bathroom": (17.4, "In doubt", True)} and not any(x.name.startswith("Ceiling: ") for x in got.draft.not_measured)
    assert all((x.line.quantity, x.state, "slopes or steps, which adds to it" in x.line.how) == (pytest.approx(m2), "In doubt", True) for x, m2 in ((lines[F, li.CEILING, li.TOTAL], 47.4), (lines[li.HOUSE, li.CEILING, li.TOTAL], 94.8)))
    assert got.notes[0].startswith("The job: a new house in place of an old one, by your answer") and not {money.MAY_STAY, NOT_APART} & set(got.notes)
    asked_open = " ".join(c.text for c in got.draft.causes)
    assert "Is all of this new work" not in asked_open and "No wall is drawn between" not in asked_open and "Is this ceiling flat" not in asked_open
    assert {(x.about, x.said) for x in got.draft.replies} >= {("Is all of this new work?", "Yes, all new"), ("Is the ceiling flat here?", "No, it slopes or steps all over"), ("Is the ceiling flat here?", "Yes, flat"),
                                                              ("No wall is drawn between these spaces. Did we part them in the right place?", "They are one space: add them together")}


def test_some_is_there_already_is_written_down_and_the_first_sheet_says_both():
    """Of the list: the run asks nobody this any more, and hands on no "some is there already" (W1.479)."""
    said = {"status||": "mixed"}
    of = [Storey(F, Reading(F, d.upper(), tagged(1, 1.5), 50, "P-1"))]
    works = listing.works(of, said)
    assert {money.MAY_STAY, money.SAID_MIXED} <= set(money.not_all_new(works, said)) and "Is all of this new work" not in " ".join(c.text for c in listing.draft(of, works).causes)


def test_the_workbook_has_a_sheet_of_answers_only_where_there_are_some(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from bim.draft import workbook
    r = read(parted())
    for said, names in (({}, ["Read me first", "Draft take-off", "Questions", "Not measured"]), ({JOINED: "no"}, ["Read me first", "Draft take-off", "Questions", "Your answers", "Not measured"])):
        x = draft_of(run(r, said=said))
        book = openpyxl.load_workbook(workbook.write(x, "Drawn", tmp_path / "x.xlsx"))
        assert book.sheetnames == names
        words = " ".join(str(c.value) for ws in book for row in ws.iter_rows() for c in row)
        assert ("A1: no wall is drawn between two spaces. You said:" in words) == ("written down" in words) == bool(said)
    row = [c.value for c in book["Your answers"][4]]
    assert row[0] == "A1" and row[2] == "No, the line is somewhere else" and "28.1" in row[5]
