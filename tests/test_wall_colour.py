"""W1.596: our code tells the colour of each part of an inside wall (design: architecture/design/wall-colours.md). Every plan is drawn here, every size invented."""
from __future__ import annotations

import math
import random

import pytest

pymupdf = pytest.importorskip("pymupdf")  # needs the bim dependency group: uv sync --group bim

from bim.joblist import held as hh
from bim.reader.job.wall_colour import NO_FILL, NOT_CLEAR, PT, Strip, parts, strip
from tests import joblist_house as d
from tests.test_run_parts import G

GREY, GREY2, BLACK, RED = (0.6, 0.6, 0.6), (0.604, 0.604, 0.604), (0, 0, 0), (1, 0, 0)
SCALE = 50                                # 1 m is 20 mm of paper


def name(rgb):
    return "#" + "".join(f"{round(c * 255):02x}" for c in rgb)


class Plan:
    """A sheet drawn in metres of the building, y up, its upper left corner at 0, 0."""

    def __init__(self, tmp_path, scale=SCALE, rotate=0):
        self.at, self.scale, self.rotate, self.doc = tmp_path / "plan.pdf", scale, rotate, pymupdf.open()
        self.on = self.doc.new_page(width=420 * PT, height=297 * PT)
        if rotate:
            self.on.set_rotation(rotate)

    def p(self, x, y):
        q = pymupdf.Point(x * 1000 / self.scale * PT, -y * 1000 / self.scale * PT)
        return q * self.on.derotation_matrix

    def shape(self, *pts, fill=None, line=None, wide=0.25):
        s = self.on.new_shape()
        s.draw_polyline([self.p(*q) for q in (*pts, pts[0])])
        s.finish(color=line, fill=fill, width=wide * PT, closePath=True)
        s.commit()

    def line(self, a, b, colour=BLACK, wide=0.25):
        self.on.draw_line(self.p(*a), self.p(*b), color=colour, width=wide * PT)

    def wall(self, x0, x1, y=-5.0, thick=0.1, fill=None, line=BLACK):
        """A level wall: its fill, then its two faces as lines."""
        if fill:
            self.shape((x0, y - thick / 2), (x1, y - thick / 2), (x1, y + thick / 2), (x0, y + thick / 2), fill=fill)
        if line:
            for s in (-1, 1):
                self.line((x0, y + s * thick / 2), (x1, y + s * thick / 2), line)

    def read(self, *strips):
        self.doc.save(self.at)
        return list(parts(self.at, 0, self.scale, {str(n): x for n, x in enumerate(strips)}).values())


def level(x0, x1, y=-5.0, thick=0.1, doors=()):
    return Strip((x0, y), (x1, y), thick, tuple(doors))


def near(got, want, off=0.01):
    assert [x[2] for x in got] == [x[2] for x in want], got
    assert all(a == pytest.approx(c, abs=off) and b == pytest.approx(d, abs=off) for (a, b, _), (c, d, _) in zip(got, want, strict=True)), got


@pytest.mark.parametrize("line", [BLACK, None, RED])
@pytest.mark.parametrize(("fill", "called"), [(GREY, name(GREY)), (BLACK, "#000000"), (None, NO_FILL)])
def test_one_wall_of_one_colour(tmp_path, fill, called, line):
    p = Plan(tmp_path)
    p.wall(2, 7, fill=fill, line=line)
    near(p.read(level(2, 7))[0], [(0, 5, called)])


def test_two_near_greys_are_two_groups(tmp_path):
    p = Plan(tmp_path)
    p.wall(2, 5, fill=GREY)
    p.wall(5, 9, fill=GREY2)
    near(p.read(level(2, 9))[0], [(0, 3, name(GREY)), (3, 7, name(GREY2))])


def test_what_is_seen_counts_and_not_what_lies_under_it(tmp_path):
    p = Plan(tmp_path)
    p.wall(2, 7, fill=GREY)
    p.wall(2, 7, fill=(1, 1, 1))
    near(p.read(level(2, 7))[0], [(0, 5, NO_FILL)])


