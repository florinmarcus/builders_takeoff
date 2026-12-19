"""Row 1 of the drawing reader's build order (design: architecture/design/bim-reader.md, "Row 1 as built"): the style
profile, the three finders, and since W1.180 the walls on a given outline ("Today: the outline is given"). Red first.

Drawings are made by code as the drawing reader's own input (`SheetVectors`, paper mm at 1:50), so these run without
PyMuPDF. Walls are given as rectangles in plan metres (x0, y0, x1, y1), y up.
"""
import math

from bim.bimmodel import BimModel
from bim.reader.offer import Trace, close_storey, offer_wall
from bim.reader.sheet_vectors import Outline, Segment, SheetVectors

K = 20.0                      # paper mm per metre at 1:50
TEXTS = ["GROUND FLOOR PLAN", "SCALE 1:50"]
WALL_W, THIN_W = 0.35, 0.13   # paper mm


def paper(x, y):
    return (round(40 + x * K, 4), round(250 - y * K, 4))


def corners(r):
    x0, y0, x1, y1 = r
    return (paper(x0, y0), paper(x1, y0), paper(x1, y1), paper(x0, y1))


def hatch_lines(c, gap=1.5):
    """Lines at 45 degrees inside an axis-aligned paper rectangle."""
    xs, ys = [p[0] for p in c], [p[1] for p in c]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    out, k = [], x0 - (y1 - y0)
    while k < x1:
        a = (max(k, x0), y1 - (max(k, x0) - k))
        bx = min(k + (y1 - y0), x1)
        b = (bx, y1 - (bx - k))
        if b[0] - a[0] > 0.2:
            out.append((a, b))
        k += gap
    return out


def vectors(walls, style, extra_segments=(), extra_outlines=()):
    """A sheet's vectors with each wall drawn in a style: 'hatch' (outline + 45 degree lines), 'fill' (grey filled
    outline) or 'two-line' (four separate heavy lines)."""
    segs, outs, n = list(extra_segments), list(extra_outlines), 1000
    segs.append(Segment(paper(0, -1.5), paper(10, -1.5), THIN_W, 999))     # a thin dimension line, as on every sheet
    for r in walls:
        c = corners(r)
        n += 1
        if style == "hatch":
            outs.append(Outline(c, WALL_W, n))
            segs += [Segment(a, b, THIN_W, n + 500) for a, b in hatch_lines(c)]
        elif style == "fill":
            outs.append(Outline(c, WALL_W, n, fill=(0.6, 0.6, 0.6)))
        else:
            segs += [Segment(c[i], c[(i + 1) % 4], WALL_W, n * 10 + i) for i in range(4)]
    return SheetVectors(segs, outs, [], list(TEXTS), TEXTS[0])


BOX = [(0, 0, 10, 0.3), (9.7, 0.3, 10, 8), (0, 7.7, 9.7, 8), (0, 0.3, 0.3, 7.7)]
# an L: 12 m along the south, 9 m up the west; the notch at the north-east (6 walls, butt joints, 300 mm)
L = [(0, 0, 12, 0.3), (11.7, 0.3, 12, 5), (6, 4.7, 11.7, 5), (6, 5, 6.3, 9), (0, 8.7, 6, 9), (0, 0.3, 0.3, 8.7)]
STYLES = ("hatch", "fill", "two-line")


def sheet_m(p):
    """Paper mm at 1:50 -> the drawing reader's frame: sheet metres, y up."""
    return (round(p[0] / K, 6), round(-p[1] / K, 6))


