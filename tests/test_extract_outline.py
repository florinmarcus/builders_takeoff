"""P121 step 6: outer girth and footprint from wall lines."""
import pytest

from extract.outline import frame_of, outline

S = 50


def m(v):
    return v * 1000 / S


def box(x0, y0, x1, y1):
    return [(m(x0), m(y0), m(x1), m(y0)), (m(x1), m(y0), m(x1), m(y1)), (m(x1), m(y1), m(x0), m(y1)),
            (m(x0), m(y1), m(x0), m(y0))]


def test_box_with_a_door_gap_is_gross_girth():
    segs = [(0, 0, m(4), 0), (m(5), 0, m(10), 0)] + box(0, 0, 10, 8)[1:] + box(.3, .3, 9.7, 7.7)
    r = outline(segs, S)
    assert r["girth_m"] == pytest.approx(36, abs=0.2) and r["area_m2"] == pytest.approx(80, abs=1.5)


def test_splay_counts_its_true_length():
    segs = [(0, 0, m(10), 0), (m(10), 0, 0, m(10)), (0, m(10), 0, 0)]
    assert outline(segs, S)["girth_m"] == pytest.approx(20 + 10 * 2 ** .5, rel=0.01)


def test_l_shape_and_a_wide_gap_left_open():
    l_shape = [(0, 0, m(10), 0), (m(10), 0, m(10), m(4)), (m(10), m(4), m(4), m(4)), (m(4), m(4), m(4), m(10)),
               (m(4), m(10), 0, m(10)), (0, m(10), 0, 0)]
    assert outline(l_shape, S)["girth_m"] == pytest.approx(40, abs=0.2)
    wide = [(0, 0, m(3), 0), (m(7), 0, m(10), 0)] + box(0, 0, 10, 8)[1:]      # a 4 m gap: not closed
    r = outline(wide, S)
    assert r["area_m2"] < 40 and "doubt" in r
    assert "doubt" not in outline(l_shape, S)


def test_far_legend_on_the_same_layer_is_framed_out():
    walls = box(0, 0, 10, 8) * 30 + box(60, 0, 61, 1)                         # legend swatch 50 m away
    fr = frame_of(walls, S)
    assert outline(walls, S, frame=fr)["girth_m"] == pytest.approx(36, abs=0.2)
