"""A room's sloping ceiling in the BIM model (W1.412; architecture/design/bim-model-ceiling.md). Every room is drawn by code, its sizes invented; every
number is worked out by hand. The first room is 4.0 m along its low wall and 5.0 m deep: low wall 1.2 m, 45 degrees, flat at 2.4 m from 1.2 m in."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from bim.bimmodel import Basis, BimModel, Edge, HeightAt, HoleIn, OpeningIn, RoofIn, RoofPartIn, RoofSide, RoomIn, Source, StoreyIn, Under, Value, WallIn
from bim.bimmodel import ceiling_quantities as cq
from bim.bimmodel import quantities as qty
from bim.bimmodel import roof_quantities as rq
from tests.test_bim_model import refuse

SRC = Source("A-104", 1, "drawn by code")
C45 = math.cos(math.radians(45))
MM2 = 1e-6


def near(n):
    return pytest.approx(n, abs=MM2)


def dim(n):
    return Value(n, Basis.DIMENSIONED)


def wall(x0, y0, x1, y1):
    a, b = (((x0, y0), (x1, y0)), ((x0, y1), (x1, y1))) if x1 - x0 >= y1 - y0 else (((x0, y0), (x0, y1)), ((x1, y0), (x1, y1)))
    return WallIn("02", a, b, True, SRC, Basis.SCALED)


def house(*openings, kinds=("wall", "wall", "wall", "wall"), ceiling="sloping or stepped", doubt=False):
    """W1 south (the low wall), W2 east, W3 north, W4 west; clear inside 4.0 x 5.0 m. Offsets along W2 and W4 are the depth into the room."""
    m = BimModel()
    for name, level in (("02", 5.4), ("03", 8.4)):
        assert m.add_storey(StoreyIn(name, dim(level), dim(3.0), SRC)).accepted
    for w in (wall(-0.3, -0.3, 4.3, 0), wall(4, 0, 4.3, 5) if kinds[1] == "wall" else wall(8, 0, 8.3, 5), wall(-0.3, 5, 4.3, 5.3), wall(-0.3, 0, 0, 5)):
        assert m.add_wall(replace(w, basis=Basis.ASSUMED, question=m.ask("where it stands", "02", ("W1",)).id) if doubt and not m.walls else w).accepted
    for o in openings:
        got = m.add_opening(o)
        assert got.accepted, got
    q = m.ask("height", "02", ("R1",)).id
    at, sides = [(0, 0), (4, 0), (4, 5), (0, 5)], [("W1", "b"), ("W2", "a"), ("W3", "a"), ("W4", "b")]
    loop = tuple(Edge(at[i], at[(i + 1) % 4], k, *(s if k == "wall" else ())) for i, (s, k) in enumerate(zip(sides, kinds, strict=True)))
    got = m.add_room(RoomIn("02", SRC, (loop,), Basis.CALCULATED, Value(None, Basis.MISSING, q), names=("Loft",), label_at=((2, 3),), ceiling=ceiling))
    assert got.accepted, got
    return m


def hole(w, offset, sill, width, height, kind="door"):
    return OpeningIn(w, kind, dim(offset), dim(sill), dim(width), dim(height), SRC)


def along(y, h, x=(0, 4)):
    return HeightAt(((x[0], y), (x[1], y)), h if isinstance(h, Value) else dim(h))


def part(kind, corners, kinds=None, pitch=None, heights=(), on=None, **more):
    n = len(corners)
    kinds = kinds or ["other"] * n
    sides = tuple(RoofSide(corners[i], corners[(i + 1) % n], kinds[i]) for i in range(n))
    return RoofPartIn("ceiling of R1", kind, sides, SRC, Basis.SCALED, pitch=None if pitch is None else pitch if isinstance(pitch, Value) else dim(pitch), heights=tuple(heights), on=on, **more)


def slope(pitch, *heights, y=1.2):
    return part("slope", [(0, 0), (4, 0), (4, y), (0, y)], ["eaves", "verge", "top", "verge"], pitch, heights)


FLAT = part("flat", [(0, 1.2), (4, 1.2), (4, 5), (0, 5)], heights=[along(1.2, 2.4)])
LOW = slope(45, along(0, 1.2))
DORMER = part("dormer", [(1, 0), (2.5, 0), (2.5, 0.9), (1, 0.9)])
OWN = part("flat", [(1, 0), (2.5, 0), (2.5, 0.9), (1, 0.9)], heights=[along(0.9, 2.1)], on="S3")
NAME = "ceiling of R1"


def put(m, *parts, close=True, **how):
    assert m.add_ceiling("R1", SRC).accepted
    for p in parts:
        got = m.add_roof_part(p)
        assert got.accepted, got
    if close:
        got = m.close_roof(NAME, **how)
        assert got.accepted, got
    return m


def totals(m):
    return cq.ceiling_totals(m, NAME)


# ---- the areas, by hand ----------------------------------------------------------------------------------------

THREE_WAYS = {"a low wall and a pitch": LOW,
              "two printed height lines": slope(None, along(0.3, 1.5), along(0.9, 2.1)),
              "the low wall and the flat part's edge": slope(None, along(0, 1.2), along(1.2, 2.4))}


@pytest.mark.parametrize("way", THREE_WAYS.values(), ids=THREE_WAYS)
def test_the_first_room_by_hand_three_ways(way):
    m = put(house(), way, FLAT)
    t = totals(m)
    assert t.slope.number == near(4 * 1.2 / C45)
    assert t.flat.number == near(4 * 3.8)
    assert t.gross.number == near(4.8 + 9.6 + 2 * 11.28)
    assert t.net.number == near(36.96) and t.openings.number == 0 and t.cheeks.number == 0 and t.without == ()
    assert t.slope.basis is t.gross.basis is Basis.CALCULATED
    assert qty.ceiling_area(m, "R1").number == near(4 * 1.2 / C45 + 15.2)
    assert m.roof_parts["S1"].pitch.number == pytest.approx(45)


def test_each_side_by_hand():
    m = put(house(), LOW, FLAT)
    by = {}
    for s in cq.room_sides(m, NAME):
        by.setdefault(s.id, []).append((s.under, s.gross.number))
    assert by == {"W1": [("S1", near(4.8))], "W2": [("S1", near(2.16)), ("S2", near(9.12))], "W3": [("S2", near(9.6))], "W4": [("S2", near(9.12)), ("S1", near(2.16))]}


def test_the_area_by_storey_takes_a_ceiling_held_and_leaves_one_that_is_not():
    without = qty.rooms_by_storey(house())[0].ceiling
    assert without.total.number is None and without.left_out[0].why == "ceiling sloping or stepped"
    assert qty.ceiling_area(house(), "R1").number == near(20)                 # as before: "if it is flat"
    assert qty.rooms_by_storey(put(house(), LOW, FLAT))[0].ceiling.total.number == near(4.8 / C45 + 15.2)


def test_a_slope_from_wall_to_wall_with_no_flat_part():
    """1.2 m to 2.7 m over 5 m."""
    m = put(house(), slope(None, along(0, 1.2), along(5, 2.7), y=5))
    t = totals(m)
    assert t.slope.number == near(4 * math.hypot(5, 1.5)) and t.flat.number == 0
    assert t.gross.number == near(4 * 1.2 + 4 * 2.7 + 2 * 5 * 1.95)


def test_two_slopes_meet_in_a_corner():
    """South and west both 45 degrees from 1.2 m; the hip runs in at 45 on plan to (1.2, 1.2). Slopes: trapezoids 4 and 2.8 long, 5 and 3.8 long."""
    south = part("slope", [(0, 0), (4, 0), (4, 1.2), (1.2, 1.2)], ["eaves", "verge", "top", "hip"], 45, [along(0, 1.2)])
    west = part("slope", [(0, 5), (0, 0), (1.2, 1.2), (1.2, 5)], ["eaves", "hip", "top", "verge"], 45, [HeightAt(((0, 0), (0, 5)), dim(1.2))])
    flat = part("flat", [(1.2, 1.2), (4, 1.2), (4, 5), (1.2, 5)], heights=[along(1.2, 2.4, (1.2, 4))])
    t = totals(put(house(), south, west, flat))
    assert t.slope.number == near((3.4 + 4.4) * 1.2 / C45)
    assert t.flat.number == near(2.8 * 3.8)
    assert t.gross.number == near(4 * 1.2 + 5 * 1.2 + (2.16 + 3.8 * 2.4) + (2.16 + 2.8 * 2.4))


def test_an_open_side_has_no_wall():
    m = put(house(kinds=("wall", "open", "wall", "wall")), LOW, FLAT)
    assert totals(m).gross.number == near(36.96 - 11.28)
    assert qty.ceiling_area(m, "R1").number == near(4.8 / C45 + 15.2)


def test_a_hole_in_the_floor_above_comes_off_the_slope_it_is_over():
    """1.0 x 0.5 m over the slope, on a storey drawn on its own origin."""
    m = house()
    above = [replace(w, storey="03") for w in (wall(-0.3, -0.3, 4.3, 0), wall(4, 0, 4.3, 5), wall(-0.3, 5, 4.3, 5.3), wall(-0.3, 0, 0, 5))]
    ids = [m.add_wall(w).id for w in above]
    at = [(0, 0), (4, 0), (4, 5), (0, 5)]
    loop = tuple(Edge(at[i], at[(i + 1) % 4], "wall", ids[i], "baab"[i]) for i in range(4))
    assert m.add_room(RoomIn("03", SRC, (loop,), Basis.CALCULATED, dim(2.4), names=("Store",), label_at=((2, 3),), ceiling="flat")).accepted
    got = m.add_hole(HoleIn("03", ((1, 0.5), (2, 0.5), (2, 1), (1, 1)), SRC, Basis.SCALED, under=Under("02", (0, 0), Basis.CALCULATED)))
    assert got.accepted, got
    t = totals(put(m, LOW, FLAT))
    assert t.slope.number == near((4.8 - 0.5) / C45) and t.flat.number == near(15.2)


# ---- openings --------------------------------------------------------------------------------------------------

def test_an_opening_under_the_ceiling_comes_off_whole():
    m = put(house(hole("W4", 2, 0, 0.9, 2.1), hole("W2", 0.5, 0.2, 1, 1.2, "window")), LOW, FLAT)
    t = totals(m)
    assert t.openings.number == near(0.9 * 2.1 + 1.2)
    assert t.net.number == near(36.96 - 1.89 - 1.2)
    assert t.net.basis is Basis.CALCULATED


def test_an_opening_over_the_ceiling_is_cut_and_asked_never_in_silence():
    """A door 0.9 x 2.1 from 0.6 m in: the ceiling is 1.8 m there and passes 2.1 at 0.9."""
    m = put(house(hole("W4", 0.6, 0, 0.9, 2.1)), LOW, FLAT, close=False)
    before = m.snapshot()
    got = m.close_roof(NAME)
    assert got.rule == "opening-over-ceiling" and got.numbers["over"] == near(0.3) and m.snapshot() == before
    assert m.close_roof(NAME, cut={"O1": "Q99"}).rule == "basis-unanswered"
    q = m.ask("over the ceiling", "02", ("O1",)).id
    assert m.close_roof(NAME, cut={"O1": q}).accepted
    t = totals(m)
    assert t.openings.number == near(0.3 * (1.8 + 2.1) / 2 + 0.6 * 2.1)
    assert (t.net.basis, t.net.question) == (Basis.ASSUMED, q) and t.gross.basis is Basis.CALCULATED
    assert [s.net.basis for s in cq.room_sides(m, NAME) if s.id != "W4"] == [Basis.CALCULATED] * 4


def test_an_arched_opening_leaves_its_side_in_doubt():
    m = house()
    q = m.ask("arched", "02", ("W3",)).id
    assert m.add_opening(replace(hole("W3", 1, 0, 0.9, 2.1), shape="arched", shape_question=q)).accepted
    t = totals(put(m, LOW, FLAT))
    assert [(v.basis, v.question) for v in (t.openings, t.net)] == [(Basis.ASSUMED, q)] * 2
    assert t.openings.number == near(1.89) and t.gross.basis is Basis.CALCULATED


def test_a_strip_two_openings_share_comes_off_once():
    """Two windows 1.0 x 1.2 m, the second from 10 mm before the first one ends."""
    t = totals(put(house(hole("W3", 1, 0.8, 1, 1.2, "window"), hole("W3", 1.99, 0.8, 1, 1.2, "window")), LOW, FLAT))
    assert t.openings.number == near(1.99 * 1.2)


def test_an_opening_added_after_the_ceiling_is_not_cut_in_silence():
    m = put(house(), LOW, FLAT)
    assert m.add_opening(hole("W4", 0.6, 0, 0.9, 2.1)).accepted
    with pytest.raises(ValueError, match="O1"):
        totals(m)


def test_an_opening_with_no_size_leaves_out_the_net_and_says_so():
    m = house()
    q = m.ask("size", "02", ("W3",)).id
    assert m.add_opening(OpeningIn("W3", "window", dim(1), dim(1), dim(1), Value(None, Basis.MISSING, q), SRC)).accepted
    t = totals(put(m, LOW, FLAT))
    assert t.gross.number == near(36.96) and t.net.number == near(36.96 - 9.6) and t.without == (("W3", q),)


# ---- dormers ---------------------------------------------------------------------------------------------------

def test_a_dormer_at_the_wall_by_hand():
    """1.5 m wide, flat at 2.1 m, so 0.9 m deep. Its cheeks differ in height from the slope on purpose, and that is no fault."""
    t = totals(put(house(), LOW, FLAT, DORMER, OWN))
    assert t.slope.number == near((4.8 - 1.35) / C45)
    assert t.flat.number == near(15.2 + 1.35)
    assert t.gross.number == near(36.96 + 1.5 * 0.9)
    assert t.cheeks.number == near(0.81)


def test_a_dormer_in_the_middle_of_a_slope():
    """1.0 wide, from 0.3 to 0.8 m in, flat at 2.2 m: the slope under it is 1.5 to 2.0. Cheeks: low side 0.7, high side 0.2, two sides 0.5 x 0.45. No wall."""
    at = [(1, 0.3), (2, 0.3), (2, 0.8), (1, 0.8)]
    t = totals(put(house(), LOW, FLAT, part("dormer", at), part("flat", at, heights=[along(0.8, 2.2)], on="S3")))
    assert t.cheeks.number == near(0.7 + 0.2 + 2 * 0.225)
    assert t.gross.number == near(36.96)
    assert t.slope.number == near((4.8 - 0.5) / C45) and t.flat.number == near(15.7)


def test_a_dormer_that_dips_a_little_under_the_slope_takes_nothing_off_its_cheeks():
    """Flat at 2.08 m: the slope is higher over the last 20 mm. That is within what agrees, and no cheek is less than nought."""
    t = totals(put(house(), LOW, FLAT, DORMER, replace(OWN, heights=(along(0.9, 2.08),))))
    assert t.cheeks.number == near(0.88 * 0.88)


def test_a_dormer_with_no_height_leaves_out_only_its_own():
    m = house()
    q = m.ask("dormer height", "02", ("R1",)).id
    t = totals(put(m, LOW, FLAT, DORMER, replace(OWN, heights=(along(0.9, Value(None, Basis.MISSING, q)),))))
    assert t.slope.number == near((4.8 - 1.35) / C45) and t.flat.number == near(15.2)
    assert t.gross.number == near(36.96 - 1.5 * 1.2)
    assert t.gross.basis is Basis.CALCULATED
    assert (t.cheeks.number, t.cheeks.basis, t.cheeks.question) == (None, Basis.MISSING, q)
    assert t.without == (("S4", q), ("W1", q))                                # the wall under it is named too
    whole = qty.ceiling_area(m, "R1")
    assert (whole.number, whole.question) == (None, q)
    assert [(s.id, s.under) for s in cq.room_sides(m, NAME) if s.gross.number is None] == [("W1", "S4")]


# ---- a doubt goes with the number ------------------------------------------------------------------------------

def test_an_assumed_height_makes_what_rests_on_it_assumed():
    m = house()
    q = m.ask("low wall", "02", ("R1",)).id
    m = put(m, slope(45, along(0, Value(1.2, Basis.ASSUMED, q))), FLAT)
    by = {(s.id, s.under): s.gross.basis for s in cq.room_sides(m, NAME)}
    assert by["W1", "S1"] is by["W2", "S1"] is Basis.ASSUMED and by["W2", "S2"] is by["W3", "S2"] is Basis.CALCULATED
    assert totals(m).gross.question == q


def test_a_dormers_cheeks_are_no_surer_than_the_slope_it_stands_in():
    m = house()
    q = m.ask("low wall", "02", ("R1",)).id
    t = totals(put(m, slope(45, along(0, Value(1.2, Basis.ASSUMED, q))), FLAT, DORMER, OWN))
    assert (t.cheeks.number, t.cheeks.basis, t.cheeks.question) == (near(0.81), Basis.ASSUMED, q)


def test_a_dormers_outline_in_doubt_goes_with_all_it_bounds():
    """The dormer's place is a guess, its flat is measured: the cheeks, the wall under it and the two pieces beside it rest on the guess; the rest of the
    room does not."""
    m = house()
    q = m.ask("dormer's place", "02", ("R1",)).id
    m = put(m, LOW, FLAT, replace(DORMER, basis=Basis.ASSUMED, question=q), OWN)
    assert (totals(m).cheeks.basis, totals(m).cheeks.question) == (Basis.ASSUMED, q)
    sides = cq.room_sides(m, NAME)
    assert [(s.under, s.gross.basis, s.gross.question) for s in sides if s.id == "W1"] == [("S1", Basis.ASSUMED, q), ("S4", Basis.ASSUMED, q), ("S1", Basis.ASSUMED, q)]
    assert {s.gross.basis for s in sides if s.id != "W1"} == {Basis.CALCULATED}


def test_a_side_is_no_surer_than_its_wall():
    m = put(house(doubt=True), LOW, FLAT)
    assert {s.id: s.gross.basis for s in cq.room_sides(m, NAME)} == {"W1": Basis.ASSUMED, "W2": Basis.CALCULATED, "W3": Basis.CALCULATED, "W4": Basis.CALCULATED}
    assert totals(m).slope.basis is totals(m).flat.basis is qty.ceiling_area(m, "R1").basis is Basis.ASSUMED      # the wall is the ceiling's edge


def test_a_gap_the_cover_check_lets_by_leaves_no_side_without_a_height():
    """The flat stops 20 mm short of the far wall."""
    short = part("flat", [(0, 1.2), (4, 1.2), (4, 4.98), (0, 4.98)], heights=[along(1.2, 2.4)])
    assert totals(put(house(), LOW, short)).gross.number == near(36.96)


def inset(west=1.0, south=0.0, h=2.1):
    """The dormer's own flat, drawn a little inside the dormer's outline."""
    return part("flat", [(west, south), (2.5, south), (2.5, 0.9), (west, 0.9)], heights=[along(0.9, h)], on="S3")


def test_a_gap_at_the_wall_in_a_dormers_own_ceiling_does_not_give_the_wall_the_slopes_height():
    for short in (0.02, 0.05):
        assert totals(put(house(), LOW, FLAT, DORMER, inset(south=short))).gross.number == near(36.96 + 1.35)
    m = house()
    q = m.ask("dormer height", "02", ("R1",)).id
    m = put(m, LOW, FLAT, DORMER, inset(south=0.02, h=Value(None, Basis.MISSING, q)))
    assert [(s.under, s.gross.question) for s in cq.room_sides(m, NAME) if s.gross.number is None] == [("S4", q)]


def test_a_dormer_drawn_a_little_short_of_the_wall_still_stands_at_it():
    """Its outline and its flat both stop 20 mm short: the wall under it is 2.1 m high, and it has no upright side in front."""
    at = [(1, 0.02), (2.5, 0.02), (2.5, 0.9), (1, 0.9)]
    t = totals(put(house(), LOW, FLAT, part("dormer", at), part("flat", at, heights=[along(0.9, 2.1)], on="S3")))
    assert t.gross.number == near(36.96 + 1.35) and t.cheeks.number == near(0.88 * 0.88)


def test_a_gap_beside_a_dormers_own_ceiling_takes_no_cheek_away():
    assert totals(put(house(), LOW, FLAT, DORMER, inset(west=1.02))).cheeks.number == near(0.81)


def test_a_gap_beside_the_slope_takes_no_cheek_away():
    """The slope is drawn as two, with 20 mm between them, along the dormer's west side."""
    a = part("slope", [(0, 0), (0.98, 0), (0.98, 1.2), (0, 1.2)], ["eaves", "verge", "top", "verge"], 45, [along(0, 1.2, (0, 0.98))])
    b = part("slope", [(1, 0), (4, 0), (4, 1.2), (1, 1.2)], ["eaves", "verge", "top", "verge"], 45, [along(0, 1.2, (1, 4))])
    assert totals(put(house(), a, b, FLAT, DORMER, replace(OWN, on="S4"))).cheeks.number == near(0.81)