@pytest.mark.parametrize("line_at_the_change", [False, True])
def test_a_wall_that_changes_on_its_way_from_either_end(tmp_path, line_at_the_change):
    p = Plan(tmp_path)
    p.wall(2, 5, fill=GREY)
    p.wall(5, 9)
    if line_at_the_change:
        p.line((5, -5.05), (5, -4.95))
    there, back = p.read(level(2, 9), Strip((9, -5.0), (2, -5.0), 0.1))
    near(there, [(0, 3, name(GREY)), (3, 7, NO_FILL)])
    near(back, [(0, 4, NO_FILL), (4, 7, name(GREY))])


@pytest.mark.parametrize("apart", [0.03, 0.1, 0.4, 1.0])
@pytest.mark.parametrize("slope", [0.0, 0.05, 0.1, 0.3])
def test_a_hatch_is_not_clear_and_never_no_fill(tmp_path, apart, slope):
    """Strokes from face to face, near each other or far, straight across or leaning."""
    p = Plan(tmp_path)
    p.wall(2, 7)
    for k in range(int(5 / apart)):
        x = 2 + apart * (k + 0.5)
        p.line((x, -5.05), (min(x + slope, 7), -4.95), wide=0.13)
    near(p.read(level(2, 7))[0], [(0, 5, NOT_CLEAR)])


@pytest.mark.parametrize("lean", [0, 0.3, 1.0])
def test_lines_of_sizes_across_a_wall_are_not_the_walls_however_many(tmp_path, lean):
    """One, and four that stand 1 m apart, each half a metre past the wall; over white and over a fill."""
    p = Plan(tmp_path)
    for y in (-5, -7, -9):
        p.wall(2, 7, y=y, fill=GREY if y == -9 else None)
        for x in (3, *(() if y == -5 else (4, 5, 6))):
            p.line((x - lean / 2, y - 0.5), (x + lean / 2, y + 0.5))
    one, four, grey = p.read(*(level(2, 7, y=y) for y in (-5, -7, -9)))
    near(one, [(0, 5, NO_FILL)])
    near(four, [(0, 5, NO_FILL)])
    near(grey, [(0, 5, name(GREY))])


@pytest.mark.parametrize(("apart", "over"), [(0.2, 0.05), (1.0, 0.05), (0.08, 0.5), (0.08, 0.05)])
def test_a_hatch_whose_strokes_run_past_the_faces_is_not_clear(tmp_path, apart, over):
    """A loose clip, far or close; and no clip at all, where the strokes stand closer together than the wall is thick."""
    p = Plan(tmp_path)
    p.wall(2, 7)
    for k in range(int(4.8 / apart)):
        p.line((2.1 + k * apart, -5.05 - over), (2.1 + k * apart, -4.95 + over), wide=0.13)
    near(p.read(level(2, 7))[0], [(0, 5, NOT_CLEAR)])


@pytest.mark.parametrize("scale", [50, 100])
def test_a_hatch_of_the_thinnest_strokes_is_seen(tmp_path, scale):
    """Strokes of 0.01 mm: thinner than a pixel, and a person sees them."""
    p = Plan(tmp_path, scale=scale)
    p.wall(2, 12, thick=0.3)
    for k in range(10):
        p.line((2.37 + k * 0.97, -5.15), (2.39 + k * 0.97, -4.85), wide=0.01)
    near(p.read(level(2, 12, thick=0.3))[0], [(0, 10, NOT_CLEAR)])


@pytest.mark.parametrize("lean", [0.003, 0.006, 0.012])
def test_a_stroke_that_leans_by_a_pixel_between_two_black_walls_is_still_ink(tmp_path, lean):
    """Each of its slices is black from a face to half the way, as the line of a face would be."""
    p = Plan(tmp_path, scale=100)
    p.shape((1, -5.1), (8, -5.1), (8, -6), (1, -6), fill=BLACK)
    p.shape((1, -4.9), (8, -4.9), (8, -4), (1, -4), fill=BLACK)
    for k in range(4):
        p.line((2.5 + k * 1.1, -5.1), (2.5 + k * 1.1 + lean, -4.9), wide=0.05)
    near(p.read(level(2, 7, thick=0.2))[0], [(0, 5, NOT_CLEAR)])


def test_a_line_of_sizes_does_not_clear_a_hatch_beside_it(tmp_path):
    p = Plan(tmp_path)
    p.wall(2, 7)
    p.line((3, -6), (3, -4))
    for k in range(4):
        p.line((4 + k * 0.5, -5.05), (4.1 + k * 0.5, -4.95), wide=0.13)
    near(p.read(level(2, 7))[0], [(0, 5, NOT_CLEAR)])


