"""BIM reader, increments 1 and 2 (ADR 0094; design architecture/design/bim-reader.md): the walls of Duplex
Level 1, then Level 2, read from each plan sheet, against the BIM model. Red first.

Boundary: cut walls only, straight only; no curved, no dashed walls above the cut, no openings, no rooms.
Frame: metres on the sheet (origin top-left, y down). Answer key: each wall IfcOpenShell cuts on Level 1, its axis
the midline of its body seen from above, thickness the short side (not the IFC Axis line: on the core).
Pass marks: count exact; axis ends within 20 mm; thickness within 10 mm; two runs byte-identical.
"""
import math

import pytest

from tests.test_bim_plans import duplex  # noqa: F401  (the pinned public Duplex model)

pytestmark = pytest.mark.bim

END_M, THICK_M = 0.020, 0.010
CUT_WALLS = {"Level 1": 17, "Level 2": 19}   # walls cut on each sheet: Level 2 holds 17, and 2 Level 1 partitions
#                                               pass through its cut (drawn there too: the sheet is what a reader sees)


def min_rect(pts):
    """(length, thickness, (end a, end b)) of the minimum-area rectangle around points: midline along the long side."""
    best = None
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        n = math.hypot(bx - ax, by - ay)
        if n < 1e-12:
            continue
        u = ((bx - ax) / n, (by - ay) / n)
        w = (-u[1], u[0])
        s = [x * u[0] + y * u[1] for x, y in pts]
        t = [x * w[0] + y * w[1] for x, y in pts]
        area = (max(s) - min(s)) * (max(t) - min(t))
        if best is None or area < best[0]:
            best = (area, u, w, min(s), max(s), min(t), max(t))
    _, u, w, s0, s1, t0, t1 = best
    if s1 - s0 < t1 - t0:
        u, w, s0, s1, t0, t1 = w, (-u[0], -u[1]), t0, t1, -s1, -s0
    mid = (t0 + t1) / 2
    end = lambda s: (s * u[0] + mid * w[0], s * u[1] + mid * w[1])   # noqa: E731
    return s1 - s0, t1 - t0, (end(s0), end(s1))


@pytest.fixture(scope="module", params=["Level 1", "Level 2"])
def level1(request, duplex, tmp_path_factory):  # noqa: F811
    """(storey, sheet PDF path, answer key): the storey's sheet printed by PyMuPDF, its cut walls in sheet metres.
    Increment 1: Level 1; increment 2: Level 2, same marks."""
    pymupdf = pytest.importorskip("pymupdf")
    import json
    import ifcopenshell.geom as geom
    from bim.plans import storey_plans, outline, to_paper, IFC_NS
    from bim.sheets import sheet, offset
    storey = request.param
    plan = next(p for p in storey_plans(duplex).values() if p.storey == storey)
    pdf = tmp_path_factory.mktemp("sheet") / "sheet.pdf"
    pdf.write_bytes(pymupdf.open(stream=sheet(plan), filetype="svg").convert_to_pdf())
    settings = geom.settings()
    settings.set("use-world-coords", True)
    matrix = json.loads(plan.svg.get(IFC_NS + "matrix3"))
    dx, dy = offset(plan)
    key = []
    for guid, mark in plan.shown.items():
        obj = duplex.by_guid(guid)
        if mark == "cut" and obj.is_a("IfcWall"):
            pts = [((x + dx) / 10, (y + dy) / 10) for x, y in to_paper(matrix, outline(duplex, guid, settings)[0])]
            length, thick, ends = min_rect(pts)
            key.append({"guid": guid, "name": obj.Name, "ends": ends, "thickness": thick})
    return storey, pdf, key


def test_key_is_the_cut_walls(level1):
    storey, _, key = level1
    assert len(key) == CUT_WALLS[storey]


def mid(a, b):
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)


def match(ours, key):
    """Pair each key wall with the read wall whose midpoint is nearest: [(key, ours, end error m, thickness error m)]."""
    pairs = []
    for k in key:
        km = mid(*k["ends"])
        w = min(ours, key=lambda o: math.dist(km, mid(o["start"], o["end"])))
        e = min(max(math.dist(w["start"], k["ends"][0]), math.dist(w["end"], k["ends"][1])),
                max(math.dist(w["start"], k["ends"][1]), math.dist(w["end"], k["ends"][0])))
        pairs.append((k, w, e, abs(w["thickness"] - k["thickness"])))
    return pairs


def test_level1_walls_read_from_the_sheet(level1, tmp_path):
    from bim.reader.walls import read_walls
    storey, pdf, key = level1
    walls = read_walls(pdf, storey=storey)
    ours = [w.as_dict() for w in walls]
    report = [f"{k['name']}: ends off {e * 1000:.0f} mm, thickness off {t * 1000:.0f} mm"
              for k, _, e, t in match(ours, key) if e > END_M or t > THICK_M] if ours else ["no walls read"]
    assert len(ours) == len(key) and not report, f"read {len(ours)} walls, key {len(key)}:\n" + "\n".join(report)


def test_two_runs_give_the_same_bytes(level1, tmp_path):
    from bim.reader.walls import read_walls
    from bim.reader.write import write_walls
    storey, pdf, _ = level1
    outs = []
    for run in ("a", "b"):
        d = tmp_path / run
        write_walls(read_walls(pdf, storey=storey), d)
        outs.append(((d / "walls.json").read_bytes(), (d / "walls.ifc").read_bytes()))
    assert outs[0] == outs[1]


def test_the_ifc_file_holds_the_walls(level1, tmp_path):
    import ifcopenshell
    from bim.reader.walls import read_walls
    from bim.reader.write import write_walls
    storey, pdf, key = level1
    walls = read_walls(pdf, storey=storey)
    write_walls(walls, tmp_path)
    model = ifcopenshell.open(str(tmp_path / "walls.ifc"))
    assert [s.Name for s in model.by_type("IfcBuildingStorey")] == [storey]
    assert len(model.by_type("IfcWall")) == len(walls)