def test_a_small_gap_between_two_parts_does_not_hide_that_they_do_not_meet():
    flat = part("flat", [(0, 1.22), (4, 1.22), (4, 5), (0, 5)], heights=[along(1.22, 2.5)])
    refuse(put(house(), LOW, flat, close=False), lambda m: m.close_roof(NAME), "planes-close")


def test_two_heights_give_a_pitch_no_surer_than_they_are():
    m = house()
    q = m.ask("low wall", "02", ("R1",)).id
    sure = put(house(), slope(None, along(0.3, 1.5), along(0.9, 2.1)), FLAT).roof_parts["S1"].pitch
    assert sure.basis is Basis.CALCULATED
    m = put(m, slope(None, along(0, Value(1.0, Basis.ASSUMED, q)), along(1.2, 2.4)), FLAT)
    assert (m.roof_parts["S1"].pitch.basis, m.roof_parts["S1"].pitch.question) == (Basis.ASSUMED, q)
    m = house()                                                                 # two sure ones go before an assumed one farther off
    guess = Value(1.0, Basis.ASSUMED, m.ask("low wall", "02", ("R1",)).id)
    pitch = put(m, slope(None, along(0, guess), along(0.3, 1.5), along(0.9, 2.1)), FLAT).roof_parts["S1"].pitch
    assert (pitch.number, pitch.basis) == (pytest.approx(45), Basis.CALCULATED)


