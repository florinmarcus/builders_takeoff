"""Tech golden L2, T-L2-W: the wall-picture reader (extract/wallpic.py) on a plan drawn by code, known runs exact.

A failure here is a bug in the reader, never a reason to edit the known answers (architecture/design/tech-golden.md).
"""
import pytest

import tl2_wallpic_plan as T
from extract import wallpic as W

pytestmark = pytest.mark.tech_l2


@pytest.fixture(scope="module")
def sheet():
    return W.from_data(T.plan())


def runs_by(sheet):
    assert len(sheet["plans"]) == 1, [p["plan_title"] for p in sheet["plans"]]   # the key's swatches are not a plan
    got = {}
    for r in sheet["plans"][0]["runs"]:
        got[(r["side"], r["kind"])] = got.get((r["side"], r["kind"]), 0) + r["length_m"]
    return got


def test_the_plan_is_read_at_its_scale_and_named_by_its_title(sheet):
    assert sheet["scale"] == T.SCALE
    p = sheet["plans"][0]
    assert p["plan_title"] == "Ground Floor Plan" and p["storey"] == "gf"


@pytest.mark.parametrize("side,kind", sorted(T.KNOWN))
def test_each_known_run_is_read_within_tolerance(sheet, side, kind):
    got = runs_by(sheet).get((side, kind), 0)
    assert abs(got - T.KNOWN[(side, kind)]) <= T.TOL_M, (side, kind, got, T.KNOWN[(side, kind)])


def test_nothing_but_the_drawn_walls_is_read_inside(sheet):
    """The dimension, the extension lines, the fitting and the radiator add nothing: no other side or kind inside."""
    inside = {k: v for k, v in runs_by(sheet).items() if k[0] != "external"}
    assert set(inside) == set(T.KNOWN), sorted(inside)


def test_two_stud_walls_with_a_radiator_between_are_two_walls(sheet):
    studs = [r for r in sheet["plans"][0]["runs"] if r["side"] == "internal" and r["kind"] == "board"
             and abs(r["line"][1] - r["line"][3]) < 1]           # D and E run along x
    assert len(studs) == 2 and all(r["thick_mm"] <= W.STUD_MAX_MM for r in studs), studs


def test_the_external_wall_is_external_all_round(sheet):
    ext = runs_by(sheet).get(("external", "hatch"), 0)
    assert ext >= 2 * (T.IN_W + T.IN_H) - 4 * T.TOL_M           # the inside girth at least


def test_each_kind_takes_its_key_row(sheet):
    p = sheet["plans"][0]
    for b in p["by_kind"]:
        if b["side"] != "external":
            assert b["key_rows"] == T.KEY_ROWS[b["kind"]], b
    assert p["separating_wall_m"] == pytest.approx(2 * (T.IN_W - 6 - T.T / 2), abs=2 * T.TOL_M)
