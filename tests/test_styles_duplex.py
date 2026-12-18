"""Metamorphic: the Duplex ground floor drawn hatched, filled and as two lines gives the same external walls
(design: architecture/design/bim-reader.md, tests (b) and (c)). Red first. The style is drawn by `bim.firm_sheet`,
apart from the drawing reader; the score's rules are the frozen ones (bim.md, "The score").

Picture pages (W1.174, "Picture pages: walls found from pixels"): the hatched sheet printed by code to a picture at
150 and 300 dpi, its text kept as vectors on top (as on F-002), must give the walls of the vector sheet; and turned
45 degrees, and at 1:100.
"""
import math
import xml.etree.ElementTree as ET

import pytest

from tests.test_bim_plans import duplex  # noqa: F401  (the pinned public Duplex model)

pytestmark = pytest.mark.bim

STOREY = "Level 1"
STYLES = ("hatch", "fill", "two-line")
PICTURES = {                     # dpi of the picture, turned (degrees), size (0.5: 1:100), wall style, JPEG quality
    "picture-150": (150, 0.0, 1.0, "hatch", None), "picture-300": (300, 0.0, 1.0, "hatch", None),
    "picture-150-turned-45": (150, 45.0, 1.0, "hatch", None), "picture-150-at-1-100": (150, 0.0, 0.5, "hatch", None),
    "picture-100": (100, 0.0, 1.0, "hatch", None), "picture-150-jpeg-60": (150, 0.0, 1.0, "hatch", 60),
    "picture-150-grey-fill": (150, 0.0, 1.0, "fill", None), "picture-150-turned-half-degree": (150, 0.5, 1.0, "hatch", None),
}
SVG = "{http://www.w3.org/2000/svg}"


def _turned(svg: bytes, centre, turn: float, size: float) -> bytes:
    """The sheet's drawing turned about `centre` (paper mm) and drawn at `size` (0.5: 1:50 becomes 1:100)."""
    root = ET.fromstring(svg)
    g = ET.Element(SVG + "g", {"transform": f"translate({centre[0]} {centre[1]}) rotate({-turn}) scale({size}) "
                                            f"translate({-centre[0]} {-centre[1]})"})
    for child in list(root):
        root.remove(child)
        g.append(child)
    root.append(g)
    if size != 1.0:
        for t in root.iter(SVG + "text"):
            if t.text and "1:50" in t.text:
                t.text = t.text.replace("1:50", f"1:{round(50 / size)}")
    return ET.tostring(root)


def _text_only(svg: bytes) -> bytes:
    root = ET.fromstring(svg)

    def keep(el) -> bool:
        for child in list(el):
            if not keep(child):
                el.remove(child)
        return el.tag == SVG + "text" or len(el) > 0
    keep(root)
    return ET.tostring(root)


def picture_pdf(pymupdf, svg: bytes, dpi: int, jpeg: int | None = None) -> bytes:
    """The whole sheet as one picture (printed by code at `dpi`; saved as JPEG at quality `jpeg` when given), its text
    again as vectors on top."""
    drawn = pymupdf.open(stream=svg, filetype="svg")
    pix = drawn[0].get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
    out = pymupdf.open()
    page = out.new_page(width=drawn[0].rect.width, height=drawn[0].rect.height)
    if jpeg:
        page.insert_image(page.rect, stream=pix.tobytes("jpeg", jpg_quality=jpeg))
    else:
        page.insert_image(page.rect, pixmap=pix)
    text = pymupdf.open(stream=pymupdf.open(stream=_text_only(svg), filetype="svg").convert_to_pdf(), filetype="pdf")
    page.show_pdf_page(page.rect, text, 0)
    return out.tobytes()


def _back(p, centre, turn: float, size: float, scale: int, origin):
    """One of our wall points (sheet metres, y up) into the original's plan frame, undoing the turn and the size."""
    x, y = p[0] * 1000.0 / scale, -p[1] * 1000.0 / scale
    a = math.radians(turn)
    dx, dy = (x - centre[0]) / size, (y - centre[1]) / size
    x, y = centre[0] + dx * math.cos(a) - dy * math.sin(a), centre[1] + dx * math.sin(a) + dy * math.cos(a)
    return ((x - origin[0]) / 20.0, (origin[1] - y) / 20.0)


