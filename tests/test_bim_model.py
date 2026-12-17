"""The BIM model's add contract and checks 1 to 7 (W1.161; architecture/design/bim-model.md).

Buildings drawn by code only: a 10 x 8 m box of external walls, 300 mm thick, mitred corners, broken on purpose.
Every refusing test also asserts the BIM model is unchanged after the refusal.
"""
from __future__ import annotations

import math

import pytest

from bim.bimmodel import (
    Accepted,
    Basis,
    BimModel,
    DimensionString,
    Refused,
    Source,
    Value,
    WallIn,
)

SRC = Source(drawing="A-100", page=1, how="faces read from the plan's vectors")
T = 0.3


def dims(overall, chain, *, storey="00", source=SRC):
    """A dimension string of printed numbers."""
    return DimensionString(storey=storey, overall=Value(overall, Basis.DIMENSIONED),
                           chain=tuple(Value(c, Basis.DIMENSIONED) for c in chain), source=source)


def wall(p, q, t=T, *, storey="00", external=True, printed=None, source=SRC, swing=0.0, t_end=None,
         basis=Basis.SCALED, question=None):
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
                  printed_length=printed_value, question=question)


def box(w=10.0, d=8.0, t=T, origin=(0.0, 0.0)):
    ox, oy = origin
    c = [(ox, oy), (ox + w, oy), (ox + w, oy + d), (ox, oy + d)]
    return [wall(c[i], c[(i + 1) % 4], t) for i in range(4)]


def built(walls):
    m = BimModel()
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
    m = BimModel()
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
    m = BimModel()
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
    refuse(BimModel(), add(wall((0, 0), (10, 0), source=source)), "source-missing")


def test_contract_refuses_dimensions_without_a_source():
    d = dims(10.0, (5.0, 5.0), source=Source("", 1, "x"))
    refuse(BimModel(), lambda m: m.add_dimensions(d), "source-missing")


def test_contract_refuses_numbers_that_are_not_finite():
    w = wall((0, 0), (10, 0))
    bad = WallIn(storey="00", face_a=((math.nan, 0.15), w.face_a[1]), face_b=w.face_b, external=True, source=SRC,
                 basis=Basis.SCALED)
    refuse(BimModel(), add(bad), "bad-geometry")


def test_contract_refuses_a_face_shorter_than_10_mm():
    bad = WallIn(storey="00", face_a=((0, 0.15), (0.005, 0.15)), face_b=((0, -0.15), (0.005, -0.15)),
                 external=True, source=SRC,
                 basis=Basis.SCALED)
    r = refuse(BimModel(), add(bad), "bad-geometry")
    assert r.numbers["face_length"] == pytest.approx(0.005)


def test_contract_refuses_faces_on_one_line():
    bad = WallIn(storey="00", face_a=((0, 0), (10, 0)), face_b=((0, 0), (10, 0)), external=True, source=SRC,
                 basis=Basis.SCALED)
    refuse(BimModel(), add(bad), "bad-geometry")


@pytest.mark.parametrize("chain", [(10.0,), (5.0, 0.0, 5.0), (6.0, -1.0, 5.0)])
def test_contract_refuses_a_chain_of_fewer_than_two_parts_or_a_part_not_above_zero(chain):
    d = dims(10.0, chain)
    refuse(BimModel(), lambda m: m.add_dimensions(d), "bad-geometry")


def test_contract_refuses_walls_on_a_closed_storey():
    m = built(box())
    assert isinstance(m.close_storey("00"), Accepted)
    refuse(m, add(wall((2, 2), (6, 2), external=False)), "storey-closed")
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
    refuse(built(box()), lambda m: m.close_storey("99"), "walls-close")


def test_contract_snapshot_is_a_value_not_a_view():
    m = built(box()[:1])
    s = m.snapshot()
    m.add_wall(box()[1])
    assert s != m.snapshot()


# ---- check 6: faces parallel, thickness steady ---------------------------------------------------------------

def test_check6_parallel_faces_pass():
    built(box())


def test_check6_a_face_0_3_degrees_off_passes():
    m = BimModel()
    # 0.3 degrees on a 10 m wall moves the far end 51 mm (not steady), so a short wall: 1 mm
    assert isinstance(m.add_wall(wall((0, 0), (0.5, 0), swing=0.3)), Accepted)


