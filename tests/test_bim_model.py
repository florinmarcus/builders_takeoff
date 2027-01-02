"""The BIM model's add contract and checks 1 to 7 (W1.161; architecture/design/bim-model.md).

Buildings drawn by code only: a 10 x 8 m box of external walls, 300 mm thick, mitred corners, broken on purpose.
Every refusing test also asserts the BIM model is unchanged after the refusal.
"""
from __future__ import annotations

import math
from copy import deepcopy
from dataclasses import replace

import pytest

from bim.bimmodel import (
    Accepted,
    Basis,
    BimModel,
    DimensionString,
    OpeningIn,
    Refused,
    Source,
    StoreyIn,
    Value,
    WallIn,
    WallTypeIn,
)
from bim.bimmodel import quantities as qty

SRC = Source(drawing="A-100", page=1, how="faces read from the plan's vectors")
T = 0.3


def dims(overall, chain, *, storey="00", source=SRC):
    """A dimension string of printed numbers."""
    return DimensionString(storey=storey, overall=Value(overall, Basis.DIMENSIONED),
                           chain=tuple(Value(c, Basis.DIMENSIONED) for c in chain), source=source)


def wall(p, q, t=T, *, storey="00", external=True, printed=None, source=SRC, swing=0.0, t_end=None,
         basis=Basis.SCALED, question=None, height=None, spans=None, thickness=None, judged=False, foot=None):
    """A wall on axis p-q, thickness t, its faces mitred so their end midpoints are p and q.
    swing: turn face_b about its start by this many degrees. t_end: thickness at q, if not t (a taper)."""
    t_end = t if t_end is None else t_end
    (px, py), (qx, qy) = p, q
    length = math.dist(p, q)
    ux, uy = (qx - px) / length, (qy - py) / length
    nx, ny = -uy, ux
    h0, h1 = t / 2, t_end / 2
    face_a = ((px - ux * h0 + nx * h0, py - uy * h0 + ny * h0), (qx + ux * h1 + nx * h1, qy + uy * h1 + ny * h1))
    b0 = (px + ux * h0 - nx * h0, py + uy * h0 - ny * h0)
    b1 = (qx - ux * h1 - nx * h1, qy - uy * h1 - ny * h1)
    if swing:
        a = math.radians(swing)
        dx, dy = b1[0] - b0[0], b1[1] - b0[1]
        b1 = (b0[0] + dx * math.cos(a) - dy * math.sin(a), b0[1] + dx * math.sin(a) + dy * math.cos(a))
    printed_value = None if printed is None else Value(printed, Basis.DIMENSIONED)
    return WallIn(storey=storey, face_a=face_a, face_b=(b0, b1), external=external, source=source, basis=basis,
                  printed_length=printed_value, question=question, height=height, spans=spans,
                  thickness=thickness, thickness_judged=judged, foot_below=foot)


M27 = Value(2.7, Basis.DIMENSIONED)


def inside(p, q, t=0.1, *, status="existing", type_=None, height=M27, type_question=None,
           status_question=None, own=False, **more):
    """An inside wall: its own height always said (W1.228); existing unless the test says new."""
    w = wall(p, q, t, external=False, height=height, **more)
    return WallIn(**{**w.__dict__, "status": status, "type": type_, "type_question": type_question,
                     "status_question": status_question, "own_wall": own})


def box(w=10.0, d=8.0, t=T, origin=(0.0, 0.0)):
    ox, oy = origin
    c = [(ox, oy), (ox + w, oy), (ox + w, oy + d), (ox, oy + d)]
    return [wall(c[i], c[(i + 1) % 4], t) for i in range(4)]


def storey(name="00", level=0.0, height=2.7, *, basis=Basis.DIMENSIONED, question=None, source=SRC,
            level_basis=Basis.DIMENSIONED, level_question=None):
    """A storey of printed numbers (or another basis for its height)."""
    lv = Value(level, level_basis, level_question)
    h = Value(height, basis, question)
    return StoreyIn(name=name, floor_level=lv, height=h, source=source)


def new():
    """A BIM model holding storeys 00 (floor 0.000, 2.7 m) and 01 (floor 2.700, 2.7 m)."""
    m = BimModel()
    for s in (storey("00", 0.0), storey("01", 2.7)):
        assert isinstance(m.add_storey(s), Accepted)
    return m


def built(walls):
    m = new()
    for w in walls:
        r = m.add_wall(w)
        assert isinstance(r, Accepted), r
    return m


def refuse(m: BimModel, call, rule: str) -> Refused:
    """Run call(m); assert it is refused under rule, with a full refusal, and the BIM model unchanged."""
    before = m.snapshot()
    r = call(m)
    assert isinstance(r, Refused), r
    assert r.rule == rule, r
    assert not r.accepted
    assert r.message and r.hint
    assert isinstance(r.numbers, dict) and isinstance(r.nearby, tuple)
    assert m.snapshot() == before
    return r


def add(w):
    return lambda m: m.add_wall(w)


# ---- contract ------------------------------------------------------------------------------------------------

def test_contract_accepts_and_numbers_walls_in_order():
    m = new()
    ids = [m.add_wall(w) for w in box()]
    assert all(isinstance(r, Accepted) and r.accepted for r in ids)
    assert [r.id for r in ids] == ["W1", "W2", "W3", "W4"]


def test_contract_derives_axis_and_thickness_from_faces():
    m = built(box())
    w1 = m.walls["W1"]
    assert w1.start == pytest.approx((0.0, 0.0)) and w1.end == pytest.approx((10.0, 0.0))
    assert w1.thickness == pytest.approx(0.3)
    assert w1.length == pytest.approx(10.0)
    assert w1.source == SRC and w1.external


def test_contract_faces_running_opposite_ways_are_turned():
    w = wall((0, 0), (10, 0))
    flipped = WallIn(storey="00", face_a=w.face_a, face_b=(w.face_b[1], w.face_b[0]), external=True, source=SRC,
                 basis=Basis.SCALED)
    m = built([flipped])
    assert m.walls["W1"].start == pytest.approx((0.0, 0.0)) and m.walls["W1"].end == pytest.approx((10.0, 0.0))


def test_contract_a_refusal_uses_no_id():
    m = new()
    assert m.add_wall(wall((0, 0), (10, 0))).id == "W1"
    refuse(m, add(wall((0, 3), (10, 3), t=0.05)), "thickness")
    assert m.add_wall(wall((10, 0), (10, 8))).id == "W2"


def test_contract_same_adds_give_same_ids_and_state():
    a, b = built(box()), built(box())
    assert a.snapshot() == b.snapshot()
    assert list(a.walls) == list(b.walls) == ["W1", "W2", "W3", "W4"]


def test_contract_ids_do_not_change_when_more_is_added():
    m = built(box()[:2])
    first = {i: (w.start, w.end) for i, w in m.walls.items()}
    for w in box()[2:]:
        m.add_wall(w)
    assert {i: (m.walls[i].start, m.walls[i].end) for i in first} == first


@pytest.mark.parametrize("source", [
    Source(drawing="", page=1, how="x"),
    Source(drawing="A-100", page=0, how="x"),
    Source(drawing="A-100", page=1, how=" "),
])
def test_contract_refuses_a_wall_without_a_full_source(source):
    refuse(new(), add(wall((0, 0), (10, 0), source=source)), "source-missing")


def test_contract_refuses_dimensions_without_a_source():
    d = dims(10.0, (5.0, 5.0), source=Source("", 1, "x"))
    refuse(new(), lambda m: m.add_dimensions(d), "source-missing")


def test_contract_refuses_numbers_that_are_not_finite():
    w = wall((0, 0), (10, 0))
    bad = WallIn(storey="00", face_a=((math.nan, 0.15), w.face_a[1]), face_b=w.face_b, external=True, source=SRC,
                 basis=Basis.SCALED)
    refuse(new(), add(bad), "bad-geometry")


def test_contract_refuses_a_face_shorter_than_10_mm():
    bad = WallIn(storey="00", face_a=((0, 0.15), (0.005, 0.15)), face_b=((0, -0.15), (0.005, -0.15)),
                 external=True, source=SRC,
                 basis=Basis.SCALED)
    r = refuse(new(), add(bad), "bad-geometry")
    assert r.numbers["face_length"] == pytest.approx(0.005)


def test_contract_refuses_faces_on_one_line():
    bad = WallIn(storey="00", face_a=((0, 0), (10, 0)), face_b=((0, 0), (10, 0)), external=True, source=SRC,
                 basis=Basis.SCALED)
    refuse(new(), add(bad), "bad-geometry")


@pytest.mark.parametrize("chain", [(10.0,), (5.0, 0.0, 5.0), (6.0, -1.0, 5.0)])
def test_contract_refuses_a_chain_of_fewer_than_two_parts_or_a_part_not_above_zero(chain):
    d = dims(10.0, chain)
    refuse(new(), lambda m: m.add_dimensions(d), "bad-geometry")


def test_contract_refuses_walls_on_a_closed_storey():
    m = built(box())
    assert isinstance(m.close_storey("00"), Accepted)
    refuse(m, add(inside((2, 2), (6, 2), t=T)), "storey-closed")
    d = dims(10.0, (5.0, 5.0))
    refuse(m, lambda mm: mm.add_dimensions(d), "storey-closed")


def test_contract_other_storeys_stay_open():
    m = built(box())
    m.close_storey("00")
    assert isinstance(m.add_wall(wall((0, 0), (10, 0), storey="01")), Accepted)


def test_contract_a_refused_close_leaves_the_storey_open_and_it_can_close_later():
    walls = box()
    m = built(walls[:3])
    refuse(m, lambda mm: mm.close_storey("00"), "walls-close")
    assert isinstance(m.add_wall(walls[3]), Accepted)
    r = m.close_storey("00")
    assert isinstance(r, Accepted) and r.id == "00"


def test_contract_closing_an_unknown_storey_is_refused():
    refuse(built(box()), lambda m: m.close_storey("99"), "storey-unknown")


def test_contract_snapshot_is_a_value_not_a_view():
    m = built(box()[:1])
    s = m.snapshot()
    m.add_wall(box()[1])
    assert s != m.snapshot()


# ---- check 6: faces parallel, thickness steady ---------------------------------------------------------------

def test_check6_parallel_faces_pass():
    built(box())


def test_check6_a_face_0_3_degrees_off_passes():
    m = new()
    # 0.3 degrees on a 10 m wall moves the far end 51 mm (not steady), so a short wall: 1 mm
    assert isinstance(m.add_wall(wall((0, 0), (0.5, 0), swing=0.3)), Accepted)


def test_check6_refuses_faces_2_degrees_apart():
    r = refuse(new(), add(wall((0, 0), (10, 0), swing=2.0)), "faces-parallel")
    assert r.numbers["angle_deg"] == pytest.approx(2.0, abs=0.01)


UNEVEN = "Slightly uneven"


def tapered(t0, t1, y=0.0, **more):
    """A wall 10 m long, cut square: exactly t0 thick at one end and t1 at the other."""
    return WallIn(**{"storey": "00", "face_a": ((0, y), (10, y)), "face_b": ((0, y + t0), (10, y + t1)), "external": True, "source": SRC, "basis": Basis.SCALED, **more})


def test_check6_refuses_a_tapered_wall():
    # 300 mm at one end, 340 mm at the other: 0.23 degrees, under the angle tolerance, but 12% of the average
    r = refuse(new(), add(tapered(0.30, 0.34)), "faces-parallel")
    assert r.numbers["thickness_start"] == pytest.approx(0.30, abs=0.001)
    assert r.numbers["thickness_end"] == pytest.approx(0.34, abs=0.001)


def test_check6_a_wall_4_mm_uneven_is_steady_and_nothing_is_asked():
    m = built([tapered(0.298, 0.302)])
    assert m.walls["W1"].basis is Basis.SCALED and m.walls["W1"].question is None and not m.questions


@pytest.mark.parametrize(("t0", "t1"), [(0.297, 0.303), (0.0955, 0.105), (0.4878, 0.5122), (0.4872, 0.5128), (0.951, 1.049)])      # 6 mm; 9.5%; 24.4 and 25.6 mm on a thick wall; 98 mm on the thickest
def test_check6_a_slightly_uneven_wall_is_held_at_its_average_as_assumed_with_a_question(t0, t1):
    m = built([tapered(t0, t1, external=False, height=M27, status="existing")])
    w = m.walls["W1"]
    assert w.thickness == pytest.approx((t0 + t1) / 2, abs=1e-6) and w.basis is Basis.ASSUMED
    assert w.thickness_value.basis is Basis.ASSUMED and w.thickness_value.question == w.question
    [q] = m.questions.values()
    assert q.id == w.question and UNEVEN in q.cause and q.elements == ("W1",)


@pytest.mark.parametrize(("t0", "t1"), [(0.0945, 0.105), (0.2835, 0.3165), (0.474, 0.526)])       # 10.5%; 11%; 10.4% of a thick wall
def test_check6_refuses_a_wall_more_uneven_than_that_and_asks_nothing(t0, t1):
    refuse(new(), add(tapered(t0, t1, external=False, height=M27, status="existing")), "faces-parallel")


def ends(length, t0, t1):
    """An old outside wall this long, t0 thick at one end and t1 at the other."""
    return WallIn("00", ((0, 0), (length, 0)), ((0, t0), (length, t1)), True, SRC, Basis.SCALED, height=M27, status="existing")


@pytest.mark.parametrize(("length", "t0", "t1", "basis"), [
    (0.27, 0.298, 0.302, Basis.SCALED),                       # 4 mm, 0.85 degrees: steady
    (0.27, 0.2974, 0.3026, Basis.ASSUMED), (0.9, 0.2955, 0.3045, Basis.ASSUMED), (4, 0.2865, 0.3135, Basis.ASSUMED), (4, 0.579, 0.621, Basis.ASSUMED)])      # 5.2 mm; 3%; 9%; 7% at 0.6 degrees
def test_check6_the_ends_alone_say_how_even_a_wall_is_short_or_long(length, t0, t1, basis):
    """W1.520: no angle and no cap in mm. A short wall leans more for the same few millimetres."""
    m = built([ends(length, t0, t1)])
    w = m.walls["W1"]
    assert (w.basis, len(m.questions)) == (basis, basis is Basis.ASSUMED) and w.thickness == pytest.approx((t0 + t1) / 2)


@pytest.mark.parametrize(("length", "t0", "t1"), [(5, 0.2835, 0.3165), (2, 0.15, 0.19), (0.3, 0.25, 0.3), (5, 0.3, -0.3), (5, -0.3, 0.3), (0.5, 0.06, -0.06), (3, 0.0, 0.1)])
def test_check6_two_lines_that_are_no_wall_are_refused(length, t0, t1):
    """W1.520: a wedge; lines of two walls; a window reveal's splay; lines that cross, as thick at both ends but for the side; lines that touch."""
    r = refuse(new(), add(ends(length, t0, t1)), "faces-parallel")
    assert ("cross" in r.message) is (t0 * t1 < 0)


def test_check6_one_question_a_storey_names_its_uneven_walls():
    m = built([tapered(0.297, 0.303), tapered(0.297, 0.303, 5.0), tapered(0.297, 0.303, storey="01")])
    assert [(q.storey, q.elements) for q in m.questions.values()] == [("00", ("W1", "W2")), ("01", ("W3",))]


