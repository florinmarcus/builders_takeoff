"""Rooms in the BIM model (W1.232; architecture/design/bim-model-inside.md): the checks, the empty regions between the
walls, floor and ceiling area by room, the floor check.

A 6.0 x 4.0 m space inside 300 mm outside walls, split by one 100 mm partition whose near face is 3.0 m from the west
wall: the west room is 3.0 x 4.0, the east room 2.9 x 4.0. Every refusal leaves the BIM model unchanged.
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from bim.bimmodel import (
    Accepted,
    Basis,
    BimModel,
    Edge,
    RoomIn,
    Source,
    StoreyIn,
    Value,
    WallIn,
)
from bim.bimmodel import geometry as g
from bim.bimmodel import quantities as qty
from bim.bimmodel.floor_check import floor_check
from bim.bimmodel.regions import (
    ClosingLine,
    NoBody,
    Pier,
    body_of,
    empty_regions,
    free_ends,
    open_spaces,
    region_at,
)
from tests.test_bim_model import refuse

SRC = Source("A-100", 1, "found between the wall faces")
M24 = Value(2.4, Basis.DIMENSIONED)


def body(x0, y0, x1, y1, *, external=False, storey="00", status="existing", question=None, own=False,
         basis=Basis.SCALED):
    """A wall as a rectangle; it runs along its longer side. Face a is the lower or the left one."""
    if x1 - x0 >= y1 - y0:
        a, b = ((x0, y0), (x1, y0)), ((x0, y1), (x1, y1))
    else:
        a, b = ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1))
    return WallIn(storey=storey, face_a=a, face_b=b, external=external, source=SRC, basis=basis, question=question,
                  height=None if external else M24, status=status, own_wall=own)


def shell(storey="00"):
    """W1 south, W2 east, W3 north, W4 west: 6.0 x 4.0 m clear inside, square corners."""
    return [body(-0.3, -0.3, 6.3, 0.0, external=True, storey=storey),
            body(6.0, 0.0, 6.3, 4.0, external=True, storey=storey),
            body(-0.3, 4.0, 6.3, 4.3, external=True, storey=storey),
            body(-0.3, 0.0, 0.0, 4.0, external=True, storey=storey)]


PARTITION = body(3.0, 0.0, 3.1, 4.0)            # W5


def new(*walls):
    m = BimModel()
    for name, level in (("00", 0.0), ("01", 2.7)):
        assert m.add_storey(StoreyIn(name, Value(level, Basis.DIMENSIONED), Value(2.7, Basis.DIMENSIONED), SRC)).accepted
    for w in walls:
        r = m.add_wall(w)
        assert isinstance(r, Accepted), r
    return m


def split():
    return new(*shell(), PARTITION)


def ring(*edges):
    """Edges from corners and what is there: ((x, y), kind, id, face) ..."""
    pts = [e[0] for e in edges]
    return tuple(Edge(p, q, *e[1:]) for p, q, e in zip(pts, pts[1:] + pts[:1], edges, strict=True))


WEST = ring(((0, 0), "wall", "W1", "b"), ((3, 0), "wall", "W5", "a"), ((3, 4), "wall", "W3", "a"),
            ((0, 4), "wall", "W4", "b"))
EAST = ring(((3.1, 0), "wall", "W1", "b"), ((6, 0), "wall", "W2", "a"), ((6, 4), "wall", "W3", "a"),
            ((3.1, 4), "wall", "W5", "b"))


def room(loop=WEST, *, names=("Office",), label=((1.0, 1.0),), loops=None, basis=Basis.CALCULATED, height=M24,
         ceiling="flat", printed=None, storey="00", **more):
    return RoomIn(storey=storey, source=SRC, loops=(loop,) if loops is None else loops, outline_basis=basis,
                  height=height, names=names, label_at=label, ceiling=ceiling,
                  printed_area=None if printed is None else Value(printed, Basis.DIMENSIONED), **more)


def add(r):
    return lambda m: m.add_room(r)


def held(m, *rooms):
    for r in rooms:
        got = m.add_room(r)
        assert isinstance(got, Accepted), got
    return m


# ---- the add contract ----------------------------------------------------------------------------------------

def test_room_two_rooms_go_in_and_are_numbered():
    m = held(split(), room(), room(EAST, names=("Store",), label=((5, 1),)))
    assert list(m.rooms) == ["R1", "R2"]
    assert m.rooms["R1"].names == ("Office",)


def test_room_needs_a_source_and_a_storey_held_and_open():
    m = split()
    refuse(m, add(replace(room(), source=Source("", 1, "x"))), "source-missing")
    refuse(m, add(room(storey="07")), "storey-unknown")
    m = closed(PARTITION)
    assert m.close_storey("00").accepted
    refuse(m, add(room()), "storey-closed")


def test_room_refuses_numbers_and_words_that_are_none():
    m = split()
    refuse(m, add(room(ceiling="coffered")), "bad-geometry")
    refuse(m, add(room(names=(" ",))), "bad-geometry")
    refuse(m, add(room(ring(((0, 0), "wall", "W1", "b"), ((float("nan"), 0), "wall", "W5", "a"),
                            ((3, 4), "wall", "W3", "a")))), "bad-geometry")
    refuse(m, add(room(printed=0.0)), "bad-geometry")
    refuse(m, add(room(ring(((0, 0), "hedge", "W1", "b"), ((3, 0), "wall", "W5", "a"), ((3, 4), "wall", "W3", "a"),
                            ((0, 4), "wall", "W4", "b")))), "bad-geometry")


def test_room_a_missing_height_needs_its_question():
    m = split()
    refuse(m, add(room(height=Value(None, Basis.MISSING))), "basis-unanswered")
    q = m.ask("ceiling height not printed", "00", ("Office",)).id
    held(m, room(height=Value(None, Basis.MISSING, q)))


# ---- room-closed ---------------------------------------------------------------------------------------------

def test_room_closed_refuses_a_gap_of_900():
    gap = WEST[:1] + (Edge((3, 0.9), (3, 4), "wall", "W5", "a"),) + WEST[2:]
    r = refuse(split(), add(room(gap)), "room-closed")
    assert r.numbers["gap"] == pytest.approx(0.9)


def test_room_closed_takes_ends_8_mm_apart():
    held(split(), room(WEST[:1] + (Edge((3, 0.008), (3, 4), "wall", "W5", "a"),) + WEST[2:]))


def test_room_closed_refuses_two_edges_a_figure_of_eight_and_a_pinch():
    m = split()
    refuse(m, add(room(WEST[:2])), "room-closed")
    eight = ring(((0, 0), "wall", "W1", "b"), ((3, 0), "open", None, None), ((0, 4), "wall", "W3", "a"),
                 ((3, 4), "open", None, None))
    refuse(m, add(room(eight)), "room-closed")
    pinch = ring(((0, 0), "wall", "W1", "b"), ((3, 0), "open", None, None), ((1.5, 2), "open", None, None),
                 ((3, 4), "wall", "W3", "a"), ((0, 4), "open", None, None), ((1.5, 2), "open", None, None))
    refuse(m, add(room(pinch)), "room-closed")


def test_room_closed_refuses_an_inner_loop_outside_or_across_the_first():
    m = split()
    out = ring(((4, 1), "other", "C1", None), ((5, 1), "other", "C1", None), ((5, 2), "other", "C1", None))
    refuse(m, add(room(loops=(WEST, out))), "room-closed")
    across = ring(((2, 1), "other", "C1", None), ((4, 1), "other", "C1", None), ((2, 2), "other", "C1", None))
    refuse(m, add(room(loops=(WEST, across))), "room-closed")
    pier = ring(((1, 2), "other", "C1", None), ((2, 2), "other", "C1", None), ((2, 3), "other", "C1", None))
    inside_it = ring(((1.7, 2.1), "other", "C2", None), ((1.9, 2.1), "other", "C2", None),
                     ((1.9, 2.3), "other", "C2", None))
    refuse(m, add(room(loops=(WEST, pier, inside_it))), "room-closed")
    held(m, room(loops=(WEST, pier)))
    assert m.rooms["R1"].outline_area == pytest.approx(11.5)


def test_room_closed_refuses_an_edge_with_no_length():
    refuse(split(), add(room(WEST[:1] + (Edge((3, 0), (3, 0), "open"),) + WEST[1:])), "room-closed")


def test_room_with_neither_outline_nor_printed_area_is_not_held():
    m = split()
    q = m.ask("room found, not closed", "00", ("Office",)).id
    refuse(m, add(room(loops=(), basis=Basis.MISSING, outline_question=q)), "room-closed")
    held(m, room(loops=(), basis=Basis.MISSING, outline_question=q, printed=12.1))


# ---- room-edge -----------------------------------------------------------------------------------------------

def test_room_edge_refuses_an_edge_50_mm_off_its_wall():
    off = ring(((0, 0), "wall", "W1", "b"), ((2.95, 0), "wall", "W5", "a"), ((2.95, 4), "wall", "W3", "a"),
               ((0, 4), "wall", "W4", "b"))
    r = refuse(split(), add(room(off)), "room-edge")
    assert r.numbers["off"] == pytest.approx(0.05)
    assert "W5" in r.nearby


def test_room_edge_refuses_the_wrong_face_a_wall_not_held_and_a_lining():
    m = split()
    for kind, i, face in (("wall", "W5", "b"), ("wall", "W9", "a"), ("wall", "W5", None), ("lining", "L1", None),
                          ("end", "W9", None), ("other", None, None)):
        refuse(m, add(room(WEST[:1] + (Edge((3, 0), (3, 4), kind, i, face),) + WEST[2:])), "room-edge")


def test_room_edge_refuses_a_wall_of_another_storey_and_an_edge_past_its_wall():
    m = new(*shell("01"))
    refuse(m, add(room()), "room-edge")
    m = new(*shell(), body(3.0, 0.0, 3.1, 3.0))
    refuse(m, add(room()), "room-edge")                    # W5 stops 1 m short of the north wall


def test_room_edge_refuses_open_or_assumed_along_a_held_wall():
    """A wall called open would lose its finish without a word, however the edge is named."""
    m = split()
    q = m.ask("edge assumed", "00", ("Office",)).id
    refuse(m, add(room(WEST[:1] + (Edge((3, 0), (3, 4), "open"),) + WEST[2:])), "room-edge")
    refuse(m, add(room(WEST[:1] + (Edge((3, 0), (3, 4), "assumed"),) + WEST[2:], basis=Basis.ASSUMED,
                       outline_question=q)), "room-edge")


@pytest.mark.parametrize("kind,more", [("open", {}), ("other", {"id": "C9"}), ("assumed", {})])
def test_room_edge_refuses_open_other_or_assumed_along_a_walls_end(kind, more):
    m = new(*shell(), body(3.0, 0.0, 3.1, 3.0))
    q = m.ask("edge assumed", "00", ("Office",)).id
    loop = ring(((0, 0), "wall", "W1", "b"), ((3, 0), "wall", "W5", "a"), ((3, 3), "end", "W5", None),
                ((3.1, 3), "wall", "W5", "b"), ((3.1, 0), "wall", "W1", "b"), ((6, 0), "wall", "W2", "a"),
                ((6, 4), "wall", "W3", "a"), ((0, 4), "wall", "W4", "b"))
    hidden = loop[:2] + (Edge((3, 3), (3.1, 3), kind, **more),) + loop[3:]
    refuse(m, add(room(hidden, basis=Basis.ASSUMED, outline_question=q)), "room-edge")
    held(m, room(loop))


# ---- room-assumed --------------------------------------------------------------------------------------------

def nib_model():
    return new(*shell(), body(3.0, 0.0, 3.1, 3.0))


def nib_room(kind="assumed", **more):
    return room(WEST[:1] + (Edge((3, 0), (3, 3), "wall", "W5", "a"), Edge((3, 3), (3, 4), kind)) + WEST[2:], **more)


def test_room_assumed_refuses_an_assumed_edge_on_a_calculated_outline():
    m = nib_model()
    refuse(m, add(nib_room()), "room-assumed")
    refuse(m, add(nib_room(basis=Basis.ASSUMED)), "basis-unanswered")
    q = m.ask("edge assumed", "00", ("Office",)).id
    held(m, nib_room(basis=Basis.ASSUMED, outline_question=q))


def test_room_assumed_refuses_no_outline_marked_calculated_and_an_outline_marked_missing():
    m = split()
    q = m.ask("no outline", "00", ("Office",)).id
    refuse(m, add(room(loops=(), printed=12.0)), "room-assumed")
    refuse(m, add(room(basis=Basis.MISSING, outline_question=q)), "room-assumed")


def test_room_open_edge_is_not_assumed():
    held(nib_model(), nib_room("open"))


# ---- room-hides-wall -----------------------------------------------------------------------------------------

BOTH = ring(((0, 0), "wall", "W1", "b"), ((6, 0), "wall", "W2", "a"), ((6, 4), "wall", "W3", "a"),
            ((0, 4), "wall", "W4", "b"))


def test_room_hides_wall_refuses_two_rooms_offered_as_one():
    r = refuse(split(), add(room(BOTH)), "room-hides-wall")
    assert r.nearby == ("W5",)


def test_room_hides_wall_refuses_a_wall_standing_free_unless_a_loop_goes_round_it():
    m = new(*shell(), body(2.0, 1.0, 2.1, 3.0))
    refuse(m, add(room(BOTH)), "room-hides-wall")
    round_it = ring(((2.0, 1.0), "wall", "W5", "a"), ((2.0, 3.0), "end", "W5", None), ((2.1, 3.0), "wall", "W5", "b"),
                    ((2.1, 1.0), "end", "W5", None))
    held(m, room(loops=(BOTH, round_it)))
    assert m.rooms["R1"].outline_area == pytest.approx(23.8)


@pytest.mark.parametrize("into,refused", [(0.008, False), (0.012, True)])
def test_room_hides_wall_lets_a_body_be_10_mm_inside(into, refused):
    """The end of a stub that no edge names comes out of the south wall's face by `into`."""
    m = new(*shell(), PARTITION, body(1.0, -0.1, 1.1, into))
    if refused:
        refuse(m, add(room()), "room-hides-wall")
    else:
        held(m, room())