@pytest.mark.parametrize("ends", [False, True])
def test_a_dense_hatch_beside_white_with_a_line_of_sizes_is_never_no_fill(tmp_path, ends):
    """White from 2 to 3, a close leaning hatch from there to 7, and a line of sizes in the white; or walls across its ends."""
    p = Plan(tmp_path)
    p.wall(2, 7)
    for k in range(130):
        p.line((3 + k * 0.03, -5.05), (3.1 + k * 0.03, -4.95), wide=0.13)
    p.line((2.5, -6), (2.5, -4))
    for x in (2, 7) if ends else ():
        p.shape((x - 0.05, -8), (x + 0.05, -8), (x + 0.05, -2), (x - 0.05, -2), fill=BLACK)
    near(p.read(level(2, 7))[0], [(0, 5, NOT_CLEAR)])


@pytest.mark.parametrize("beside", [(0.9, 0.95, 1.0), BLACK])
@pytest.mark.parametrize("over", [0.0, 0.05])
def test_a_sparse_hatch_between_two_rooms_with_a_colour_is_never_no_fill(tmp_path, beside, over):
    """The tint of a floor, or a black wall, on both sides of it fills the rows outside the faces: that is no line that goes on."""
    p = Plan(tmp_path)
    for a, b in ((-5.05, -6), (-4.95, -4)):
        p.shape((1, a), (8, a), (8, b), (1, b), fill=beside)
    p.wall(2, 7)
    for k in range(4):
        p.line((2.5 + k, -5.05 - over), (2.55 + k, -4.95 + over), wide=0.13)
    near(p.read(level(2, 7))[0], [(0, 5, NOT_CLEAR)])


def test_a_line_of_sizes_over_two_rooms_with_a_tint_is_still_not_the_walls(tmp_path):
    p = Plan(tmp_path)
    for a, b in ((-5.05, -6), (-4.95, -4)):
        p.shape((1, a), (8, a), (8, b), (1, b), fill=(0.9, 0.95, 1.0))
    p.wall(2, 7)
    p.line((3, -6), (3, -4))
    p.line((5, -6), (5.5, -4))
    near(p.read(level(2, 7))[0], [(0, 5, NO_FILL)])


@pytest.mark.parametrize("line", [BLACK, None])
def test_a_fill_that_spills_over_one_face_by_a_lines_width(tmp_path, line):
    p = Plan(tmp_path)
    p.shape((2, -5.05), (7, -5.05), (7, -4.95 + 0.0125), (2, -4.95 + 0.0125), fill=GREY)
    p.wall(2, 7, line=line)
    p.line((2, -5.01), (7, -5.01), wide=0.13)                 # and a thin line runs along inside it
    near(p.read(level(2, 7))[0], [(0, 5, name(GREY))])


def test_a_word_over_a_white_wall_makes_it_not_clear_and_over_a_fill_it_does_not(tmp_path):
    p = Plan(tmp_path)
    p.wall(2, 7)
    p.wall(2, 7, y=-7, fill=GREY)
    for y in (-5.04, -7.04):
        p.on.insert_text(p.p(4, y), "FD30", fontsize=5)
    white, grey = p.read(level(2, 7), level(2, 7, y=-7))
    near(white, [(0, 5, NOT_CLEAR)])
    near(grey, [(0, 5, name(GREY))])


def test_a_door_takes_the_word_of_the_wall_on_both_sides(tmp_path):
    p = Plan(tmp_path)
    for y, left, right in ((-3, GREY, GREY), (-5, GREY, BLACK), (-7, None, None)):
        p.wall(2, 4, y=y, fill=left)
        p.wall(5, 7, y=y, fill=right)
        p.line((4, y), (4.5, y + 0.8))                        # its leaf
        for x in (4, 5):
            p.line((x, y - 0.05), (x, y + 0.05))
    same, two, white = p.read(*(level(2, 7, y=y, doors=[(2, 3)]) for y in (-3, -5, -7)))
    near(same, [(0, 5, name(GREY))])
    near(two, [(0, 2, name(GREY)), (2, 3, NOT_CLEAR), (3, 5, "#000000")])
    near(white, [(0, 5, NO_FILL)])