def test_check6_an_uneven_wall_refused_by_another_check_leaves_no_question():
    refuse(built([wall((5, -2), (5, 2))]), add(tapered(0.297, 0.303)), "no-crossing")


def test_check6_a_question_the_wall_came_with_stays_and_names_it():
    m = new()
    q = m.ask("wall line through an opening", "00", ("G1",)).id
    m.add_wall(tapered(0.297, 0.303, basis=Basis.ASSUMED, question=q))
    assert m.questions[q].elements == ("G1", "W1") and UNEVEN in m.questions[m.walls["W1"].question].cause


def test_check6_a_question_id_nobody_asked_is_no_matter_on_an_uneven_wall_either():
    [w] = built([tapered(0.297, 0.303, question="Q99")]).walls.values()
    assert (w.basis, w.question) == (Basis.ASSUMED, "Q1")


def test_check6_the_doubt_comes_back_when_a_held_wall_is_offered_to_another_bim_model():
    w = built([tapered(0.297, 0.303)]).walls["W1"]
    m = new()
    assert m.add_wall(WallIn("00", w.face_a, w.face_b, True, SRC, Basis.SCALED)).accepted
    assert m.walls["W1"].basis is Basis.ASSUMED and len(m.questions) == 1


def test_check6_the_areas_of_an_uneven_wall_and_of_the_wall_less_its_door_are_assumed():
    m = built([tapered(0.297, 0.303)])
    door = m.add_opening(OpeningIn("W1", "door", *(Value(v, Basis.DIMENSIONED) for v in (2.0, 0.0, 0.9, 2.1)), SRC))
    assert door.accepted, door
    areas, q = qty.wall_areas(m, "W1"), m.walls["W1"].question
    assert all((v.basis, v.question) == (Basis.ASSUMED, q) for v in (*areas.gross, *areas.net))
    assert m.openings["O1"].width.basis is Basis.DIMENSIONED                                      # the door's own printed size is no weaker


# ---- check 2: thickness 100 to 600 mm ------------------------------------------------------------------------

@pytest.mark.parametrize("t", [0.100, 0.215, 0.600])
def test_check2_thickness_in_range_passes(t):
    assert isinstance(new().add_wall(wall((0, 0), (10, 0), t=t)), Accepted)


@pytest.mark.parametrize("t", [0.050, 0.099, 0.601, 0.900])
def test_check2_refuses_thickness_out_of_range(t):
    r = refuse(new(), add(wall((0, 0), (10, 0), t=t)), "thickness")
    assert r.numbers["thickness"] == pytest.approx(t)
    assert r.numbers["min"] == 0.100 and r.numbers["max"] == 0.600


def thin(t, step=0.0005, y=0.0, **more):
    """An inside wall `t` thick, on a sheet whose lines are drawn on a grid of `step` metres."""
    return WallIn(**{**wall((0, y), (10, y), t=t, external=False, height=M27).__dict__, "status": "existing", "grid_step": step, **more})


@pytest.mark.parametrize(("t", "step"), [(0.0497, 0.0005), (0.0495, 0.0005), (0.047, 0.004), (1.5003, 0.0005)])
def test_check2_a_wall_outside_its_range_by_the_grid_of_its_sheet_is_held_as_assumed_with_a_question(t, step):
    m = built([thin(t, step)])                                # W1.354: under the least and over the most
    w = m.walls["W1"]
    assert w.thickness == pytest.approx(t, abs=1e-9) and w.basis is w.thickness_value.basis is Basis.ASSUMED and w.grid_step == step
    [q] = m.questions.values()
    assert q.id == w.question and UNEVEN in q.cause and q.elements == ("W1",)


@pytest.mark.parametrize(("t", "step"), [(0.0497, None), (0.0494, 0.0005), (0.0444, 0.050), (1.5006, 0.0005), (1.5056, 0.050)])   # no step; more than a step; more than the cap
def test_check2_refuses_a_wall_further_outside_than_the_grid_or_than_5_mm(t, step):
    r = refuse(new(), add(thin(t, step)), "thickness")
    assert (r.numbers["min"], r.numbers["max"]) == (0.050, 1.500)


@pytest.mark.parametrize("t", [0.0500, 0.0503, 0.300, 1.000])
def test_check2_a_wall_inside_its_range_is_as_sure_as_before_whatever_the_grid(t):
    m = built([thin(t, 0.004)])
    assert m.walls["W1"].basis is Basis.SCALED and not m.questions


@pytest.mark.parametrize(("t", "step", "assumed"), [(0.097, 0.005, True), (0.0995, 0.0005, True), (0.097, None, False), (0.094, 0.005, False), (0.100, 0.005, False),
                                                    (1.0003, 0.0005, True), (1.0003, None, False), (1.006, 0.005, False)])
def test_check2_a_wall_at_the_limit_by_its_grid_stays_assumed_where_the_wider_range_would_take_it(t, step, assumed):
    """W1.578: an outside wall whose status is asked about. Until then it was held so, and only what was refused is new."""
    m = BimModel()
    m.add_storey(StoreyIn("00", *[Value(None, Basis.MISSING, m.ask("no level", "00", ("00",)).id)] * 2, SRC))
    q, high = m.ask("is all of this new work?", "00", ("00",)).id, Value(None, Basis.MISSING, m.ask("no height", "00", ("00",)).id)
    assert isinstance(m.add_wall(WallIn(**{**wall((0, 0), (10, 0), t=t, height=high).__dict__, "status": None, "status_question": q, "grid_step": step})), Accepted)
    w = m.walls["W1"]
    assert (w.basis is Basis.ASSUMED) is assumed is (UNEVEN in (m.questions[w.question].cause if w.question else ""))


def test_check2_a_printed_thickness_is_not_measured_so_the_grid_helps_it_not():
    refuse(new(), add(thin(0.050, 0.004, thickness=Value(0.048, Basis.DIMENSIONED))), "thickness")


def test_check2_one_question_a_storey_for_a_wall_in_the_grid_and_an_uneven_one():
    m = built([thin(0.0497), tapered(0.297, 0.303, 5.0)])
    assert [q.elements for q in m.questions.values()] == [("W1", "W2")]


def test_check2_the_doubt_comes_back_when_the_wall_is_offered_again_with_its_grid_and_not_without():
    w = built([thin(0.0497)]).walls["W1"]
    again = WallIn("00", w.face_a, w.face_b, False, SRC, Basis.SCALED, height=M27, status="existing", grid_step=w.grid_step)
    assert built([again]).walls["W1"].basis is Basis.ASSUMED
    refuse(new(), add(replace(again, grid_step=None)), "thickness")


@pytest.mark.parametrize("step", [0.0, -0.001, float("nan"), float("inf")])
def test_check2_a_grid_step_that_is_none_is_refused(step):
    refuse(new(), add(thin(0.0497, step)), "bad-geometry")


@pytest.mark.parametrize(("external", "new"), [(True, (0.100, 0.600)), (False, (0.050, 0.600))])
def test_check2_a_wall_whose_status_is_asked_about_may_be_as_thick_as_an_old_one(external, new):
    m = BimModel()                                            # W1.299: it may turn out to be an old one
    m.add_storey(StoreyIn("00", *[Value(None, Basis.MISSING, m.ask("no level", "00", ("00",)).id)] * 2, SRC))
    q, high = m.ask("is all of this new work?", "00", ("00",)).id, Value(None, Basis.MISSING, m.ask("no height", "00", ("00",)).id)
    typed_ = None if external else m.ask("no type", "00", ("00",)).id
    def offered(t, y, question=q, status=None):
        return WallIn(**{**wall((0, y), (10, y), t=t, external=external, height=high).__dict__, "status": status, "status_question": question, "type_question": typed_})
    for n, t in enumerate((0.050, new[0], 0.700, 1.000)):
        assert isinstance(m.add_wall(offered(t, 5.0 * n)), Accepted)
    for t in (0.049, 1.501):                                  # as thin as an old one too (W1.578): the list asks about it
        r = refuse(m, add(offered(t, 30)), "thickness")
        assert (r.numbers["min"], r.numbers["max"]) == (0.050, 1.500)
    r = refuse(m, add(offered(0.7, 30, status="new")), "thickness")                      # said to be new: a question beside it changes nothing
    assert (r.numbers["min"], r.numbers["max"]) == new
    if external:                                              # nobody asked, or a question the BIM model does not hold: as a new one, so the first reader is as it was
        for question in (None, "Q99"):
            assert refuse(m, add(offered(0.7, 30, question=question)), "thickness").numbers["max"] == 0.600


# ---- check 3: measured length = printed dimension within 1% --------------------------------------------------

@pytest.mark.parametrize("printed", [10.0, 10.09, 9.91])
def test_check3_printed_length_within_1_percent_passes(printed):
    assert isinstance(new().add_wall(wall((0, 0), (10, 0), printed=printed)), Accepted)


def test_check3_no_printed_length_is_not_checked():
    assert isinstance(new().add_wall(wall((0, 0), (10, 0), printed=None)), Accepted)


@pytest.mark.parametrize("printed", [10.2, 9.8, 12.0])
def test_check3_refuses_a_length_off_the_printed_dimension(printed):
    r = refuse(new(), add(wall((0, 0), (10, 0), printed=printed)), "printed-length")
    assert r.numbers["measured"] == pytest.approx(10.0)
    assert r.numbers["printed"] == pytest.approx(printed)
    assert r.numbers["diff_pct"] == pytest.approx(abs(10.0 - printed) / printed * 100)


def test_check3_refuses_a_printed_length_not_above_zero():
    refuse(new(), add(wall((0, 0), (10, 0), printed=0.0)), "bad-geometry")


# ---- check 4: no crossing or overlap -------------------------------------------------------------------------

def test_check4_corner_joins_pass():
    built(box())


def test_check4_a_t_join_passes():
    m = built(box())
    assert isinstance(m.add_wall(inside((5, 0), (5, 8), t=0.1)), Accepted)


def test_check4_walls_on_another_storey_do_not_clash():
    m = built(box())
    assert isinstance(m.add_wall(wall((0, 0), (10, 0), storey="01")), Accepted)


def test_check4_refuses_a_wall_crossing_another():
    m = built(box())
    r = refuse(m, add(inside((5, -2), (5, 3), t=T)), "no-crossing")
    assert r.numbers["x"] == pytest.approx(5.0) and r.numbers["y"] == pytest.approx(0.0)
    assert r.nearby[0] == "W1"


def test_check4_refuses_an_end_15_mm_past_the_other_axis():
    m = built(box())
    r = refuse(m, add(inside((5, -0.015), (5, 4), t=0.1)), "no-crossing")
    assert r.numbers["y"] == pytest.approx(0.0, abs=1e-9)


def test_check4_refuses_the_same_wall_twice():
    m = built(box())
    r = refuse(m, add(box()[0]), "no-crossing")
    assert r.nearby[0] == "W1"
    assert r.numbers["gap"] == pytest.approx(0.0, abs=1e-9)
    assert r.numbers["overlap"] == pytest.approx(10.0)


def test_check4_refuses_a_parallel_wall_lying_on_another():
    m = built(box())
    r = refuse(m, add(inside((2, 0.1), (6, 0.1), t=0.2)), "no-crossing")
    assert r.numbers["gap"] == pytest.approx(0.1)
    assert r.numbers["overlap"] == pytest.approx(4.0)


def test_check4_a_parallel_wall_just_clear_passes():
    m = built(box())
    # axes 0.30 apart; half thicknesses 0.15 + 0.10 = 0.25: clear
    assert isinstance(m.add_wall(inside((2, 0.30), (6, 0.30), t=0.2)), Accepted)


def test_check4_refuses_a_wall_running_on_along_another():
    m = built(box()[:1])
    r = refuse(m, add(wall((8, 0), (14, 0))), "no-crossing")
    assert r.numbers["overlap"] == pytest.approx(2.0)


# ---- check 7: chain dimensions sum to the overall -----------------------------------------------------------

def test_check7_chain_that_sums_passes():
    m = new()
    r = m.add_dimensions(dims(10.0, (3.0, 4.0, 3.0)))
    assert isinstance(r, Accepted) and r.id == "D1"
    assert m.dimensions["D1"].overall.number == 10.0


def test_check7_rounding_of_1_mm_per_part_passes():
    d = dims(10.0, (3.001, 4.001, 3.001))
    assert isinstance(new().add_dimensions(d), Accepted)


@pytest.mark.parametrize("overall,chain", [(10.5, (3.0, 4.0, 3.0)), (10.0, (3.0, 4.0, 3.004)), (8.0, (4.0, 4.1))])
def test_check7_refuses_a_chain_that_does_not_sum(overall, chain):
    d = dims(overall, chain)
    r = refuse(new(), lambda m: m.add_dimensions(d), "chain-sum")
    assert r.numbers["chain_sum"] == pytest.approx(sum(chain))
    assert r.numbers["overall"] == pytest.approx(overall)
    assert r.numbers["diff"] == pytest.approx(sum(chain) - overall)


def test_check7_walls_and_dimensions_number_apart():
    m = built(box()[:1])
    r = m.add_dimensions(dims(10.0, (5.0, 5.0)))
    assert r.id == "D1"
    assert m.add_wall(box()[1]).id == "W2"


# ---- check 1: external walls close -------------------------------------------------------------------------

def test_check1_a_closed_box_passes():
    m = built(box())
    r = m.close_storey("00")
    assert isinstance(r, Accepted) and r.id == "00"
    assert m.is_closed("00")


def test_check1_an_l_shaped_house_passes():
    pts = [(0, 0), (12, 0), (12, 5), (6, 5), (6, 9), (0, 9)]
    m = built([wall(pts[i], pts[(i + 1) % 6]) for i in range(6)])
    assert isinstance(m.close_storey("00"), Accepted)


def test_check1_internal_walls_are_not_in_the_loop():
    m = built(box() + [inside((5, 0), (5, 8), t=0.1)])
    assert isinstance(m.close_storey("00"), Accepted)


def test_check1_refuses_an_open_u():
    m = built(box()[:3])
    r = refuse(m, lambda mm: mm.close_storey("00"), "walls-close")
    assert (r.numbers["x"], r.numbers["y"]) in {(0.0, 0.0), (0.0, 8.0)}
    assert r.numbers["gap"] == pytest.approx(8.0)


def test_check1_refuses_a_gap_of_200_mm():
    walls = box()
    walls[3] = wall((0, 8), (0, 0.2))
    m = built(walls)
    r = refuse(m, lambda mm: mm.close_storey("00"), "walls-close")
    assert r.numbers["gap"] == pytest.approx(0.2)
    assert set(r.nearby) >= {"W1", "W4"}


def test_check1_a_gap_of_8_mm_passes():
    walls = box()
    walls[3] = wall((0, 8), (0, 0.008))
    assert isinstance(built(walls).close_storey("00"), Accepted)


def test_check1_refuses_two_walls():
    m = built([wall((0, 0), (10, 0)), wall((10, 0), (0, 0.5))])
    r = refuse(m, lambda mm: mm.close_storey("00"), "walls-close")
    assert r.numbers["walls"] == 2


