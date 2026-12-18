"""The pixel finder alone (design: architecture/design/bim-reader.md, "Picture pages: walls found from pixels"). Red
first.

Pictures are drawn by code here, with their own small rasteriser (apart from the finder): a page of grey pixels at
150 dpi, 1:50, walls given as rectangles in plan metres (x0, y0, x1, y1), y up, as in tests/test_finders.py.
"""
import math

import pytest

np = pytest.importorskip("numpy")
pytestmark = pytest.mark.bim

K = 20.0                       # paper mm per metre at 1:50
DPI = 150
PAGE = (300.0, 220.0)          # paper mm
WALL_W, THIN_W = 0.35, 0.13    # paper mm


def paper(x, y):
    return (40 + x * K, 200 - y * K)


class Canvas:
    def __init__(self, dpi=DPI):
        self.dpi = dpi
        self.px = 25.4 / dpi
        self.grey = np.full((round(PAGE[1] / self.px), round(PAGE[0] / self.px)), 255, np.uint8)
        r, c = np.mgrid[0:self.grey.shape[0], 0:self.grey.shape[1]]
        self.y, self.x = (r + 0.5) * self.px, (c + 0.5) * self.px

    def line(self, a, b, w, level=0):
        (ax, ay), (bx, by) = a, b
        dx, dy = bx - ax, by - ay
        n2 = dx * dx + dy * dy or 1e-12
        t = np.clip(((self.x - ax) * dx + (self.y - ay) * dy) / n2, 0, 1)
        d = np.hypot(self.x - (ax + t * dx), self.y - (ay + t * dy))
        self.grey[d <= w / 2] = level

    def poly(self, pts, w=WALL_W):
        for a, b in zip(pts, pts[1:] + pts[:1]):
            self.line(a, b, w)

    def fill(self, r, level=153):
        (x0, y0), (x1, y1) = paper(r[0], r[3]), paper(r[2], r[1])
        self.grey[(self.x >= x0) & (self.x <= x1) & (self.y >= y0) & (self.y <= y1)] = level

    def wall(self, r, style="hatch", gap=1.5):
        c = [paper(r[0], r[1]), paper(r[2], r[1]), paper(r[2], r[3]), paper(r[0], r[3])]
        if style == "fill":
            self.fill(r)
        else:
            xs, ys = [p[0] for p in c], [p[1] for p in c]
            x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
            k = x0 - (y1 - y0)
            while k < x1:                                    # 45 degree hatch, clipped to the rectangle
                ax = max(k, x0)
                bx = min(k + (y1 - y0), x1)
                if bx > ax:
                    self.line((ax, y1 - (ax - k)), (bx, y1 - (bx - k)), THIN_W)
                k += gap
        self.poly(c)

    def text(self, at, words, h=2.5):
        """Capital letters drawn as strokes (a tiny stroke font), as a picture shows printed words."""
        font = {"E": [((0, 0), (0, 1)), ((0, 0), (.7, 0)), ((0, .5), (.6, .5)), ((0, 1), (.7, 1))],
                "L": [((0, 0), (0, 1)), ((0, 1), (.7, 1))], "T": [((0, 0), (.8, 0)), ((.4, 0), (.4, 1))],
                "H": [((0, 0), (0, 1)), ((.7, 0), (.7, 1)), ((0, .5), (.7, .5))],
                "O": [((0, .2), (0, .8)), ((.7, .2), (.7, .8)), ((.15, 0), (.55, 0)), ((.15, 1), (.55, 1))],
                "N": [((0, 0), (0, 1)), ((.7, 0), (.7, 1)), ((0, 0), (.7, 1))],
                "I": [((.2, 0), (.2, 1))], "U": [((0, 0), (0, .85)), ((.7, 0), (.7, .85)), ((.1, 1), (.6, 1))]}
        x, y = at
        for ch in words:
            for (a, b), (c, d) in font.get(ch, []):
                self.line((x + a * h, y + b * h), (x + c * h, y + d * h), 0.3)
            x += h if ch != " " else h * 0.8

    def drawing(self, scale=50):
        from bim.reader.candidates import Drawing, style_profile
        from bim.reader.sheet_pixels import PagePixels
        from bim.reader.sheet_vectors import SheetVectors
        vec = SheetVectors([], [], [], [], "")
        return Drawing(vec, scale, style_profile(vec, scale), PagePixels(self.grey, self.dpi))