def test_a_sure_height_goes_before_an_assumed_one():
    m = house()
    q = m.ask("low wall", "02", ("R1",)).id
    m = put(m, slope(45, along(0, Value(1.0, Basis.ASSUMED, q)), along(1.2, 2.4)), FLAT)
    assert totals(m).gross.number == near(36.96) and totals(m).gross.basis is Basis.CALCULATED


def test_closed_in_doubt_every_number_is_assumed():
    m = put(house(), LOW, close=False)
    q = m.ask("gap", "02", ("R1",)).id
    assert m.close_roof(NAME, q).accepted
    t = totals(m)
    assert {(v.basis, v.question) for v in (t.slope, t.gross, t.openings, t.net, t.cheeks, qty.ceiling_area(m, "R1"))} == {(Basis.ASSUMED, q)}
    assert (t.flat.number, t.flat.basis, t.flat.question) == (None, Basis.MISSING, q)                    # none was read: that is not nought


def test_closed_in_doubt_no_plane_runs_on_into_what_was_not_read():
    """Only the slope is held, 1.2 m deep. The far wall and the rest of the end walls have no number; nothing is measured off the slope run on."""
    m = put(house(hole("W3", 1, 0, 0.9, 2.1)), LOW, close=False)
    q = m.ask("gap", "02", ("R1",)).id
    assert m.close_roof(NAME, q).accepted
    sides = {(s.id, s.under): (s.gross.number, s.gross.question) for s in cq.room_sides(m, NAME)}
    assert sides == {("W1", "S1"): (near(4.8), q), ("W2", "S1"): (near(2.16), q), ("W2", None): (None, q), ("W3", None): (None, q), ("W4", None): (None, q),
                     ("W4", "S1"): (near(2.16), q)}
    t = totals(m)
    assert t.gross.number == near(4.8 + 2 * 2.16)
    assert t.without == (("R1", q), ("W2", q), ("W3", q), ("W4", q))