# ---- room-label ----------------------------------------------------------------------------------------------

def test_room_label_lies_in_its_room_and_a_name_has_a_place():
    m = split()
    refuse(m, add(room(label=((4.0, 1.0),))), "room-label")
    refuse(m, add(room(label=())), "room-label")
    refuse(m, add(room(label=((1, 1), (4, 1)))), "room-label")
    held(m, room(label=((1, 1), (1, 3))))                 # one name printed twice in one room


def test_room_label_two_names_or_none_need_a_question():
    m = split()
    refuse(m, add(room(names=(), label=())), "room-label")
    refuse(m, add(room(names=("Office", "Store"), label=((1, 1), (1, 3)))), "room-label")
    refuse(m, add(room(names=(), label=(), names_question="Q9")), "room-label")
    q = m.ask("two names or none", "00", ("RG1",)).id
    held(m, room(names=("Office", "Store"), label=((1, 1), (1, 3)), names_question=q))


@pytest.mark.parametrize("outline_first", [True, False])
def test_room_label_of_a_room_with_no_outline_is_in_no_other_room(outline_first):
    m = split()
    q = m.ask("no outline", "00", ("Store",)).id
    store = room(names=("Store",), label=((1, 3),), loops=(), basis=Basis.MISSING, outline_question=q, printed=5.0)
    first, last = (room(), store) if outline_first else (store, room())
    held(m, first)
    refuse(m, add(last), "room-label")