def find(canvas, scale=50, ends=False):
    """The pixel finder's walls; its end squares (each band's ends, offered again as near-square pieces) only with
    `ends`."""
    from bim.reader.finders import FINDERS
    finder = next(f for f in FINDERS if f.id == "pixels")
    return [c for c in finder.find(canvas.drawing(scale)) if ends or not c.id.endswith(("end0", "end1"))]


def apart(c):
    """Distance between the two faces, paper mm (from the middle of face_a to the line of face_b)."""
    (a0, a1), (b0, b1) = c.face_a, c.face_b
    m = ((a0[0] + a1[0]) / 2, (a0[1] + a1[1]) / 2)
    dx, dy = b1[0] - b0[0], b1[1] - b0[1]
    return abs((m[0] - b0[0]) * dy - (m[1] - b0[1]) * dx) / math.hypot(dx, dy)


def length(c):
    return math.dist(*c.face_a)


PX = 25.4 / DPI


# ---- finds its style ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("style", ["hatch", "fill"])
def test_one_wall(style):
    cv = Canvas()
    cv.wall((0, 0, 4, 0.3), style)
    got = find(cv)
    assert len(got) == 1, got
    c = got[0]
    assert c.finder == "pixels" and c.kind == "unknown" and c.primitives
    assert math.isclose(apart(c), 0.3 * K, abs_tol=2 * PX)
    assert math.isclose(length(c), 4 * K, abs_tol=2 * PX)


def test_a_corner_runs_each_wall_to_the_corner():
    cv = Canvas()
    cv.wall((0, 0, 5, 0.3))
    cv.wall((0, 0.3, 0.3, 4))
    got = find(cv)
    assert len(got) == 2, got
    assert sorted(round(length(c) / K, 1) for c in got) == [4.0, 5.0]


def test_each_end_is_also_offered_as_a_square_piece():
    cv = Canvas()
    cv.wall((0, 0, 4, 0.3))
    got = find(cv, ends=True)
    assert len(got) == 3
    ends = [c for c in got if c.id.endswith(("end0", "end1"))]
    assert len(ends) == 2 and all(math.isclose(length(c), apart(c), abs_tol=PX) for c in ends)


def test_a_wall_with_an_opening_gives_two_pieces_on_the_same_faces():
    cv = Canvas()
    cv.wall((0, 0, 3, 0.3))
    cv.wall((4, 0, 8, 0.3))
    got = sorted(find(cv), key=lambda c: min(p[0] for p in c.face_a))
    assert len(got) == 2
    for c in got:
        assert math.isclose(apart(c), 0.3 * K, abs_tol=2 * PX)
    ys = sorted(round(p[1], 1) for c in got for p in (*c.face_a, *c.face_b))
    assert ys[0] == ys[3] and ys[4] == ys[7]          # both pieces share the two face lines


def test_a_wall_turned_45_degrees():
    cv = Canvas()
    a, n = (40.0, 150.0), (math.cos(math.radians(45)), -math.sin(math.radians(45)))
    t = (-n[1] * 0.3 * K, n[0] * 0.3 * K)
    pts = [a, (a[0] + n[0] * 80, a[1] + n[1] * 80), (a[0] + n[0] * 80 + t[0], a[1] + n[1] * 80 + t[1]),
           (a[0] + t[0], a[1] + t[1])]
    cv.poly(pts)
    for k in range(1, 54):                            # hatch across the wall
        p = (a[0] + n[0] * k * 1.5, a[1] + n[1] * k * 1.5)
        cv.line(p, (p[0] + t[0], p[1] + t[1]), THIN_W)
    got = find(cv)
    assert len(got) == 1, got
    assert math.isclose(apart(got[0]), 0.3 * K, abs_tol=2 * PX)
    assert math.isclose(length(got[0]), 80, abs_tol=3 * PX)