def test_closed_in_doubt_a_cheek_against_a_part_not_read_is_missing():
    """The slope behind the dormer is held only up to 0.5 m in."""
    m = put(house(), slope(45, along(0, 1.2), y=0.5), DORMER, replace(OWN, on="S2"), close=False)
    q = m.ask("gap", "02", ("R1",)).id
    assert m.close_roof(NAME, q).accepted
    assert (totals(m).cheeks.number, totals(m).cheeks.question) == (None, q)


def test_closed_in_doubt_a_dormer_half_read_has_the_cheeks_of_that_half():
    m = put(house(), LOW, FLAT, DORMER, part("flat", [(1, 0), (1.5, 0), (1.5, 0.9), (1, 0.9)], heights=[along(0.9, 2.1)], on="S3"), close=False)
    q = m.ask("gap", "02", ("R1",)).id
    assert m.close_roof(NAME, q).accepted
    t = totals(m)
    assert t.cheeks.number == near(0.405) and ("S3", q) in t.without


def test_closed_in_doubt_a_dormer_with_nothing_read_on_it_has_no_cheeks_of_nought():
    m = put(house(), LOW, FLAT, DORMER, close=False)
    q = m.ask("gap", "02", ("R1",)).id
    assert m.close_roof(NAME, q).accepted
    assert (totals(m).cheeks.number, totals(m).cheeks.basis, totals(m).cheeks.question) == (None, Basis.MISSING, q)