def test_room_label_the_same_printed_name_makes_one_room_only():
    m = split()
    q = m.ask("no outline", "00", ("Store",)).id
    store = room(names=("Store",), label=((1, 3),), loops=(), basis=Basis.MISSING, outline_question=q, printed=5.0)
    held(m, store)
    refuse(m, add(store), "room-label")


# ---- rooms-overlap -------------------------------------------------------------------------------------------

def test_rooms_overlap_refuses_the_same_room_twice_and_not_the_next_one():
    m = split()
    q = m.ask("two names or none", "00", ("RG1",)).id
    no_name = room(names=(), label=(), names_question=q)
    held(m, no_name)
    r = refuse(m, add(no_name), "rooms-overlap")
    assert r.numbers["shared"] == pytest.approx(12.0) and r.nearby == ("R1",)
    held(m, room(EAST, names=("Store",), label=((5, 1),)))


# ---- room-area, room-height -----------------------------------------------------------------------------------

def test_room_area_refuses_more_than_5_percent_off_the_printed():
    m = split()
    r = refuse(m, add(room(printed=15.2)), "room-area")
    assert r.numbers["outline"] == pytest.approx(12.0) and r.numbers["printed"] == 15.2
    refuse(m, add(room(printed=11.4)), "room-area")
    held(m, room(printed=12.5))


@pytest.mark.parametrize("printed", [
    8.0,                                     # to a head height, under a sloping roof
    11.0, 12.5,                              # near, on either side
    15.2, 18.5,                              # a stair or a corner of another room in it
    23.9, 24.1])                             # another place's area
@pytest.mark.parametrize("area", [qty.floor_area, qty.ceiling_area])
def test_an_outline_in_doubt_is_the_number_whatever_is_printed(printed, area):
    m = split()
    q = m.ask("which is right?", "00", ("Office",)).id
    held(m, room(printed=printed, basis=Basis.ASSUMED, outline_question=q))
    got = area(m, "R1")
    assert (got.number, got.basis, got.question) == (pytest.approx(12.0), Basis.ASSUMED, q)
    assert not qty.floor_is_printed(m, "R1")


def test_a_room_with_no_outline_has_the_printed_area():
    m = split()
    q = m.ask("no outline", "00", ("Store",)).id
    held(m, room(names=("Store",), label=((1, 3),), loops=(), basis=Basis.MISSING, outline_question=q, printed=5.0))
    assert qty.floor_area(m, "R1") == Value(5.0, Basis.ASSUMED, q) and qty.floor_is_printed(m, "R1")


def test_room_height_is_1_8_to_6_0_and_not_over_its_storey():
    m = split()
    for h in (24.0, 1.7, 2.75):
        refuse(m, add(room(height=Value(h, Basis.DIMENSIONED))), "room-height")
    held(m, room(height=Value(2.705, Basis.DIMENSIONED)))


# ---- any order of adds ---------------------------------------------------------------------------------------

def test_rooms_held_refuses_a_wall_added_after_its_rooms():
    m = held(split(), room())
    r = refuse(m, lambda m: m.add_wall(body(1.0, 0.0, 1.1, 4.0)), "rooms-held")
    assert r.nearby == ("R1",)
    assert m.add_wall(body(1.0, 0.0, 1.1, 4.0, storey="01")).accepted


def parts():
    """The block's west half on storey 00, the wing's east half on 00w: one floor, no wall between them."""
    m = BimModel()
    for name, part in (("00", None), ("00w", "wing")):
        assert m.add_storey(StoreyIn(name, Value(0.0, Basis.DIMENSIONED), Value(2.7, Basis.DIMENSIONED), SRC, part)).accepted
    for w in (body(-0.3, -0.3, 3.0, 0.0, external=True), body(-0.3, 4.0, 3.0, 4.3, external=True),
              body(-0.3, 0.0, 0.0, 4.0, external=True),
              body(3.0, -0.3, 6.3, 0.0, external=True, storey="00w"),
              body(3.0, 4.0, 6.3, 4.3, external=True, storey="00w"),
              body(6.0, 0.0, 6.3, 4.0, external=True, storey="00w")):
        assert m.add_wall(w).accepted
    return m


ACROSS = ring(((0, 0), "wall", "W1", "b"), ((3, 0), "wall", "W4", "b"), ((6, 0), "wall", "W6", "a"),
              ((6, 4), "wall", "W5", "a"), ((3, 4), "wall", "W2", "a"), ((0, 4), "wall", "W3", "b"))


def test_room_across_two_parts_names_both():
    m = parts()
    refuse(m, add(room(ACROSS)), "room-edge")
    held(m, room(ACROSS, with_parts=("00w",)))
    refuse(m, lambda m: m.add_wall(body(4.0, 0.0, 4.1, 4.0, storey="00w")), "rooms-held")
    regions = empty_regions(m.walls.values())
    assert [round(r.area, 6) for r in regions] == [24.0]


def test_room_with_parts_refuses_two_floors_as_one():
    m = split()
    refuse(m, add(room(with_parts=("01",))), "parts-apart")
    refuse(m, add(room(with_parts=("07",))), "storey-unknown")


