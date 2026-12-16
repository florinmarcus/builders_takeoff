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


OPEN_2BB = ("2b-b stopped twice (16 Dec, S3 ifc-target/INC2B-B.md): the key now fuses linings into their walls, the "
            "reader does not yet (second attempt not committed: fusion groups, junctions on fused walls, window marks)")


@pytest.fixture(scope="module",
                params=[(lv, st) if st == "clean" else pytest.param((lv, st), marks=pytest.mark.xfail(reason=OPEN_2BB))
                        for st in ("clean", "export", "layers") for lv in ("Level 1", "Level 2")],
                ids=[f"L{n}-{st}" for st in ("clean", "export", "layers") for n in (1, 2)])
def level1(request, duplex, tmp_path_factory):  # noqa: F811
    """(storey, sheet PDF path, answer key): the storey's sheet printed by PyMuPDF, its cut walls in sheet metres.
    Increment 1: Level 1; increment 2: Level 2; increment 2b: both again on an export-style sheet (one compound wall
    path, hatch in the poche, door swings of 3 to 24 segments, jitter at the measured 0 mm) and, 2b-b, on a
    layer-strip sheet (each wall as layer rectangles, own path each); same keys, same marks."""
    pymupdf = pytest.importorskip("pymupdf")
    import json
    import ifcopenshell.geom as geom
    from bim.plans import storey_plans, outline, to_paper, IFC_NS
    from bim.sheets import sheet, offset
    storey, style = request.param
    plan = next(p for p in storey_plans(duplex).values() if p.storey == storey)
    pdf = tmp_path_factory.mktemp("sheet") / "sheet.pdf"
    pdf.write_bytes(pymupdf.open(stream=sheet(plan, style=style), filetype="svg").convert_to_pdf())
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


JUNCTION_M = 0.020      # 2b-a: centre-line junction rule (bim-reader.md), test's own implementation


def _line_cross(a, u, b, v):
    """Where the line a + s*u crosses the line b + t*v (None when parallel)."""
    den = u[0] * v[1] - u[1] * v[0]
    if abs(den) < 1e-12:
        return None
    s = ((b[0] - a[0]) * v[1] - (b[1] - a[1]) * v[0]) / den
    return (a[0] + s * u[0], a[1] + s * u[1])


def _to_segment(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    ll = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / ll))
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))


FUSE_GAP_M, FUSE_DEG, FUSE_RUN = 0.002, 1.0, 0.5


def fuse_linings(key):
    """2b-b: walls side by side (parallel, faces touching or overlapping, running together for half the shorter) are
    one wall: outline = their joint rectangle, thickness = its width, layers = the parts' thicknesses across it."""
    def frame(k):
        (a, b) = k["ends"]
        ln = math.dist(a, b)
        u = ((b[0] - a[0]) / ln, (b[1] - a[1]) / ln)
        if u[0] < -1e-9 or (abs(u[0]) <= 1e-9 and u[1] < 0):
            u = (-u[0], -u[1])
        s = [p[0] * u[0] + p[1] * u[1] for p in (a, b)]
        t = -a[0] * u[1] + a[1] * u[0]
        return u, min(s), max(s), t - k["thickness"] / 2, t + k["thickness"] / 2
    fr = [frame(k) for k in key]
    parent = list(range(len(key)))

    def find(i):
        while parent[i] != i:
            i = parent[i]
        return i
    for i in range(len(key)):
        for j in range(i + 1, len(key)):
            (u, s0, s1, t0, t1), (v, r0, r1, q0, q1) = fr[i], fr[j]
            if abs(u[0] * v[1] - u[1] * v[0]) > math.sin(math.radians(FUSE_DEG)):
                continue
            gap = max(q0 - t1, t0 - q1)
            run = min(s1, r1) - max(s0, r0)
            if gap <= FUSE_GAP_M and run >= FUSE_RUN * min(s1 - s0, r1 - r0):
                parent[find(j)] = find(i)
    groups = {}
    for i in range(len(key)):
        groups.setdefault(find(i), []).append(i)
    out = []
    for members in groups.values():
        if len(members) == 1:
            out.append(dict(key[members[0]], layers=(key[members[0]]["thickness"],)))
            continue
        u = fr[members[0]][0]
        s0 = min(fr[m][1] for m in members)
        s1 = max(fr[m][2] for m in members)
        t0 = min(fr[m][3] for m in members)
        t1 = max(fr[m][4] for m in members)
        mid = (t0 + t1) / 2
        pt = lambda s: (s * u[0] - mid * u[1], s * u[1] + mid * u[0])  # noqa: E731
        out.append({"guid": "+".join(key[m]["guid"] for m in members),
                    "name": " + ".join(key[m]["name"] for m in members), "ends": (pt(s0), pt(s1)),
                    "thickness": t1 - t0,
                    "layers": tuple(key[m]["thickness"] for m in sorted(members, key=lambda m: fr[m][3]))})
    return out