def test_closed_in_doubt_an_opening_is_not_judged_against_a_part_not_read():
    """A window up to 2.6 m in the low wall; only the flat, at 2.4 m and 1.2 m off, is held."""
    m = put(house(hole("W1", 2, 1.6, 0.6, 1, "window")), FLAT, close=False)
    q = m.ask("gap", "02", ("R1",)).id
    assert m.close_roof(NAME, q).accepted
    assert [(s.net.number, s.net.question) for s in cq.room_sides(m, NAME) if s.id == "W1"] == [(None, q)]


def test_closed_in_doubt_with_no_slope_the_slope_is_missing():
    m = put(house(), FLAT, close=False)
    q = m.ask("gap", "02", ("R1",)).id
    assert m.close_roof(NAME, q).accepted
    assert (totals(m).slope.number, totals(m).slope.question, totals(m).flat.basis) == (None, q, Basis.ASSUMED)


def test_a_ceiling_never_closed_leaves_its_room_out_and_stops_nothing_else():
    m = put(house(), LOW, close=False)
    got = qty.rooms_by_storey(m)[0]
    assert (qty.ceiling_area(m, "R1").number, qty.ceiling_area(m, "R1").basis) == (None, Basis.MISSING)
    assert [(o.id, o.why) for o in got.ceiling.left_out] == [("R1", "its sloping ceiling is not closed")] and got.floor.total.number == near(20)


