"""Signs of a second space inside a held room (W1.265). Every case is a small plan drawn here in metres with made-up sizes; no firm's sheet.
Design: architecture/design/bim-reader-job.md, "Signs of a second space"."""
from __future__ import annotations

import math
from itertools import pairwise

import pytest

from bim.bimmodel import geometry as g
from bim.reader.job.doors import FACE_M, Host, swings
from bim.reader.job.second_space import CROSS, DOOR, SAME, STAIR, WORD, ask, signs, voids

ROOM = [[(0, 0), (5, 0), (5, 4), (0, 4)]]


def arc(c, r, a0, a1, n=12):
    ps = [(c[0] + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), c[1] + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
    return list(pairwise(ps))


def front(y, thick, hole=(2, 2.8), ends=(0, 5)):
    """A thin wall drawn level across the room, with a hole for its door; `thick` 0: one line."""
    return [((a, f), (b, f)) for f in sorted({y, y + thick}) for a, b in ((ends[0], hole[0]), (hole[1], ends[1])) if b > a]


def door(y, r=0.8, x=2):
    """A leaf hung at x, shut along the level y, standing open upwards."""
    return [*arc((x, y), r, 0, 90), ((x, y), (x, y + r))]


def said(drawn, walls=(), spaces=None, stairs=()):
    got = signs(spaces or {"RG1": ROOM}, frozenset(stairs), walls, drawn, swings(drawn), lambda p: any(g.distance_to_segment(p, s) <= FACE_M for s in drawn))
    return [(s.space, s.what, tuple(round(v, 1) for v in s.at)) for s in got]


def turned(lines, by):
    c, s = math.cos(math.radians(by)), math.sin(math.radians(by))
    return [tuple((c * x - s * y, s * x + c * y) for x, y in line) for line in lines]


# ---- a door where no wall is held -----------------------------------------------------------------------------

def test_a_door_in_a_thin_wall_nobody_holds_is_a_sign():
    assert said(front(1.5, 0.04) + door(1.54)) == [("RG1", DOOR, (2.4, 1.5))]


@pytest.mark.parametrize("by", [30, 90, 200])
def test_the_same_drawn_turned(by):
    drawn = turned(front(1.5, 0.04) + door(1.54), by)
    assert [x[:2] for x in said(drawn, spaces={"RG1": turned(ROOM, by)})] == [("RG1", DOOR)]


def test_a_pair_of_doors_in_the_thin_wall_is_one_sign():
    drawn = front(1.5, 0.04, (2, 3.4)) + door(1.54, 0.7) + [*arc((3.4, 1.54), 0.7, 180, 90), ((3.4, 1.54), (3.4, 2.24))]
    assert said(drawn) == [("RG1", DOOR, (2.7, 1.5))]


@pytest.mark.parametrize("drawn, why", [
    (front(1.5, 0.04), "a hole and no door: a nib each side"),
    (front(3.4, 0.04) + door(3.39, 0.5), "a wardrobe, 0.6 m deep"),
    (front(0.52, 0.04) + door(0.56), "a wardrobe on the other side"),
    ([((y, x), (v, u)) for (x, y), (u, v) in front(4.4, 0.04, ends=(0, 4)) + door(4.39, 0.5)], "a wardrobe drawn upright"),
    (front(1.5, 0.1, (2, 2)) + door(1.6), "a thin wall drawn right through, 0.1 m"),
    (front(1.5, 0.01) + door(1.51), "a shower's glass screen with a glass door, 10 mm"),
    (front(1.5, 0.0), "a shower's screen drawn as one line"),
    (front(1.5, 0.04, (2, 2)) + door(1.54), "a line drawn right through: a bath's edge under a curve"),
    (door(0.0), "the room's own door, drawn in the room"),
    ([*arc((0, 1.5), 0.8, -90, 0), ((0, 1.5), (0.8, 1.5))], "a door in the side, its leaf open into the room"),
    (front(1.5, 0.04, ends=(0, 4)) + door(1.54), "a screen that stops 1 m short of the wall"),
    (front(1.5, 0.04) + door(1.8), "a door that shuts 0.26 m off"),
])
def test_what_stays_sure(drawn, why):
    assert said(drawn) == [], why


def test_a_door_open_against_a_wall_is_the_door_of_the_wall_it_shuts_in():
    walls = [Host("W1", ((0, -0.1), (5, -0.1)), ((0, 0), (5, 0))), Host("W2", ((0, 0), (0, 4)), ((-0.1, 0), (-0.1, 4)))]
    drawn = front(-0.1, 0.1, (0.05, 0.85)) + [((0, 0), (0, 4)), ((-0.1, 0), (-0.1, 4))] + door(0.0, x=0.05)
    assert said(drawn, walls, {"RG1": ROOM, "RG2": [[(0, -3), (5, -3), (5, -0.1), (0, -0.1)]]}) == []


# ---- a door with the same space on both sides ------------------------------------------------------------------

def stub(end):
    """A wall held from the left side to `end`, with a door in it; the room goes round its end, or stops at it."""
    w = Host("W1", ((0, 1.9), (end, 1.9)), ((0, 2), (end, 2)))
    return w, front(1.9, 0.1, (1, 1.8), (0, end)) + [((end, 1.9), (end, 2))] + door(2.0, x=1)


def test_a_door_in_a_held_wall_with_one_space_on_both_sides_is_a_sign():
    w, drawn = stub(3)
    round_it = [[(0, 0), (5, 0), (5, 4), (0, 4), (0, 2), (3, 2), (3, 1.9), (0, 1.9)]]
    assert [x[:2] for x in said(drawn, [w], {"RG1": round_it})] == [("RG1", SAME)]


def test_a_door_that_has_its_held_wall_is_not_taken_for_one_in_a_thin_wall_beside_it():
    w = Host("W1", ((0, 1.3), (5, 1.3)), ((0, 1.4), (5, 1.4)))
    drawn = front(1.3, 0.1) + front(1.46, 0.04) + door(1.5)
    assert [x[:2] for x in said(drawn, [w])] == [("RG1", SAME)]
    assert [x[:2] for x in said(drawn)] == [("RG1", DOOR)]


def test_a_door_between_two_spaces_is_none():
    w, drawn = stub(5)
    assert said(drawn, [w], {"RG1": [[(0, 0), (5, 0), (5, 1.9), (0, 1.9)]], "RG2": [[(0, 2), (5, 2), (5, 4), (0, 4)]]}) == []


def test_a_door_to_no_space_at_all_is_none():
    w, drawn = stub(5)
    assert said(drawn, [w], {"RG1": [[(0, 9), (5, 9), (5, 11), (0, 11)]]}) == []


def test_the_spaces_beside_a_thick_wall_are_looked_for_past_its_faces():
    w = Host("W1", ((0, 1.5), (3, 1.5)), ((0, 2), (3, 2)))
    round_it = [[(0, 0), (5, 0), (5, 4), (0, 4), (0, 2), (3, 2), (3, 1.5), (0, 1.5)]]
    drawn = front(1.5, 0.5, (1, 1.8), (0, 3)) + door(2.0, x=1)
    assert [x[:2] for x in said(drawn, [w], {"RG1": round_it})] == [("RG1", SAME)]


def test_an_opening_with_no_door_in_a_held_wall_is_none():
    w, _ = stub(3)
    round_it = [[(0, 0), (5, 0), (5, 4), (0, 4), (0, 2), (3, 2), (3, 1.9), (0, 1.9)]]
    assert said(front(1.9, 0.1, (1, 1.8), (0, 3)), [w], {"RG1": round_it}) == []


def test_a_wall_drawn_through_beside_a_curve_is_none():                                     # a chair by a held wall with a way round it
    w, _ = stub(3)
    round_it = [[(0, 0), (5, 0), (5, 4), (0, 4), (0, 2), (3, 2), (3, 1.9), (0, 1.9)]]
    assert said(front(1.9, 0.1, (1, 1), (0, 3)) + door(2.0, x=1), [w], {"RG1": round_it}) == []


# ---- stairs ---------------------------------------------------------------------------------------------------

NARROW = {"RG1": [[(0, 0), (5, 0), (5, 1), (0, 1)]]}


def treads(at, y=(0, 1)):
    return [((x, y[0]), (x, y[1])) for x in at]


def test_a_flight_in_a_room_not_named_as_a_stair_is_a_sign():
    flight = treads([2 + 0.24 * i for i in range(4)])
    assert said(flight, spaces=NARROW) == [("RG1", STAIR, (2.5, 0.5))]
    assert [x[:2] for x in said([*flight, ((1.8, 0), (3, 1))], spaces=NARROW)] == [("RG1", STAIR)]          # a line across it, askew
    assert said(flight, spaces=NARROW, stairs=["RG1"]) == []


def test_a_flight_past_other_lines_is_seen():
    assert [x[:2] for x in said(treads([0.4, 1.4, *(2 + 0.24 * i for i in range(5))]), spaces=NARROW)] == [("RG1", STAIR)]


@pytest.mark.parametrize("drawn, why", [
    (treads([2, 2.24, 2.48]), "two goings: a step or a shelf"),
    (treads([2 + 0.18 * i for i in range(9)]), "boards 0.18 m wide"),
    (treads([0.5 + 0.6 * i for i in range(7)]), "slabs of 0.6 m"),
    (treads([2, 2.24, 2.53, 2.77]), "not alike"),
    (treads([2 + 0.24 * i for i in range(6)], (0, 0.8)), "0.2 m short of the wall: shelves"),
])
def test_what_is_no_flight(drawn, why):
    assert said(drawn, spaces=NARROW) == [], why


def test_a_floor_of_tiles_is_no_flight():
    one_way = treads([0.3 * i for i in range(1, 17)], (0, 4))
    assert [x[:2] for x in said(one_way)] == [("RG1", STAIR)]                              # the limit: boards as wide as a tread
    assert said(one_way + [((0, 0.3 * i), (5, 0.3 * i)) for i in range(1, 14)]) == []


# ---- the question -----------------------------------------------------------------------------------------------

def asked(names, drawn, spaces=None):
    book = []

    def question(cause, *ids):
        book.append((cause, ids))
        return f"Q{len(book)}"
    got, first = ask(spaces or {"RG1": ROOM}, names, [], drawn, swings(drawn), lambda p: any(g.distance_to_segment(p, s) <= FACE_M for s in drawn), question)
    return [s.space for s in got], first, book


def test_a_sign_becomes_the_question_of_its_own_room():
    away = [[(x + 9, y) for x, y in ROOM[0]]]
    got, first, book = asked({"RG1": ["Bedroom"], "RG2": ["Hall"]}, front(1.5, 0.04) + door(1.54), {"RG2": away, "RG1": ROOM})
    assert (got, first) == (["RG1"], {"RG1": "Q1"})
    assert book == [(f"RG1 (Bedroom): {DOOR}. Is there a second space in it?", ("RG1",))]


def test_each_sign_is_asked_and_the_room_keeps_the_first():
    got, first, book = asked({"RG1": ["Bedroom"]}, front(1.0, 0.04) + door(1.04) + front(2.4, 0.04) + door(2.44))
    assert (got, first, len(book)) == (["RG1", "RG1"], {"RG1": "Q1"}, 2)


@pytest.mark.parametrize("names", [[], ["Bedroom", "Hall"]])
def test_a_space_with_no_name_or_two_is_a_question_already(names):
    assert asked({"RG1": names}, front(1.5, 0.04) + door(1.54)) == ([], {}, [])


@pytest.mark.parametrize("name, want", [("Hall", ["RG1"]), ("STAIRCASE", [])])
def test_a_flight_is_a_sign_only_where_the_sheet_names_no_stair(name, want):
    assert asked({"RG1": [name]}, treads([2 + 0.24 * i for i in range(4)]), NARROW)[0] == want


# ---- a void inside a room (W1.336) ----------------------------------------------------------------------------

def crossed(x0, y0, x1, y1):
    return [((x0, y0), (x1, y1)), ((x0, y1), (x1, y0))]


def void(texts=(), drawn=(), spaces=None):
    return [(v.space, v.what, tuple(round(c, 2) for c in v.at)) for v in voids(spaces or {"RG1": ROOM}, texts, drawn)]


@pytest.mark.parametrize("word", ["VOID", "Void", "Void over hall", "STAIRWELL VOID"])
def test_the_word_void_inside_a_room_is_a_sign(word):
    assert void([(word, (2, 2)), ("Landing", (1, 1))]) == [("RG1", WORD, (2, 2))]


def test_the_word_void_outside_the_room_or_inside_another_word_is_none():
    assert void([("VOID", (6, 2)), ("avoid the drain", (2, 2))]) == []


@pytest.mark.parametrize("by", [0, 30, 90])
def test_a_crossed_box_with_no_word_is_a_sign(by):
    (v,) = voids({"RG1": turned(ROOM, by)}, (), turned(crossed(1, 1, 3, 2), by))
    assert (v.space, v.what) == ("RG1", CROSS)


def test_a_void_with_its_word_and_its_cross_is_one_sign():
    assert void([("VOID", (2, 1.2))], crossed(1, 1, 3, 2)) == [("RG1", WORD, (2, 1.2))]


@pytest.mark.parametrize("drawn, why", [
    (crossed(1, 1, 1.6, 1.6), "a machine or a unit: 0.36 m2"),
    (crossed(1, 1, 3, 2)[:1], "one line only"),
    ([((1, 1), (3, 2)), ((1, 2), (2.6, 1.2))], "two lines that do not cross at their middles"),
    (crossed(-1, 1, 3, 2), "it runs out of the room"),
    (crossed(-3, -3, 8, 7), "two long lines of the sheet"),
])
def test_what_is_no_crossed_box_is_no_void(drawn, why):
    assert void((), drawn) == [], why