def test_check1_refuses_two_separate_loops():
    m = built(box() + box(origin=(20.0, 0.0)))
    r = refuse(m, lambda mm: mm.close_storey("00"), "walls-close")
    assert r.numbers["loops"] == 2


def test_check1_refuses_an_external_spur():
    m = built(box() + [wall((10, 4), (14, 4))])
    r = refuse(m, lambda mm: mm.close_storey("00"), "walls-close")
    assert r.numbers["x"] == pytest.approx(14.0) or r.numbers["x"] == pytest.approx(10.0)


def test_check1_refuses_three_ends_at_one_corner():
    m = built(box() + [wall((0, 0), (10, 8))])
    r = refuse(m, lambda mm: mm.close_storey("00"), "walls-close")
    assert r.numbers["ends_met"] == 2


def test_check1_refuses_a_storey_with_no_external_walls():
    m = built([inside((0, 0), (10, 0), t=T)])
    r = refuse(m, lambda mm: mm.close_storey("00"), "walls-close")
    assert r.numbers["walls"] == 0


# ---- check 5: footprint area 10 to 2,000 m2 ----------------------------------------------------------------

def test_check5_area_is_recorded_on_close():
    m = built(box())
    m.close_storey("00")
    assert m.footprint_area("00") == pytest.approx(80.0)


@pytest.mark.parametrize("w,d", [(2.5, 4.0), (40.0, 50.0)])
def test_check5_area_at_the_limits_passes(w, d):
    assert isinstance(built(box(w, d)).close_storey("00"), Accepted)


@pytest.mark.parametrize("w,d", [(2.0, 2.0), (3.0, 3.0), (50.0, 50.0), (100.0, 25.0)])
def test_check5_refuses_an_area_out_of_range(w, d):
    m = built(box(w, d))
    r = refuse(m, lambda mm: mm.close_storey("00"), "footprint-area")
    assert r.numbers["area"] == pytest.approx(w * d)
    assert r.numbers["min"] == 10.0 and r.numbers["max"] == 2000.0
    assert not m.is_closed("00")


def test_check5_the_loop_direction_does_not_matter():
    c = [(0, 0), (0, 8), (10, 8), (10, 0)]
    m = built([wall(c[i], c[(i + 1) % 4]) for i in range(4)])
    assert isinstance(m.close_storey("00"), Accepted)
    assert m.footprint_area("00") == pytest.approx(80.0)


def test_check5_walls_added_head_to_head_still_close():
    c = [(0, 0), (10, 0), (10, 8), (0, 8)]
    walls = [wall(c[0], c[1]), wall(c[2], c[1]), wall(c[2], c[3]), wall(c[0], c[3])]
    m = built(walls)
    assert isinstance(m.close_storey("00"), Accepted)
    assert m.footprint_area("00") == pytest.approx(80.0)


# ---- basis on every number, basis-unanswered, grouped questions (part B, ADR 0097) --------------------------

def test_basis_the_list_is_fixed():
    assert [b.value for b in Basis] == ["dimensioned", "scaled", "calculated", "schedule", "inferred", "read by eye",
                                        "said by the estimator", "assumed", "missing"]


@pytest.mark.parametrize("basis", [Basis.DIMENSIONED, Basis.SCALED, Basis.CALCULATED, Basis.SCHEDULE, Basis.INFERRED])
def test_basis_answered_bases_need_no_question(basis):
    m = new()
    assert isinstance(m.add_wall(wall((0, 0), (10, 0), basis=basis)), Accepted)
    assert m.walls["W1"].basis is basis and m.walls["W1"].question is None


def test_basis_is_kept_on_the_wall_and_its_printed_length():
    m = built([wall((0, 0), (10, 0), printed=10.0)])
    w = m.walls["W1"]
    assert w.basis is Basis.SCALED
    assert w.printed_length == Value(10.0, Basis.DIMENSIONED)


def test_basis_refuses_assumed_faces_without_a_question():
    r = refuse(new(), add(wall((0, 0), (10, 0), basis=Basis.ASSUMED)), "basis-unanswered")
    assert "wall's faces" in r.message


def test_basis_refuses_a_question_id_that_was_never_asked():
    r = refuse(new(), add(wall((0, 0), (10, 0), basis=Basis.ASSUMED, question="Q9")), "basis-unanswered")
    assert "Q9" in r.message


def test_basis_assumed_faces_with_an_asked_question_pass():
    m = new()
    q = m.ask("wall face hidden by a hatch", "00", ("C3",)).id
    assert isinstance(m.add_wall(wall((0, 0), (10, 0), basis=Basis.ASSUMED, question=q)), Accepted)
    assert m.walls["W1"].question == "Q1"


def test_basis_refuses_faces_marked_missing():
    refuse(new(), add(wall((0, 0), (10, 0), basis=Basis.MISSING, question=None)), "bad-geometry")


def _printed(v: Value):
    w = wall((0, 0), (10, 0))
    return WallIn(storey=w.storey, face_a=w.face_a, face_b=w.face_b, external=True, source=SRC, basis=Basis.SCALED,
                  printed_length=v)


def test_basis_refuses_a_missing_printed_length_without_a_question():
    refuse(new(), add(_printed(Value(None, Basis.MISSING))), "basis-unanswered")


def test_basis_a_missing_printed_length_with_a_question_passes_and_check3_does_not_run():
    m = new()
    q = m.ask("no printed dimension", "00", ("C1",)).id
    assert isinstance(m.add_wall(_printed(Value(None, Basis.MISSING, q))), Accepted)


def test_basis_refuses_an_assumed_printed_length_without_a_question():
    refuse(new(), add(_printed(Value(10.0, Basis.ASSUMED))), "basis-unanswered")


def test_basis_refuses_a_missing_value_with_a_number():
    m = new()
    q = m.ask("no printed dimension", "00", ("C1",)).id
    refuse(m, add(_printed(Value(10.0, Basis.MISSING, q))), "bad-geometry")


@pytest.mark.parametrize("number", [None, math.nan, math.inf])
def test_basis_refuses_an_answered_value_without_a_finite_number(number):
    refuse(new(), add(_printed(Value(number, Basis.DIMENSIONED))), "bad-geometry")


def test_basis_refuses_a_chain_part_assumed_without_a_question():
    d = DimensionString(storey="00", overall=Value(10.0, Basis.DIMENSIONED),
                        chain=(Value(5.0, Basis.DIMENSIONED), Value(5.0, Basis.ASSUMED)), source=SRC)
    r = refuse(new(), lambda m: m.add_dimensions(d), "basis-unanswered")
    assert "chain part 2" in r.message


def test_basis_a_missing_chain_part_with_a_question_passes_and_check7_waits():
    m = new()
    q = m.ask("chain part not legible", "00", ("C8",)).id
    d = DimensionString(storey="00", overall=Value(10.0, Basis.DIMENSIONED),
                        chain=(Value(3.0, Basis.DIMENSIONED), Value(None, Basis.MISSING, q)), source=SRC)
    assert isinstance(m.add_dimensions(d), Accepted)


def test_basis_refuses_an_overall_missing_without_a_question():
    d = DimensionString(storey="00", overall=Value(None, Basis.MISSING),
                        chain=(Value(5.0, Basis.DIMENSIONED), Value(5.0, Basis.DIMENSIONED)), source=SRC)
    refuse(new(), lambda m: m.add_dimensions(d), "basis-unanswered")


def test_questions_one_per_cause_and_storey_listing_ids():
    m = new()
    assert m.ask("no storey height", "00", ("W1", "W2")).id == "Q1"
    assert m.ask("no storey height", "00", ("W2", "W3")).id == "Q1"
    assert m.questions["Q1"].elements == ("W1", "W2", "W3")
    assert m.ask("no storey height", "01", ("W9",)).id == "Q2"
    assert m.ask("wall not resolved", "00", ("C4",)).id == "Q3"
    assert m.questions["Q2"].storey == "01" and m.questions["Q3"].cause == "wall not resolved"


def test_questions_repeated_ids_are_listed_once():
    m = new()
    m.ask("no storey height", "00", ("W1", "W1", "W2"))
    assert m.questions["Q1"].elements == ("W1", "W2")


@pytest.mark.parametrize("cause,storey,ids", [("", "00", ("W1",)), (" ", "00", ()), ("x", "", ("W1",)),
                                              ("x", "00", ("W1", " "))])
def test_questions_refuse_a_blank_cause_storey_or_id(cause, storey, ids):
    refuse(new(), lambda m: m.ask(cause, storey, ids), "bad-question")


def test_questions_can_be_asked_on_a_closed_storey():
    m = built(box())
    m.close_storey("00")
    assert isinstance(m.ask("no storey height", "00", tuple(m.walls)), Accepted)


def test_questions_are_part_of_the_state():
    m = new()
    before = m.snapshot()
    m.ask("no storey height", "00", ("W1",))
    assert m.snapshot() != before


def test_questions_a_refused_add_leaves_its_question_unchanged():
    m = new()
    q = m.ask("wall face hidden", "00", ("C3",)).id
    refuse(m, add(wall((0, 0), (10, 0), t=0.05, basis=Basis.ASSUMED, question=q)), "thickness")
    assert m.questions[q].elements == ("C3",)


# ---- storeys (W1.207): added first, height 2.0 to 6.0 m, they stack -----------------------------------------

def test_storey_added_answers_its_name_and_is_kept():
    m = BimModel()
    r = m.add_storey(storey("00", 0.0, 2.7))
    assert isinstance(r, Accepted) and r.id == "00"
    assert m.storeys["00"].height == Value(2.7, Basis.DIMENSIONED)
    assert m.storeys["00"].floor_level == Value(0.0, Basis.DIMENSIONED)


def test_storey_refuses_a_wall_on_a_storey_not_added():
    refuse(new(), add(wall((0, 0), (10, 0), storey="02")), "storey-unknown")
    refuse(BimModel(), add(wall((0, 0), (10, 0))), "storey-unknown")


def test_storey_refuses_dimensions_on_a_storey_not_added():
    d = dims(10.0, (5.0, 5.0), storey="02")
    refuse(new(), lambda m: m.add_dimensions(d), "storey-unknown")


def test_storey_refuses_the_same_name_twice():
    refuse(new(), lambda m: m.add_storey(storey("00", 10.0)), "storey-twice")


def test_storey_refuses_a_blank_name_or_no_source():
    refuse(BimModel(), lambda m: m.add_storey(storey(" ")), "bad-geometry")
    refuse(BimModel(), lambda m: m.add_storey(storey(source=Source("A-100", 0, "x"))), "source-missing")


@pytest.mark.parametrize("h", [2.0, 2.4, 3.0, 6.0])
def test_storey_height_in_range_passes(h):
    assert isinstance(BimModel().add_storey(storey(height=h)), Accepted)


@pytest.mark.parametrize("h", [0.0, -2.7, 1.99, 6.01, 27.0, 2700.0])
def test_storey_refuses_a_height_out_of_range(h):
    r = refuse(BimModel(), lambda m: m.add_storey(storey(height=h)), "storey-height")
    assert r.numbers == {"height": h, "min": 2.0, "max": 6.0}


def test_storey_refuses_a_height_that_is_not_finite():
    refuse(BimModel(), lambda m: m.add_storey(storey(height=math.inf)), "bad-geometry")


def test_storey_stacked_floors_pass_in_any_order():
    m = BimModel()
    for s in (storey("01", 2.7), storey("00", 0.0), storey("-1", -2.5, 2.5), storey("02", 5.4)):
        assert isinstance(m.add_storey(s), Accepted)


def test_storey_a_floor_8_mm_low_passes_and_a_gap_passes():
    m = new()
    assert isinstance(m.add_storey(storey("02", 5.392)), Accepted)
    assert isinstance(m.add_storey(storey("03", 9.0)), Accepted)


def test_storey_refuses_a_floor_inside_the_storey_below():
    r = refuse(new(), lambda m: m.add_storey(storey("02", 5.3)), "storeys-stack")
    assert r.numbers["floor_level"] == pytest.approx(5.3)
    assert r.numbers["below_top"] == pytest.approx(5.4)
    assert r.numbers["overlap"] == pytest.approx(0.1)


def test_storey_refuses_a_storey_whose_height_reaches_into_the_one_above():
    refuse(new(), lambda m: m.add_storey(storey("-1", -2.5, 3.0)), "storeys-stack")


def test_storey_refuses_two_storeys_on_one_floor_level():
    refuse(new(), lambda m: m.add_storey(storey("00b", 0.0)), "storeys-stack")


def test_storey_refuses_an_assumed_height_without_a_question():
    refuse(BimModel(), lambda m: m.add_storey(storey(basis=Basis.ASSUMED)), "basis-unanswered")
    refuse(BimModel(), lambda m: m.add_storey(storey(level_basis=Basis.ASSUMED)), "basis-unanswered")


def test_storey_a_missing_height_with_a_question_passes_and_waits():
    m = BimModel()
    q = m.ask("storey height not read", "00", ("00",)).id
    s = StoreyIn("00", Value(None, Basis.MISSING, q), Value(None, Basis.MISSING, q), SRC)
    assert isinstance(m.add_storey(s), Accepted)
    assert isinstance(m.add_storey(storey("01", 2.7)), Accepted)      # stacking waits for the numbers
    assert isinstance(m.add_wall(wall((0, 0), (10, 0))), Accepted)


def test_storey_refuses_a_missing_height_with_a_number():
    m = BimModel()
    q = m.ask("storey height not read", "00", ("00",)).id
    refuse(m, lambda mm: mm.add_storey(storey(height=2.7, basis=Basis.MISSING, question=q)), "bad-geometry")


def test_storey_is_part_of_the_state():
    m = BimModel()
    s = m.snapshot()
    m.add_storey(storey())
    assert s != m.snapshot()


# ---- a wall's height (W1.207): the storey's, or its own -----------------------------------------------------

def test_height_a_wall_takes_its_storeys_height():
    m = built(box())
    assert qty.wall_height(m, "W1") == Value(2.7, Basis.DIMENSIONED)


def test_height_a_lower_wing_wall_keeps_its_own():
    m = new()
    h = Value(2.4, Basis.SCALED)
    m.add_wall(wall((0, 0), (10, 0), height=h))
    assert m.walls["W1"].height == h and qty.wall_height(m, "W1") == h


@pytest.mark.parametrize("h", [0.0, -1.0, 15.01])
def test_height_refuses_a_wall_height_out_of_range(h):
    r = refuse(new(), add(wall((0, 0), (10, 0), height=Value(h, Basis.SCALED), spans="storeys")), "wall-height")
    assert r.numbers == {"height": h, "min": 0.0, "max": 15.0}


def test_height_a_wall_8_mm_taller_than_its_storey_passes():
    assert isinstance(new().add_wall(wall((0, 0), (10, 0), height=Value(2.708, Basis.SCALED))), Accepted)


def test_height_refuses_a_wall_taller_than_its_storey():
    r = refuse(new(), add(wall((0, 0), (10, 0), height=Value(3.2, Basis.SCALED))), "wall-taller")
    assert r.numbers == {"height": 3.2, "storey_height": 2.7}


@pytest.mark.parametrize("spans", ["storeys", "gable"])
def test_height_a_taller_wall_that_spans_storeys_or_is_a_gable_passes(spans):
    assert isinstance(new().add_wall(wall((0, 0), (10, 0), height=Value(5.4, Basis.SCALED), spans=spans)), Accepted)