# ---- each rule refuses its own fault ---------------------------------------------------------------------------

def test_a_ceiling_needs_a_room_that_slopes_and_has_none_yet():
    refuse(house(), lambda m: m.add_ceiling("R9", SRC), "ceiling-room")
    refuse(house(ceiling="flat"), lambda m: m.add_ceiling("R1", SRC), "ceiling-room")
    refuse(put(house(), close=False), lambda m: m.add_ceiling("R1", SRC), "ceiling-room")


HUNG = HeightAt(((0, 0), (4, 1)), dim(1.2))
BAD_PARTS = {"no height": (slope(45), "plane-heights"), "no pitch, one height": (slope(None, along(0, 1.2)), "plane-heights"),
             "two heights too close": (slope(None, along(0, 1.2), along(0.2, 1.4)), "plane-heights"), "a line that is not level": (slope(45, HUNG), "plane-heights"),
             "a flat with none": (replace(FLAT, heights=()), "plane-heights"), "a height on a dormer": (replace(DORMER, heights=(along(0, 2),)), "plane-heights"),
             "a chimney": (replace(DORMER, kind="chimney"), "plane-heights"), "a pitch and a line that differ by 60 mm": (slope(45, along(0, 1.2), along(1.2, 2.46)), "heights-agree"),
             "too high": (replace(FLAT, heights=(along(1.2, 6.1),)), "ceiling-height"), "under the floor": (slope(45, along(1.2, 1.1)), "ceiling-height"),
             "it falls the wrong way": (slope(None, along(0, 2.4), along(1.2, 1.2)), "slope-pitch"), "no level side": (replace(LOW, sides=tuple(replace(s, kind="other") for s in LOW.sides)), "slope-level")}