def test_room_with_parts_refuses_floors_on_two_levels():
    m = BimModel()
    for name, level, part in (("00", 0.0, None), ("00w", 0.15, "wing")):
        assert m.add_storey(StoreyIn(name, Value(level, Basis.DIMENSIONED), Value(2.7, Basis.DIMENSIONED), SRC, part)).accepted
    refuse(m, add(room(ACROSS, with_parts=("00w",))), "floor-levels")


def mitred_parts():
    """As `parts`, with corners that close as one loop: the axes meet."""
    m = BimModel()
    for name, part in (("00", None), ("00w", "wing")):
        assert m.add_storey(StoreyIn(name, Value(0.0, Basis.DIMENSIONED), Value(2.7, Basis.DIMENSIONED), SRC, part)).accepted
    o, i = -0.3, 0.0
    x, y = 6.0, 4.0

    def w(a, b, storey="00"):
        return WallIn(storey, a, b, True, SRC, Basis.SCALED)
    for wall in (w(((o, o), (3, o)), ((i, i), (3, i))), w(((3, o), (x - o, o)), ((3, i), (x, i)), "00w"),
                 w(((x - o, o), (x - o, y - o)), ((x, i), (x, y)), "00w"),
                 w(((x - o, y - o), (3, y - o)), ((x, y), (3, y)), "00w"),
                 w(((3, y - o), (o, y - o)), ((3, y), (i, y))), w(((o, y - o), (o, o)), ((i, y), (i, i)))):
        assert m.add_wall(wall).accepted
    return m


def block_half(kind="open", **more):
    return room(ring(((0, 0), "wall", "W1", "b"), ((3, 0), kind, None, None), ((3, 4), "wall", "W5", "b"),
                     ((0, 4), "wall", "W6", "b")), **more)


def test_close_judges_rooms_of_one_part_against_the_other_parts_walls():
    """The room names its own storey only, so a wing wall inside its outline is met when the parts close."""
    m = mitred_parts()
    assert m.add_wall(body(1.5, 1.0, 1.6, 3.0, storey="00w")).accepted
    held(m, block_half())
    refuse(m, lambda m: m.close_storey("00", ("00w",)), "room-hides-wall")


def test_close_judges_rooms_of_two_parts_against_each_other():
    m = mitred_parts()
    held(m, block_half())
    over = ring(((2, 1), "other", "C1", None), ((5, 1), "other", "C1", None), ((5, 3), "other", "C1", None),
                ((2, 3), "other", "C1", None))
    held(m, room(over, storey="00w", names=("Wing",), label=((4, 2),)))
    refuse(m, lambda m: m.close_storey("00", ("00w",)), "rooms-overlap")


def test_close_refuses_a_name_printed_in_the_other_parts_room():
    """The wing's room has no outline, so only its name's place tells that it is the block's room, or in it."""
    m = mitred_parts()
    held(m, block_half())
    q = m.ask("no outline", "00w", ("Wing",)).id
    held(m, room(storey="00w", names=("Wing",), label=((1, 3),), loops=(), basis=Basis.MISSING, outline_question=q,
                 printed=5.0))
    refuse(m, lambda m: m.close_storey("00", ("00w",)), "room-label")


def test_close_refuses_an_open_edge_along_a_wall_of_the_other_part():
    """The wall between the two halves is the wing's, so the block's room does not see it before the close."""
    m = mitred_parts()
    assert m.add_wall(body(3.0, 0.0, 3.1, 4.0, storey="00w")).accepted
    held(m, block_half())
    refuse(m, lambda m: m.close_storey("00", ("00w",)), "room-edge")


def test_close_takes_a_floor_whose_rooms_agree():
    m = mitred_parts()
    held(m, block_half())
    assert m.close_storey("00", ("00w",)).accepted


# ---- the empty regions ---------------------------------------------------------------------------------------

def as_room(region, **more):
    return room(loops=region.loops, **more)


def test_regions_are_the_two_rooms_and_go_in_as_they_are():
    m = split()
    regions = empty_regions(m.walls.values())
    assert sorted(round(r.area, 6) for r in regions) == [11.6, 12.0]
    west, east = region_at(regions, (1, 1)), region_at(regions, (5, 1))
    assert [len(r.loops) for r in (west, east)] == [1, 1] and len(west.loops[0]) == 4
    held(m, as_room(west), as_room(east, names=("Store",), label=((5, 1),)))
    assert {(e.kind, e.id, e.face) for e in m.rooms["R1"].loops[0]} == {
        ("wall", "W1", "b"), ("wall", "W5", "a"), ("wall", "W3", "a"), ("wall", "W4", "b")}


def test_regions_two_walls_in_line_make_two_edges_and_a_nib_has_its_end():
    m = new(*shell(), body(2.0, 0.0, 2.1, 1.5), body(3.0, 0.0, 3.1, 2.0), body(3.0, 2.0, 3.1, 4.0))
    west = region_at(empty_regions(m.walls.values()), (1, 1))
    kinds = [(e.kind, e.id, e.face) for e in west.loops[0]]
    assert ("end", "W5", None) in kinds and ("wall", "W6", "a") in kinds and ("wall", "W7", "a") in kinds
    assert west.area == pytest.approx(12.0 - 0.15)
    held(m, as_room(west))


def test_regions_a_wall_standing_free_is_a_second_loop():
    m = new(*shell(), body(2.0, 1.0, 2.1, 3.0))
    [one] = empty_regions(m.walls.values())
    assert len(one.loops) == 2 and one.area == pytest.approx(23.8)
    held(m, as_room(one))


@pytest.mark.parametrize("off", [0.0, 0.000001, 0.000004, 0.00004])
def test_regions_two_corners_a_hair_apart_leave_no_edge_without_a_length(off):
    """W1.417: two lengths of one wall, the second a hair out of line with the first: where they meet, the two corners are one point."""
    def length(y0, y1, x0, x1):
        return WallIn(storey="00", face_a=((x0, y0), (x1, y1)), face_b=((x0 + 0.3, y0), (x1 + 0.3, y1)), external=True, source=SRC, basis=Basis.SCALED, height=None, status="existing")
    south, _, north, west = shell()
    m = new(south, north, west, length(0.0, 2.0, 6.0, 6.0), length(2.0, 4.0, 6.0 + off, 6.0 + 300 * off))
    one, = empty_regions(m.walls.values())
    assert len(one.loops[0]) == 5 and all(e.end == n.start for e, n in zip(one.loops[0], one.loops[0][1:] + one.loops[0][:1], strict=True))
    held(m, as_room(one))
    assert m.rooms["R1"].outline_area == pytest.approx(24.0 + 300 * off, abs=0.001)