def test_a_door_at_the_end_of_a_wall_takes_the_piece_beside_it_and_a_wall_that_is_all_door_is_not_clear(tmp_path):
    p = Plan(tmp_path)
    p.wall(3, 7, fill=GREY)
    end, nib, all_door = p.read(level(2, 7, doors=[(0, 1)]), level(1.95, 7, doors=[(0.05, 1.05)]), level(2, 3, doors=[(0, 1)]))
    near(end, [(0, 5, name(GREY))])
    near(nib, [(0, 5.05, name(GREY))])
    near(all_door, [(0, 1, NOT_CLEAR)])


def test_the_corner_of_another_wall_at_its_end_is_not_its_colour(tmp_path):
    p = Plan(tmp_path)
    p.wall(2, 7, fill=GREY)
    p.shape((1.95, -8), (2.05, -8), (2.05, -2), (1.95, -2), fill=BLACK)
    near(p.read(level(2, 7))[0], [(0, 5, name(GREY))])


def test_a_thin_wall_is_not_the_colour_of_its_two_lines(tmp_path):
    """0.5 mm of paper between two lines of 0.25 mm: half of it is line."""
    p = Plan(tmp_path, scale=100)
    p.wall(2, 7, thick=0.05)
    p.wall(2, 7, y=-7, thick=0.05, fill=GREY)
    white, grey = p.read(level(2, 7, thick=0.05), level(2, 7, y=-7, thick=0.05))
    near(white, [(0, 5, NO_FILL)])
    near(grey, [(0, 5, name(GREY))])


def test_many_colours_in_one_wall_are_not_clear(tmp_path):
    p = Plan(tmp_path)
    for k in range(100):
        p.wall(2 + k * 0.05, 2.05 + k * 0.05, fill=(k / 100, 0.5, 0.2))
    near(p.read(level(2, 7))[0], [(0, 5, NOT_CLEAR)])


@pytest.mark.parametrize("rotate", [0, 90, 180, 270])
def test_a_sheet_that_is_turned(tmp_path, rotate):
    """The wall lies where the sheet as it is shown has it: neither axis is turned over, and the scale is kept."""
    p = Plan(tmp_path, rotate=rotate, scale=25)
    p.wall(1, 3, y=-2, fill=GREY)
    p.wall(3, 4, y=-2, fill=RED)
    near(p.read(level(1, 4, y=-2))[0], [(0, 2, name(GREY)), (2, 3, name(RED))])


@pytest.mark.parametrize("turned", [0, 90, 180, 270])
def test_a_turned_sheet_by_the_readers_own_way_from_its_lines(tmp_path, turned):
    """Drawn in the page's own frame, then the page is turned. The reader finds the lines there and turns them into the sheet as it is shown
    (`displayed`); the walls held stand in that frame, and so does the picture that is looked at."""
    from bim.reader.floor.texts import displayed
    from bim.reader.sheet_vectors import read_vectors
    page = (doc := pymupdf.open()).new_page(width=420 * PT, height=297 * PT)
    page.draw_rect(pymupdf.Rect(320 * PT, 20 * PT, 380 * PT, 24 * PT), color=None, fill=GREY)
    page.draw_rect(pymupdf.Rect(380 * PT, 20 * PT, 400 * PT, 24 * PT), color=None, fill=RED)
    for y in (20, 24):
        page.draw_line((320 * PT, y * PT), (400 * PT, y * PT), width=0.25 * PT)
    page.set_rotation(turned)
    doc.save(at := tmp_path / "plan.pdf")
    with pymupdf.open(at) as pdf:
        show = displayed(pdf[0])
    one, other = ((show(x.a), show(x.b)) for x in read_vectors(at).segments)
    start, end = (((a[0] + b[0]) / 2 * SCALE / 1000, -(a[1] + b[1]) / 2 * SCALE / 1000) for a, b in zip(one, other, strict=True))
    near(parts(at, 0, SCALE, {"W": Strip(start, end, 0.2)})["W"], [(0, 3, name(GREY)), (3, 4, name(RED))])


def test_a_wall_off_the_sheet_is_not_clear_and_never_no_fill(tmp_path):
    p = Plan(tmp_path)
    p.wall(2, 7)
    off, half = p.read(level(2, 7, y=3), Strip((-3, -5), (2, -5), 0.1))
    near(off, [(0, 5, NOT_CLEAR)])
    assert half[0][2] == NOT_CLEAR and half[0][1] >= 3 - 0.01