@pytest.mark.parametrize(("bad", "rule"), BAD_PARTS.values(), ids=BAD_PARTS)
def test_a_part_that_is_wrong_is_refused(bad, rule):
    refuse(put(house(), close=False), lambda m: m.add_roof_part(bad), rule)


def test_heights_40_mm_apart_agree():
    assert put(house(), slope(45, along(0, 1.2), along(1.2, 2.44)), FLAT)


BAD_WHOLES = {"a slope 60 mm off the flat": ((slope(45, along(0, 1.14)), FLAT), "planes-close"), "no flat": ((LOW,), "ceiling-cover"),
              "a step": ((LOW, part("flat", [(0, 1.2), (4, 1.2), (4, 3), (0, 3)], heights=[along(1.2, 2.4)]),
                          part("flat", [(0, 3), (4, 3), (4, 5), (0, 5)], heights=[along(3, 2.6)])), "planes-close"),
              "a dormer with no ceiling of its own": ((LOW, FLAT, DORMER), "ceiling-cover"),
              "a dormer's ceiling under the slope": ((LOW, FLAT, DORMER, replace(OWN, heights=(along(0.9, 2.0),))), "planes-close")}


@pytest.mark.parametrize(("parts", "rule"), BAD_WHOLES.values(), ids=BAD_WHOLES)
def test_a_ceiling_that_does_not_close_is_refused(parts, rule):
    refuse(put(house(), *parts, close=False), lambda m: m.close_roof(NAME), rule)