def test_height_refuses_spans_that_is_not_a_known_word_or_has_no_height():
    refuse(new(), add(wall((0, 0), (10, 0), height=Value(5.4, Basis.SCALED), spans="tall")), "bad-geometry")
    refuse(new(), add(wall((0, 0), (10, 0), spans="gable")), "bad-geometry")


def test_height_refuses_an_assumed_wall_height_without_a_question():
    refuse(new(), add(wall((0, 0), (10, 0), height=Value(2.4, Basis.ASSUMED))), "basis-unanswered")


def test_height_a_wall_on_a_storey_of_missing_height_is_not_compared():
    m = BimModel()
    q = m.ask("storey height not read", "00", ("00",)).id
    m.add_storey(StoreyIn("00", Value(0.0, Basis.DIMENSIONED), Value(None, Basis.MISSING, q), SRC))
    assert isinstance(m.add_wall(wall((0, 0), (10, 0), height=Value(9.0, Basis.SCALED))), Accepted)


# ---- thickness judged by the AI (W1.207) ---------------------------------------------------------------------

def test_judged_an_assumed_thickness_with_a_question_passes_and_is_kept():
    m = new()
    q = m.ask("thickness judged, not printed", "00", ("C1",)).id
    t = Value(0.3, Basis.ASSUMED, q)
    assert isinstance(m.add_wall(wall((0, 0), (10, 0), thickness=t, judged=True)), Accepted)
    assert m.walls["W1"].thickness_value == t


@pytest.mark.parametrize("basis", [Basis.SCALED, Basis.DIMENSIONED, Basis.INFERRED, Basis.CALCULATED])
def test_judged_refuses_a_judged_thickness_not_assumed(basis):
    refuse(new(), add(wall((0, 0), (10, 0), thickness=Value(0.3, basis), judged=True)), "thickness-judged")


def test_judged_refuses_judged_with_no_thickness_given():
    refuse(new(), add(wall((0, 0), (10, 0), judged=True)), "thickness-judged")


def test_judged_refuses_an_assumed_thickness_without_a_question():
    refuse(new(), add(wall((0, 0), (10, 0), thickness=Value(0.3, Basis.ASSUMED), judged=True)), "basis-unanswered")


def test_judged_a_given_thickness_is_checked_against_100_to_600_mm():
    m = new()
    q = m.ask("thickness judged, not printed", "00", ("C1",)).id
    refuse(m, add(wall((0, 0), (10, 0), thickness=Value(0.8, Basis.ASSUMED, q), judged=True)), "thickness")


def test_judged_no_thickness_given_keeps_the_measured_one_with_the_faces_basis():
    m = built(box()[:1])
    tv = m.walls["W1"].thickness_value
    assert tv.basis is Basis.SCALED and tv.number == pytest.approx(0.3)


# ---- quantities read from the BIM model (W1.207) -------------------------------------------------------------

def test_quantity_face_areas_are_face_length_times_height():
    m = built(box())
    a, b = qty.face_areas(m, "W1")              # (0,0)-(10,0), 300 mm, mitred: faces 10.3 and 9.7 m
    assert sorted([a.number, b.number]) == pytest.approx([9.7 * 2.7, 10.3 * 2.7])
    assert a.basis is Basis.CALCULATED and a.question is None


def test_quantity_face_areas_use_the_walls_own_height():
    m = new()
    m.add_wall(wall((0, 0), (10, 0), height=Value(2.4, Basis.SCALED)))
    a, b = qty.face_areas(m, "W1")
    assert sorted([a.number, b.number]) == pytest.approx([9.7 * 2.4, 10.3 * 2.4])


def test_quantity_face_area_is_missing_while_the_height_is():
    m = BimModel()
    q = m.ask("storey height not read", "00", ("00",)).id
    m.add_storey(StoreyIn("00", Value(0.0, Basis.DIMENSIONED), Value(None, Basis.MISSING, q), SRC))
    m.add_wall(wall((0, 0), (10, 0)))
    a, _ = qty.face_areas(m, "W1")
    assert a == Value(None, Basis.MISSING, q)


def test_quantity_face_area_is_assumed_when_the_height_is():
    m = new()
    q = m.ask("wing height assumed", "00", ("C1",)).id
    m.add_wall(wall((0, 0), (10, 0), height=Value(2.4, Basis.ASSUMED, q)))
    a, b = qty.face_areas(m, "W1")
    assert a.basis is b.basis is Basis.ASSUMED and a.question == b.question == q
    assert sorted([a.number, b.number]) == pytest.approx([9.7 * 2.4, 10.3 * 2.4])


def test_quantity_centre_line_and_outer_girth_of_a_box():
    m = built(box())
    m.close_storey("00")
    assert qty.centre_line(m, "00") == Value(pytest.approx(36.0), Basis.CALCULATED)
    assert qty.outer_girth(m, "00") == Value(pytest.approx(37.2), Basis.CALCULATED)


def test_quantity_outer_girth_either_direction_and_an_l_shape():
    c = [(0, 0), (0, 8), (10, 8), (10, 0)]
    m = built([wall(c[i], c[(i + 1) % 4]) for i in range(4)])
    m.close_storey("00")
    assert qty.outer_girth(m, "00").number == pytest.approx(37.2)
    pts = [(0, 0), (12, 0), (12, 5), (6, 5), (6, 9), (0, 9)]
    m = built([wall(pts[i], pts[(i + 1) % 6]) for i in range(6)])
    m.close_storey("00")
    assert qty.centre_line(m, "00").number == pytest.approx(42.0)
    assert qty.outer_girth(m, "00").number == pytest.approx(43.2)      # 5 corners out, 1 in: 42 + (5 - 1) x 0.3


def test_quantity_outer_girth_with_two_thicknesses_and_a_wall_split_in_two():
    c = [(0, 0), (10, 0), (10, 8), (0, 8)]
    walls = [wall((0, 0), (4, 0), 0.3), wall((4, 0), (10, 0), 0.3), wall(c[1], c[2], 0.3), wall(c[2], c[3], 0.5),
             wall(c[3], c[0], 0.3)]
    m = built(walls)
    m.close_storey("00")
    assert qty.centre_line(m, "00").number == pytest.approx(36.0)
    # outer corners: (-0.15,-0.15), (10.15,-0.15), (10.15,8.25), (-0.15,8.25): 2 x (10.3 + 8.4)
    assert qty.outer_girth(m, "00").number == pytest.approx(37.4)


def test_quantity_girth_is_assumed_when_a_wall_is():
    m = new()
    q = m.ask("wall face hidden", "00", ("C1",)).id
    walls = box()
    walls[0] = wall((0, 0), (10, 0), basis=Basis.ASSUMED, question=q)
    for w in walls:
        m.add_wall(w)
    m.close_storey("00")
    assert qty.outer_girth(m, "00").basis is Basis.ASSUMED and qty.outer_girth(m, "00").question == q


def test_quantity_girth_needs_a_closed_storey():
    with pytest.raises(KeyError):
        qty.outer_girth(built(box()), "00")
    with pytest.raises(KeyError):
        qty.centre_line(built(box()), "00")


@pytest.mark.parametrize("joint_y", [0.0, 0.002, -0.004])
def test_quantity_outer_girth_steps_where_a_straight_run_changes_thickness(joint_y):
    # the front wall in two parts, 300 then 500 mm, joined on the line or a few mm off it: a step, never a far corner
    walls = [wall((0, 0), (4, joint_y), 0.3), wall((4, joint_y), (10, 0), 0.5), wall((10, 0), (10, 8)),
             wall((10, 8), (0, 8)), wall((0, 8), (0, 0))]
    m = built(walls)
    assert isinstance(m.close_storey("00"), Accepted)
    # outer: 4.15 + step 0.1 + 6.15 along the front, 8.4 right, 10.3 back, 8.3 left
    assert qty.outer_girth(m, "00").number == pytest.approx(37.4, abs=0.01)


def test_quantity_a_gable_has_no_rectangle_area():
    m = new()
    m.add_wall(wall((0, 0), (10, 0), height=Value(5.4, Basis.SCALED), spans="gable"))
    with pytest.raises(ValueError, match="gable"):
        qty.face_areas(m, "W1")


def test_quantity_a_wall_spanning_storeys_is_a_rectangle():
    m = new()
    m.add_wall(wall((0, 0), (10, 0), height=Value(5.4, Basis.SCALED), spans="storeys"))
    a, b = qty.face_areas(m, "W1")
    assert sorted([a.number, b.number]) == pytest.approx([9.7 * 5.4, 10.3 * 5.4])


# ---- parts of a building: each part its own stack of storeys (W1.211) --------------------------------------------
# A 10 x 8 m two-storey block (storeys 2.7 m) with a 4 x 3 m one-storey wing on its east side, the wing 3.1 m high:
# taller than the block's ground storey. Ground-floor loop, on the axes:
# (0,0) (10,0) (10,2) (14,2) (14,5) (10,5) (10,8) (0,8).

BLOCK_00 = [((0, 0), (10, 0)), ((10, 0), (10, 2)), ((10, 5), (10, 8)), ((10, 8), (0, 8)), ((0, 8), (0, 0))]
WING_00 = [((10, 2), (14, 2)), ((14, 2), (14, 5)), ((14, 5), (10, 5))]


def wing_storey(level=0.0, height=3.1, name="wing 00", part="wing"):
    return StoreyIn(name, Value(level, Basis.DIMENSIONED), Value(height, Basis.DIMENSIONED), SRC, part)


def block_and_wing(wing=None):
    """The block's storeys 00 and 01 and the wing's storey, with the ground-floor walls of both; nothing closed."""
    m = new()
    assert isinstance(m.add_storey(wing or wing_storey()), Accepted)
    for p, q in BLOCK_00:
        assert isinstance(m.add_wall(wall(p, q)), Accepted)
    for p, q in WING_00:
        assert isinstance(m.add_wall(wall(p, q, storey="wing 00")), Accepted)
    return m


def test_parts_a_storey_of_another_part_may_share_a_floor_level():
    m = new()
    assert m.add_storey(wing_storey()) == Accepted("wing 00")
    assert m.storeys["wing 00"].part == "wing" and m.storeys["00"].part is None


def test_parts_refuses_two_storeys_of_one_named_part_on_one_floor_level():
    m = new()
    m.add_storey(wing_storey())
    r = refuse(m, lambda m: m.add_storey(wing_storey(name="wing 00b")), "storeys-stack")
    assert r.nearby == ("wing 00",)


def test_parts_each_part_stacks_on_its_own():
    m = new()
    for s in (wing_storey(0.0, 3.1), wing_storey(3.1, 3.0, name="wing 01")):
        assert isinstance(m.add_storey(s), Accepted)       # 3.1 m is inside the block's 01, another part: no matter
    refuse(m, lambda m: m.add_storey(wing_storey(6.0, 3.0, name="wing 02")), "storeys-stack")


def test_parts_refuses_a_blank_part_name():
    refuse(BimModel(), lambda m: m.add_storey(wing_storey(part="  ")), "bad-geometry")


def test_parts_a_wall_is_checked_against_its_own_parts_storey():
    m = new()
    m.add_storey(wing_storey())
    tall = Value(3.1, Basis.SCALED)
    assert isinstance(m.add_wall(wall((10, 2), (14, 2), storey="wing 00", height=tall)), Accepted)
    r = refuse(m, lambda m: m.add_wall(wall((0, 0), (10, 0), height=tall)), "wall-taller")
    assert r.numbers == {"height": 3.1, "storey_height": 2.7}


def test_parts_refuses_a_wall_taller_than_its_own_parts_storey():
    m = new()
    m.add_storey(wing_storey())
    r = refuse(m, lambda m: m.add_wall(wall((10, 2), (14, 2), storey="wing 00", height=Value(3.4, Basis.SCALED))),
               "wall-taller")
    assert r.numbers == {"height": 3.4, "storey_height": 3.1}


def test_parts_refuses_a_wall_on_a_storey_of_a_part_not_added():
    refuse(new(), lambda m: m.add_wall(wall((10, 2), (14, 2), storey="wing 00")), "storey-unknown")


def test_parts_one_floor_of_two_parts_closes_as_one_loop():
    m = block_and_wing()
    assert m.close_storey("00", ("wing 00",)) == Accepted("00")
    assert m.is_closed("00") and m.is_closed("wing 00") and not m.is_closed("01")
    assert m.footprint_area("00") == m.footprint_area("wing 00") == pytest.approx(92.0)      # 10 x 8 + 4 x 3
    assert m.loop("00") == m.loop("wing 00") and len(m.loop("00")) == 8
    for name in ("00", "wing 00"):
        assert qty.centre_line(m, name) == Value(pytest.approx(44.0), Basis.CALCULATED)       # 36 + 2 x 4
        assert qty.outer_girth(m, name) == Value(pytest.approx(45.2), Basis.CALCULATED)       # 6 out, 2 in: + 4 x 0.3
    refuse(m, lambda m: m.add_wall(inside((11, 2), (11, 5), storey="wing 00", t=T)), "storey-closed")


def test_parts_the_wing_keeps_its_own_height_in_the_face_areas():
    m = block_and_wing()
    for p, q in ((0, 0), (10, 0)), ((10, 0), (10, 8)), ((10, 8), (0, 8)), ((0, 8), (0, 0)):
        assert isinstance(m.add_wall(wall(p, q, storey="01")), Accepted)
    assert isinstance(m.close_storey("00", ("wing 00",)), Accepted)
    assert isinstance(m.close_storey("01"), Accepted)
    a, b = qty.face_areas(m, "W7")                          # the wing's end wall (14,2)-(14,5): faces 3.3 and 2.7 m
    assert sorted([a.number, b.number]) == pytest.approx([2.7 * 3.1, 3.3 * 3.1])
    both = {s: sum(v.number for w in m.walls.values() if w.storey == s for v in qty.face_areas(m, w.id))
            for s in m.storeys}
    # a wall's two mitred faces add up to twice its axis: block ground 33 m, wing 11 m, first floor 36 m
    assert both == {"00": pytest.approx(2 * 33 * 2.7), "wing 00": pytest.approx(2 * 11 * 3.1),
                    "01": pytest.approx(2 * 36 * 2.7)}
    one_height = 2 * (33 + 11 + 36) * 2.7
    assert sum(both.values()) - one_height == pytest.approx(2 * 11 * 0.4)    # the wing's 11 m, 0.4 m taller
    assert qty.centre_line(m, "01").number == pytest.approx(36.0)


def test_parts_closing_one_part_alone_is_refused_and_leaves_both_open():
    m = block_and_wing()
    r = refuse(m, lambda m: m.close_storey("00"), "walls-close")
    assert (r.numbers["x"], r.numbers["y"]) == (10.0, 2.0)  # the free end where the wing's wall would meet
    assert r.numbers["ends_met"] == 0.0
    assert not m.is_closed("00") and not m.is_closed("wing 00")


def test_parts_refuses_a_close_naming_a_storey_not_added_or_closed():
    refuse(block_and_wing(), lambda m: m.close_storey("00", ("annexe 00",)), "storey-unknown")
    m = block_and_wing()
    m.close_storey("00", ("wing 00",))
    for p, q in ((0, 0), (10, 0)), ((10, 0), (10, 8)), ((10, 8), (0, 8)), ((0, 8), (0, 0)):
        m.add_wall(wall(p, q, storey="01"))
    refuse(m, lambda m: m.close_storey("01", ("wing 00",)), "storey-closed")


