"""The hole beside the steps (W1.420; architecture/design/stair-holes.md): the pieces code cuts a landing into, and what two looks give.
One landing, 5.0 x 4.0 m, its corner at 0, 0. Every size is invented."""
from __future__ import annotations

import math
import random

import pytest

pytest.importorskip("numpy")

from bim.reader.job.stair_holes import (  # noqa: E402
    FLOOR,
    LIFT_WORD,
    OPEN,
    OVERHEAD,
    STAIR,
    UNSURE,
    Door,
    Space,
    pieces,
    settle,
)


def ring(x, y, a, b):
    return (x, y), (x + a, y), (x + a, y + b), (x, y + b)


def run(*pts):
    return list(zip(pts, pts[1:], strict=False))


ROOM = ring(0, 0, 5, 4)
WALLS = tuple(run(*ROOM, ROOM[0]))
LANDING = Space("R1", (ROOM,), WALLS, (("Landing", (4.0, 3.0)),))
FLIGHT = ring(0, 0, 0.9, 3.0)                                      # a straight flight along the west wall
DOORS = (Door((3.5, 4.05), 0.8),)
SCALE = 50


def cut(lines, stairs=(FLIGHT,), words=(), space=LANDING, doors=DOORS):
    return pieces([space], stairs, doors, lines, words, SCALE)


def offered(faces):
    return [f for f in faces if f.id]


def got(lines, *looks, stairs=(FLIGHT,), words=(), space=LANDING, doors=DOORS):
    """The looks give one word for all the pieces, or a word by place."""
    faces = cut(lines, stairs, words, space, doors)
    said = [{f.id: look if isinstance(look, str) else look(f) for f in offered(faces)} for look in looks or (OPEN, OPEN)]
    return settle(faces, said, [space], words, stairs)


RAIL = run((0.9, 3.0), (2.4, 3.0), (2.4, 0))                       # one line: the hole is 1.5 x 3.0 m, beside the flight
DOUBLE = RAIL + run((0.9, 3.05), (2.45, 3.05), (2.45, 0))          # two lines, 50 mm apart


def _spied(monkeypatch):
    from bim.reader.job import stair_holes
    asked, real = [], stair_holes.empty_regions
    monkeypatch.setattr(stair_holes, "empty_regions", lambda *a: asked.append(1) or real(*a))
    return asked


def test_a_room_with_no_stair_no_crossed_box_and_no_void_is_not_cut(monkeypatch):
    asked = _spied(monkeypatch)
    assert cut(DOUBLE, stairs=()) == [] and cut(DOUBLE, stairs=(ring(20, 20, 1, 3),)) == [] and not asked
    box = ring(1, 1, 1.5, 1.2)
    assert offered(cut(run(*box, box[0]), stairs=(), words=(("VOID", (1.8, 1.5)),))) and asked


def test_a_room_with_too_much_drawn_in_it_says_so_and_is_not_cut(monkeypatch):
    """The stair's own question, and the void's, stand on the list as they did: nothing is lost without a word."""
    from bim.reader.job import stair_holes
    asked = _spied(monkeypatch)
    assert offered(cut(DOUBLE))
    monkeypatch.setattr(stair_holes, "MOST_LINES", 3)
    asked.clear()
    (f,) = cut(DOUBLE)
    assert not asked and not f.id and f.why == (stair_holes.TOO_MUCH,) and f.area == pytest.approx(20)
    assert settle([f], [{}, {}], [LANDING], (), (FLIGHT,)) == []


@pytest.mark.parametrize(("lines", "m2"), [(RAIL, 4.5), (DOUBLE, 1.55 * 3.05)])
def test_beside_a_straight_flight_to_the_room_side_of_the_rail(lines, m2):
    faces = cut(lines)
    assert len(offered(faces)) == 1 and offered(faces)[0].why == ("beside a stair",)
    (h,) = got(lines)
    assert h.off and h.area == pytest.approx(m2, abs=0.01) and not h.against


