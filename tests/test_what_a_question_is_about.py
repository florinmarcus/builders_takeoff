"""Every question the reading and the floor check can ask is about a room or about a wall, and a yes settles no wall unless it is about one
(W1.474; design: architecture/design/questions.md, "What an answer does"). The words are taken out of the code that writes them: a new one fails here until someone decides."""
from __future__ import annotations

import ast
import itertools
import re
from pathlib import Path

import pytest

from bim.bimmodel import Basis, rules
from bim.joblist import answers as an
from bim.joblist import lines as li
from bim.joblist.doubts import ABOUT_A_ROOM, ABOUT_A_WALL, Doubt, of_reader, on_the_outside, spares_the_walls
from tests.test_answers_change_the_draft import WALLS, draft_of, landing
from tests.test_joblist_answers import read, run
from tests.test_joblist_doubts import G, get

ROOM, WALL, OTHER = "a room, or at least no wall's place", "a wall", "asked in words of our own, or not at all"
WRITERS = {"bim/bimmodel/floor_check.py": {"Ask": 1}, "bim/reader/floor/names.py": {"ask": 0}, "bim/reader/floor/spaces.py": {"ask": 0}, "bim/reader/floor/space_doubts.py": {"ask": 0, "ask_of": 0}, "bim/reader/floor/rooms.py": {"ask": 0}, "bim/reader/floor/walls.py": {"ask": 0},
           "bim/reader/floor/wall_ends.py": {"ask": 0}, "bim/reader/job/second_space.py": {"question": 0}}
# Decided by hand: the beginning, or a part no other has, of each question, and what it is about
DECIDED = {
    "a name is printed at": ROOM, "is no room: a room or a shaft not held": OTHER, "m2 between its walls and": ROOM, "lies outside the outside walls": ROOM, "is held as no room": OTHER,
    "runs out between the walls": WALL, "names: open plan, or an inside wall missed": OTHER, "than printed: is": WALL,
    "is this text its space's name": ROOM, "not this space's own": ROOM, "gives more area than the space has": ROOM, "a wall straight on one side": WALL, "a wall with no line drawn on one side": WALL,
    "strips of an outside wall": WALL, "a wall's trace stops at an opening": WALL, "a wall line through an opening": WALL, "a wall's end stops": WALL, "code reads these as rooms' names": ROOM,
    "area read, no name": OTHER, "an open line: where": OTHER, "no wall is held between them": ROOM, "looks like a void": OTHER, "beside the room's name": ROOM, "which of these printed texts": OTHER,
    "the homes or the storey print": ROOM, "the outside walls do not close": OTHER, "a line drawn from wall to wall": OTHER, "the name prints": ROOM, "is held as one space": ROOM, "a glass screen: no room is named": ROOM,
    "a wall that was read and is not held": WALL, "a wall's end that stands open": OTHER, "room with no name, or with two": OTHER, "a side of the outline is a line code drew": OTHER, "existing wall's height not printed": OTHER,
    "storey height and floor level not printed": OTHER, "ceiling height not printed": OTHER, "height not printed for this wall": ROOM,              # of a height: no word on where the wall stands
    "the sheet gives 2 m2": ROOM, "Is there a second space in it": ROOM, "Slightly uneven walls": WALL,
}
# Of a room, and it asks if an outside wall is in its place; of a height, on the wall itself; of a whole floor, a part of which may not be read, so that the ring is too short
OF_BOTH = ("lies outside the outside walls", "height not printed for this wall", "the homes or the storey print")
PASSED_ON = {"a.cause", "cause", "corners"}                    # words another writer of this list gave, handed on


def ways(n: ast.expr, given: dict[str, list[ast.expr]]) -> list[str]:
    """Every way the words of an expression can come out; a value is "2"."""
    match n:
        case ast.Constant():
            return [str(n.value)]
        case ast.FormattedValue():
            return ways(n.value, given) if isinstance(n.value, ast.IfExp) else ["2"]
        case ast.JoinedStr():
            return ["".join(x) for x in itertools.product(*(ways(v, given) for v in n.values))]
        case ast.BinOp():
            sides = [["2"] if isinstance(x, ast.Call) else ways(x, given) for x in (n.left, n.right)]             # a list of rooms joined up, behind the words
            return [a + b for a, b in itertools.product(*sides) if a + b != "2 2"]                                # `ask_of`: the words are its caller's
        case ast.IfExp():
            return ways(n.body, given) + ways(n.orelse, given)
        case ast.Name() | ast.Subscript() if (name := ast.unparse(n).partition("[")[0]) in given:
            return [w for v in given[name] for w in ways(v, {})]
    return [] if ast.unparse(n) in PASSED_ON else [ast.unparse(n)]


def written() -> list[str]:
    out = [rules.UNEVEN]
    for path, calls in WRITERS.items():
        tree, given, n = ast.parse(Path(path).read_text()), {}, 0
        for a in (a for a in ast.walk(tree) if isinstance(a, ast.Assign)):
            for name in (ast.unparse(t).partition("[")[0] for t in a.targets):
                if name in ("cause", "judged", "q_h") and path != "bim/reader/job/second_space.py":
                    given.setdefault(name, []).append(a.value)
        for c in (c for c in ast.walk(tree) if isinstance(c, ast.Call)):
            at = calls.get(c.func.id if isinstance(c.func, ast.Name) else getattr(c.func, "attr", ""))
            if at is not None and len(c.args) > at:
                out += ways(c.args[at], given)
                n += 1
        assert n, path
    return [x for x in dict.fromkeys(out) if x != "not printed"]                       # that one is asked of an empty BIM model, to try a wall on, and is never saved