def outline_of(walls, turn=None):
    """The given outline of rectangles in plan metres: the outer boundary of their union (the largest loop), as the
    drawing reader takes it (sheet metres). `turn`: a function turning paper points (a turned sheet)."""
    from bim.reader.outline import BuildingOutline
    xs = sorted({v for r in walls for v in (r[0], r[2])})
    ys = sorted({v for r in walls for v in (r[1], r[3])})
    full = {(i, j) for i in range(len(xs) - 1) for j in range(len(ys) - 1)
            if any(r[0] <= xs[i] and xs[i + 1] <= r[2] and r[1] <= ys[j] and ys[j + 1] <= r[3] for r in walls)}
    edges = {}                                   # directed boundary edges, the union on their left
    for i, j in full:
        x0, x1, y0, y1 = xs[i], xs[i + 1], ys[j], ys[j + 1]
        for (a, b), nb in ((((x0, y0), (x1, y0)), (i, j - 1)), (((x1, y0), (x1, y1)), (i + 1, j)),
                           (((x1, y1), (x0, y1)), (i, j + 1)), (((x0, y1), (x0, y0)), (i - 1, j))):
            if nb not in full:
                edges[a] = b
    loops, left = [], dict(edges)
    while left:
        start, _ = next(iter(left.items()))
        loop, p = [start], left.pop(start)
        while p != start:
            loop.append(p)
            p = left.pop(p)
        loops.append(loop)

    def area(lp):
        return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(lp, lp[1:] + lp[:1])) / 2
    loop = max(loops, key=area)
    pts = [loop[k] for k in range(len(loop))
           if (loop[k - 1][0] - loop[k][0]) * (loop[(k + 1) % len(loop)][1] - loop[k][1])
           != (loop[k - 1][1] - loop[k][1]) * (loop[(k + 1) % len(loop)][0] - loop[k][0])]   # corners only
    paper_pts = [paper(*q) for q in pts]
    if turn is not None:
        paper_pts = [turn(q) for q in paper_pts]
    return BuildingOutline(tuple(sheet_m(q) for q in paper_pts))


def outline_file(path, walls, turn=None):
    """The given outline as a JSON file, as a job list names it (`"outline": path`)."""
    import json
    o = outline_of(walls, turn)
    path.write_text(json.dumps({"points": [list(p) for p in o.points], "source": o.source}))
    return path


def find(vec, walls=None, turn=None, **kw):
    from bim.reader.wall_faces import candidates_of
    return candidates_of(vec, "00", outline=outline_of(walls or BOX, turn), **kw)


def offer_all(found):
    m, tr = BimModel(), Trace("t")
    outs = [offer_wall(m, c.id, c.look, tr) for c in found.candidates]
    r = close_storey(m, "00", tuple(c.id for c in found.candidates), tr)
    return m, outs, r


def axis_lengths(m):
    return sorted(round(w.length, 3) for w in m.walls.values())


# ---- the style profile --------------------------------------------------------------------------------------

def test_profile_finds_the_wall_weight_and_the_hatch_angle():
    from bim.reader.candidates import style_profile
    p = style_profile(vectors(BOX, "hatch"), 50)
    assert p.wall_weight == WALL_W or p.wall_weight is None      # hatch walls are outlines, not lines
    assert 45.0 in p.hatch_angles
    p2 = style_profile(vectors(BOX, "two-line"), 50)
    assert p2.wall_weight == WALL_W
    p3 = style_profile(vectors(BOX, "fill"), 50)
    assert (0.6, 0.6, 0.6) in p3.fills


# ---- each finder alone --------------------------------------------------------------------------------------

def run_finder(name, vec):
    from bim.reader.candidates import Drawing, style_profile
    from bim.reader.finders import FINDERS
    finder = next(f for f in FINDERS if f.id == name)
    return finder.find(Drawing(vec, 50, style_profile(vec, 50)))


def test_each_finder_finds_its_own_style_and_nothing_of_another():
    for name, own in (("hatch", "hatch"), ("fill", "fill"), ("two-line", "two-line")):
        for style in STYLES:
            got = run_finder(name, vectors(BOX, style))
            if style == own:
                assert len(got) == 4, (name, style, len(got))
                assert all(c.finder == name and c.kind in ("leaf", "whole", "unknown") for c in got)
                assert all(c.primitives for c in got)
            else:
                assert got == [], (name, style, len(got))


def test_a_candidate_has_two_faces_one_thickness_apart():
    for name in ("hatch", "fill", "two-line"):
        got = run_finder(name, vectors(BOX[:1], name))
        assert len(got) == 1
        a, b = got[0].face_a, got[0].face_b
        apart = abs((b[0][1] + b[1][1]) / 2 - (a[0][1] + a[1][1]) / 2)
        assert math.isclose(apart, 0.3 * K, abs_tol=0.05), name


