"""One tiny code-drawn sheet per cause of a missed wall found on real plans (design: bim-reader.md, "Why code misses
walls" and "The loop that stops us going in circles"). Named after the cause, never the job; our own geometry. Red
before its fix. Drawn as the drawing reader's own input (`SheetVectors`, paper mm at 1:50), no PyMuPDF.
"""
import math

import pytest

from bim.reader.sheet_vectors import Segment
from tests.test_finders import (
    BOX,
    STYLES,
    THIN_W,
    WALL_W,
    find,
    offer_all,
    paper,
    run_finder,
    vectors,
)

PATTERN_W = 0.25      # paper mm: between the wall weight and the dimension weight, so it counts as a wall weight
GLASS_W = 0.2         # paper mm: a window's glass and sill lines, lighter than the wall (F-009: 0.169 against 0.508)


def dashed_pattern(x0=-2.0, y0=-2.0, x1=12.0, y1=10.0, step=0.6, dash=0.15, apart=0.08, gap=0.25):
    """A floor or material pattern: short dashes in pairs, all at 135 degrees, in rows across a region (plan metres).
    Each pair is two dashes `apart` across, like a wall's two faces seen through a keyhole."""
    u = (math.cos(math.radians(45)), math.sin(math.radians(45)))       # along the dashes, plan metres, y up
    n = (-u[1], u[0])
    segs, k = [], 0
    c = ((x0 + x1) / 2, (y0 + y1) / 2)
    reach = math.hypot(x1 - x0, y1 - y0) / 2
    t = -reach
    while t <= reach:
        for side in (0.0, apart):
            s = -reach
            while s <= reach:
                p = (c[0] + u[0] * s + n[0] * (t + side), c[1] + u[1] * s + n[1] * (t + side))
                q = (p[0] + u[0] * dash, p[1] + u[1] * dash)
                if x0 <= p[0] <= x1 and y0 <= p[1] <= y1 and x0 <= q[0] <= x1 and y0 <= q[1] <= y1:
                    k += 1
                    segs.append(Segment(paper(*p), paper(*q), PATTERN_W, 20000 + k))
                s += dash + gap
        t += step
    return segs


def long_lines_at_the_pattern_weight():
    """A few long lines at the pattern's weight elsewhere on the sheet (a title-block frame), so the weight counts as
    a wall weight, as it does on a real sheet."""
    return [Segment(paper(20, y), paper(30, y), PATTERN_W, 30000 + i) for i, y in enumerate((0, 1, 2))]


def _dash_pairs(cands):
    return [c for c in cands if c.primitives and min(c.primitives) >= 20000 and max(c.primitives) < 30000]


def test_a_dashed_pattern_is_not_a_wall():
    """The habit floor_pattern (seam A) marks the dashes; the two-line finder then pairs none. Without the habit the
    finder alone pairs them: the habit, not the finder, holds the rule (W1.177)."""
    from bim.reader.candidates import Drawing, style_profile
    from bim.reader.finders.two_line import TwoLineFinder
    from bim.reader.habits.floor_pattern import HABIT
    vec = vectors([], "two-line", extra_segments=dashed_pattern() + long_lines_at_the_pattern_weight())
    assert _dash_pairs(run_finder("two-line", vec))
    d = Drawing(vec, 50, style_profile(vec, 50))
    ev = HABIT.detect(d)
    assert ev is not None and ev.habit == "floor_pattern" and len(ev.marks) > 100
    assert _dash_pairs(TwoLineFinder().find(HABIT.apply(d, ev))) == []


@pytest.mark.parametrize("style", STYLES)
def test_a_box_under_a_dashed_pattern_running_past_it_still_closes_with_four_walls(style):
    extra = dashed_pattern() + long_lines_at_the_pattern_weight()
    m, _, r = offer_all(find(vectors(BOX, style, extra_segments=extra)))
    assert r.accepted and len(m.walls) == 4, (style, len(m.walls))
    assert sorted(round(w.length, 3) for w in m.walls.values()) == [7.7, 7.7, 9.7, 9.7]


def windows_in_the_south_wall(style):
    """The box with two windows in its south wall: the wall is drawn in three pieces, each window as thin lines
    across the opening (frame and glass)."""
    pieces = [(0, 0, 2.5, 0.3), (4.0, 0, 6.0, 0.3), (7.5, 0, 10, 0.3)]
    walls = pieces + BOX[1:]
    glass = []
    for x0, x1 in ((2.5, 4.0), (6.0, 7.5)):
        glass += [Segment(paper(x0, y), paper(x1, y), THIN_W, 40000 + int(x0 * 10) + i)
                  for i, y in enumerate((0.0, 0.15, 0.3))]
    return vectors(walls, style, extra_segments=glass)