def test_parts_refuses_a_close_of_two_storeys_of_one_part_or_one_named_twice():
    r = refuse(block_and_wing(), lambda m: m.close_storey("00", ("01",)), "parts-apart")
    assert r.nearby == ("00", "01")
    refuse(block_and_wing(), lambda m: m.close_storey("00", ("wing 00", "wing 00")), "parts-apart")
    refuse(block_and_wing(), lambda m: m.close_storey("00", ("00",)), "parts-apart")


def test_parts_refuses_a_close_across_floor_levels_that_differ():
    m = block_and_wing(wing_storey(level=0.3))
    r = refuse(m, lambda m: m.close_storey("00", ("wing 00",)), "floor-levels")
    assert r.numbers == {"low": 0.0, "high": 0.3, "diff": pytest.approx(0.3)}
    assert r.nearby == ("00", "wing 00")


def test_parts_floor_levels_8_mm_apart_close_and_a_missing_level_waits():
    m = block_and_wing(wing_storey(level=0.008))
    assert isinstance(m.close_storey("00", ("wing 00",)), Accepted)
    m = new()
    q = m.ask("floor level not read", "wing 00", ("wing 00",)).id
    m.add_storey(StoreyIn("wing 00", Value(None, Basis.MISSING, q), Value(3.1, Basis.DIMENSIONED), SRC, "wing"))
    for p, q_ in BLOCK_00:
        m.add_wall(wall(p, q_))
    for p, q_ in WING_00:
        m.add_wall(wall(p, q_, storey="wing 00"))
    assert isinstance(m.close_storey("00", ("wing 00",)), Accepted)


def test_parts_refuses_a_close_where_a_wall_of_one_part_lies_on_a_wall_of_another():
    m = block_and_wing()
    assert isinstance(m.add_wall(inside((10, 0), (10, 2), storey="wing 00", t=T)), Accepted)
    r = refuse(m, lambda m: m.close_storey("00", ("wing 00",)), "no-crossing")
    assert r.numbers["gap"] == pytest.approx(0.0) and r.numbers["overlap"] == pytest.approx(2.0)


def test_parts_refuses_a_close_with_a_part_that_has_no_wall_in_the_loop():
    m = built(box())                                        # the block's walls close on their own
    m.add_storey(wing_storey())
    r = refuse(m, lambda m: m.close_storey("00", ("wing 00",)), "walls-close")      # the wing has no walls
    assert r.numbers == {"walls": 4.0} and "wing 00" in r.message
    refuse(m, lambda m: m.close_storey("wing 00", ("00",)), "walls-close")          # named first: the same
    assert isinstance(m.add_wall(inside((11, 2), (11, 5), storey="wing 00", t=T)), Accepted)
    refuse(m, lambda m: m.close_storey("00", ("wing 00",)), "walls-close")          # only an internal wall
    assert not m.is_closed("00") and not m.is_closed("wing 00")
    assert m.close_storey("00") == Accepted("00")           # the block alone still closes


def test_parts_a_building_with_no_parts_named_closes_as_before():
    m = built(box())
    assert m.close_storey("00") == Accepted("00")
    assert qty.centre_line(m, "00").number == pytest.approx(36.0)


# ---- openings in walls (W1.216; bim-model.md, "Openings in walls") --------------------------------------------
# The block and wing above, with the block's first floor. Wall ids: W1 (0,0)-(10,0) and W5 (0,8)-(0,0) on 00;
# W7 the wing's end wall (14,2)-(14,5), 3 m long on a 3.1 m storey; W9 (0,0)-(10,0) on 01.

SCHED = Source(drawing="A-600", page=1, how="size from the window and door schedule, place from the plan")


def opening(wall_id="W1", offset=1.0, width=1.2, height=1.2, sill=0.9, *, kind="window", basis=Basis.SCHEDULE,
            question=None, judged=False, shape="rectangle", shape_question=None, source=SCHED,
            offset_value=None, sill_value=None, width_value=None, height_value=None):
    """An opening of schedule sizes, its place scaled off the plan (or another basis for its size)."""
    return OpeningIn(wall=wall_id, kind=kind,
                     offset=offset_value or Value(offset, Basis.SCALED),
                     sill=sill_value or Value(sill, Basis.SCALED),
                     width=width_value or Value(width, basis, question),
                     height=height_value or Value(height, basis, question),
                     source=source, size_judged=judged, shape=shape, shape_question=shape_question)


def door(wall_id="W1", offset=4.0, width=0.9, height=2.1, **kw):
    return opening(wall_id, offset, width, height, 0.0, kind="door", **kw)


def two_storeys_and_wing():
    """block_and_wing plus the block's first-floor walls (W9 to W12); nothing closed."""
    m = block_and_wing()
    for p, q in ((0, 0), (10, 0)), ((10, 0), (10, 8)), ((10, 8), (0, 8)), ((0, 8), (0, 0)):
        assert isinstance(m.add_wall(wall(p, q, storey="01")), Accepted)
    return m


def put(o):
    return lambda m: m.add_opening(o)


def test_opening_accepts_and_numbers_openings_in_order():
    m = two_storeys_and_wing()
    assert m.add_opening(opening()) == Accepted("O1")
    assert m.add_opening(door()) == Accepted("O2")
    assert m.add_opening(opening("W9", 2.0, 1.5)) == Accepted("O3")
    o = m.openings["O2"]
    assert (o.wall, o.storey, o.kind, o.width, o.sill) == ("W1", "00", "door", Value(0.9, Basis.SCHEDULE),
                                                           Value(0.0, Basis.SCALED))
    assert m.openings["O3"].storey == "01" and o.source == SCHED


def test_opening_a_refusal_uses_no_id():
    m = two_storeys_and_wing()
    refuse(m, put(opening("W99")), "wall-unknown")
    assert m.add_opening(opening()) == Accepted("O1")


def test_opening_refuses_no_source():
    m = two_storeys_and_wing()
    refuse(m, put(opening(source=Source("", 1, "read"))), "source-missing")


def test_opening_refuses_a_wall_not_held():
    r = refuse(two_storeys_and_wing(), put(opening("W13")), "wall-unknown")
    assert "W13" in r.message


def test_opening_refuses_a_wall_on_a_closed_storey():
    m = two_storeys_and_wing()
    assert isinstance(m.close_storey("01"), Accepted)
    refuse(m, put(opening("W9")), "storey-closed")
    assert m.add_opening(opening("W1")) == Accepted("O1")          # storey 00 is still open


@pytest.mark.parametrize("o", [
    opening(kind="rooflight"),
    opening(shape="round"),
    opening(width_value=Value(math.inf, Basis.SCHEDULE)),
    opening(height_value=Value(None, Basis.SCHEDULE)),
    opening(sill_value=Value(0.9, Basis.MISSING)),
    opening(offset_value=Value(math.nan, Basis.SCALED)),
])
def test_opening_refuses_a_bad_kind_shape_or_number(o):
    refuse(two_storeys_and_wing(), put(o), "bad-geometry")


def test_opening_refuses_a_judged_size_that_is_not_assumed():
    m = two_storeys_and_wing()
    r = refuse(m, put(opening(judged=True, basis=Basis.SCALED)), "size-judged")
    assert "width" in r.message and r.nearby == ("W1",)
    q = m.ask("opening size judged from a picture", "00", ("C1",)).id
    half = opening(judged=True, width_value=Value(1.2, Basis.ASSUMED, q), height_value=Value(1.2, Basis.SCHEDULE))
    assert "height" in refuse(m, put(half), "size-judged").message


def test_opening_refuses_a_judged_size_with_no_question_and_accepts_it_with_one():
    m = two_storeys_and_wing()
    refuse(m, put(opening(judged=True, basis=Basis.ASSUMED)), "basis-unanswered")
    refuse(m, put(opening(judged=True, basis=Basis.ASSUMED, question="Q9")), "basis-unanswered")
    q = m.ask("opening size judged from a picture", "00", ("C1",)).id
    assert m.add_opening(opening(judged=True, basis=Basis.ASSUMED, question=q)) == Accepted("O1")
    assert qty.opening_area(m, "O1") == Value(pytest.approx(1.44), Basis.ASSUMED, q)


def test_opening_refuses_an_assumed_offset_with_no_question():
    m = two_storeys_and_wing()
    refuse(m, put(opening(offset_value=Value(1.0, Basis.ASSUMED))), "basis-unanswered")


def test_opening_refuses_an_arched_head_with_no_question_held():
    m = two_storeys_and_wing()
    refuse(m, put(door(width=2.4, height=2.4, shape="arched")), "arched-head")
    r = refuse(m, put(door(width=2.4, height=2.4, shape="arched", shape_question="Q7")), "arched-head")
    assert "Q7" in r.message


def test_opening_an_arched_head_is_its_rectangle_assumed_with_its_question():
    m = two_storeys_and_wing()
    q = m.ask("arched head: held as the rectangle to its crown", "00", ("C4",)).id
    assert m.add_opening(door(width=2.4, height=2.4, shape="arched", shape_question=q)) == Accepted("O1")
    assert qty.opening_area(m, "O1") == Value(pytest.approx(5.76), Basis.ASSUMED, q)
    assert qty.opening_perimeter(m, "O1") == Value(pytest.approx(9.6), Basis.ASSUMED, q)
    net_a, _ = qty.wall_areas(m, "W1").net
    assert net_a.basis is Basis.ASSUMED and net_a.question == q


@pytest.mark.parametrize("kw, name", [({"width": 0.0}, "width"), ({"width": -1.2}, "width"),
                                      ({"height": 0.0}, "height"), ({"height": -0.5}, "height")])
def test_opening_refuses_a_width_or_height_not_above_zero(kw, name):
    r = refuse(two_storeys_and_wing(), put(opening(**kw)), "opening-size")
    assert list(r.numbers) == [name]


def test_opening_refuses_one_that_starts_before_the_walls_start():
    r = refuse(two_storeys_and_wing(), put(opening(offset=-0.5)), "opening-in-wall")     # the longer face starts at -0.15
    assert r.numbers == {"offset": -0.5, "width": 1.2, "end": pytest.approx(0.7), "wall_length": pytest.approx(10.0),
                         "reach_from": pytest.approx(-0.15), "reach_to": pytest.approx(10.15)}
    assert r.nearby == ("W1",)


def test_opening_refuses_one_that_runs_past_the_walls_end():
    r = refuse(two_storeys_and_wing(), put(opening(offset=9.5)), "opening-in-wall")       # ends at 10.7; faces to 10.15
    assert r.numbers == {"offset": 9.5, "width": 1.2, "end": pytest.approx(10.7), "wall_length": pytest.approx(10.0),
                         "reach_from": pytest.approx(-0.15), "reach_to": pytest.approx(10.15)}


def test_opening_refuses_a_number_that_cannot_fit_while_the_other_is_missing():
    m = two_storeys_and_wing()
    q = m.ask("opening not fully read", "00", ("C3",)).id
    gone = Value(None, Basis.MISSING, q)
    r = refuse(m, put(opening(offset_value=gone, width=12.0)), "opening-in-wall")           # 12 m in a 10 m wall
    assert r.numbers == {"width": 12.0, "wall_length": pytest.approx(10.0), "reach_from": pytest.approx(-0.15), "reach_to": pytest.approx(10.15)}
    r = refuse(m, put(opening(offset=50.0, width_value=gone)), "opening-in-wall")
    assert r.numbers == {"offset": 50.0, "wall_length": pytest.approx(10.0), "reach_from": pytest.approx(-0.15), "reach_to": pytest.approx(10.15)}
    r = refuse(m, put(opening(sill_value=gone, height=3.0)), "opening-in-height")           # 3.0 m in a 2.7 m wall
    assert r.numbers == {"height": 3.0, "wall_height": 2.7}
    r = refuse(m, put(opening(sill=2.9, height_value=gone)), "opening-in-height")
    assert r.numbers == {"sill": 2.9, "wall_height": 2.7}
    assert isinstance(m.add_opening(opening(offset_value=gone, width=1.2)), Accepted)       # what is there fits


def test_opening_one_exactly_as_long_as_its_wall_is_accepted():
    m = two_storeys_and_wing()                                    # the wing's end wall W7 is 3 m: a sliding door
    assert m.add_opening(door("W7", 0.0, 3.0, 2.4)) == Accepted("O1")


def test_opening_8_mm_over_the_faces_end_fits_and_12_mm_does_not():
    m = two_storeys_and_wing()                                    # W7's longer face runs from -0.15 to 3.15 m
    refuse(m, put(door("W7", 0.0, 3.162, 2.4)), "opening-in-wall")
    refuse(m, put(door("W7", -0.162, 3.0, 2.4)), "opening-in-wall")
    assert isinstance(m.add_opening(door("W7", 0.0, 3.158, 2.4)), Accepted)


# ---- openings on a face that runs past the axis, and walls whose foot is below the floor (W1.219) -------------

def skew_wall(storey="00"):
    """A 10 m wall cut the same way at both ends: face a runs from -0.2 to 9.8 m along the axis, face b from 0.2 to
    10.2 m. Its axis runs (0, 0) to (10, 0); no one face holds the whole axis."""
    return WallIn(storey=storey, face_a=((-0.2, 0.15), (9.8, 0.15)), face_b=((0.2, -0.15), (10.2, -0.15)),
                  external=True, source=SRC, basis=Basis.SCALED)


def test_opening_a_window_that_fills_a_bay_face_longer_than_the_axis_is_accepted():
    m = two_storeys_and_wing()                               # a made-up bay face: W7, axis 3.0 m, longer face 3.3 m
    assert m.add_opening(opening("W7", -0.15, 3.3, 1.5, 0.9)) == Accepted("O1")
    a = qty.wall_areas(m, "W7")                              # faces 3.3 and 2.7 m x 3.1 m; the window is 3.3 x 1.5 m
    assert a.openings.number == pytest.approx(4.95)
    assert sorted(v.number for v in a.deducted) == pytest.approx([2.7 * 1.5, 3.3 * 1.5])   # each face: what lies on it
    assert sorted(v.number for v in a.net) == pytest.approx([2.7 * 1.6, 3.3 * 1.6])


def test_opening_a_wide_door_near_an_outside_corner_fits_the_face_it_is_drawn_on():
    m = two_storeys_and_wing()
    assert isinstance(m.add_opening(door("W7", 2.2, 0.9, 2.1)), Accepted)      # ends at 3.1: past the axis, on the face
    a = qty.wall_areas(m, "W7")                              # the shorter face ends at 2.85: 0.65 m of the door on it
    assert sorted(v.number for v in a.deducted) == pytest.approx([0.65 * 2.1, 0.9 * 2.1])