def test_linings_fuse_into_their_walls_in_the_key(level1):
    """2b-b: Duplex linings fuse into the party walls they stand against; free partitions stay. Checked by name (16 Dec):
    Level 1 two party walls with one 152 mm furring each, and the 550 mm party wall with a furring on each face
    (17 -> 13 walls); Level 2 the 550 mm party wall with a furring on each face (19 -> 17)."""
    storey, _, key = level1
    assert len(fuse_linings(key)) == {"Level 1": 13, "Level 2": 17}[storey]


def centre_line_key(key):
    """Each key wall's ends moved to junction centres (the 2b-a rule); free ends stay."""
    def unit(e):
        ln = math.dist(*e)
        return ((e[1][0] - e[0][0]) / ln, (e[1][1] - e[0][1]) / ln)
    out = []
    for k in key:
        u = unit(k["ends"])
        ends = []
        for end in k["ends"]:
            best = None
            for o in key:
                if o is k:
                    continue
                v = unit(o["ends"])
                if abs(u[0] * v[1] - u[1] * v[0]) <= math.sin(math.radians(30)):
                    continue
                ext = o["thickness"] / 2 + JUNCTION_M
                a = (o["ends"][0][0] - v[0] * ext, o["ends"][0][1] - v[1] * ext)
                b = (o["ends"][1][0] + v[0] * ext, o["ends"][1][1] + v[1] * ext)
                d = _to_segment(end, a, b)
                if d <= (k["thickness"] + o["thickness"]) / 2 + JUNCTION_M and (best is None or d < best[0]):
                    best = (d, _line_cross(k["ends"][0], u, o["ends"][0], v))
            ends.append(best[1] if best else end)
        out.append(dict(k, ends=tuple(ends)))
    return out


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


@pytest.mark.xfail(reason=OPEN_2BB)
def test_level1_walls_read_from_the_sheet(level1, tmp_path):
    from bim.reader.walls import read_walls
    storey, pdf, key = level1
    walls = read_walls(pdf, storey=storey)
    ours = [w.as_dict() for w in walls]
    key = centre_line_key(fuse_linings(key))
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


# ---- Increment 3: doors and windows in their host walls ------------------------------------------------------------
# Key: each opening of a wall cut on the sheet whose body spans the 1.2 m cut (it leaves a gap in the wall's poche),
# with its filling's class (IfcDoor, IfcWindow). Centre: the opening's middle along the host wall's axis; width: its
# length along that axis. Pass marks (written before the code): count exact per kind; centre within 50 mm; width
# within 10 mm; host wall right.
POS_M, WIDTH_M = 0.050, 0.010
OPENINGS = {"Level 1": {"IfcDoor": 6, "IfcWindow": 4}, "Level 2": {"IfcDoor": 8, "IfcWindow": 10}}