def test_between_the_flights_of_a_u():
    up, down, land = ring(0, 0, 0.9, 3.0), ring(1.5, 0, 0.9, 3.0), run((0.9, 3.0), (1.5, 3.0))
    (h,) = got(land, stairs=(up, down))
    assert h.off and h.area == pytest.approx(0.6 * 3.0, abs=0.01)


def test_round_a_landing():
    """The void goes round two sides of the landing, inside a rail with a corner."""
    lines = run((0.9, 1.0), (3.0, 1.0), (3.0, 4.0))
    space = Space("R1", (ROOM,), WALLS, (("Landing", (4.0, 3.0)),))
    (h,) = got(lines, stairs=(ring(0, 0, 0.9, 3.0),), space=space, doors=(Door((5.05, 3.0), 0.8),))
    assert h.off and h.area == pytest.approx(3.0 * 3.0 - 0.9 * 2.0, abs=0.01)


def arc(n=24):
    """A quarter round, 2.0 m, about the flight's top corner by the wall."""
    return run(*((0.9 + 2.0 * math.sin(math.pi / 2 * k / n), 2.0 * math.cos(math.pi / 2 * k / n)) for k in range(n + 1)))


def test_a_curved_rail():
    (h,) = got(arc())
    assert h.off and h.area == pytest.approx(math.pi, rel=0.01)


def test_a_rail_that_ends_open_closes_nothing():
    lines = run((0.9, 3.0), (2.4, 3.0), (2.4, 0.5))                # half a metre short of the wall
    assert not offered(cut(lines)) and got(lines) == []


def test_a_rail_that_stops_a_post_short_is_closed():
    (h,) = got(run((1.0, 3.0), (2.4, 3.0), (2.4, 0.1)))
    assert h.area == pytest.approx(4.5, abs=0.02)


@pytest.mark.parametrize(("lines", "why"), [(RAIL, ("beside a stair", "the word void")), (run((3.0, 0), (3.0, 1.5), (5.0, 1.5)), ("the word void",))])
def test_the_word_offers_a_piece_and_does_not_decide(lines, why):
    word = (("VOID", (1.5, 1.5) if "beside a stair" in why else (4.0, 0.7)),)
    (f,) = offered(cut(lines, words=word))
    assert f.why == why and got(lines, FLOOR, FLOOR, words=word) == [] and got(lines, words=word)[0].off


def test_a_void_with_no_stair_and_no_word_is_not_offered():
    assert not offered(cut(run((3.0, 0), (3.0, 1.5), (5.0, 1.5)), stairs=()))


def crossed(x, y, a, b, dash=None):
    p = ring(x, y, a, b)
    lines = [*run(*p, p[0]), (p[0], p[2]), (p[1], p[3])]
    if not dash:
        return lines
    out = []
    for s, e in lines:
        n, k = math.dist(s, e), 0.0
        while k < n:
            out.append(tuple((s[0] + (e[0] - s[0]) * t / n, s[1] + (e[1] - s[1]) * t / n) for t in (k, min(k + dash, n))))
            k += dash + dash / 2
    return out


@pytest.mark.parametrize(("dash", "how"), [(None, "whole"), (0.1, "dashed"), (0.36, "dashed")])
def test_a_crossed_box_is_one_piece_whatever_its_dashes(dash, how):
    (f,) = offered(cut(crossed(2.5, 0.6, 2.0, 1.5, dash), stairs=()))
    assert f.why == (f"a crossed box, {how}",) and f.area == pytest.approx(3.0, abs=0.03)


def test_a_loft_hatch_is_overhead_and_changes_nothing():
    assert got(crossed(2.5, 0.6, 0.7, 0.7, 0.1), OVERHEAD, OVERHEAD, stairs=()) == [] and got(crossed(2.5, 0.6, 0.7, 0.7, 0.1), OVERHEAD, FLOOR, stairs=()) == []