def test_opening_refuses_one_past_the_end_of_the_longest_face():
    m = two_storeys_and_wing()
    r = refuse(m, put(opening("W7", -0.15, 3.312, 1.5, 0.9)), "opening-in-wall")           # 12 mm wider than the face
    assert r.numbers["reach_from"] == pytest.approx(-0.15) and r.numbers["reach_to"] == pytest.approx(3.15)
    refuse(m, put(door("W7", 2.2, 0.962, 2.1)), "opening-in-wall")                         # ends 12 mm past the face
    refuse(m, put(door("W7", -0.2, 0.9, 2.1)), "opening-in-wall")                          # starts 50 mm before it
    assert isinstance(m.add_opening(opening("W7", -0.15, 3.308, 1.5, 0.9)), Accepted)      # 8 mm over still fits


def test_opening_lies_within_the_axis_or_one_face_whole_not_across_two():
    m = new()
    assert m.add_wall(skew_wall()) == Accepted("W1")
    assert isinstance(m.add_opening(opening(offset=0.0, width=10.0, sill=0.0, height=0.5)), Accepted)   # the axis
    assert isinstance(m.add_opening(opening(offset=-0.2, width=10.0, sill=0.6, height=0.5)), Accepted)  # face a
    assert isinstance(m.add_opening(opening(offset=0.2, width=10.0, sill=1.2, height=0.5)), Accepted)   # face b
    r = refuse(m, put(opening(offset=-0.2, width=10.4, sill=1.8, height=0.5)), "opening-in-wall")       # a's start to b's end
    assert r.numbers["width"] == 10.4 and r.numbers["reach_to"] == pytest.approx(10.2)
    refuse(m, put(opening(offset=-0.1, width=10.2, sill=1.8, height=0.5)), "opening-in-wall")           # in none whole


def test_opening_a_number_alone_is_checked_against_the_faces_while_the_other_is_missing():
    m = two_storeys_and_wing()
    q = m.ask("opening not fully read", "wing 00", ("C3",)).id
    gone = Value(None, Basis.MISSING, q)
    refuse(m, put(opening("W7", width=3.32, offset_value=gone)), "opening-in-wall")        # wider than the longest face
    refuse(m, put(opening("W7", offset=-0.2, width_value=gone)), "opening-in-wall")        # before every face
    refuse(m, put(opening("W7", offset=3.2, width_value=gone)), "opening-in-wall")         # after every face
    assert isinstance(m.add_opening(opening("W7", width=3.3, offset_value=gone)), Accepted)


def garage(foot=0.15, **kw):
    """Storey 00 (floor 0.000, 2.7 m) with one 6 m garage wall whose foot is `foot` below the floor level."""
    m = BimModel()
    assert isinstance(m.add_storey(storey("00", 0.0)), Accepted)
    value = foot if isinstance(foot, Value) or foot is None else Value(foot, Basis.DIMENSIONED)
    assert m.add_wall(wall((0, 0), (6, 0), foot=value, **kw)) == Accepted("W1")
    return m


def test_foot_a_garage_door_below_the_floor_level_is_accepted_and_its_strip_is_wall():
    m = garage()                                             # faces 6.3 and 5.7 m; foot 0.15 m below the floor
    assert m.walls["W1"].foot_below == Value(0.15, Basis.DIMENSIONED)
    assert m.add_opening(door("W1", 1.0, 2.4, 2.25, sill_value=Value(-0.15, Basis.SCALED))) == Accepted("O1")
    assert qty.wall_height(m, "W1").number == 2.7            # the wall's height is still floor to head
    assert qty.face_height(m, "W1") == Value(pytest.approx(2.85), Basis.CALCULATED)
    a = qty.wall_areas(m, "W1")
    assert sorted(v.number for v in a.gross) == pytest.approx([5.7 * 2.85, 6.3 * 2.85])
    assert [v.number for v in a.deducted] == pytest.approx([5.4, 5.4])        # 2.4 x 2.25, all of it on the wall
    assert sorted(v.number for v in a.net) == pytest.approx([5.7 * 2.85 - 5.4, 6.3 * 2.85 - 5.4])
    assert qty.total_wall_areas(m).gross.number == pytest.approx(6.0 * 2.85)


def test_foot_refuses_a_sill_below_the_walls_foot():
    m = garage()
    r = refuse(m, put(door("W1", 1.0, 2.4, 2.25, sill_value=Value(-0.3, Basis.SCALED))), "opening-in-height")
    assert r.numbers == {"sill": -0.3, "wall_foot": -0.15}
    assert isinstance(m.add_opening(door("W1", 1.0, 2.4, 2.25, sill_value=Value(-0.158, Basis.SCALED))), Accepted)


def test_foot_a_wall_with_no_foot_given_still_refuses_a_sill_below_the_floor():
    m = garage(foot=None)
    refuse(m, put(door("W1", 1.0, 2.4, 2.25, sill_value=Value(-0.1, Basis.SCALED))), "opening-in-height")
    assert qty.face_height(m, "W1") == qty.wall_height(m, "W1")              # no foot: the same Value as before
    assert sorted(v.number for v in qty.face_areas(m, "W1")) == pytest.approx([5.7 * 2.7, 6.3 * 2.7])


def test_foot_the_head_is_still_checked_from_the_floor_and_the_height_against_the_whole_face():
    m = garage()
    q = m.ask("door not fully read", "00", ("C1",)).id
    gone = Value(None, Basis.MISSING, q)
    refuse(m, put(door("W1", 1.0, 2.4, 2.9, sill_value=Value(-0.15, Basis.SCALED))), "opening-in-height")  # head 2.75
    r = refuse(m, put(door("W1", 1.0, 2.4, 2.9, sill_value=gone)), "opening-in-height")    # taller than the 2.85 face
    assert r.numbers == {"height": 2.9, "wall_height": 2.7, "wall_foot": -0.15}
    assert isinstance(m.add_opening(door("W1", 1.0, 2.4, 2.8, sill_value=gone)), Accepted)  # fits the face: waits


def test_foot_refuses_an_assumed_foot_with_no_question_and_takes_it_with_one():
    m = BimModel()
    m.add_storey(storey("00", 0.0))
    refuse(m, lambda m: m.add_wall(wall((0, 0), (6, 0), foot=Value(0.15, Basis.ASSUMED))), "basis-unanswered")
    q = m.ask("garage threshold level not printed", "00", ("C1",)).id
    assert isinstance(m.add_wall(wall((0, 0), (6, 0), foot=Value(0.15, Basis.ASSUMED, q))), Accepted)
    assert qty.face_areas(m, "W1")[0] == Value(pytest.approx(6.3 * 2.85), Basis.ASSUMED, q)


def test_foot_refuses_a_wall_with_a_foot_and_no_full_source():
    m = BimModel()
    m.add_storey(storey("00", 0.0))
    bare = Source(drawing="", page=1, how="threshold level read off the section")
    refuse(m, lambda m: m.add_wall(wall((0, 0), (6, 0), foot=Value(0.15, Basis.DIMENSIONED), source=bare)),
           "source-missing")


@pytest.mark.parametrize("foot,rule", [(-0.1, "wall-foot"), (1.2, "wall-foot"), (math.nan, "bad-geometry")])
def test_foot_refuses_a_foot_above_the_floor_deeper_than_1_m_or_not_a_number(foot, rule):
    m = BimModel()
    m.add_storey(storey("00", 0.0))
    refuse(m, lambda m: m.add_wall(wall((0, 0), (6, 0), foot=Value(foot, Basis.DIMENSIONED))), rule)


def test_foot_refuses_a_foot_below_the_floor_where_a_storey_of_its_part_lies_below():
    m = new()                                                # 00 at 0.000 and 01 at 2.700, one part
    r = refuse(m, lambda m: m.add_wall(wall((0, 0), (6, 0), storey="01", foot=Value(0.15, Basis.DIMENSIONED))),
               "wall-foot")
    assert r.numbers == {"foot_below": 0.15}
    assert isinstance(m.add_wall(wall((0, 0), (6, 0), storey="01", foot=Value(0.0, Basis.DIMENSIONED))), Accepted)
    assert isinstance(m.add_storey(wing_storey()), Accepted)                 # the wing is its own part: its lowest
    assert isinstance(m.add_wall(wall((14, 2), (14, 5), storey="wing 00", foot=Value(0.15, Basis.DIMENSIONED))),
                      Accepted)


def test_foot_does_not_change_the_wall_taller_check_or_the_loop():
    m = BimModel()
    m.add_storey(storey("00", 0.0))
    own = Value(2.7, Basis.DIMENSIONED)                      # as tall as its storey, floor to head: fits
    for i, w in enumerate(box()):
        foot = Value(0.15, Basis.DIMENSIONED) if i == 0 else None
        assert isinstance(m.add_wall(WallIn(**{**w.__dict__, "height": own, "foot_below": foot})), Accepted)
    refuse(m, lambda m: m.add_wall(inside((2, 2), (6, 2), t=T, height=Value(2.8, Basis.DIMENSIONED),
                                          foot=Value(0.15, Basis.DIMENSIONED))), "wall-taller")
    assert isinstance(m.close_storey("00"), Accepted)
    assert qty.centre_line(m, "00").number == pytest.approx(36.0)
    assert qty.total_wall_areas(m).gross.number == pytest.approx(36.0 * 2.7 + 10.0 * 0.15)


def test_foot_a_missing_foot_waits_and_the_face_area_is_missing():
    m = BimModel()
    m.add_storey(storey("00", 0.0))
    q = m.ask("garage threshold level not read", "00", ("C1",)).id
    assert isinstance(m.add_wall(wall((0, 0), (6, 0), foot=Value(None, Basis.MISSING, q))), Accepted)
    assert isinstance(m.add_opening(door("W1", 1.0, 2.4, 2.25, sill_value=Value(-0.1, Basis.SCALED))), Accepted)
    assert qty.face_areas(m, "W1")[0] == Value(None, Basis.MISSING, q)
    assert qty.wall_areas(m, "W1").net[0].basis is Basis.MISSING


def test_foot_a_missing_foot_still_refuses_what_fits_no_foot_the_rule_allows():
    m = BimModel()
    m.add_storey(storey("00", 0.0))
    q = m.ask("garage threshold level not read", "00", ("C1",)).id
    gone = Value(None, Basis.MISSING, q)
    assert isinstance(m.add_wall(wall((0, 0), (6, 0), foot=gone)), Accepted)       # 2.7 m high; foot at most 1.0 m
    r = refuse(m, put(door("W1", 1.0, 2.4, 9.0, sill_value=Value(-7.0, Basis.SCALED))), "opening-in-height")
    assert r.numbers == {"sill": -7.0, "wall_foot": -1.0}
    r = refuse(m, put(door("W1", 1.0, 2.4, 9.0, sill_value=gone)), "opening-in-height")    # taller than 2.7 + 1.0
    assert r.numbers == {"height": 9.0, "wall_height": 2.7, "wall_foot": -1.0}
    refuse(m, put(door("W1", 1.0, 2.4, 2.25, sill_value=Value(-1.02, Basis.SCALED))), "opening-in-height")
    assert isinstance(m.add_opening(door("W1", 1.0, 2.4, 3.6, sill_value=Value(-0.95, Basis.SCALED))), Accepted)


def test_opening_refuses_a_sill_below_the_walls_foot():
    r = refuse(two_storeys_and_wing(), put(opening(sill=-0.3)), "opening-in-height")
    assert r.numbers == {"sill": -0.3}


def test_opening_refuses_a_head_above_the_wall_head():
    r = refuse(two_storeys_and_wing(), put(opening(sill=1.6, height=1.2)), "opening-in-height")   # 2.8 on 2.7 m
    assert r.numbers == {"sill": 1.6, "height": 1.2, "head": pytest.approx(2.8), "wall_height": 2.7}


def test_opening_height_is_checked_against_the_walls_own_storey_and_own_height():
    m = two_storeys_and_wing()
    assert isinstance(m.add_opening(opening("W7", 0.2, 1.0, 2.0, 1.0)), Accepted)   # head 3.0 on the wing's 3.1 m
    refuse(m, put(opening("W1", 6.0, 1.0, 2.0, 1.0)), "opening-in-height")          # head 3.0 on the block's 2.7 m
    low = new()
    low.add_wall(wall((0, 0), (10, 0), height=Value(2.2, Basis.SCALED)))            # a wall with its own height
    r = refuse(low, put(door(height=2.3)), "opening-in-height")
    assert r.numbers["wall_height"] == 2.2


def test_opening_a_missing_wall_height_waits():
    m = BimModel()
    q = m.ask("storey height not read", "00", ("00",)).id
    m.add_storey(StoreyIn("00", Value(0.0, Basis.DIMENSIONED), Value(None, Basis.MISSING, q), SRC))
    m.add_wall(wall((0, 0), (10, 0)))
    assert m.add_opening(opening(sill=1.6, height=4.0)) == Accepted("O1")
    refuse(m, put(opening(offset=5.0, sill=-0.3)), "opening-in-height")             # the foot is known all the same
    assert qty.wall_areas(m, "W1").net[0] == Value(None, Basis.MISSING, q)


def test_opening_refuses_the_same_opening_read_twice():
    m = two_storeys_and_wing()
    m.add_opening(opening())
    r = refuse(m, put(opening()), "openings-overlap")
    assert r.numbers == {"overlap_along": pytest.approx(1.2), "overlap_up": pytest.approx(1.2)}
    assert r.nearby == ("O1", "W1")


def test_opening_refuses_two_that_overlap_in_part():
    m = two_storeys_and_wing()
    m.add_opening(opening(offset=1.0, width=1.2))
    r = refuse(m, put(opening(offset=2.0, width=1.2)), "openings-overlap")           # 2.0 to 2.2 shared
    assert r.numbers["overlap_along"] == pytest.approx(0.2)


def test_opening_side_by_side_and_one_above_another_are_accepted():
    m = two_storeys_and_wing()
    assert isinstance(m.add_opening(door(offset=4.0, width=0.9, height=2.1)), Accepted)
    assert isinstance(m.add_opening(door(offset=4.9, width=0.9, height=2.1)), Accepted)      # touching jambs
    assert isinstance(m.add_opening(opening(offset=4.0, width=0.9, height=0.4, sill=2.2)), Accepted)   # a fanlight
    assert isinstance(m.add_opening(opening("W5", 1.0)), Accepted)                           # the same place, another wall


def test_opening_overlap_along_the_wall_refuses_when_a_height_is_not_there():
    m = two_storeys_and_wing()
    q = m.ask("window height not on the schedule", "00", ("C2",)).id
    assert isinstance(m.add_opening(opening(height_value=Value(None, Basis.MISSING, q))), Accepted)
    r = refuse(m, put(opening(offset=1.5, sill=2.0, height=0.5)), "openings-overlap")
    assert "overlap_up" not in r.numbers