@pytest.fixture(scope="module")
def opening_key(level1, duplex):  # noqa: F811
    """[{kind, centre (sheet m), width m, host key wall index}] for the storey's sheet."""
    import json
    import ifcopenshell.geom as geom
    from bim.plans import storey_plans, outline, to_paper, IFC_NS
    from bim.sheets import offset
    storey, _, key = level1
    plan = next(p for p in storey_plans(duplex).values() if p.storey == storey)
    cut = float(duplex.by_guid(plan.guid).Elevation) + 1.2
    settings = geom.settings()
    settings.set("use-world-coords", True)
    matrix = json.loads(plan.svg.get(IFC_NS + "matrix3"))
    dx, dy = offset(plan)
    out = []
    for i, k in enumerate(key):
        (a, b) = k["ends"]
        ln = math.dist(a, b)
        u = ((b[0] - a[0]) / ln, (b[1] - a[1]) / ln)
        for rel in duplex.by_guid(k["guid"]).HasOpenings:
            op = rel.RelatedOpeningElement
            got = outline(duplex, op.GlobalId, settings)
            fills = [x.RelatedBuildingElement for x in op.HasFillings]
            if not got or not fills or not got[1] <= cut <= got[2]:
                continue
            pts = [((x + dx) / 10, (y + dy) / 10) for x, y in to_paper(matrix, got[0])]
            s = [(x - a[0]) * u[0] + (y - a[1]) * u[1] for x, y in pts]
            m = (min(s) + max(s)) / 2
            out.append({"kind": fills[0].is_a(), "centre": (a[0] + m * u[0], a[1] + m * u[1]),
                        "width": max(s) - min(s), "host": i})
    return out


def test_opening_key_counts(level1, opening_key):
    storey = level1[0]
    got = {k: sum(1 for o in opening_key if o["kind"] == k) for k in ("IfcDoor", "IfcWindow")}
    assert got == OPENINGS[storey]


def test_doors_and_windows_read_in_their_host_walls(level1, opening_key):
    from bim.reader.walls import read_walls
    from bim.reader.openings import read_openings
    storey, pdf, key = level1
    walls = read_walls(pdf, storey=storey)
    ours = read_openings(pdf, walls)
    # host = the fused wall holding the opening's model wall: a lining is a layer of the wall it stands against
    # (manager, 16 Dec; bim-reader.md 2b-b), so a party wall and its lining are one host
    fused = centre_line_key(fuse_linings(key))
    group_of = {g: j for j, f in enumerate(fused) for g in f["guid"].split("+")}
    wall_of_fused = {fused.index(k): ws for k, ws, _, _ in match([w.as_dict() for w in walls], fused)}
    wall_of_key = {i: wall_of_fused[group_of[k["guid"]]] for i, k in enumerate(key)}
    counts = {k: sum(1 for o in ours if o.kind == k) for k in ("IfcDoor", "IfcWindow")}
    bad = []
    for o in opening_key:
        near = min(ours, key=lambda x: math.dist(x.centre, o["centre"]), default=None)
        if near is None:
            bad.append(f"{o['kind']} at {o['centre']}: none read")
            continue
        host = wall_of_key[o["host"]]
        err = (math.dist(near.centre, o["centre"]), abs(near.width - o["width"]))
        if (near.kind != o["kind"] or err[0] > POS_M or err[1] > WIDTH_M
                or near.host != (tuple(host["start"]), tuple(host["end"]))):
            bad.append(f"{o['kind']} w {o['width']:.3f}: read {near.kind} w {near.width:.3f}, centre off "
                       f"{err[0] * 1000:.0f} mm, host {'right' if near.host == (tuple(host['start']), tuple(host['end'])) else 'wrong'}")
    assert counts == OPENINGS[storey] and not bad, f"read {counts}, key {OPENINGS[storey]}:\n" + "\n".join(bad)


def test_the_ifc_file_holds_doors_and_windows_in_their_walls(level1, tmp_path):
    """Each opening is an IfcOpeningElement voiding its host IfcWall and filled by its IfcDoor or IfcWindow."""
    import ifcopenshell
    from bim.reader.walls import read_walls
    from bim.reader.openings import read_openings
    from bim.reader.write import write_walls
    storey, pdf, _ = level1
    walls = read_walls(pdf, storey=storey)
    ops = read_openings(pdf, walls)
    for run in ("a", "b"):
        write_walls(walls, tmp_path / run, ops)
    model = ifcopenshell.open(str(tmp_path / "a" / "walls.ifc"))
    assert len(model.by_type("IfcDoor")) == OPENINGS[storey]["IfcDoor"]
    assert len(model.by_type("IfcWindow")) == OPENINGS[storey]["IfcWindow"]
    assert len(model.by_type("IfcRelVoidsElement")) == len(model.by_type("IfcRelFillsElement")) == len(ops)
    assert all(r.RelatingBuildingElement.is_a("IfcWall") for r in model.by_type("IfcRelVoidsElement"))
    assert (tmp_path / "a" / "walls.ifc").read_bytes() == (tmp_path / "b" / "walls.ifc").read_bytes()


