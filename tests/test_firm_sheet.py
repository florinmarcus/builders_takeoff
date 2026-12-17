"""Full circle step 1, part B, increment 2: the reference storey drawn as a firm would (design: architecture/design/
bim.md, "a sheet in a firm's style"). Red first.

Input: the public Duplex model (pinned, fetched at test time; see tests/test_bim_plans.py), storey Level 1 (the
ground floor). Pass marks are in the design doc, fixed before the code.
"""
import math
import re
import xml.etree.ElementTree as ET

import pytest

from tests.test_bim_plans import duplex  # noqa: F401  (the pinned public Duplex model)

pytestmark = pytest.mark.bim

STOREY = "Level 1"
SVG = "{http://www.w3.org/2000/svg}"
NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)")
CUT_M = 1.2
PAPER_TOL = 0.5          # paper mm


@pytest.fixture(scope="module")
def drawn(duplex):  # noqa: F811
    from bim.firm_sheet import firm_sheet
    return firm_sheet(duplex, STOREY)


@pytest.fixture(scope="module")
def root(drawn):
    return ET.fromstring(drawn.svg)


def groups(root, cls):
    return [g for g in root.iter(SVG + "g") if cls in (g.get("class") or "").split()]


def points(path):
    n = [float(v) for v in NUM.findall(re.sub(r"[AaZz].*$", "", path.get("d")))]
    return list(zip(n[0::2], n[1::2]))


def cut_openings(model, wall, elevation):
    """(along-wall interval in metres, kind) of each opening of the wall that spans the cut, from the IFC itself."""
    import ifcopenshell.geom
    from bim.plans import outline
    s = ifcopenshell.geom.settings()
    s.set("use-world-coords", True)
    out = []
    for rel in wall.HasOpenings:
        got = outline(model, rel.RelatedOpeningElement.GlobalId, s)
        if got and got[1] <= elevation + CUT_M <= got[2]:
            out.append(got[0])
    return out


def test_the_reference_storey_has_4_external_walls(duplex):  # noqa: F811
    from bim.reference import external_walls
    walls = external_walls(duplex, STOREY)
    assert len(walls) == 4
    assert all("Exterior" in w.name for w in walls)          # the party walls, also flagged external, are not here


def test_sheet_is_a1_at_1_to_50(root):
    assert root.get("width") == "841mm" and root.get("height") == "594mm"
    words = " ".join(t.text or "" for t in root.iter(SVG + "text"))
    assert "SCALE 1:50 @ A1" in words


def test_every_external_wall_is_on_the_sheet_hatched_not_filled(duplex, drawn, root):  # noqa: F811
    from bim.reference import external_walls
    pieces = groups(root, "wall-piece")
    for w in external_walls(duplex, STOREY):
        corners = [drawn.to_sheet(x, y) for x, y in w.outline]
        xs, ys = [c[0] for c in corners], [c[1] for c in corners]
        box = (min(xs) - PAPER_TOL, min(ys) - PAPER_TOL, max(xs) + PAPER_TOL, max(ys) + PAPER_TOL)
        inside = lambda p: box[0] <= p[0] <= box[2] and box[1] <= p[1] <= box[3]   # noqa: E731
        mine = [g for g in pieces if all(inside(p) for path in g.iter(SVG + "path") for p in points(path))]
        assert mine, f"{w.name}: no wall piece on the sheet"
        outlines = [p for g in mine for p in g.iter(SVG + "path") if "outline" in (p.get("class") or "")]
        hatch = [p for g in mine for p in g.iter(SVG + "path") if "hatch" in (p.get("class") or "")]
        assert len(hatch) >= 10, f"{w.name}: {len(hatch)} hatch lines"
        for p in outlines:
            assert "fill:none" in p.get("style").replace(" ", "")
        # the pieces cover the wall's length less its cut openings
        long = max(max(xs) - min(xs), max(ys) - min(ys))
        axis = 0 if max(xs) - min(xs) >= max(ys) - min(ys) else 1
        drawn_len = sum(max(q[axis] for q in points(p)) - min(q[axis] for q in points(p)) for p in outlines)
        gaps = 0.0
        for op in cut_openings(duplex, duplex.by_guid(w.guid), w.elevation):
            oc = [drawn.to_sheet(x, y)[axis] for x, y in op]
            gaps += max(oc) - min(oc)
        assert drawn_len == pytest.approx(long - gaps, abs=2 * PAPER_TOL), w.name
        # its end corners are drawn
        verts = [q for p in outlines for q in points(p)]
        for c in corners:
            assert min(math.dist(c, v) for v in verts) <= PAPER_TOL, (w.name, c)


def test_no_path_is_filled_black(root):
    for p in root.iter(SVG + "path"):
        style = (p.get("style") or "").replace(" ", "")
        assert "fill:#000000" not in style and "fill:black" not in style


def test_every_cut_door_has_a_swing(duplex, root):  # noqa: F811
    from bim.reference import storey_doors
    doors = storey_doors(duplex, STOREY)
    arcs = [p for g in groups(root, "door") for p in g.iter(SVG + "path") if " A" in p.get("d")]
    assert len(doors) >= 4
    assert len(arcs) == len(doors)


def test_each_side_has_an_overall_and_a_chain_that_sums_to_it(root):
    overall = {g.get("data-side"): int(g.find(SVG + "text").text) for g in groups(root, "dim-overall")}
    chains = {g.get("data-side"): [int(t.text) for t in g.iter(SVG + "text")] for g in groups(root, "dim-chain")}
    assert sorted(overall.values()) == [8800, 8800, 17800, 17800]
    assert set(chains) == set(overall)
    for side, parts in chains.items():
        assert len(parts) >= 2
        assert abs(sum(parts) - overall[side]) <= len(parts), (side, parts, overall[side])


def test_dimensions_have_tick_ends(root):
    for g in groups(root, "dim-chain") + groups(root, "dim-overall"):
        parts = len(list(g.iter(SVG + "text")))
        ticks = [p for p in g.iter(SVG + "path") if "tick" in (p.get("class") or "")]
        assert len(ticks) == parts + 1
        for t in ticks:
            (x0, y0), (x1, y1) = points(t)
            assert math.dist((x0, y0), (x1, y1)) == pytest.approx(2.0, abs=0.01)
            assert abs(abs(x1 - x0) - abs(y1 - y0)) < 0.01        # 45 degrees


def test_same_drawing_twice(duplex, drawn):  # noqa: F811
    from bim.firm_sheet import firm_sheet
    assert firm_sheet(duplex, STOREY).svg == drawn.svg


def test_the_printed_pdf_keeps_the_dimension_text(drawn, root):
    pymupdf = pytest.importorskip("pymupdf")
    page = pymupdf.open(stream=pymupdf.open(stream=drawn.svg, filetype="svg").convert_to_pdf(), filetype="pdf")[0]
    text = page.get_text()
    for g in groups(root, "dim-overall"):
        assert g.find(SVG + "text").text in text
    assert "1:50" in text