@pytest.mark.parametrize(("x0", "t0", "x1", "t1"), [(2.0, 0.1, 2.05, 0.105), (2.0, 0.105, 2.05, 0.1), (0.0, 0.105, 0.05, 0.1), (3.5, 0.3, 3.55, 0.305)])
@pytest.mark.parametrize("turned", [False, True])
def test_regions_a_short_face_that_leans_gives_the_right_space_and_the_wall_stays(x0, t0, x1, t1, turned):
    """W1.563: 5 cm long and 5 mm out of true, beside 4 m: check 6 takes it. Run on, it crosses the long face, and the tracing of spaces stopped, or laid one over a wall."""
    long_, short = ((1, 2), (5, 2)), ((1 + x0, 2 + t0), (1 + x1, 2 + t1))
    a, b = (long_[::-1], short[::-1]) if turned else (long_, short)
    m = new(*shell(), WallIn(storey="00", face_a=a, face_b=b, external=False, source=SRC, basis=Basis.SCALED, height=M24, status="existing"))
    [one] = empty_regions(m.walls.values())
    assert one.area == pytest.approx(24.0 - (4 + 0.05) / 2 * (t0 + t1) / 2, abs=0.001) and len(one.loops) == 2
    held(m, as_room(one))


def test_regions_a_corner_that_the_grid_turns_inwards_by_a_hair_stops_nothing():
    """W1.563: face b, 9 cm long beside 2 m, leans as much as check 6 lets it. Its end runs on into the wall below, its corners go on the 0.1 mm grid, and the body has a corner
    turned inwards."""
    a, b = ((2.97142246, 1.98984906), (2.97142246, 0.0)), ((2.92141813, 0.08972807), (2.91894486, -0.005))
    m = new(*shell(), WallIn(storey="00", face_a=a, face_b=b, external=False, source=SRC, basis=Basis.SCALED, height=M24, status="existing"))
    [one] = empty_regions(m.walls.values())
    assert one.area == pytest.approx(24.0 - g.shoelace_area([*a, *b[::-1]]), abs=0.001)
    held(m, as_room(one))


@pytest.mark.parametrize("gap,rooms", [(0.0, 2), (0.009, 2), (0.012, 1)])
def test_regions_a_gap_over_10_mm_is_never_closed(gap, rooms):
    m = new(*shell(), body(3.0, 0.0, 3.1, 4.0 - gap))
    got = empty_regions(m.walls.values())
    assert len(got) == rooms
    if rooms == 2:
        held(m, as_room(region_at(got, (1, 1))))


def test_regions_a_missing_outside_wall_leaks():
    m = new(*shell()[:3], PARTITION)
    regions = empty_regions(m.walls.values())
    assert region_at(regions, (1, 1)) is None and region_at(regions, (5, 1)) is not None


def test_regions_free_ends_and_a_line_across_the_gap():
    m = new(*shell(), body(3.0, 0.0, 3.1, 1.0), body(3.0, 2.0, 3.1, 4.0))
    gaps = free_ends(m.walls.values())
    assert [(g.wall, g.ahead, round(g.length, 6)) for g in gaps] == [("W5", "W6", 1.0), ("W6", "W5", 1.0)]
    line = ClosingLine(gaps[0].start, gaps[0].end, "open")
    regions = empty_regions(m.walls.values(), [line])
    assert len(regions) == 2
    west, east = region_at(regions, (1, 1)), region_at(regions, (5, 1))
    assert sum(e.kind == "open" for e in west.loops[0]) == 1
    assert west.area + east.area == pytest.approx(24.0 - 0.3)
    held(m, as_room(west), as_room(east, names=("Store",), label=((5, 1),)))


def test_regions_a_line_that_divides_nothing_is_left_out():
    m = split()
    regions = empty_regions(m.walls.values(), [ClosingLine((1, 1), (2, 2), "assumed"),
                                               ClosingLine((0, 2), (1, 2), "open")])
    assert sorted(round(r.area, 6) for r in regions) == [11.6, 12.0]
    assert all(e.kind == "wall" for r in regions for loop in r.loops for e in loop)


def test_regions_a_pier_against_a_wall_and_a_column_are_other_edges():
    m = split()
    pier = Pier("C7", ((1, 0), (1, 0.5), (1.4, 0.5), (1.4, 0)))
    column = Pier("C8", ((2, 2), (2.5, 2), (2.5, 2.5), (2, 2.5)))
    west = region_at(empty_regions(m.walls.values(), piers=[pier, column]), (1, 1))
    assert west.area == pytest.approx(12.0 - 0.2 - 0.25)
    assert [sum(e.id == i for loop in west.loops for e in loop) for i in ("C7", "C8")] == [3, 4]
    held(m, as_room(west))


@pytest.mark.parametrize("flat", [((1, 0), (2, 0), (2, 0), (1, 0)), ((1, 2), (2, 2), (2, 2.00004), (1, 2.00004)), ((-0.1, 2), (6.1, 2), (6.1, 2), (-0.1, 2)), ((1, 2),) * 4])
def test_regions_a_pier_with_no_thickness_takes_no_space(flat):
    """W1.563: on a wall, free in the room, right across it, and one point."""
    [one] = empty_regions(new(*shell()).walls.values(), piers=[Pier("M1", flat)])
    assert one.area == pytest.approx(24.0) and len(one.loops[0]) == 4


@pytest.mark.parametrize("crossed", [((1, 1), (2, 2), (2, 1), (1, 2)), ((1, 1), (3, 2), (3, 1), (1, 1.5)), ((1, 1), (3, 1), (1.5, 1.5), (1, 3))])
def test_regions_a_pier_that_crosses_itself_or_has_a_corner_inwards_is_refused_in_words(crossed):
    with pytest.raises(NoBody, match="M1 is no body beside which a space can be told: its sides cross") as e:
        empty_regions(new(*shell()).walls.values(), piers=[Pier("M1", crossed)])
    assert e.value.id == "M1"


def test_regions_a_screen_drawn_across_a_gap_is_an_other_edge():
    m = new(*shell(), body(3.0, 0.0, 3.1, 1.0), body(3.0, 2.0, 3.1, 4.0))
    west = region_at(empty_regions(m.walls.values(), [ClosingLine((3.05, 1), (3.05, 2), "other", "S1")]), (1, 1))
    assert [e.id for e in west.loops[0] if e.kind == "other"] == ["S1"]
    held(m, as_room(west))


def test_regions_a_splayed_wall_that_touches_its_neighbour_at_a_point():
    walls = [body(-0.3, -0.3, 6.3, 0.0, external=True), body(6.0, 0.0, 6.3, 4.0, external=True),
             body(-0.3, 4.0, 6.3, 4.3, external=True), body(-0.3, 1.0, 0.0, 4.0, external=True),
             WallIn("00", ((0.0, 1.0), (1.0, 0.0)), ((-0.3, 0.9), (0.9, -0.3)), True, SRC, Basis.SCALED)]
    m = new(*walls)
    [one] = empty_regions(m.walls.values())
    assert one.area == pytest.approx(23.5, abs=0.01)
    held(m, as_room(one, label=((3, 2),)))


# ---- quantities ----------------------------------------------------------------------------------------------

def test_quantity_floor_and_ceiling_by_room_by_hand():
    m = held(split(), room(printed=12.1), room(EAST, names=("Store",), label=((5, 1),), ceiling="not said"))
    [t] = qty.rooms_by_storey(m)
    assert t.storey == "00" and t.rooms == ("R1", "R2")
    assert t.floor.total.number == pytest.approx(23.6) and t.floor.is_whole
    assert t.ceiling.total.number == pytest.approx(12.0)
    assert [(o.id, o.why) for o in t.ceiling.left_out] == [("R2", "ceiling not said")]