def test_two_slopes_60_mm_apart_are_refused_and_40_mm_pass():
    """One slope drawn as two side by side: they share an upright line on plan, a verge each."""
    def two(h):
        a = part("slope", [(0, 0), (2, 0), (2, 1.2), (0, 1.2)], ["eaves", "verge", "top", "verge"], 45, [along(0, 1.2, (0, 2))])
        b = part("slope", [(2, 0), (4, 0), (4, 1.2), (2, 1.2)], ["eaves", "verge", "top", "verge"], 45, [along(0, h, (2, 4))])
        q_flat = [part("flat", [(0, 1.2), (4, 1.2), (4, 5), (0, 5)], heights=[along(1.2, 2.42)])]
        return put(house(), a, b, *q_flat, close=False)
    assert two(1.24).close_roof(NAME).accepted
    refuse(two(1.26), lambda m: m.close_roof(NAME), "planes-close")


def test_a_height_in_doubt_is_not_judged_against_its_neighbour():
    m = house()
    q = m.ask("flat", "02", ("R1",)).id
    assert put(m, LOW, replace(FLAT, heights=(along(1.2, Value(2.6, Basis.ASSUMED, q)),)))


def test_a_roof_takes_no_heights_and_a_ceiling_is_no_roof():
    m = BimModel()
    assert m.add_roof(RoofIn("house", (((0, 0), (4, 0), (4, 1.2), (0, 1.2)),), SRC, Basis.SCALED)).accepted
    refuse(m, lambda m: m.add_roof_part(replace(LOW, roof="house")), "plane-heights")
    with pytest.raises(ValueError, match="ceiling"):
        rq.roof_totals(put(house(), LOW, FLAT), NAME)
    with pytest.raises(ValueError, match="not a closed ceiling"):
        totals(put(house(), LOW, FLAT, close=False))