@pytest.mark.parametrize("cut_at", [0.8, 1.7])
def test_a_roof_light_drawn_over_the_hole_does_not_split_it(cut_at):
    """Its dashed outline runs over the hole and out over the landing: only the hole comes off, as one."""
    light = run((cut_at + 0.4, 1.0), (3.2, 1.0), (3.2, 1.9), (cut_at + 0.4, 1.9), (cut_at + 0.4, 1.0))
    faces = cut(RAIL + light)
    inside = lambda f: OPEN if max(p[0] for p in f.loops[0]) <= 2.41 else FLOOR  # noqa: E731
    assert len(offered(faces)) == 3                                # the hole, the part of the light in it, and the part over the landing
    (h,) = got(RAIL + light, inside, inside)
    assert h.off and len(h.ids) == 2 and h.area == pytest.approx(4.5, abs=0.01)


def test_a_stairs_outline_too_long_covers_part_of_the_hole():
    """The flight is cut at 2.0 m, its outline runs on to 3.0: the rest of the hole is taken, nothing twice, and no strip falls between."""
    from bim.bimmodel import geometry as g
    long, short = ring(0, 0, 0.9, 3.0), ring(0, 0, 0.9, 2.0)
    lines = run((0, 3.0), (2.4, 3.0), (2.4, 0))
    a, b = got(lines, stairs=(long,))[0], got(lines, stairs=(short,))[0]
    assert a.area == pytest.approx(4.5, abs=0.01) and b.area == pytest.approx(4.5 + 0.9, abs=0.01)
    assert g.shared_area([list(a.outline)], [list(long)]) < 0.001 and a.area + 2.7 == pytest.approx(b.area + 1.8, abs=0.01)


@pytest.mark.parametrize(("looks", "off", "says"), [
    ((OPEN, OPEN), True, ""), ((OPEN, FLOOR), False, "do not agree"), ((OPEN, UNSURE), False, "do not agree"), ((UNSURE, UNSURE), False, "does not show"), ((FLOOR, UNSURE), False, "do not agree"),
    ((OPEN, LIFT_WORD), False, "do not agree"), ((LIFT_WORD, LIFT_WORD), False, "lift")])
def test_what_two_looks_give(looks, off, says):
    (h,) = got(RAIL, *looks)
    assert h.off is off and says in h.against and h.area == pytest.approx(4.5, abs=0.01)


@pytest.mark.parametrize("looks", [(FLOOR, FLOOR), (STAIR, STAIR), (OVERHEAD, STAIR)])
def test_two_looks_that_see_no_hole_change_nothing(looks):
    assert got(RAIL, *looks) == []


def test_a_lift_printed_in_it_is_asked_about():
    (h,) = got(RAIL, words=(("Platform lift", (1.6, 1.5)),))
    assert not h.off and h.against == "a lift is printed in it"


def test_most_of_the_room_is_asked_about():
    (h,) = got(run((0.9, 3.0), (4.6, 3.0), (4.6, 0)), space=Space("R1", (ring(0, 0, 5, 3.2),), tuple(run(*ring(0, 0, 5, 3.2), (0, 0)))), doors=())
    assert not h.off and "most of this room" in h.against


def dashed(s, dash=0.3, gap=0.1):
    (a, b), n, k, out = s, math.dist(*s), 0.0, []
    while k < n:
        out.append(tuple((a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n) for t in (k, min(k + dash, n))))
        k += dash + gap
    return out


NO_NAME = Space("R1", (ROOM,), WALLS)
ACROSS = [((-2, 1.2), (7, 1.2)), ((1.7, -2), (1.7, 6)), ((-1, 3.4), (5.2, 3.4))]                  # grid, height and ceiling lines: through the walls


@pytest.mark.parametrize("over", [ACROSS, [d for s in ACROSS for d in dashed(s)], run((1.7, -2), (1.7, 1.2), (7, 1.2)), dashed(((0.9, 1.2), (5, 1.2))), [d for s in run(*ring(1.5, 1, 2, 1), (1.5, 1)) for d in dashed(s, 0.2)]],
                         ids=["whole", "dashed", "with a corner", "dashed, stops at the walls", "a dashed box over the edge"])