def test_opening_quantities_of_a_block_and_wing_by_hand():
    m = two_storeys_and_wing()
    for o in (opening("W1", 1.0, 1.2, 1.2, 0.9),             # window 1.44 m2, round it 4.8 m
              door("W1", 4.0, 0.9, 2.1),                     # door 1.89 m2, 6.0 m
              door("W7", 0.0, 3.0, 2.4),                     # sliding door, the wing's whole end wall: 7.2 m2, 10.8 m
              opening("W9", 2.0, 1.5, 1.2, 0.9)):            # first-floor window 1.8 m2, 5.4 m
        assert isinstance(m.add_opening(o), Accepted)
    assert isinstance(m.close_storey("00", ("wing 00",)), Accepted) and isinstance(m.close_storey("01"), Accepted)
    w1 = qty.wall_areas(m, "W1")                             # faces 10.3 and 9.7 m x 2.7 m, less 3.33 m2
    assert sorted(v.number for v in w1.gross) == pytest.approx([26.19, 27.81])
    assert w1.openings == Value(pytest.approx(3.33), Basis.CALCULATED) and w1.count == 2
    assert sorted(v.number for v in w1.net) == pytest.approx([22.86, 24.48])
    assert w1.sources == (SRC, SCHED)
    assert [v.number for v in w1.deducted] == pytest.approx([3.33, 3.33])     # both openings lie on both faces
    w7 = qty.wall_areas(m, "W7")                             # faces 3.3 and 2.7 m x 3.1 m; the door is 3.0 x 2.4 m
    assert w7.openings.number == pytest.approx(7.2)
    # the mitred inner face is 2.7 m: only 2.7 m of the door lies on it (6.48 m2); all 3.0 m on the outer (7.2 m2)
    assert sorted(v.number for v in w7.deducted) == pytest.approx([6.48, 7.2])
    assert sorted(v.number for v in w7.net) == pytest.approx([2.7 * 3.1 - 6.48, 3.3 * 3.1 - 7.2])     # 1.89, 3.03
    plain = qty.wall_areas(m, "W5")
    assert plain.count == 0 and plain.openings == Value(0, Basis.CALCULATED) and plain.net == plain.gross
    assert plain.deducted == (Value(0, Basis.CALCULATED), Value(0, Basis.CALCULATED))
    assert plain.gross == qty.face_areas(m, "W5")            # the gross figures are the ones of before
    total = qty.total_wall_areas(m)                          # axes: block ground 33 m, wing 11 m, first floor 36 m
    assert total.gross == Value(pytest.approx(33 * 2.7 + 11 * 3.1 + 36 * 2.7), Basis.CALCULATED)      # 220.4
    assert total.openings.number == pytest.approx(12.33)     # 1.44 + 1.89 + 7.2 + 1.8
    assert total.deducted.number == pytest.approx(11.97)     # the sliding door on its mean face: (6.48 + 7.2) / 2
    assert total.net == Value(pytest.approx(208.43), Basis.CALCULATED)
    ground = qty.total_wall_areas(m, [w.id for w in m.walls.values() if w.storey != "01"])
    assert (ground.gross.number, ground.openings.number, ground.net.number) == pytest.approx((123.2, 10.53, 113.03))
    t = qty.opening_totals(m)
    assert t.count == {"window": 2, "door": 2}
    assert t.area["window"].number == pytest.approx(3.24) and t.area["door"].number == pytest.approx(9.09)
    assert t.perimeter == Value(pytest.approx(27.0), Basis.CALCULATED) and t.sources == (SCHED,)
    assert qty.opening_totals(m, ["W9"]).count == {"window": 1, "door": 0}
    assert qty.centre_line(m, "00").number == pytest.approx(44.0)       # openings leave the loop as it was


def test_opening_as_big_as_its_wall_leaves_no_face_below_zero():
    m = two_storeys_and_wing()                               # the wing's end wall, 3.0 m on its axis, 3.1 m high
    assert isinstance(m.add_opening(door("W7", 0.0, 3.0, 3.1)), Accepted)
    a = qty.wall_areas(m, "W7")
    assert a.openings.number == pytest.approx(9.3)
    assert sorted(v.number for v in a.net) == pytest.approx([0.0, 0.3 * 3.1])    # inner face all door; outer 0.3 m left
    assert all(v.number >= -1e-9 for v in a.net)
    assert qty.total_wall_areas(m, ["W7"]).net.number == pytest.approx(0.15 * 3.1)


def test_opening_two_that_fill_a_face_and_share_10_mm_take_the_shared_strip_off_once():
    m = two_storeys_and_wing()                               # W7's inner face is 2.7 m; the two share 10 mm, allowed
    assert isinstance(m.add_opening(door("W7", 0.0, 1.505, 3.1)), Accepted)
    assert isinstance(m.add_opening(door("W7", 1.495, 1.505, 3.1)), Accepted)
    a = qty.wall_areas(m, "W7")                              # every accepted BIM model answers: nothing raises
    assert a.openings.number == pytest.approx(2 * 1.505 * 3.1)                  # the two doors' own areas, 9.331
    # together they cover 0 to 3.0 m: all of the 2.7 m inner face, 3.0 m of the 3.3 m outer face
    assert sorted(v.number for v in a.deducted) == pytest.approx([2.7 * 3.1, 3.0 * 3.1])
    assert sorted(v.number for v in a.net) == pytest.approx([0.0, 0.3 * 3.1])
    assert all(v.number >= 0 and v.basis is Basis.CALCULATED for v in a.net)
    total = qty.total_wall_areas(m, ["W7"])
    assert total.deducted.number == pytest.approx(2.85 * 3.1) and total.net.number == pytest.approx(0.15 * 3.1)
    assert qty.opening_totals(m, ["W7"]).count == {"window": 0, "door": 2}


def test_opening_a_fanlight_above_a_door_and_a_door_beside_come_off_once_each():
    m = two_storeys_and_wing()
    for o in (door(offset=4.0, width=0.9, height=2.1), door(offset=4.9, width=0.9, height=2.1),
              opening(offset=4.0, width=0.9, height=0.4, sill=2.2)):
        assert isinstance(m.add_opening(o), Accepted)
    a = qty.wall_areas(m, "W1")
    assert [v.number for v in a.deducted] == pytest.approx([4.14, 4.14])        # 1.89 + 1.89 + 0.36, no overlap
    assert a.openings.number == pytest.approx(4.14)


def test_opening_totals_count_a_wall_named_twice_once():
    m = two_storeys_and_wing()
    m.add_opening(opening())
    once, twice = qty.total_wall_areas(m, ["W1"]), qty.total_wall_areas(m, ["W1", "W1"])
    assert twice == once and once.openings.number == pytest.approx(1.44)
    assert qty.opening_totals(m, ["W1", "W1"]) == qty.opening_totals(m, ["W1"])


def test_opening_totals_refuse_a_wall_id_not_held():
    m = two_storeys_and_wing()
    m.add_opening(opening())
    for ids in (["W99"], ["W1", "W99"], "W1"):               # a bare string is not a list of ids
        with pytest.raises(KeyError):
            qty.opening_totals(m, ids)
        with pytest.raises(KeyError):
            qty.total_wall_areas(m, ids)
    assert qty.opening_totals(m, ["W1"]).count == {"window": 1, "door": 0}


def test_opening_quantities_are_missing_while_a_size_is():
    m = two_storeys_and_wing()
    q = m.ask("window height not on the schedule", "00", ("C2",)).id
    m.add_opening(opening(height_value=Value(None, Basis.MISSING, q)))
    m.add_opening(door())
    assert qty.opening_area(m, "O1") == Value(None, Basis.MISSING, q)
    assert qty.wall_areas(m, "W1").openings == Value(None, Basis.MISSING, q)
    assert qty.wall_areas(m, "W1").deducted[0] == Value(None, Basis.MISSING, q)
    assert qty.total_wall_areas(m).net == Value(None, Basis.MISSING, q)
    t = qty.opening_totals(m)
    assert t.count == {"window": 1, "door": 1}                          # the count needs no size
    assert t.area["window"].basis is Basis.MISSING and t.area["door"].number == pytest.approx(1.89)
    assert t.perimeter.basis is Basis.MISSING


def test_opening_in_a_gable_has_no_rectangle_net_area():
    m = new()
    m.add_wall(wall((0, 0), (10, 0), height=Value(4.0, Basis.SCALED), spans="gable"))
    assert isinstance(m.add_opening(opening(sill=2.8, height=0.6)), Accepted)
    assert qty.opening_area(m, "O1").number == pytest.approx(0.72)
    with pytest.raises(ValueError):
        qty.wall_areas(m, "W1")


def test_foot_a_missing_foot_on_a_storey_with_one_below_allows_nothing_below_the_floor():
    m = new()                                                # 00 at 0.000 and 01 at 2.700, one part: no foot on 01
    q = m.ask("threshold level not read", "01", ("C1",)).id
    gone = Value(None, Basis.MISSING, q)
    assert isinstance(m.add_wall(wall((0, 0), (6, 0), storey="01", foot=gone)), Accepted)
    r = refuse(m, put(door("W1", 1.0, 2.4, 2.1, sill_value=Value(-0.5, Basis.SCALED))), "opening-in-height")
    assert r.numbers == {"sill": -0.5, "wall_foot": 0.0}
    r = refuse(m, put(door("W1", 1.0, 2.4, 2.9, sill_value=gone)), "opening-in-height")    # taller than the 2.7 m wall
    assert r.numbers == {"height": 2.9, "wall_height": 2.7, "wall_foot": 0.0}
    assert isinstance(m.add_opening(door("W1", 1.0, 2.4, 2.1)), Accepted)


# ---- a storey added below walls already held, and checks across parts: any order of adds (W1.229) -----------

def upper(foot, *openings, level=2.7):
    """Storey 01 alone, with one 6 m wall (W1, foot as given) and its openings; the storey below is not added yet."""
    m = BimModel()
    assert m.ask("threshold level not read", "01", ("C1",)) == Accepted("Q1")
    assert isinstance(m.add_storey(storey("01", level)), Accepted)
    assert m.add_wall(wall((0, 0), (6, 0), storey="01", foot=foot)) == Accepted("W1")
    for o in openings:
        assert isinstance(m.add_opening(o), Accepted)
    return m


FOOT = Value(0.15, Basis.DIMENSIONED)
NOT_READ = Value(None, Basis.MISSING, "Q1")
LOW_DOOR = door("W1", 1.0, 2.4, 2.1, sill_value=Value(-0.5, Basis.SCALED))     # its sill is 0.5 m below the floor
TALL_DOOR = door("W1", 1.0, 2.4, 2.9, sill_value=NOT_READ)                      # taller than the 2.7 m wall


def test_foot_refuses_a_storey_added_below_a_wall_with_its_foot_below_the_floor():
    m = upper(FOOT)
    r = refuse(m, lambda m: m.add_storey(storey("00", 0.0)), "wall-foot")
    assert r.numbers == {"foot_below": 0.15, "floor_level": 0.0, "level_above": 2.7}
    assert r.nearby == ("W1",) and "01" in r.message
    m = BimModel()                                           # the other order: the wall is refused, same rule
    m.add_storey(storey("00", 0.0)), m.add_storey(storey("01", 2.7))
    refuse(m, add(wall((0, 0), (6, 0), storey="01", foot=FOOT)), "wall-foot")


def test_foot_refuses_a_storey_below_an_assumed_foot_and_below_a_closed_storey():
    refuse(upper(Value(0.15, Basis.ASSUMED, "Q1")), lambda m: m.add_storey(storey("00", 0.0)), "wall-foot")
    m = BimModel()
    m.add_storey(storey("01", 2.7))
    for w in box():
        m.add_wall(WallIn(**{**w.__dict__, "storey": "01", "foot_below": FOOT}))
    assert isinstance(m.close_storey("01"), Accepted)
    assert refuse(m, lambda m: m.add_storey(storey("00", 0.0)), "wall-foot").nearby == ("W1", "W2", "W3", "W4")


@pytest.mark.parametrize("o,numbers", [
    (LOW_DOOR, {"sill": -0.5, "wall_foot": 0.0}),
    (TALL_DOOR, {"height": 2.9, "wall_height": 2.7, "wall_foot": 0.0})])
def test_foot_refuses_a_storey_below_a_missing_foot_whose_opening_needs_one(o, numbers):
    m = upper(NOT_READ, o)                                   # accepted while the foot could be 1.0 m down
    r = refuse(m, lambda m: m.add_storey(storey("00", 0.0)), "wall-foot")
    assert r.numbers == {**numbers, "floor_level": 0.0, "level_above": 2.7} and r.nearby == ("W1", "O1")
    m = upper(NOT_READ)                                      # the other order: the opening is refused
    assert isinstance(m.add_storey(storey("00", 0.0)), Accepted)
    refuse(m, put(o), "opening-in-height")


@pytest.mark.parametrize("foot", [None, Value(0.0, Basis.DIMENSIONED), NOT_READ])
def test_foot_a_storey_below_walls_that_can_stand_on_their_floor_is_accepted(foot):
    m = upper(foot, door("W1", 1.0, 2.4, 2.1))
    assert isinstance(m.add_storey(storey("00", 0.0)), Accepted)


def test_foot_a_storey_that_is_not_below_in_the_same_part_is_accepted():
    m = upper(FOOT)
    assert isinstance(m.add_storey(storey("02", 5.4)), Accepted)             # above
    assert isinstance(m.add_storey(wing_storey()), Accepted)                 # below, but of another part
    gone = Value(None, Basis.MISSING, "Q1")
    assert isinstance(m.add_storey(StoreyIn("00", gone, gone, SRC)), Accepted)       # its level is not read: waits


@pytest.mark.parametrize("host_storey,new_storey", [("wing 00", "00"), ("00", "wing 00")])
@pytest.mark.parametrize("host_first", [True, False])
@pytest.mark.parametrize("own", [False, True])
def test_lining_is_wall_is_judged_across_parts_when_they_close(host_storey, new_storey, host_first, own):
    m = block_and_wing()                                     # the block's old outside wall now stands inside
    q = m.ask("type not told", "00", ("C1",)).id
    host = inside((10, 2.2), (10, 4.8), T, storey=host_storey)
    lining = inside((9.76, 2.3), (9.76, 4.7), status="new", type_question=q, storey=new_storey, own=own)
    for w in (host, lining) if host_first else (lining, host):
        assert isinstance(m.add_wall(w), Accepted)           # on add each is judged on its own storey only
    if own:
        assert isinstance(m.close_storey("00", ("wing 00",)), Accepted)
        return
    r = refuse(m, lambda m: m.close_storey("00", ("wing 00",)), "lining-is-wall")
    assert r.numbers == pytest.approx({"gap": 0.04, "along": 2.4, "length": 2.4})
    assert r.nearby == (("W10", "W9") if host_first else ("W9", "W10"))      # the lining, then the wall it is on


# ---- inside the building: wall types, status, own height (W1.228; architecture/design/bim-model-inside.md) ------

def wall_type(mark="P1", use="partition", frame="metal stud", thickness=0.1, source=SRC):
    """A row of the wall legend, its overall thickness printed (or none)."""
    t = None if thickness is None else Value(thickness, Basis.DIMENSIONED)
    return WallTypeIn(mark=mark, use=use, frame=frame, source=source, thickness=t)


def typed(*types, walls=()):
    """A BIM model with the types held (T1 ...), then the walls."""
    m = new()
    for t in types or (wall_type(),):
        assert isinstance(m.add_wall_type(t), Accepted)
    for w in walls:
        r = m.add_wall(w)
        assert isinstance(r, Accepted), r
    return m


def fresh(p=(2, 4), q=(6, 4), t=0.1, **more):
    """A new partition of type T1, clear of everything."""
    return inside(p, q, t, **{"status": "new", "type_": "T1", **more})