def test_every_question_written_is_decided_and_the_code_says_the_same():
    used = set()
    for words in written():
        fits = {k for k in DECIDED if k in words}
        assert len(fits) == 1, f"nobody has said whether this is about a room or a wall, in DECIDED here and in doubts.ABOUT_A_WALL: {words!r} {fits}"
        used |= fits
        about, (kind, said) = DECIDED[next(iter(fits))], ("reader", words) if words == rules.UNEVEN else of_reader(words)        # `held` asks that one itself
        assert (kind == "reader") == (about != OTHER), words
        if about != OTHER:
            assert spares_the_walls(Doubt("reader", G, said, ("R1", "W1")), {"W1"}) == (about == ROOM), words
            assert spares_the_walls(Doubt("reader", G, said, ("R1",)), {"W1"}), words                # asked on a room alone
            on, here = type("W", (), {"external": True}), [x for x in ABOUT_A_ROOM if re.search(x, said, re.IGNORECASE)]
            assert on_the_outside(Doubt("reader", G, said, ("R1", "W1")), {"W1": on}) == (about == WALL or any(x in words for x in OF_BOTH)), words       # W1.516
            assert len(here) <= 1 and not (here and about == WALL), (words, here)
    assert used == set(DECIDED)
    assert all(any(re.search(x, w, re.IGNORECASE) for w in written()) for x in ABOUT_A_ROOM)
    assert all(any(re.search(x, w, re.IGNORECASE) for w in written()) for x in ABOUT_A_WALL)       # none on the short list that nobody asks


ON = ("R1", "S", "P", "N", "W")


@pytest.mark.parametrize("cause", [
    "a name is printed at (2.00, 3.00) inside R1, which is held with no name: is it the name of the room?",
    "a name is printed at (2.00, 3.00) inside R1, which has another name: an inside wall missed, or open plan?",
    "3.00 m2 of R1 lies outside the outside walls: a room of another building, or an outside wall in the wrong place?",
    "R1: words that nobody has thought of yet?"])
def test_a_yes_to_a_question_that_lists_the_walls_of_a_room_settles_none_of_them(cause):
    r = read(landing(cause, *ON))
    place, = (s.place for q in run(r).open if q.id == "reader" for s in q.spots)
    now = run(r, said={place: "yes"})
    assert get(now.lines, G, li.FLOOR, "Landing").basis is Basis.SAID
    sure = {li.OUTSIDE_WALL, li.ROUND} if cause.startswith("a name is printed") else set()         # it is about the room alone, so the length round the house was in no doubt (W1.516)
    assert {x.basis for x in now.lines if x.item in WALLS and x.item not in sure} == {Basis.ASSUMED} and {x.basis for x in now.lines if x.item in sure} <= {Basis.CALCULATED}
    assert not any("you said" in x.how for x in now.lines if x.item in WALLS)
    assert "size_walls" in {q.id for q in now.open} and [x.said for x in draft_of(now).replies] == ["Yes, it looks right"]


def test_a_walls_own_question_asked_on_the_room_beside_it_settles_no_wall():
    """The reading asks it of each room beside such a wall too (W1.383). With no wall named it reaches every wall of the floor."""
    r = read(landing("T1, a wall with no line drawn on one side, measured there to the edge of its hatch: is that all of its thickness?", "RG1"))
    place, = (s.place for q in run(r).open if q.id == "reader" for s in q.spots)
    now = run(r, said={place: "yes"})
    assert get(now.lines, G, li.FLOOR, "Landing").basis is Basis.SAID and {x.basis for x in now.lines if x.item in WALLS} == {Basis.ASSUMED} and "size_walls" in {q.id for q in now.open}


def test_a_yes_that_one_wall_is_in_its_place_settles_it():
    r = read(landing("the 2 rooms along P are all larger than printed: is P in the right place?", "P", "R1", "R2"))
    place, = (s.place for q in run(r).open if q.id == "reader" for s in q.spots)
    assert get((now := run(r, said={place: "yes"})).lines, G, li.INSIDE_WALL, "60 to 120 mm thick").basis is Basis.SAID and "size_walls" not in {q.id for q in now.questions}


@pytest.mark.parametrize(("elements", "settles"), [(("R1", "P"), False), (("P",), True)])
def test_a_look_at_the_plans_that_marks_a_room_and_its_wall_settles_the_room(elements, settles):
    """`looked`: a yes to what a session marked. Only a wall marked by itself is said to be right."""
    seen = [an.Seen(G, "Does this follow the plan?", (li.FLOOR, li.INSIDE_WALL), elements)]
    now = run(seen=seen, said={seen[0].place: "yes"})
    wall = get(now.lines, G, li.INSIDE_WALL, "60 to 120 mm thick")
    assert (wall.basis is Basis.SAID) == settles and ("you said" in wall.how) == settles and "looked" not in {q.id for q in now.open}
    if not settles:
        assert wall.basis is Basis.ASSUMED and next(x for x in now.lines if x.item == li.FLOOR and "R1" in x.elements).basis is Basis.SAID