def test_a_box_among_clutter_gives_its_four_walls():
    cv = Canvas()
    for r in [(0, 0, 10, 0.3), (9.7, 0.3, 10, 8), (0, 7.7, 9.7, 8), (0, 0.3, 0.3, 7.7)]:
        cv.wall(r)
    furniture(cv)
    got = find(cv)
    assert len(got) == 4, [(round(length(c) / K, 2), round(apart(c) / K, 3)) for c in got]


# ---- must find nothing --------------------------------------------------------------------------------------

def furniture(cv):
    cv.poly([paper(2, 2), paper(3.2, 2), paper(3.2, 2.8), paper(2, 2.8)], THIN_W)        # a bed, a table
    cv.poly([paper(5, 2), paper(7, 2), paper(7, 2.9), paper(5, 2.9)], THIN_W)
    cv.line(paper(4, 3), paper(4, 3.9), THIN_W)                                       # a door leaf and its swing
    for i in range(12):
        a0, a1 = math.radians(i * 7.5), math.radians((i + 1) * 7.5)
        cv.line(paper(4 + 0.9 * math.cos(a0), 3 + 0.9 * math.sin(a0)),
                paper(4 + 0.9 * math.cos(a1), 3 + 0.9 * math.sin(a1)), THIN_W)
    cv.text(paper(2, 5.5), "LIVING ROOM")
    cv.text(paper(2, 4.8), "HOTEL TENT")


def test_furniture_door_swings_and_text_give_no_wall():
    cv = Canvas()
    furniture(cv)
    cv.line(paper(-1, -1), paper(11, -1), THIN_W)                                      # a grid line
    assert find(cv) == []


def test_a_hatched_floor_gives_no_wall():
    cv = Canvas()
    cv.wall((1, 1, 5, 4))                               # a 4 x 3 m area, outlined and hatched like a wall
    assert find(cv) == []


def test_big_text_gives_no_wall():
    cv = Canvas()
    cv.text((60, 60), "HOTEL INN TOILET", h=5.0)
    assert find(cv) == []


def test_a_blank_page_and_a_vector_drawing_give_nothing():
    from bim.reader.candidates import Drawing, style_profile
    from bim.reader.finders import FINDERS
    from bim.reader.sheet_pixels import BLANK
    from tests.test_finders import BOX, vectors
    vec = vectors(BOX, "hatch")
    d = Drawing(vec, 50, style_profile(vec, 50))
    assert d.pixels == BLANK                           # a drawing made without pixels has a blank page
    finder = next(f for f in FINDERS if f.id == "pixels")
    assert finder.find(d) == []


def test_vector_finders_ignore_the_pixels():
    from bim.reader.candidates import Drawing, style_profile
    from bim.reader.finders import FINDERS
    from bim.reader.sheet_pixels import PagePixels
    from tests.test_finders import BOX, vectors
    vec = vectors(BOX, "hatch")
    cv = Canvas()
    cv.wall((0, 0, 4, 0.3))
    plain = Drawing(vec, 50, style_profile(vec, 50))
    with_pixels = Drawing(vec, 50, style_profile(vec, 50), PagePixels(cv.grey, DPI))
    for f in FINDERS:
        if f.id != "pixels":
            assert f.find(plain) == f.find(with_pixels), f.id


def test_grow_and_shrink_leave_the_picture_edge_alone():
    from bim.reader.finders.pixels import _grow, _shrink
    m = np.zeros((20, 30), bool)
    m[8:12, 10:20] = True
    assert not _shrink(np.zeros((20, 30), bool), 3).any()           # nothing in, nothing out: no frame at the edge
    assert (_shrink(_grow(m, 2), 2) == m).all()
    g = _grow(m, 2)
    assert g[6:14, 8:22].all() and g.sum() == 8 * 14