@pytest.fixture(scope="module")
def scored(duplex, tmp_path_factory):  # noqa: F811
    pymupdf = pytest.importorskip("pymupdf")
    from bim.firm_sheet import MM_PER_M, firm_sheet
    from bim.reader.offer import read_storey
    from bim.reference import external_walls
    from bim.score import original_axes, our_axes, score
    orig = original_axes([(w.guid, list(w.outline)) for w in external_walls(duplex, STOREY)])
    out = {}
    for style in STYLES:
        sheet = firm_sheet(duplex, STOREY, style=style)
        d = tmp_path_factory.mktemp(style)
        (d / "sheet.pdf").write_bytes(pymupdf.open(stream=sheet.svg, filetype="svg").convert_to_pdf())
        read = read_storey(d / "sheet.pdf", STOREY, d / "trace.jsonl", run=f"duplex-{style}")
        shift = (-sheet.origin[0] / MM_PER_M, sheet.origin[1] / MM_PER_M)
        out[style] = (read, score(our_axes(list(read.model.walls.values()), shift), orig))
    from bim.score import Axis
    for name, (dpi, turn, size, style, jpeg) in PICTURES.items():
        sheet = firm_sheet(duplex, STOREY, style=style)
        xs = [sheet.to_sheet(x, y) for w in external_walls(duplex, STOREY) for x, y in w.outline]
        centre = ((min(p[0] for p in xs) + max(p[0] for p in xs)) / 2,
                  (min(p[1] for p in xs) + max(p[1] for p in xs)) / 2)
        d = tmp_path_factory.mktemp(name)
        svg = _turned(sheet.svg, centre, turn, size) if (turn or size != 1.0) else sheet.svg
        (d / "sheet.pdf").write_bytes(picture_pdf(pymupdf, svg, dpi, jpeg))
        read = read_storey(d / "sheet.pdf", STOREY, d / "trace.jsonl", run=f"duplex-{name}")
        back = lambda p, read=read, turn=turn, size=size, centre=centre, sheet=sheet: _back(
            p, centre, turn, size, read.scale, sheet.origin)
        ours = [Axis(w.id, back(w.start), back(w.end), w.thickness) for w in read.model.walls.values()]
        out[name] = (read, score(ours, orig))
    return out


@pytest.mark.parametrize("style", STYLES)
def test_each_style_scores_all_within_10(scored, style):
    read, s = scored[style]
    assert read.closed, style
    assert s.headline["paired"] == 4 and s.headline["within_10"] == 4, (style, s.headline)
    assert s.missed == [] and s.invented == []


def test_the_styles_give_the_same_walls(scored):
    lengths = {st: sorted(round(p.length_ours, 3) for p in scored[st][1].pairs) for st in STYLES}
    thick = {st: sorted(round(p.thickness_ours, 3) for p in scored[st][1].pairs) for st in STYLES}
    assert lengths["hatch"] == lengths["fill"] == lengths["two-line"]
    assert thick["hatch"] == thick["fill"] == thick["two-line"]


@pytest.mark.parametrize("name", list(PICTURES))
def test_a_picture_scores_all_within_10(scored, name):
    read, s = scored[name]
    assert read.closed, name
    assert s.headline["paired"] == 4 and s.headline["within_10"] == 4, (name, s.headline)
    assert s.missed == [] and s.invented == []


@pytest.mark.parametrize("name", list(PICTURES))
def test_a_picture_gives_the_walls_of_the_vector_sheet(scored, name):
    """Convergence: each wall's length and thickness from the picture within the frozen score's first band (10%) of
    the vector sheet's own, wall by wall (paired to the same original wall)."""
    vec = {p.original: p for p in scored[PICTURES[name][3]][1].pairs}       # the vector sheet in the same style
    assert len(scored[name][1].pairs) == len(vec) == 4, name
    for p in scored[name][1].pairs:
        v = vec[p.original]
        assert abs(p.length_ours - v.length_ours) <= 0.10 * v.length_ours, (name, p, v)
        assert abs(p.thickness_ours - v.thickness_ours) <= 0.10 * v.thickness_ours, (name, p, v)