# ---- Increment 2b-layers: walls drawn as layer strips (as B-004, a Revit export) ---------------------------------
# Manager (16 Dec): each cut wall drawn as side-by-side layer rectangles, each its own path, 10-51 mm like B-004's.
# Mark: the reader joins strips that share a long edge into the wall pieces of the clean sheet (count exact; centre,
# length, thickness within 2 mm); each piece keeps its layers' thicknesses, adding up to its thickness.
PIECE_M = 0.002


@pytest.fixture(scope="module", params=["Level 1", "Level 2"])
def strip_sheets(request, duplex, tmp_path_factory):  # noqa: F811
    pymupdf = pytest.importorskip("pymupdf")
    from bim.plans import storey_plans
    from bim.sheets import sheet
    plan = next(p for p in storey_plans(duplex).values() if p.storey == request.param)
    d = tmp_path_factory.mktemp("strips")
    out = []
    for style in ("clean", "layers"):
        (d / f"{style}.pdf").write_bytes(pymupdf.open(stream=sheet(plan, style=style), filetype="svg").convert_to_pdf())
        out.append(d / f"{style}.pdf")
    return out


def test_layer_strips_join_into_the_clean_sheets_wall_pieces(strip_sheets):
    from bim.reader.walls import wall_pieces
    clean, layers = (wall_pieces(p) for p in strip_sheets)
    bad = []
    for c in clean:
        n = min(layers, key=lambda x: math.dist(x.centre, c.centre))
        if (math.dist(n.centre, c.centre) > PIECE_M or abs(n.length - c.length) > PIECE_M
                or abs(n.thick - c.thick) > PIECE_M):
            bad.append(f"piece at {c.centre}: {c.length:.3f} x {c.thick:.3f}, nearest {n.length:.3f} x {n.thick:.3f}")
    assert len(layers) == len(clean) and not bad, f"{len(layers)} pieces vs {len(clean)} clean:\n" + "\n".join(bad)
    assert sum(1 for p in layers if len(p.layers) >= 2) >= len(layers) // 2
    assert all(abs(sum(p.layers) - p.thick) <= PIECE_M for p in layers)


@pytest.mark.xfail(strict=True, reason=OPEN_2BB)
def test_a_window_is_read_from_its_frame_lines_in_the_gap():
    """2b-b: one window on its own: a wall line, a 1.2 m gap, two black frame lines in the wall's band across it."""
    pytest.importorskip("pymupdf")
    from bim.reader.walls import Piece, Sheet, opening_kind
    line = Piece((0.0, 0.0), (1.0, 0.0), 6.0, 0.3, False)
    frames = [((2.0, -0.05), (3.2, -0.05)), ((2.0, 0.05), (3.2, 0.05))]
    assert opening_kind(line, 2.0, 3.2, Sheet([], [], frames, [])) == "IfcWindow"
    assert opening_kind(line, 2.0, 3.2, Sheet([], [], [], [])) is None


@pytest.mark.xfail(strict=True, reason=OPEN_2BB)
def test_a_door_swing_is_a_quarter_circle_of_any_segment_count():
    """2b-b: a hinge, the open leaf's end, then the arc: points on a circle round the hinge, about 90 degrees."""
    pytest.importorskip("pymupdf")
    from bim.reader.openings import door_swing
    h = (10.0, 5.0)
    arc = [(h[0] + 0.8 * math.cos(math.radians(a)), h[1] + 0.8 * math.sin(math.radians(a))) for a in (90, 45, 0)]
    assert door_swing([h] + arc) == (h, arc[0], arc[-1])          # 2 arc segments
    assert door_swing([h] + [(h[0] + 0.8, h[1]), (h[0] + 0.8, h[1] + 0.8), (h[0], h[1] + 0.8)]) is None   # a box