def test_quantity_a_stair_has_neither_and_a_sloping_ceiling_is_named():
    m = held(split(), room(ceiling="none"), room(EAST, names=("Store",), label=((5, 1),),
                                                 ceiling="sloping or stepped"))
    [t] = qty.rooms_by_storey(m)
    assert t.no_floor == ("R1",)
    assert t.floor.covered == ("R2",) and t.floor.is_whole
    assert t.ceiling.total.number is None and [o.id for o in t.ceiling.left_out] == ["R2"]


def test_quantity_a_storey_with_only_a_stair_has_no_total_and_never_0():
    [t] = qty.rooms_by_storey(held(split(), room(ceiling="none")))
    assert t.no_floor == ("R1",)
    for total in (t.floor, t.ceiling):
        assert total.total == Value(None, Basis.MISSING) and total.covered == ()
        assert not total.is_whole


def test_quantity_an_assumed_outline_with_nothing_printed_is_an_assumed_area():
    m = nib_model()
    q = m.ask("edge assumed", "00", ("Office",)).id
    held(m, nib_room(basis=Basis.ASSUMED, outline_question=q))
    a = qty.floor_area(m, "R1")
    assert a.basis is Basis.ASSUMED and a.question == q and a.number == pytest.approx(12.0)


def test_quantity_a_room_along_a_slightly_uneven_wall_has_an_assumed_floor():
    """W1.346: the partition's far face runs 8 mm out over 4 m; the room beside its straight face is assumed too, with the wall's question."""
    m = new(*shell())
    r = m.add_wall(replace(body(3.0, 0.0, 3.1, 4.0), face_b=((3.1, 0.0), (3.108, 4.0))))
    assert r.accepted, r
    held(m, room())
    w, a = m.walls[r.id], qty.floor_area(m, "R1")
    assert (a.basis, a.question) == (Basis.ASSUMED, w.question) and a.number == pytest.approx(12.0) and w.question in m.questions


def test_quantity_a_wall_with_assumed_faces_makes_the_area_assumed():
    m = new(*shell())
    q = m.ask("wall line through an opening", "00", ("G1",)).id
    assert m.add_wall(body(3.0, 0.0, 3.1, 4.0, basis=Basis.ASSUMED, question=q)).accepted
    held(m, room())
    a = qty.floor_area(m, "R1")
    assert (a.basis, a.question) == (Basis.ASSUMED, q)


def test_quantity_a_floor_across_two_parts_is_counted_once():
    m = held(parts(), room(ACROSS, with_parts=("00w",)))
    [t] = qty.rooms_by_storey(m)
    assert t.storey == "00" and t.floor.total.number == pytest.approx(24.0)


# ---- the floor check -----------------------------------------------------------------------------------------

def closed(*walls):
    """The shell with mitred corners, so that it closes."""
    m = new()
    o, x, y = -0.3, 6.0, 4.0
    for a, b in ((((o, o), (x - o, o)), ((0, 0), (x, 0))), (((x - o, o), (x - o, y - o)), ((x, 0), (x, y))),
                 (((x - o, y - o), (o, y - o)), ((x, y), (0, y))), (((o, y - o), (o, o)), ((0, y), (0, 0)))):
        assert m.add_wall(WallIn("00", a, b, True, SRC, Basis.SCALED)).accepted
    for w in walls:
        assert m.add_wall(w).accepted
    return m


def causes(c):
    return [a.cause for a in c.asks]


def fill(m, pts, **named):
    regions = empty_regions(m.walls.values())
    for name, pt in named.items():
        held(m, as_room(region_at(regions, pt), names=(name,), label=(pt,), printed=pts.get(name)))
    return m


def test_floor_check_rooms_and_walls_fill_the_space():
    m = fill(closed(PARTITION), {"Office": 12.0}, Office=(1, 1), Store=(5, 1))
    assert m.close_storey("00").accepted
    before = m.snapshot()
    c = floor_check(m, "00")
    assert c.space_checked and c.asks == ()
    assert c.space == pytest.approx(24.0) and c.rooms == pytest.approx(23.6) and c.bodies == pytest.approx(0.4)
    assert (c.held, c.with_area, c.with_name) == (2, 1, 2)
    store = next(i for i, r in m.rooms.items() if r.names == ("Store",))
    assert c.not_checked == (store,)                       # nothing printed for it: it agrees with nothing
    assert m.snapshot() == before


def test_floor_check_a_patch_that_is_no_room_is_asked_with_its_place_and_area():
    m = fill(closed(PARTITION), {}, Office=(1, 1))
    assert m.close_storey("00").accepted
    c = floor_check(m, "00")
    [ask] = c.asks
    assert ask.kind == "patch" and ask.area == pytest.approx(11.6)
    assert 3.1 < ask.at[0] < 6.0 and "W5" in ask.ids


def test_floor_check_a_pier_drawn_is_no_patch():
    m = closed(PARTITION)
    pier = Pier("C7", ((1, 0), (1, 0.5), (1.4, 0.5), (1.4, 0)))
    regions = empty_regions(m.walls.values(), piers=[pier])
    held(m, as_room(region_at(regions, (2, 2)), label=((2, 2),)), as_room(region_at(regions, (5, 1)), names=("Store",),
                                                                          label=((5, 1),)))
    assert m.close_storey("00").accepted
    assert [round(a.area, 6) for a in floor_check(m, "00").asks] == [0.2]
    c = floor_check(m, "00", piers=[pier])
    assert c.asks == () and c.bodies == pytest.approx(0.6)


@pytest.mark.parametrize("storey,with_parts", [("00", ()), ("00w", ()), ("00", ("00w",))])
def test_floor_check_looks_at_every_part_the_floor_was_closed_with(storey, with_parts):
    m = mitred_parts()
    held(m, block_half())
    assert m.close_storey("00", ("00w",)).accepted
    c = floor_check(m, storey, with_parts)
    assert set(c.storeys) == {"00", "00w"}
    assert (c.space, c.rooms) == (pytest.approx(24.0), pytest.approx(12.0))
    assert [(a.kind, round(a.area, 6)) for a in c.asks] == [("patch", 12.0)]


