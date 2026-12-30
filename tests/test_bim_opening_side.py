"""Which side of the house an elevation shows, and where it lies along it (W1.437; design: heights-off-elevations.md, "Which side it shows").
Drawn by code, sizes invented."""
from __future__ import annotations

import pytest

np = pytest.importorskip("numpy")

from bim.reader.job.opening_heights import Opening  # noqa: E402
from bim.reader.job.opening_lines import frames  # noqa: E402
from bim.reader.job.opening_side import Frame, where  # noqa: E402

PX = 0.005
FRONT = [(0, 1.0, 2.2), (0, 3.0, 3.8), (0, 6.0, 7.5), (1, 1.0, 2.2), (1, 4.5, 5.3)]           # storey, from, to; the front faces down the page
BACK = [(0, 0.8, 3.0), (0, 5.0, 5.9), (1, 0.8, 1.6), (1, 6.4, 7.6)]
UP = {0: (1.0, 2.3), 1: (3.9, 5.0)}


def opening(name, storey, a, b, y=0.0):
    return Opening(name, storey, False, ((a, y), (b, y)))


def house(front=FRONT, back=BACK):
    return {"front": ((0, -1), [opening(f"F{i}", *x) for i, x in enumerate(front)]), "back": ((0, 1), [opening(f"B{i}", *x, y=8.0) for i, x in enumerate(back)])}


def drawn(openings, shift, flip=False):
    """The frames of one side, as an elevation has them."""
    return [Frame(*sorted((shift + (-a if flip else a), shift + (-b if flip else b))), *UP[s]) for s, a, b in openings]


def test_the_side_and_the_shift_are_found():
    got = where(drawn(FRONT, 2.0), house())
    assert got.side == "front" and got.shift == pytest.approx(2.0)
    got = where(drawn(BACK, 9.5, flip=True), house())                            # seen from behind, right is left
    assert got.side == "back" and got.shift == pytest.approx(9.5)


def test_a_drawing_the_wrong_way_round_is_asked():
    got = where(drawn(FRONT, 9.5, flip=True), house())
    assert got.side is None and "mirror" in got.why


def test_a_front_that_is_its_own_mirror_is_asked():
    even = [(0, 1.0, 2.2), (0, 4.0, 5.0), (0, 6.8, 8.0), (1, 1.0, 2.2), (1, 6.8, 8.0)]
    assert where(drawn(even, 0.0), house(front=even)).side is None


def test_two_sides_alike_are_asked():
    turned = [(s, 10 - b, 10 - a) for s, a, b in FRONT]
    got = where(drawn(FRONT, 0.0), house(back=turned))
    assert got.side is None and {"front", "back"} <= {f.side for f in got.fits}


def test_a_row_of_like_windows_that_fits_one_off_is_asked():
    row = [(0, float(x), x + 1.0) for x in range(0, 12, 2)]
    assert where(drawn(row[:5], 0.0), house(front=row)).side is None


def test_a_missing_frame_and_strange_ones_do_not_matter():
    more = [Frame(11.0, 12.0, 1.0, 2.3), Frame(4.9, 5.4, 6.0, 6.5)]
    got = where([*drawn(FRONT, 2.0)[1:], *more], house())
    assert got.side == "front" and got.shift == pytest.approx(2.0)


def test_the_storeys_stand_in_the_plans_order():
    upside = [Frame(a + 2.0, b + 2.0, *UP[1 - s]) for s, a, b in FRONT]
    assert where(upside, house()).side is None


def test_too_few_openings_or_none_are_asked():
    assert where(drawn(FRONT[:2], 0.0), house(front=FRONT[:2], back=[])).side is None
    assert where([], house()).side is None and where(drawn(FRONT, 0.0), {}).side is None


def picture(shapes, frame):
    grey = np.full((round(6 / PX), round(12 / PX)), 235.0)
    for f in shapes:
        x0, x1, y0, y1 = (round(v / PX) for v in (f.left, f.right, 6 - f.head, 6 - f.foot))
        grey[y0:y1, x0:x1] = 0 if frame == "line" else 20
        t = 3 if frame == "line" else 12
        grey[y0 + t:y1 - t, x0 + t:x1 - t] = 235 if frame == "line" else 150
    return grey


@pytest.mark.parametrize("frame", ["line", "dark"])
def test_frames_are_found_in_a_picture_and_give_the_side(frame):
    seen = [Frame((a * PX), (b * PX), 6 - f * PX, 6 - h * PX) for a, b, h, f in frames(picture(drawn(FRONT, 2.0), frame), PX)]
    for f in drawn(FRONT, 2.0):
        assert any(max(abs(p - q) for p, q in zip((f.left, f.right, f.foot, f.head), (s.left, s.right, s.foot, s.head), strict=True)) < 0.02 for s in seen)
    got = where(seen, house())
    assert got.side == "front" and got.shift == pytest.approx(2.0, abs=0.02)


def test_a_tag_over_a_side_does_not_hide_the_frame():
    grey = picture([Frame(3.0, 4.2, 1.0, 2.4)], "line")
    grey[round(4.2 / PX):round(4.45 / PX), round(2.9 / PX):round(3.1 / PX)] = 250
    assert any(abs(a * PX - 3.0) < 0.02 and abs(b * PX - 4.2) < 0.02 and abs((f - h) * PX - 1.4) < 0.03 for a, b, h, f in frames(grey, PX))