def clutter():
    """Furniture (thin outlines), a door swing (a leaf and an arc of short lines), grid lines (long, thin)."""
    outs = [Outline(corners((2, 2, 3.2, 2.8)), THIN_W, 1), Outline(corners((5, 2, 7, 2.9)), THIN_W, 2)]
    segs = [Segment(paper(4, 3), paper(4, 3.9), THIN_W, 3)]
    for i in range(12):
        a0, a1 = math.radians(i * 7.5), math.radians((i + 1) * 7.5)
        segs.append(Segment(paper(4 + 0.9 * math.cos(a0), 3 + 0.9 * math.sin(a0)),
                            paper(4 + 0.9 * math.cos(a1), 3 + 0.9 * math.sin(a1)), THIN_W, 4))
    segs += [Segment(paper(x, -2), paper(x, 10), THIN_W, 5 + i) for i, x in enumerate((0, 3.6, 7.2))]
    return segs, outs


def test_furniture_door_swings_and_grid_lines_give_no_wall():
    segs, outs = clutter()
    vec = vectors([], "hatch", extra_segments=segs, extra_outlines=outs)
    for name in ("hatch", "fill", "two-line"):
        assert run_finder(name, vec) == [], name


# ---- the resolver: outer ring, walk, clashes, largest group --------------------------------------------------

def test_an_l_shaped_building_closes_in_every_style():
    for style in STYLES:
        found = find(vectors(L, style), L)
        assert len(found.candidates) == 6, style
        m, outs, r = offer_all(found)
        assert all(o.id for o in outs), (style, [o.rounds for o in outs])
        assert r.accepted, (style, getattr(r, "message", ""))
        assert math.isclose(m.footprint_area("00"), 11.7 * 4.7 + 6.0 * 4.0, rel_tol=0.01), style


def test_a_box_gives_the_same_walls_in_every_style():
    got = {}
    for style in STYLES:
        m, _, r = offer_all(find(vectors(BOX, style)))
        assert r.accepted, style
        got[style] = axis_lengths(m)
    assert got["hatch"] == got["fill"] == got["two-line"] == [7.7, 7.7, 9.7, 9.7]


def test_a_box_with_clutter_still_closes_with_four_walls():
    segs, outs = clutter()
    for style in STYLES:
        m, _, r = offer_all(find(vectors(BOX, style, extra_segments=segs, extra_outlines=outs)))
        assert r.accepted and len(m.walls) == 4, style


def test_a_small_far_group_is_never_a_side_wall():
    far = [(30, 0, 31, 0.2), (30, 0.6, 31, 0.8)]          # like a scale bar's blocks
    found = find(vectors(BOX + far, "hatch"))
    assert len(found.candidates) == 4


def test_a_thin_band_inside_a_side_wall_is_not_that_sides_wall():
    inside = Outline(corners((2, 0.0, 6, 0.1)), WALL_W, 77, fill=(0.6, 0.6, 0.6))   # on the south face, 0.1 m, short
    found = find(vectors(BOX, "hatch", extra_outlines=[inside]))
    assert len(found.candidates) == 4 and all(abs(c.thickness - 0.3) < 0.01 for c in found.candidates)


def test_no_outline_stops_the_drawing_with_a_question():
    from bim.reader.wall_faces import NO_OUTLINE, candidates_of
    assert candidates_of(vectors(BOX, "hatch"), "00").problem == NO_OUTLINE


def test_two_line_a_face_pairs_with_its_other_face_not_a_wall_end_the_same_distance_away():
    """A tie in distance (the other face, or the next wall's end on the same line) goes to the longer overlap, so a
    turned sheet pairs the same lines as an upright one."""
    from tests.test_reader_variants import turned
    for deg in (0.0, 45.0, 30.0):
        got = run_finder("two-line", turned(vectors(BOX, "two-line"), deg))
        long = sorted(round(max(math.dist(*c.face_a), math.dist(*c.face_b)) / K, 1) for c in got)
        assert long.count(9.7) + long.count(10.0) >= 2 and long.count(7.4) + long.count(7.7) >= 2, (deg, long)