def test_open_spaces_round_a_room_whose_corner_the_way_round_passes_twice():
    """W1.375: a room of four walls, no corner mitred, and three walls standing free round it. The line pulled round everything touches the room at one
    corner, so the open space goes right round the room and is back at that corner: from there to there is no cut."""
    room = [((1.5, 1.2), (3.5, 1.2), (3.5, 1.5), (1.5, 1.5)), ((3.5, 1.5), (3.8, 1.5), (3.8, 3.5), (3.5, 3.5)),
            ((1.5, 3.5), (3.5, 3.5), (3.5, 3.8), (1.5, 3.8)), ((1.2, 1.5), (1.5, 1.5), (1.5, 3.5), (1.2, 3.5))]
    m = new(*(body(*c[0], *c[2]) for c in room), body(5, 3, 5.1, 4), body(-1.4, 0.1, -1.3, 1.4), body(0, 0.1, 3, 0.4))
    spaces = open_spaces(m.walls.values())
    pulled = [(-1.4, 0.1), (3, 0.1), (5.1, 3), (5.1, 4), (5, 4), (1.5, 3.8), (-1.4, 1.4)]
    walls, room_inside = sum(g.shoelace_area(body_of(w)) for w in m.walls.values()), 4.0
    assert sum(s.area for s in spaces) == pytest.approx(g.shoelace_area(pulled) - walls - room_inside, abs=0.001)      # nothing lost, nothing twice
    assert region_at(spaces, (2.5, 2.5)) is None and {region_at(spaces, p) is None for p in ((0.5, 1), (4.4, 2.5))} == {False}


def test_floor_check_raises_on_a_storey_not_held_or_not_of_that_floor():
    m = closed(PARTITION)
    assert m.close_storey("00").accepted
    for storey, more in (("07", ()), ("00", ("07",)), ("00", ("01",))):
        with pytest.raises(KeyError):
            floor_check(m, storey, more)


def test_floor_check_is_not_run_where_the_walls_do_not_close_and_says_so():
    m = fill(split(), {}, Office=(1, 1), Store=(5, 1))
    c = floor_check(m, "00")
    assert not c.space_checked and "not closed" in c.why_not
    assert c.space is None


def test_floor_check_a_name_read_in_no_room_leaks_or_is_a_patch():
    m = new(*shell()[:3], PARTITION)
    c = floor_check(m, "00", names_read=(("Office", (1, 1)), ("Store", (5, 1))))
    by = {a.kind: a for a in c.asks if a.names}
    assert by["open space"].names == ("Office",) and by["patch"].names == ("Store",)
    [ask] = [a for a in floor_check(m, "00", names_read=(("Post", (9, 9)),)).asks if a.names]
    assert ask.kind == "leak"                             # out in the open, in no space at all


def test_floor_check_two_names_in_one_room_ask_for_a_missed_wall():
    m = closed()
    q = m.ask("two names or none", "00", ("RG1",)).id
    [one] = empty_regions(m.walls.values())
    held(m, as_room(one, names=("Office", "Store"), label=((1, 1), (5, 1)), names_question=q))
    assert [a.kind for a in floor_check(m, "00").asks] == ["two names"]


def test_floor_check_a_second_name_read_inside_a_held_room_asks():
    m = held(split(), room(), room(EAST, names=("Store",), label=((5, 1),)))
    read = (("Office", (1, 1)), ("Office", (1, 3)), ("Store", (5, 1)))          # one name printed twice is one name
    assert floor_check(m, "00", names_read=read).asks == ()
    [ask] = floor_check(m, "00", names_read=(*read, ("Post", (2, 2)))).asks
    assert ask.kind == "two names" and ask.names == ("Post",) and ask.at == (2, 2)
    assert ask.ids[0] == "R1" and "W5" in ask.ids


def test_floor_check_a_name_read_inside_a_room_held_with_no_name_asks():
    m = split()
    q = m.ask("no name", "00", ("RG1",)).id
    held(m, room(names=(), label=(), names_question=q), room(EAST, names=("Store",), label=((5, 1),)))
    [ask] = floor_check(m, "00", names_read=(("Office", (1, 1)), ("Store", (5, 1)))).asks
    assert ask.kind == "name left out" and ask.ids[0] == "R1" and ask.names == ("Office",)


def test_floor_check_a_name_in_a_small_patch_asks_however_small():
    m = held(new(*shell(), PARTITION, body(3.1, 0.3, 6.0, 0.4), body(3.3, 0.0, 3.4, 0.3)), room())
    small = (3.2, 0.1)                                    # 0.2 x 0.3 m: under a patch's 0.1 m2
    assert not [a for a in floor_check(m, "00").asks if a.area < 0.1]
    [ask] = [a for a in floor_check(m, "00", names_read=(("Duct", small),)).asks if a.area < 0.1]
    assert ask.kind == "patch" and ask.names == ("Duct",)


def test_floor_check_a_room_outside_the_outside_walls_asks():
    m = fill(closed(PARTITION), {}, Office=(1, 1), Store=(5, 1))
    yard = ring(((8, 0), "other", "C1", None), ((10, 0), "other", "C1", None), ((10, 2), "other", "C1", None),
                ((8, 2), "other", "C1", None))
    held(m, room(yard, names=("Yard",), label=((9, 1),)))
    assert m.close_storey("00").accepted
    [ask] = floor_check(m, "00").asks
    assert ask.kind == "outside" and ask.ids == ("R3",) and ask.area == pytest.approx(4.0)


def test_floor_check_says_how_many_names_it_was_given():
    m = held(split(), room())
    assert floor_check(m, "00").names_read == 0
    assert floor_check(m, "00", names_read=(("Office", (1, 1)),)).names_read == 1


def test_floor_check_a_room_smaller_than_printed_asks_the_other_way():
    m = split()
    q = m.ask("outline 12.0 m2, printed 15.2 m2", "00", ("Office",)).id
    held(m, room(printed=15.2, basis=Basis.ASSUMED, outline_question=q))
    [ask] = [a for a in floor_check(m, "00").asks if a.ids[0] == "R1"]
    assert ask.kind == "smaller than printed" and ask.area == pytest.approx(-3.2)


def test_floor_check_a_room_larger_than_printed_asks_for_a_missed_wall():
    m = split()
    q = m.ask("outline 12.0 m2, printed 9.0 m2", "00", ("Office",)).id
    held(m, room(printed=9.0, basis=Basis.ASSUMED, outline_question=q))
    asks = [a for a in floor_check(m, "00").asks if a.ids[0] == "R1"]
    assert [a.kind for a in asks] == ["larger than printed"]


def test_floor_check_rooms_along_one_wall_that_are_all_short_ask_about_that_wall():
    m = fill(split(), {"Office": 12.3, "Store": 11.9}, Office=(1, 1), Store=(5, 1))     # 0.3 m2 over 3.0, 2.9 m
    asks = [a for a in floor_check(m, "00").asks if a.kind == "wall out of place"]
    assert {a.ids[0] for a in asks} == {"W1", "W3"}
    m = fill(split(), {"Office": 12.3, "Store": 11.4}, Office=(1, 1), Store=(5, 1))     # one short, one long
    assert not [a for a in floor_check(m, "00").asks if a.kind == "wall out of place"]


# ---- the floor check: a space open where a wall is missing (W1.235) ------------------------------------------

def open_east(*more):
    """The west room is held; the east one is open to the north, 2.9 m wide: that outside wall is not held."""
    return held(new(*shell()[:2], body(-0.3, 4.0, 3.1, 4.3, external=True), shell()[3], PARTITION, *more), room())


def spaces(c):
    return [a for a in c.asks if a.kind == "open space"]


