"""Finders and resolver end to end, no AI: one parametrised test over every shape, style and cause case (design:
bim-reader.md, "The loop that stops us going in circles"). Each new cause case found on a real plan joins this list.

Synthetic cases are drawn by code as `SheetVectors` (paper mm, 1:50); their expected walls are the walls drawn. The
Duplex cases are drawn by `bim.firm_sheet` from the pinned public model; their expected walls come from that reference
BIM model, scored with the frozen score (marked `bim`: needs PyMuPDF and IfcOpenShell).
"""
import math

import pytest

from bim.reader.sheet_vectors import Outline, Segment, SheetVectors
from tests.test_bim_plans import duplex  # noqa: F401  (the pinned public Duplex model)
from tests.test_finders import BOX, STYLES, L, clutter, find, offer_all, vectors
from tests.test_reader_causes import dashed_pattern, long_lines_at_the_pattern_weight

BOX_WALLS = [7.7, 7.7, 9.7, 9.7]
L_WALLS = [4.0, 4.7, 5.7, 6.0, 8.7, 11.7]   # axis lengths: south 11.7, east 4.7, notch 5.7 and 4.0, north 6.0, west 8.7


def turn_of(deg: float):
    """A paper point turned about a fixed paper point."""
    a = math.radians(deg)
    cx, cy = 140.0, 170.0

    def t(p):
        x, y = p[0] - cx, p[1] - cy
        return (round(cx + x * math.cos(a) - y * math.sin(a), 4), round(cy + x * math.sin(a) + y * math.cos(a), 4))
    return t


def turned(vec: SheetVectors, deg: float) -> SheetVectors:
    """The same sheet turned about a paper point: every line and outline."""
    t = turn_of(deg)
    segs = [Segment(t(s.a), t(s.b), s.width, s.path) for s in vec.segments]
    outs = [Outline(tuple(t(p) for p in o.corners), o.width, o.path, o.fill) for o in vec.outlines]
    return SheetVectors(segs, outs, vec.numbers, vec.texts, vec.title)


def case_box(style):
    return vectors(BOX, style), BOX_WALLS


def case_l(style):
    return vectors(L, style), L_WALLS, L


def case_box_turned_45(style):
    return turned(vectors(BOX, style), 45.0), BOX_WALLS, BOX, turn_of(45.0)


def case_box_with_clutter(style):
    segs, outs = clutter()
    return vectors(BOX, style, extra_segments=segs, extra_outlines=outs), BOX_WALLS


def case_box_under_a_dashed_pattern(style):            # cause: a pattern's dashes read as wall pairs (W1.173)
    return vectors(BOX, style, extra_segments=dashed_pattern() + long_lines_at_the_pattern_weight()), BOX_WALLS


CASES = (case_box, case_l, case_box_turned_45, case_box_with_clutter, case_box_under_a_dashed_pattern)
PARAMS = [pytest.param(c, s, id=f"{c.__name__[5:]}-{s}") for c in CASES for s in STYLES]
PARAMS += [pytest.param(None, s, id=f"duplex-{s}", marks=pytest.mark.bim) for s in STYLES]


@pytest.mark.parametrize(("case", "style"), PARAMS)
def test_finders_and_resolver_end_to_end(case, style, request, tmp_path):
    if case is None:
        _duplex(style, request, tmp_path)
        return
    vec, expected, *given = case(style)
    m, outs, r = offer_all(find(vec, *given))
    assert all(o.id for o in outs), [o.rounds for o in outs]
    assert r.accepted, getattr(r, "message", "")
    assert sorted(round(w.length, 1) for w in m.walls.values()) == sorted(round(x, 1) for x in expected)


def _duplex(style, request, tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    from bim.firm_sheet import MM_PER_M, firm_sheet
    from bim.reader.offer import read_storey
    from bim.reference import external_walls
    from bim.score import original_axes, our_axes, score
    model = request.getfixturevalue("duplex")
    storey = "Level 1"
    orig = original_axes([(w.guid, list(w.outline)) for w in external_walls(model, storey)])
    sheet = firm_sheet(model, storey, style=style)
    (tmp_path / "sheet.pdf").write_bytes(pymupdf.open(stream=sheet.svg, filetype="svg").convert_to_pdf())
    read = read_storey(tmp_path / "sheet.pdf", storey, tmp_path / "trace.jsonl", run=f"duplex-{style}",
                       outline=sheet.given())
    shift = (-sheet.origin[0] / MM_PER_M, sheet.origin[1] / MM_PER_M)
    s = score(our_axes(list(read.model.walls.values()), shift), orig)
    assert read.closed
    assert s.headline["paired"] == 4 and s.headline["within_10"] == 4, s.headline