def window_frames_drawn_as_lines(style):
    """The box with two windows in its south wall, each frame also drawn as two lines at the wall weight from the
    outer face 0.07 m in (under a third of the 0.3 m wall, as real frames are: F-009 about a fifth), across the
    opening (the frame habit, W1.177)."""
    frames = []
    for x0, x1 in ((2.5, 4.0), (6.0, 7.5)):
        frames += [Segment(paper(x0, y), paper(x1, y), WALL_W, 41000 + int(x0 * 10) + i)
                   for i, y in enumerate((0.0, 0.07))]
    vec = windows_in_the_south_wall(style)
    vec.segments.extend(frames)
    return vec


@pytest.mark.parametrize("style", STYLES)
def test_a_window_frame_drawn_as_two_lines_is_not_a_wall(style):
    """Red before the habit window_frame (W1.177): the frame read as a thin wall inside the real one."""
    m, outs, r = offer_all(find(window_frames_drawn_as_lines(style)))
    assert r.accepted and len(m.walls) == 4, (style, len(m.walls), len(outs))
    assert sorted(round(w.length, 3) for w in m.walls.values()) == [7.7, 7.7, 9.7, 9.7]


def windows_drawn_in_several_lines(style):
    """The box with two windows in its south wall, each drawn as a real plan draws one (F-009, W1.180): a sill line
    0.07 m outside, frame stubs 0.10 m in at each jamb (at the wall weight), glass lines 0.15 and 0.20 m in and an inner
    sill 0.25 m in (lighter, as F-009 draws them), so the outer face's nearest line is window ink, not the inner face."""
    ink = []
    for i, (x0, x1) in enumerate(((2.5, 4.0), (6.0, 7.5))):
        n = 42000 + i * 10
        rows = [(-0.07, x0 - 0.15, x1 + 0.15), (0.10, x0 - 0.10, x0), (0.10, x1, x1 + 0.10), (0.15, x0, x1),
                (0.20, x0, x1), (0.25, x0 - 0.15, x1 + 0.15)]
        ink += [Segment(paper(a, y), paper(b, y), WALL_W if b - a <= 0.10 + 1e-9 else GLASS_W, n + k)
                for k, (y, a, b) in enumerate(rows)]
    vec = windows_in_the_south_wall(style)
    vec.segments.extend(ink)
    return vec


@pytest.mark.parametrize("style", STYLES)
def test_a_window_drawn_in_several_lines_leaves_one_wall(style):
    """Red before the habit glass_line (W1.180): the face pairs with the window's ink, the wall is lost or split."""
    m, outs, r = offer_all(find(windows_drawn_in_several_lines(style)))
    assert r.accepted and len(m.walls) == 4, (style, len(m.walls), len(outs))
    assert sorted(round(w.length, 3) for w in m.walls.values()) == [7.7, 7.7, 9.7, 9.7]


@pytest.mark.parametrize("style", STYLES)
def test_a_wall_split_by_clean_windows_is_one_wall(style):
    """A guard: pieces on the same faces join across an opening. The split seen on a real plan has another cause,
    not reproduced yet (parking lot, W1.173)."""
    m, _, r = offer_all(find(windows_in_the_south_wall(style)))
    assert r.accepted and len(m.walls) == 4, (style, len(m.walls))


def test_walls_drawn_as_a_picture_are_found(tmp_path):
    """Walls in a picture: the page carries the plan as an image, only text and a dimension as vectors. Red until
    the picture finder (its own brief: the finders' input has no pixels today)."""
    pymupdf = pytest.importorskip("pymupdf")
    from bim.reader.sheet_vectors import read_vectors
    from bim.reader.wall_faces import candidates_of
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 400, 330), 0)
    pix.set_rect(pix.irect, (255, 255, 255))
    for r in ((0, 0, 400, 12), (388, 0, 400, 330), (0, 318, 400, 330), (0, 0, 12, 330)):   # 0.3 m walls, 10 m box
        pix.set_rect(pymupdf.IRect(*r), (128, 128, 128))
    doc = pymupdf.open()
    page = doc.new_page(width=842, height=595)
    k = 72 / 25.4
    page.insert_image(pymupdf.Rect(40 * k, 90 * k, 240 * k, 255 * k), pixmap=pix)
    page.insert_text((40 * k, 30 * k), "GROUND FLOOR PLAN", fontsize=20)
    page.insert_text((40 * k, 40 * k), "SCALE 1:50", fontsize=9)
    page.draw_line((40 * k, 270 * k), (240 * k, 270 * k), width=0.3)
    doc.save(tmp_path / "picture.pdf")
    found = candidates_of(read_vectors(tmp_path / "picture.pdf"), "00")
    if len(found.candidates) != 4:
        pytest.xfail("walls in a picture: own brief (W1.173 diagnosis); no vector finder can see them")
    assert len(found.candidates) == 4