@pytest.mark.parametrize("seed", range(40))
def test_random_walls_at_any_angle_make_up_each_wall(tmp_path, seed):
    """Random pieces of four fills, each longer than the wall is thick; doors anywhere. The parts are the drawn ones, and make the wall to the last digit."""
    by = random.Random(seed)
    p, strips, want = Plan(tmp_path, scale=by.choice([20, 50, 100])), [], []
    wide, turn = 420 * p.scale / 1000, by.uniform(-0.15, 0.15)        # one for all: none crosses another or leaves the sheet
    for k in range(4):
        thick = by.uniform(0.05, 0.3)
        y = -p.scale * 0.297 * (k + 1) / 5
        cuts, fills = [0.0], []
        while cuts[-1] < wide * 0.6:
            cuts.append(cuts[-1] + by.uniform(2 * thick, wide / 4))
            fills.append(by.choice([f for f in (GREY, GREY2, BLACK, None) if not fills or f != fills[-1]]))
        u, v = (math.cos(turn), math.sin(turn)), (-math.sin(turn), math.cos(turn))
        def at(t, s, u=u, v=v, y=y):
            return wide * 0.05 + u[0] * t + v[0] * s, y + u[1] * t + v[1] * s
        for a, b, f in zip(cuts, cuts[1:], fills, strict=False):
            if f:
                p.shape(at(a, -thick / 2), at(b, -thick / 2), at(b, thick / 2), at(a, thick / 2), fill=f)
        wide_mm = by.choice([0.05, 0.1, 0.25, 0.35])
        for s in (-1, 1):
            p.line(at(0, s * thick / 2), at(cuts[-1], s * thick / 2), wide=wide_mm)
        strips.append(Strip(at(0, 0), at(cuts[-1], 0), thick))
        want.append([(a, b, name(f) if f else NO_FILL) for a, b, f in zip(cuts, cuts[1:], fills, strict=False)])
    for got, right, w in zip(p.read(*strips), want, strips, strict=True):
        near(got, right, off=w.thick / 10)
        assert got[0][0] == 0 and got[-1][1] == math.dist(w.start, w.end) and all(x[1] == y[0] for x, y in zip(got, got[1:], strict=False))


def test_the_library_draws_as_before_after_it(tmp_path):
    was = pymupdf.TOOLS.show_aa_level()
    p = Plan(tmp_path)
    p.wall(2, 7)
    p.read(level(2, 7))
    assert pymupdf.TOOLS.show_aa_level() == was


def test_a_long_thin_wall_that_leans_is_drawn_in_clips_and_read_the_same(tmp_path):
    p = Plan(tmp_path, scale=100)
    u = math.sqrt(0.5)
    def at(t, s):
        return 1 + u * t + u * s, -28 + u * t - u * s
    for a, b in ((0, 13), (21, 36)):
        p.shape(at(a, -0.05), at(b, -0.05), at(b, 0.05), at(a, 0.05), fill=GREY)
    for s in (-0.05, 0.05):
        p.line(at(0, s), at(36, s))
    near(p.read(Strip(at(0, 0), at(36, 0), 0.1))[0], [(0, 13, name(GREY)), (13, 21, NO_FILL), (21, 36, name(GREY))])


def test_a_held_wall_is_looked_at_by_its_own_line_and_without_its_doors():
    """The door is 0.9 m wide, its middle 1.5 m up the plan."""
    doors = d.doors(d.door(1, "P", (d.P + 0.05, 1.5), hole_w=[0.9, "schedule"], hole_h=[2.1, "schedule"]))
    m = hh.hold([hh.Reading(G, d.ground(), doors, 50, "P-1")]).model
    wall, = (w for w in m.walls.values() if any(o.wall == w.id for o in m.openings.values()) and not w.external)
    got = strip(m, wall.id)
    assert (got.start, got.end, got.thick) == (wall.start, wall.end, wall.thickness)
    (a, b), = got.open
    middle = (a + b) / 2
    assert b - a == pytest.approx(0.9) and got.start[1] + (got.end[1] - got.start[1]) * middle / wall.length == pytest.approx(1.5)