def test_check6_refuses_faces_2_degrees_apart():
    r = refuse(BimModel(), add(wall((0, 0), (10, 0), swing=2.0)), "faces-parallel")
    assert r.numbers["angle_deg"] == pytest.approx(2.0, abs=0.01)


def test_check6_refuses_a_tapered_wall():
    # 300 mm at one end, 320 mm at the other: 0.11 degrees, under the angle tolerance, but not steady
    r = refuse(BimModel(), add(wall((0, 0), (10, 0), t=0.30, t_end=0.32)), "faces-parallel")
    assert r.numbers["thickness_start"] == pytest.approx(0.30, abs=0.001)
    assert r.numbers["thickness_end"] == pytest.approx(0.32, abs=0.001)


def test_check6_a_taper_of_4_mm_passes():
    assert isinstance(BimModel().add_wall(wall((0, 0), (10, 0), t=0.300, t_end=0.304)), Accepted)


# ---- check 2: thickness 100 to 600 mm ------------------------------------------------------------------------

@pytest.mark.parametrize("t", [0.100, 0.215, 0.600])
def test_check2_thickness_in_range_passes(t):
    assert isinstance(BimModel().add_wall(wall((0, 0), (10, 0), t=t)), Accepted)


@pytest.mark.parametrize("t", [0.050, 0.099, 0.601, 0.900])
def test_check2_refuses_thickness_out_of_range(t):
    r = refuse(BimModel(), add(wall((0, 0), (10, 0), t=t)), "thickness")
    assert r.numbers["thickness"] == pytest.approx(t)
    assert r.numbers["min"] == 0.100 and r.numbers["max"] == 0.600


# ---- check 3: measured length = printed dimension within 1% --------------------------------------------------

@pytest.mark.parametrize("printed", [10.0, 10.09, 9.91])
def test_check3_printed_length_within_1_percent_passes(printed):
    assert isinstance(BimModel().add_wall(wall((0, 0), (10, 0), printed=printed)), Accepted)


def test_check3_no_printed_length_is_not_checked():
    assert isinstance(BimModel().add_wall(wall((0, 0), (10, 0), printed=None)), Accepted)


@pytest.mark.parametrize("printed", [10.2, 9.8, 12.0])
def test_check3_refuses_a_length_off_the_printed_dimension(printed):
    r = refuse(BimModel(), add(wall((0, 0), (10, 0), printed=printed)), "printed-length")
    assert r.numbers["measured"] == pytest.approx(10.0)
    assert r.numbers["printed"] == pytest.approx(printed)
    assert r.numbers["diff_pct"] == pytest.approx(abs(10.0 - printed) / printed * 100)


def test_check3_refuses_a_printed_length_not_above_zero():
    refuse(BimModel(), add(wall((0, 0), (10, 0), printed=0.0)), "bad-geometry")


# ---- check 4: no crossing or overlap -------------------------------------------------------------------------

def test_check4_corner_joins_pass():
    built(box())


def test_check4_a_t_join_passes():
    m = built(box())
    assert isinstance(m.add_wall(wall((5, 0), (5, 8), t=0.1, external=False)), Accepted)


def test_check4_walls_on_another_storey_do_not_clash():
    m = built(box())
    assert isinstance(m.add_wall(wall((0, 0), (10, 0), storey="01")), Accepted)


def test_check4_refuses_a_wall_crossing_another():
    m = built(box())
    r = refuse(m, add(wall((5, -2), (5, 3), external=False)), "no-crossing")
    assert r.numbers["x"] == pytest.approx(5.0) and r.numbers["y"] == pytest.approx(0.0)
    assert r.nearby[0] == "W1"


def test_check4_refuses_an_end_15_mm_past_the_other_axis():
    m = built(box())
    r = refuse(m, add(wall((5, -0.015), (5, 4), t=0.1, external=False)), "no-crossing")
    assert r.numbers["y"] == pytest.approx(0.0, abs=1e-9)


def test_check4_refuses_the_same_wall_twice():
    m = built(box())
    r = refuse(m, add(box()[0]), "no-crossing")
    assert r.nearby[0] == "W1"
    assert r.numbers["gap"] == pytest.approx(0.0, abs=1e-9)
    assert r.numbers["overlap"] == pytest.approx(10.0)