def test_lines_through_the_walls_and_dashed_ones_cut_nothing(over):
    """What is over the floor, or a line of the grid: the hole stays one piece, and no piece of plain floor is offered."""
    (f,) = offered(cut(DOUBLE + over))
    assert f.area == pytest.approx(1.5 * 3.0, abs=0.01) and not offered(cut(over))
    (h,) = got(DOUBLE + over)
    assert h.off and h.area == pytest.approx(1.55 * 3.05, abs=0.01)


def test_a_rail_in_line_with_a_wall_of_the_next_room_is_an_edge():
    """The room north of this one has a wall whose face is in line with the rail; a wall's face is no line that runs on."""
    north = ring(0, 4.1, 2.4, 3)
    faces = pieces([LANDING, Space("R2", (north,), tuple(run(*north, north[0])))], [FLIGHT], (), [((2.4, 0), (2.4, 4)), ((2.4, 4.1), (2.4, 7.1)), ((0, 3), (2.4, 3))], (), SCALE)
    assert 4.5 in [round(f.area, 2) for f in offered(faces) if f.room == "R1"]


def test_a_rail_in_line_with_the_end_of_a_wall_in_the_room_is_an_edge():
    """A wall 0.1 m thick comes 1.0 m into the room from the north; the rail and its west face are one line on the plan."""
    room = ((0, 0), (5, 0), (5, 4), (2.5, 4), (2.5, 3), (2.4, 3), (2.4, 4), (0, 4))
    faces = cut([((2.4, 0), (2.4, 3)), ((2.4, 3), (2.4, 4)), ((0.9, 3), (2.4, 3))], space=Space("R1", (room,), tuple(run(*room, room[0])), LANDING.names))
    assert 4.5 in [round(f.area, 2) for f in offered(faces)]


def test_a_void_goes_on_past_one_line():
    """One whole line stops at its edges: the word stands in one half, and the other is offered beside it."""
    box = ring(1, 1, 2, 1.5)
    assert [round(f.area, 2) for f in offered(cut(run(*box, box[0]) + [((1.5, 1), (1.5, 2.5))], stairs=(), words=(("VOID", (2.2, 1.7)),)))] == [0.75, 2.25]


@pytest.mark.parametrize("seed", range(120))
def test_whatever_its_posts_the_outline_is_one_the_bim_model_takes(seed):
    """A rail of two lines with a post at its corner and one at the stair, none quite in place, and lines over the hole."""
    from bim.bimmodel import Basis, HoleIn, Source
    from bim.bimmodel.hole_rules import bad_hole_geometry
    pick = random.Random(seed)
    x, y, t, p = round(pick.uniform(1.8, 3), 3), round(pick.uniform(2, 3), 3), pick.choice([0.03, 0.05, 0.08]), pick.choice([0.08, 0.1, 0.12])
    dx, dy = (round(pick.uniform(-p, 0), 3) for _ in "xy")
    posts = [ring(x + dx, y + dy, p, p), ring(0.9 + pick.uniform(-0.05, 0.05), y - pick.uniform(0, p), p, p)]
    lines = [s for q in posts for s in run(*q, q[0])]
    for by in (0, t):
        lines += [((0.9 + pick.choice([0, 0.06]), y + by), (x + dx, y + by)), ((x + by, y + dy), (x + by, pick.choice([0, 0.06])))]
    lines += [((x * k, 0), (x * k + pick.uniform(-0.02, 0.02), y + pick.uniform(-0.1, 0.1))) for k in (0.3, 0.8)[:pick.randint(0, 2)]]

    def look(f):
        xs, ys = zip(*f.loops[0], strict=True)
        return OPEN if max(xs) < x + 0.3 and max(ys) < y + 0.3 and min(ys) < y - 0.2 else FLOOR
    (h,) = got(lines, look, look)
    assert not bad_hole_geometry(HoleIn("First floor", h.outline, Source("A1", 1, "drawn"), Basis.ASSUMED))
    assert 0.97 * (x - 0.9) * y <= h.area <= 1.01 * (x + t - 0.9) * (y + t)           # to the room side of the rail, at the most