def test_floor_check_an_unnamed_room_open_where_its_outside_wall_was_refused_asks():
    m = open_east()
    leaning = WallIn("00", ((3.1, 4.0), (6.3, 4.0)), ((3.1, 4.3), (6.3, 4.36)), True, SRC, Basis.SCALED)
    assert new(*shell()[:2]).add_wall(leaning).rule == "faces-parallel"
    before = m.snapshot()
    c = floor_check(m, "00", refused=(("H5", leaning), ("H9", body(20, 0, 24, 0.3, external=True))))
    [ask] = spaces(c)
    assert ask.area == pytest.approx(11.6, abs=0.1) and 3.1 < ask.at[0] < 6.0 and 0 < ask.at[1] < 4.0
    assert "H5" in ask.ids and "H5" in ask.cause and "H9" not in ask.ids and "W5" in ask.ids
    assert ask.gaps == (pytest.approx(2.9, abs=0.05),) and "2.9 m" in ask.cause
    assert m.snapshot() == before
    [t] = qty.rooms_by_storey(m)
    assert t.floor.total.number == pytest.approx(12.0)    # no area of the open space is in a total


def test_floor_check_an_unnamed_room_open_where_a_wall_was_never_offered_asks():
    c = floor_check(open_east(), "00")
    assert len(spaces(c)) == 1 and c.open_checked and not c.space_checked


def test_floor_check_one_open_room_with_outside_walls_only_asks():
    c = floor_check(new(*shell()[:2], shell()[3]), "00")
    [ask] = spaces(c)
    assert ask.area == pytest.approx(24.0, abs=0.1) and ask.gaps == (pytest.approx(6.0, abs=0.05),)


def yard(*more, leave_out=()):
    """A building round three sides of a 4 x 4 m yard, each wing one room; its walls enclose but do not close."""
    return new(*(body(*w, external=True) for i, w in enumerate((
        (-0.3, -0.3, 10.3, 0.0), (-0.3, 0.0, 0.0, 6.3), (0.0, 6.0, 2.7, 6.3), (2.7, 2.0, 3.0, 6.3), (3.0, 2.0, 7.0, 2.3),
        (7.0, 2.0, 7.3, 6.3), (7.3, 6.0, 10.0, 6.3), (10.0, 0.0, 10.3, 6.3))) if i not in leave_out), *more)


def test_floor_check_an_open_yard_outside_the_building_does_not_ask():
    m = yard()
    assert len(open_spaces(m.walls.values())) == 1        # the yard is seen, and known to be outside
    [inside] = empty_regions(m.walls.values())
    held(m, as_room(inside))
    c = floor_check(m, "00")
    assert c.open_checked and c.asks == ()


def test_floor_check_a_yard_beside_an_open_wing_asks_about_the_building_only():
    c = floor_check(yard(body(7.3, 3.0, 9.0, 3.1), leave_out=(6,)), "00")
    [ask] = spaces(c)
    x, y = ask.at
    assert not (3.0 < x < 7.0 and y > 2.3)                # the yard is there


def test_floor_check_a_wall_refused_on_another_storey_is_not_named():
    up = replace(shell()[2], storey="01")
    [ask] = spaces(floor_check(open_east(), "00", refused=(("H5", up),)))
    assert "H5" not in ask.ids and "is a wall missed there?" in ask.cause


@pytest.mark.parametrize("x", [20.0, math.nan, math.inf])
def test_floor_check_a_wall_refused_for_a_bad_face_does_not_stop_the_check(x):
    """A face with no length, or no place, is refused by the contract; the other questions still come."""
    bad = WallIn("00", ((x, 0), (x, 0)), ((x, 0.3), (x, 0.3)), True, SRC, Basis.SCALED)
    assert not new().add_wall(bad).accepted
    [ask] = spaces(floor_check(open_east(), "00", refused=(("H7", bad),)))
    assert "H7" not in ask.ids


def test_floor_check_with_no_outside_wall_says_the_open_spaces_did_not_run():
    c = floor_check(new(PARTITION, body(0.0, 0.0, 3.0, 0.1), body(0.0, 3.9, 3.0, 4.0)), "00")
    assert not c.open_checked and "no outside wall" in c.why_not and spaces(c) == []
    m = fill(closed(PARTITION), {}, Office=(1, 1), Store=(5, 1))
    assert m.close_storey("00").accepted
    assert floor_check(m, "00").open_checked              # closed all round: nothing is open


def test_floor_check_an_open_space_held_as_a_room_does_not_ask():
    m = open_east()
    held(m, room(EAST[:2] + (Edge((6, 4), (3.1, 4), "open"),) + EAST[3:], names=("Store",), label=((5, 1),)))
    assert spaces(floor_check(m, "00")) == []


def test_floor_check_a_name_in_an_open_space_is_asked_about_once():
    read = (("Office", (1, 1)), ("Store", (5, 1)), ("Store", (9, 9)))
    ask, far = floor_check(open_east(), "00", names_read=read).asks
    assert ask.kind == "open space" and ask.names == ("Store",)
    assert far.kind == "leak" and far.at == (9, 9)        # the same name elsewhere is another room


def test_open_spaces_run_to_the_gap_and_not_along_a_wall_outside():
    """A step in the outside face leaves a strip under the line round the building: it is no part of the room."""
    m = new(body(-0.3, 0.0, 0.0, 4.0, external=True), body(-0.3, -0.3, 9.0, 0.0, external=True),
            body(9.0, -0.3, 9.3, 4.4, external=True), body(0.0, 3.7, 5.0, 4.0, external=True), body(5.0, 0.0, 5.1, 3.7))
    [space] = [s for s in open_spaces(m.walls.values()) if region_at([s], (7, 1))]
    [gap] = [e for loop in space.loops for e in loop if e.kind == "open"]
    assert abs(gap.start[0] - gap.end[0]) == pytest.approx(4.0, abs=0.11)


def test_open_spaces_of_two_gaps_has_both():
    m = new(*shell()[:2], body(-0.3, 4.0, 1.0, 4.3, external=True), body(2.0, 4.0, 3.0, 4.3, external=True),
            body(5.0, 4.0, 6.3, 4.3, external=True), shell()[3])
    [ask] = spaces(floor_check(m, "00"))
    assert sorted(round(g, 2) for g in ask.gaps) == [1.0, 2.0]


def test_floor_check_every_room_open_along_one_missing_wall_asks():
    """Three unlike rooms side by side; the outside wall over all three is missing, so they open into one strip."""
    m = new(body(-0.3, -0.3, 10.3, 0.0, external=True), body(-0.3, 0.0, 0.0, 4.3, external=True),
            body(10.0, 0.0, 10.3, 4.3, external=True), body(2.0, 0.0, 2.1, 4.0), body(5.0, 0.0, 5.1, 4.0))
    asks = spaces(floor_check(m, "00"))
    assert sorted(round(a.area) for a in asks) == [8, 32]           # one question may cover two rooms; none is left out
    assert {i for a in asks for i in a.ids} == {"W1", "W2", "W3", "W4", "W5"}