def test_check4_refuses_a_parallel_wall_lying_on_another():
    m = built(box())
    r = refuse(m, add(wall((2, 0.1), (6, 0.1), t=0.2, external=False)), "no-crossing")
    assert r.numbers["gap"] == pytest.approx(0.1)
    assert r.numbers["overlap"] == pytest.approx(4.0)


def test_check4_a_parallel_wall_just_clear_passes():
    m = built(box())
    # axes 0.30 apart; half thicknesses 0.15 + 0.10 = 0.25: clear
    assert isinstance(m.add_wall(wall((2, 0.30), (6, 0.30), t=0.2, external=False)), Accepted)


def test_check4_refuses_a_wall_running_on_along_another():
    m = built(box()[:1])
    r = refuse(m, add(wall((8, 0), (14, 0))), "no-crossing")
    assert r.numbers["overlap"] == pytest.approx(2.0)


# ---- check 7: chain dimensions sum to the overall -----------------------------------------------------------

def test_check7_chain_that_sums_passes():
    m = BimModel()
    r = m.add_dimensions(dims(10.0, (3.0, 4.0, 3.0)))
    assert isinstance(r, Accepted) and r.id == "D1"
    assert m.dimensions["D1"].overall.number == 10.0


def test_check7_rounding_of_1_mm_per_part_passes():
    d = dims(10.0, (3.001, 4.001, 3.001))
    assert isinstance(BimModel().add_dimensions(d), Accepted)


@pytest.mark.parametrize("overall,chain", [(10.5, (3.0, 4.0, 3.0)), (10.0, (3.0, 4.0, 3.004)), (8.0, (4.0, 4.1))])
def test_check7_refuses_a_chain_that_does_not_sum(overall, chain):
    d = dims(overall, chain)
    r = refuse(BimModel(), lambda m: m.add_dimensions(d), "chain-sum")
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
    m = built(box() + [wall((5, 0), (5, 8), t=0.1, external=False)])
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
    m = built([wall((0, 0), (10, 0), external=False)])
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
    assert [b.value for b in Basis] == ["dimensioned", "scaled", "calculated", "schedule", "inferred", "assumed",
                                        "missing"]


@pytest.mark.parametrize("basis", [Basis.DIMENSIONED, Basis.SCALED, Basis.CALCULATED, Basis.SCHEDULE, Basis.INFERRED])
def test_basis_answered_bases_need_no_question(basis):
    m = BimModel()
    assert isinstance(m.add_wall(wall((0, 0), (10, 0), basis=basis)), Accepted)
    assert m.walls["W1"].basis is basis and m.walls["W1"].question is None


def test_basis_is_kept_on_the_wall_and_its_printed_length():
    m = built([wall((0, 0), (10, 0), printed=10.0)])
    w = m.walls["W1"]
    assert w.basis is Basis.SCALED
    assert w.printed_length == Value(10.0, Basis.DIMENSIONED)


def test_basis_refuses_assumed_faces_without_a_question():
    r = refuse(BimModel(), add(wall((0, 0), (10, 0), basis=Basis.ASSUMED)), "basis-unanswered")
    assert "wall's faces" in r.message


def test_basis_refuses_a_question_id_that_was_never_asked():
    r = refuse(BimModel(), add(wall((0, 0), (10, 0), basis=Basis.ASSUMED, question="Q9")), "basis-unanswered")
    assert "Q9" in r.message


def test_basis_assumed_faces_with_an_asked_question_pass():
    m = BimModel()
    q = m.ask("wall face hidden by a hatch", "00", ("C3",)).id
    assert isinstance(m.add_wall(wall((0, 0), (10, 0), basis=Basis.ASSUMED, question=q)), Accepted)
    assert m.walls["W1"].question == "Q1"


def test_basis_refuses_faces_marked_missing():
    refuse(BimModel(), add(wall((0, 0), (10, 0), basis=Basis.MISSING, question=None)), "bad-geometry")


def _printed(v: Value):
    w = wall((0, 0), (10, 0))
    return WallIn(storey=w.storey, face_a=w.face_a, face_b=w.face_b, external=True, source=SRC, basis=Basis.SCALED,
                  printed_length=v)