def test_past_a_double_rail_nothing_is_offered():
    """A printed size's line cuts the landing: its part beside the rail has no name in it. Past one line only, it is offered."""
    size, wide = [((2.5, 1.2), (5, 1.2))], RAIL + run((0.9, 3.1), (2.5, 3.1), (2.5, 0))
    assert [round(f.area, 2) for f in offered(cut(wide + size))] == [4.5] and len(offered(cut(RAIL + size))) == 2


def test_beside_a_crossed_box_nothing_is_offered():
    """The word, or a stair, offers what touches it; a crossed box is all there is of it."""
    lines = crossed(2.5, 0.6, 2.0, 1.5) + run((2.5, 2.1), (2.5, 3.0), (4.5, 3.0), (4.5, 2.1))
    assert [round(f.area, 2) for f in offered(cut(lines, stairs=(), space=NO_NAME, doors=()))] == [3.0]


@pytest.mark.parametrize(("doors", "names"), [((Door((1.6, -0.05), 0.8),), LANDING.names), (DOORS, (("Landing", (1.6, 1.5)),))])
def test_where_a_door_leads_or_the_rooms_name_stands_is_floor(doors, names):
    assert not offered(cut(RAIL, space=Space("R1", (ROOM,), WALLS, names), doors=doors))


def test_a_doors_swing_and_leaf_are_no_edge():
    """A door beside the flight, its swing drawn: the quarter it opens over is no piece."""
    swing = run((1.2, 0), (1.2, 0.8)) + run(*((1.2 + 0.8 * math.sin(math.pi / 2 * k / 12), 0.8 * math.cos(math.pi / 2 * k / 12)) for k in range(13)))
    assert not offered(cut(swing, doors=(Door((1.6, -0.05), 0.8),)))


def test_a_door_that_opens_across_a_narrow_landing_cuts_no_piece_off_it():
    """The landing is 0.8 m wide beside the flight; the leaf, open, reaches the steps. Behind it is floor."""
    room = ring(0, 0, 1.7, 4)
    leaf = run((1.7, 1.0), (0.9, 1.0)) + run(*((1.7 - 0.8 * math.cos(math.pi / 2 * k / 12), 1.0 + 0.8 * math.sin(math.pi / 2 * k / 12)) for k in range(13)))
    space = Space("R1", (room,), tuple(run(*room, room[0])), (("Landing", (1.0, 3.5)),))
    assert not offered(cut(leaf, space=space, doors=(Door((1.75, 1.4), 0.8),))) and offered(cut(leaf, space=space, doors=()))


def test_a_line_drawn_twice_is_one():
    assert len(cut(RAIL + run((0.915, 0), (0.915, 3.0)) + run((2.385, 0), (2.385, 2.985)))) == len(cut(RAIL)) == 2


def test_a_room_beside_the_stairs_wall_is_not_offered():
    room = ring(1.0, 0, 2, 3)
    space = Space("R2", (room,), tuple(run(*room, room[0])))
    assert not cut([], space=space, doors=())


def test_two_rooms_number_their_pieces_through():
    other = ring(6, 0, 5, 4)
    two = [LANDING, Space("R2", (other,), tuple(run(*other, other[0])), (("Hall", (10, 3)),))]
    far = [((a[0] + 6, a[1]), (b[0] + 6, b[1])) for a, b in RAIL]
    faces = pieces(two, (FLIGHT, tuple((x + 6, y) for x, y in FLIGHT)), DOORS, RAIL + far, (), SCALE)
    assert [(f.id, f.room) for f in offered(faces)] == [("H1", "R1"), ("H2", "R2")]


@pytest.mark.parametrize("deg", [7, 45, 211])
def test_turned_on_the_sheet_it_is_the_same(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    t = lambda p: (p[0] * c - p[1] * s, p[0] * s + p[1] * c)  # noqa: E731
    room = tuple(map(t, ROOM))
    space = Space("R1", (room,), tuple(run(*room, room[0])), (("Landing", t((4.0, 3.0))),))
    (h,) = got([tuple(map(t, x)) for x in DOUBLE], stairs=(tuple(map(t, FLIGHT)),), space=space, doors=())
    assert h.off and h.area == pytest.approx(1.55 * 3.05, abs=0.01)