def test_type_is_held_with_its_id_and_a_refusal_uses_none():
    m = new()
    assert m.add_wall_type(wall_type("P1")) == Accepted("T1")
    refuse(m, lambda m: m.add_wall_type(wall_type("P1")), "type-twice")
    assert m.add_wall_type(wall_type("P2", thickness=None)) == Accepted("T2")
    t = m.wall_types["T1"]
    assert (t.id, t.mark, t.use, t.frame, t.thickness) == ("T1", "P1", "partition", "metal stud", Value(0.1, Basis.DIMENSIONED))


def test_type_the_same_mark_for_another_use_passes():
    m = typed(wall_type("P1"))
    assert m.add_wall_type(wall_type("P1", use="lining")) == Accepted("T2")


@pytest.mark.parametrize("mark", ["P1", " p1 "])
def test_type_twice_refuses_the_same_mark_from_two_legends(mark):
    other = Source("A-200", 1, "wall legend, row 1")
    refuse(typed(wall_type("P1")), lambda m: m.add_wall_type(wall_type(mark, source=other)), "type-twice")


@pytest.mark.parametrize("bad", [{"mark": " "}, {"use": "ceiling"}, {"frame": "straw"}, {"thickness": 0.0},
                                 {"thickness": math.nan}])
def test_type_refuses_a_bad_row(bad):
    refuse(new(), lambda m: m.add_wall_type(wall_type(**bad)), "bad-geometry")


def test_type_refuses_no_source_and_an_unasked_thickness():
    refuse(new(), lambda m: m.add_wall_type(wall_type(source=Source("", 1, "legend"))), "source-missing")
    t = WallTypeIn(mark="P1", use="partition", frame="not said", source=SRC, thickness=Value(None, Basis.MISSING))
    refuse(new(), lambda m: m.add_wall_type(t), "basis-unanswered")


def test_inside_a_new_partition_is_held_with_its_type_status_and_height():
    m = typed(walls=[fresh()])
    w = m.walls["W1"]
    assert (w.type, w.status, w.height, w.own_wall) == ("T1", "new", M27, False)


def test_type_unknown_refuses_a_type_not_held():
    refuse(new(), add(fresh(type_="T9")), "type-unknown")


def test_type_unknown_refuses_a_partition_given_a_linings_type():
    refuse(typed(wall_type("L1", use="lining")), add(fresh()), "type-unknown")


def test_type_unanswered_refuses_a_new_partition_with_no_type_and_no_question():
    m = typed()
    refuse(m, add(fresh(type_=None)), "type-unanswered")
    refuse(m, add(fresh(type_=None, type_question="Q9")), "type-unanswered")
    q = m.ask("type not told by the drawing", "00", ("C1",)).id
    assert isinstance(m.add_wall(fresh(type_=None, type_question=q)), Accepted)


def test_type_unanswered_an_existing_wall_needs_no_type():
    assert isinstance(typed().add_wall(inside((2, 4), (6, 4))), Accepted)


def test_status_unanswered_refuses_an_inside_wall_with_neither():
    m = typed()
    refuse(m, add(fresh(status=None)), "status-unanswered")
    refuse(m, add(fresh(status=None, status_question="Q9")), "status-unanswered")
    q = m.ask("status not told by the drawing", "00", ("C1",)).id
    assert isinstance(m.add_wall(fresh(status=None, status_question=q)), Accepted)


def test_status_off_the_list_is_refused():
    refuse(typed(), add(fresh(status="to be removed")), "bad-geometry")


def test_status_an_outside_wall_says_neither_as_before():
    m = built(box())
    assert m.walls["W1"].status is None and m.walls["W1"].type is None


@pytest.mark.parametrize("status,external,t,fits", [
    ("new", False, 0.05, True), ("new", False, 0.075, True), ("new", False, 0.6, True),
    ("new", False, 0.04, False), ("new", False, 0.61, False),
    ("existing", False, 0.05, True), ("existing", False, 1.0, True), ("existing", True, 0.9, True),
    ("existing", False, 0.04, False), ("existing", False, 1.5, True), ("existing", False, 1.51, False),
    ("new", True, 0.1, True), ("new", True, 0.075, False), (None, True, 0.075, False), (None, True, 0.61, False)])
def test_thickness_range_follows_where_the_wall_is(status, external, t, fits):
    m = typed(wall_type(thickness=None))
    w = fresh(t=t, status=status) if status == "new" and not external else inside((2, 4), (6, 4), t, status=status)
    w = WallIn(**{**w.__dict__, "external": external})
    if fits:
        assert isinstance(m.add_wall(w), Accepted)
    else:
        assert refuse(m, add(w), "thickness").numbers["thickness"] == pytest.approx(t)


def test_thickness_an_inside_wall_asked_about_is_50_to_1500_mm():
    m = new()
    q = m.ask("status not told by the drawing", "00", ("C1",)).id
    assert isinstance(m.add_wall(inside((2, 4), (6, 4), 0.05, status=None, status_question=q)), Accepted)
    assert isinstance(m.add_wall(inside((2, 6), (6, 6), 0.7, status=None, status_question=q)), Accepted)
    refuse(m, add(inside((2, 9), (6, 9), 1.51, status=None, status_question=q)), "thickness")


@pytest.mark.parametrize("t, drawn, by_hatch", [(1.0, True, True), (1.001, True, False), (1.34, True, False), (1.5, True, False), (1.501, False, False)])
def test_thickness_over_1_m_is_held_only_where_both_faces_are_drawn_lines(t, drawn, by_hatch):
    """W1.578: a grey with no line on its far side is as thick as its hatch, which is assumed: refused, with its thickness."""
    m = new()
    q = m.ask("is that all of its thickness?", "00", ("C1",)).id
    for basis, held in ((Basis.SCALED, drawn), (Basis.ASSUMED, by_hatch)):
        w = WallIn(**{**inside((2, 4), (6, 4), t, status="existing").__dict__, "basis": basis, "question": q if basis is Basis.ASSUMED else None})
        got = deepcopy(m).add_wall(w)
        assert isinstance(got, Accepted) is held and (held or f"{t * 1000:.0f} mm thick" in got.message)


@pytest.mark.parametrize("t, held", [(0.049, False), (0.05, True), (0.061, True), (0.093, True), (0.9, True)])
@pytest.mark.parametrize("asked", [False, True])
def test_thickness_what_a_floor_holds_as_existing_the_list_holds_while_it_asks(t, held, asked):
    """W1.578: the reader offers a wall as existing, the list offers the same one with a question on its status."""
    m = new()
    of = {"status": None, "status_question": m.ask("status not told by the drawing", "00", ("C1",)).id} if asked else {"status": "existing"}
    w = WallIn(**{**inside((2, 4), (6, 4), t, **of).__dict__, "external": True})
    assert isinstance(m.add_wall(w), Accepted) is held


@pytest.mark.parametrize("t", [0.075, 0.1, 0.125])
def test_type_thickness_within_25_mm_passes(t):
    assert isinstance(typed().add_wall(fresh(t=t)), Accepted)


def test_type_thickness_refuses_a_200_mm_wall_tagged_as_a_100_mm_type():
    r = refuse(typed(), add(fresh(t=0.2)), "type-thickness")
    assert r.numbers == pytest.approx({"thickness": 0.2, "type_thickness": 0.1, "diff": 0.1})


def test_type_thickness_refuses_a_given_thickness_far_from_its_type():
    refuse(typed(), add(fresh(thickness=Value(0.15, Basis.DIMENSIONED))), "type-thickness")


def test_type_thickness_waits_when_the_type_prints_none():
    assert isinstance(typed(wall_type(thickness=None)).add_wall(fresh(t=0.2)), Accepted)


def test_inside_height_refuses_an_inside_wall_that_says_none():
    m = typed()
    refuse(m, add(fresh(height=None)), "inside-height")
    refuse(m, add(inside((2, 4), (6, 4), height=None)), "inside-height")
    refuse(m, add(fresh(height=Value(None, Basis.MISSING))), "basis-unanswered")
    q = m.ask("partition height not printed", "00", ("C1",)).id
    assert isinstance(m.add_wall(fresh(height=Value(None, Basis.MISSING, q))), Accepted)


def test_inside_a_partition_taller_than_its_storey_is_refused():
    refuse(typed(), add(fresh(height=Value(3.4, Basis.DIMENSIONED))), "wall-taller")


HOST = inside((0, 0), (6, 0), 0.2)                           # its face is at y = 0.1


def beside(gap, t=0.12, p=1.0, q=5.0, **more):
    """A new wall beside HOST with this gap between the two bodies."""
    y = 0.1 + gap + t / 2
    return fresh((p, y), (q, y), t, **more)


def test_lining_is_wall_refuses_the_120_mm_lining_against_the_wall_even_as_own_wall():
    for own in (False, True):
        r = refuse(typed(walls=[HOST]), add(beside(0.0, own=own)), "lining-is-wall")
        assert r.numbers == pytest.approx({"gap": 0.0, "along": 4.0, "length": 4.0}, abs=1e-9)
        assert r.nearby[0] == "W1"


def test_lining_is_wall_a_stud_lining_40_mm_off_passes_only_when_looked_at_twice():
    m = typed(walls=[HOST])
    refuse(m, add(beside(0.04)), "lining-is-wall")
    assert isinstance(m.add_wall(beside(0.04, own=True)), Accepted)


def test_lining_is_wall_runs_in_the_other_order_too():
    m = typed(walls=[beside(0.04)])
    refuse(m, add(HOST), "lining-is-wall")
    assert isinstance(m.add_wall(WallIn(**{**HOST.__dict__, "own_wall": True})), Accepted)
    m = typed(walls=[beside(0.0)])
    refuse(m, add(WallIn(**{**HOST.__dict__, "own_wall": True})), "lining-is-wall")


def test_lining_is_wall_own_wall_on_the_held_partition_also_answers():
    m = typed(walls=[beside(0.04, own=True)])
    assert isinstance(m.add_wall(HOST), Accepted)


@pytest.mark.parametrize("host", [
    WallIn(**{**HOST.__dict__, "external": True, "status": "new"}),
    WallIn(**{**HOST.__dict__, "external": True, "status": None, "height": None})])
def test_lining_is_wall_the_host_may_be_an_outside_wall(host):
    refuse(typed(walls=[host]), add(beside(0.04)), "lining-is-wall")


def test_lining_is_wall_the_host_may_be_a_wall_not_said():
    m = typed()
    q = m.ask("status not told by the drawing", "00", ("C1",)).id
    assert isinstance(m.add_wall(inside((0, 0), (6, 0), 0.2, status=None, status_question=q)), Accepted)
    refuse(m, add(beside(0.04)), "lining-is-wall")


def test_lining_is_wall_counts_a_host_read_in_pieces():
    m = typed(walls=[inside((0, 0), (2.4, 0), 0.2), inside((3.6, 0), (6, 0), 0.2)])
    r = refuse(m, add(beside(0.04)), "lining-is-wall")       # 1.4 m on each piece, of 4.0
    assert r.numbers["along"] == pytest.approx(2.8)


@pytest.mark.parametrize("w", [
    beside(0.151),                                           # a corridor or a duct behind it
    beside(0.04, p=5.0, q=9.0),                              # a quarter of its length beside
    beside(0.04, p=4.0, q=8.0),                              # exactly half: not more than half
    fresh((3, 0.1), (3, 4)),                                 # square to it
    fresh((6.0, 0.0), (9.0, 0.0)),                           # runs on from its end
])
def test_lining_is_wall_lets_a_real_partition_pass(w):
    assert isinstance(typed(walls=[HOST]).add_wall(w), Accepted)


def test_lining_is_wall_two_new_partitions_close_together_pass():
    m = typed(walls=[fresh((0, 2), (6, 2))])
    assert isinstance(m.add_wall(fresh((0, 2.2), (6, 2.2))), Accepted)


# ---- length and gross area by type, and what a total covers (W1.228) ----------------------------------------

def test_partitions_by_type_the_worked_example():
    m = typed(walls=[inside((0, 0), (6, 0), 0.2), fresh((3.05, 0.1), (3.05, 4.1))])
    [new_p, old] = sorted(qty.partitions_by_type(m), key=lambda p: p.status != "new")
    assert (new_p.type, new_p.status, new_p.storey, new_p.walls) == ("T1", "new", "00", ("W2",))
    assert new_p.length.total == Value(pytest.approx(4.0), Basis.CALCULATED)
    assert new_p.gross.total == Value(pytest.approx(10.8), Basis.CALCULATED)
    assert new_p.gross.is_whole and new_p.gross.covered == ("W2",)
    assert (old.type, old.status, old.walls) == (None, "existing", ("W1",))


def test_partitions_by_type_one_wall_with_no_height_leaves_the_area_at_least():
    m = typed()
    q = m.ask("partition height not printed", "00", ("C1",)).id
    m.add_wall(fresh((2, 2), (6, 2)))
    m.add_wall(fresh((2, 4), (5, 4), height=Value(None, Basis.MISSING, q)))
    [p] = qty.partitions_by_type(m)
    assert p.length.total.number == pytest.approx(7.0) and p.length.is_whole
    assert p.gross.total == Value(pytest.approx(10.8), Basis.CALCULATED)
    assert not p.gross.is_whole and p.gross.covered == ("W1",)
    assert [(o.id, o.question) for o in p.gross.left_out] == [("W2", q)]


def test_partitions_by_type_with_no_height_at_all_the_area_is_missing_never_nought():
    m = typed()
    q = m.ask("partition height not printed", "00", ("C1",)).id
    m.add_wall(fresh(height=Value(None, Basis.MISSING, q)))
    [p] = qty.partitions_by_type(m)
    assert p.gross.total == Value(None, Basis.MISSING, q)
    assert p.length.total.number == pytest.approx(4.0)


def test_partitions_by_type_an_assumed_height_marks_the_total():
    m = typed()
    q = m.ask("partition height not printed", "00", ("C1",)).id
    m.add_wall(fresh((2, 2), (6, 2)))
    m.add_wall(fresh((2, 4), (6, 4), height=Value(2.7, Basis.ASSUMED, q)))
    [p] = qty.partitions_by_type(m)
    assert p.gross.total == Value(pytest.approx(21.6), Basis.ASSUMED, q) and p.gross.is_whole


def test_partitions_by_type_no_type_storey_and_status_are_groups_of_their_own():
    m = typed(wall_type("P1"), wall_type("P2"))
    qt, qs = m.ask("type not told", "00", ("C1",)).id, m.ask("status not told", "00", ("C1",)).id
    for w in (fresh((2, 1), (4, 1)), fresh((2, 2), (4, 2), type_="T2"), fresh((2, 3), (4, 3), storey="01"),
              fresh((2, 4), (4, 4), type_=None, type_question=qt),
              fresh((2, 5), (4, 5), status=None, status_question=qs), wall((0, 0), (8, 0))):
        assert isinstance(m.add_wall(w), Accepted)
    groups = [(p.storey, p.type, p.status) for p in qty.partitions_by_type(m)]
    assert groups == [("00", "T1", "new"), ("00", "T2", "new"), ("01", "T1", "new"), ("00", None, "new"),
                      ("00", "T1", None)]                    # the outside wall is no partition


def test_partitions_by_type_a_gable_is_left_out_and_named():
    m = typed(walls=[fresh(height=Value(4.0, Basis.SCALED), spans="gable")])
    [p] = qty.partitions_by_type(m)
    assert p.gross.total.number is None and "gable" in p.gross.left_out[0].why