def test_basis_refuses_a_missing_printed_length_without_a_question():
    refuse(BimModel(), add(_printed(Value(None, Basis.MISSING))), "basis-unanswered")


def test_basis_a_missing_printed_length_with_a_question_passes_and_check3_does_not_run():
    m = BimModel()
    q = m.ask("no printed dimension", "00", ("C1",)).id
    assert isinstance(m.add_wall(_printed(Value(None, Basis.MISSING, q))), Accepted)


def test_basis_refuses_an_assumed_printed_length_without_a_question():
    refuse(BimModel(), add(_printed(Value(10.0, Basis.ASSUMED))), "basis-unanswered")


def test_basis_refuses_a_missing_value_with_a_number():
    m = BimModel()
    q = m.ask("no printed dimension", "00", ("C1",)).id
    refuse(m, add(_printed(Value(10.0, Basis.MISSING, q))), "bad-geometry")


@pytest.mark.parametrize("number", [None, math.nan, math.inf])
def test_basis_refuses_an_answered_value_without_a_finite_number(number):
    refuse(BimModel(), add(_printed(Value(number, Basis.DIMENSIONED))), "bad-geometry")


def test_basis_refuses_a_chain_part_assumed_without_a_question():
    d = DimensionString(storey="00", overall=Value(10.0, Basis.DIMENSIONED),
                        chain=(Value(5.0, Basis.DIMENSIONED), Value(5.0, Basis.ASSUMED)), source=SRC)
    r = refuse(BimModel(), lambda m: m.add_dimensions(d), "basis-unanswered")
    assert "chain part 2" in r.message


def test_basis_a_missing_chain_part_with_a_question_passes_and_check7_waits():
    m = BimModel()
    q = m.ask("chain part not legible", "00", ("C8",)).id
    d = DimensionString(storey="00", overall=Value(10.0, Basis.DIMENSIONED),
                        chain=(Value(3.0, Basis.DIMENSIONED), Value(None, Basis.MISSING, q)), source=SRC)
    assert isinstance(m.add_dimensions(d), Accepted)


def test_basis_refuses_an_overall_missing_without_a_question():
    d = DimensionString(storey="00", overall=Value(None, Basis.MISSING),
                        chain=(Value(5.0, Basis.DIMENSIONED), Value(5.0, Basis.DIMENSIONED)), source=SRC)
    refuse(BimModel(), lambda m: m.add_dimensions(d), "basis-unanswered")


def test_questions_one_per_cause_and_storey_listing_ids():
    m = BimModel()
    assert m.ask("no storey height", "00", ("W1", "W2")).id == "Q1"
    assert m.ask("no storey height", "00", ("W2", "W3")).id == "Q1"
    assert m.questions["Q1"].elements == ("W1", "W2", "W3")
    assert m.ask("no storey height", "01", ("W9",)).id == "Q2"
    assert m.ask("wall not resolved", "00", ("C4",)).id == "Q3"
    assert m.questions["Q2"].storey == "01" and m.questions["Q3"].cause == "wall not resolved"


def test_questions_repeated_ids_are_listed_once():
    m = BimModel()
    m.ask("no storey height", "00", ("W1", "W1", "W2"))
    assert m.questions["Q1"].elements == ("W1", "W2")


@pytest.mark.parametrize("cause,storey,ids", [("", "00", ("W1",)), (" ", "00", ()), ("x", "", ("W1",)),
                                              ("x", "00", ("W1", " "))])
def test_questions_refuse_a_blank_cause_storey_or_id(cause, storey, ids):
    refuse(BimModel(), lambda m: m.ask(cause, storey, ids), "bad-question")


def test_questions_can_be_asked_on_a_closed_storey():
    m = built(box())
    m.close_storey("00")
    assert isinstance(m.ask("no storey height", "00", tuple(m.walls)), Accepted)


def test_questions_are_part_of_the_state():
    m = BimModel()
    before = m.snapshot()
    m.ask("no storey height", "00", ("W1",))
    assert m.snapshot() != before


def test_questions_a_refused_add_leaves_its_question_unchanged():
    m = BimModel()
    q = m.ask("wall face hidden", "00", ("C3",)).id
    refuse(m, add(wall((0, 0), (10, 0), t=0.05, basis=Basis.ASSUMED, question=q)), "thickness")
    assert m.questions[q].elements == ("C3",)
