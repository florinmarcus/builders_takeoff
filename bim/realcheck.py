"""The BIM reader on a real plan sheet against the firm's BIM model (W1.151; manager, 16 Dec). Plain code.

Inputs never in git (firm files): the BIM model (IFC file), the plan sheet (PDF), and a registration that maps the
sheet to the model (`{"summary": {"registration": {"matrix": [[a, b, c], [d, e, f]]}}}`: paper mm -> model metres;
W1.146 fits it from room centroids). Frame for the comparison: model metres.

- Walls: each IfcWall of the storey the 1.2 m cut passes through; its band = the share of its axis a read wall covers
  (`bim.compare.covered_share`: parallel, within 300 mm).
- False reads: read walls whose middle lies more than 300 mm from every wall, curtain wall and column axis.
- Doors, windows: each of the storey; found when a read opening of that kind lies within 1 m.
- Partitions (W1.151): the walls whose type name starts with a given prefix; one is found when a read wall lies on
  it with both ends within END_M (after the centre-line rule on the model's walls) and its thickness within THICK_M.

    python -m bim.realcheck IFC PDF REGISTRATION --storey 03 [--out OUT.json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element
import ifcopenshell.util.placement
import ifcopenshell.util.unit

from bim.compare import BANDS, _beside, band, covered_share, wall_axis
from bim.plans import CUT_M, outline
from bim.reader.openings import read_openings
from bim.reader.walls import read_walls

END_M, THICK_M, NEAR_M = 0.050, 0.010, 0.300
X = 10.0   # bim.compare works in sheet mm at 1:100: model metres x 10


def to_model(matrix: list[list[float]], p: tuple[float, float]) -> tuple[float, float]:
    """Sheet metres (1:100: paper mm / 10) to model metres."""
    x, y = p[0] * 10, p[1] * 10
    return (matrix[0][0] * x + matrix[0][1] * y + matrix[0][2], matrix[1][0] * x + matrix[1][1] * y + matrix[1][2])


def _rect(pts):
    """(length, thickness, (end a, end b)) of the minimum-area rectangle, midline along the long side (metres)."""
    best = None
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        n = math.hypot(bx - ax, by - ay)
        if n < 1e-12:
            continue
        u = ((bx - ax) / n, (by - ay) / n)
        s = [x * u[0] + y * u[1] for x, y in pts]
        t = [-x * u[1] + y * u[0] for x, y in pts]
        area = (max(s) - min(s)) * (max(t) - min(t))
        if best is None or area < best[0]:
            best = (area, u, min(s), max(s), min(t), max(t))
    _, u, s0, s1, t0, t1 = best
    if s1 - s0 < t1 - t0:
        u, s0, s1, t0, t1 = (-u[1], u[0]), t0, t1, -s1, -s0
    m = (t0 + t1) / 2
    end = lambda s: (s * u[0] - m * u[1], s * u[1] + m * u[0])  # noqa: E731
    return s1 - s0, t1 - t0, (end(s0), end(s1))


def _junctions(walls: list[dict]) -> list[dict]:
    """The centre-line rule (bim-reader.md 2b-a) on model walls: an end at a junction moves to where midlines cross."""
    def unit(w):
        (a, b) = w["ends"]
        n = math.dist(a, b)
        return ((b[0] - a[0]) / n, (b[1] - a[1]) / n)
    out = []
    for w in walls:
        u = unit(w)
        ends = []
        for e in w["ends"]:
            best = None
            for o in walls:
                if o is w:
                    continue
                v = unit(o)
                cross = u[0] * v[1] - u[1] * v[0]
                if abs(cross) <= math.sin(math.radians(30)):
                    continue
                ext = o["thickness"] / 2 + 0.02
                a = (o["ends"][0][0] - v[0] * ext, o["ends"][0][1] - v[1] * ext)
                b = (o["ends"][1][0] + v[0] * ext, o["ends"][1][1] + v[1] * ext)
                d = _beside_or_end(e, a, b)
                if d <= (w["thickness"] + o["thickness"]) / 2 + 0.02 and (best is None or d < best[0]):
                    p0 = w["ends"][0]
                    s = ((o["ends"][0][0] - p0[0]) * v[1] - (o["ends"][0][1] - p0[1]) * v[0]) / cross
                    best = (d, (p0[0] + s * u[0], p0[1] + s * u[1]))
            ends.append(best[1] if best else e)
        out.append(dict(w, ends=tuple(ends)))
    return out


def _beside_or_end(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    ll = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / ll))
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))


def model_walls(model: ifcopenshell.file, storey_prefix: str) -> list[dict]:
    """The storey's IfcWall the 1.2 m cut passes through: guid, type name, axis ends and thickness (model metres)."""
    storey = next(s for s in model.by_type("IfcBuildingStorey") if (s.Name or "").startswith(storey_prefix))
    cut = float(storey.Elevation) * ifcopenshell.util.unit.calculate_unit_scale(model) + CUT_M
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    out = []
    for w in ifcopenshell.util.element.get_decomposition(storey):
        if not w.is_a("IfcWall"):
            continue
        got = outline(model, w.GlobalId, settings)
        if not got or len(got[0]) < 3 or not got[1] <= cut <= got[2]:
            continue
        length, thick, ends = _rect(got[0])
        name = w.Name or ""
        out.append({"guid": w.GlobalId, "type": name.split(":")[1].strip() if ":" in name else name,
                    "ends": ends, "thickness": thick, "length": length})
    return out


def check(ifc: Path, pdf: Path, registration: Path, storey: str, partitions: str = "I.PT") -> dict:
    model = ifcopenshell.open(str(ifc))
    matrix = json.loads(Path(registration).read_text())["summary"]["registration"]["matrix"]
    walls = read_walls(pdf, storey)
    ops = read_openings(pdf, walls)
    read = [(to_model(matrix, w.start), to_model(matrix, w.end), w.thickness) for w in walls]
    runs = [((a[0] * X, a[1] * X), (b[0] * X, b[1] * X)) for a, b, _ in read]
    key = model_walls(model, storey)
    rows = []
    for k in key:
        share = covered_share(((k["ends"][0][0] * X, k["ends"][0][1] * X), (k["ends"][1][0] * X, k["ends"][1][1] * X)),
                              runs)
        rows.append({"type": k["type"], "length_m": k["length"], "band": band(share if share > 0 else None),
                     "share": share})
    summary = {"objects": len(rows), "length_m": round(sum(r["length_m"] for r in rows), 1),
               "length covered m": round(sum(r["length_m"] * r["share"] for r in rows), 1)}
    for b in BANDS:
        summary[b] = sum(1 for r in rows if r["band"] == b)
    summary["within 25%"] += summary["within 10%"]
    summary["within 50%"] += summary["within 25%"]
    # false reads: read walls far from every model axis (walls, curtain walls, columns)
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    storey_e = next(s for s in model.by_type("IfcBuildingStorey") if (s.Name or "").startswith(storey))
    axes = []
    for e in ifcopenshell.util.element.get_decomposition(storey_e):
        if e.is_a("IfcWall") or e.is_a("IfcCurtainWall") or e.is_a("IfcColumn"):
            got = outline(model, e.GlobalId, settings)
            if got and len(got[0]) >= 3:
                axes.append(wall_axis([(x * X, y * X) for x, y in got[0]])[0])
    false = [round(math.dist(a, b), 3) for a, b, _ in read
             if not any(_beside(((a[0] + b[0]) / 2 * X, (a[1] + b[1]) / 2 * X), p, q) <= NEAR_M * X for p, q in axes)]
    # doors and windows
    sc = ifcopenshell.util.unit.calculate_unit_scale(model)
    openings = {}
    for cls in ("IfcDoor", "IfcWindow"):
        objs = [e for e in ifcopenshell.util.element.get_decomposition(storey_e) if e.is_a(cls)]
        found = 0
        for e in objs:
            p = ifcopenshell.util.placement.get_local_placement(e.ObjectPlacement)[:2, 3] * sc
            found += any(o.kind == cls and math.dist(to_model(matrix, o.centre), p) <= 1.0 for o in ops)
        openings[cls] = {"model": len(objs), "found": found, "read": sum(1 for o in ops if o.kind == cls)}
    # partitions
    centred = _junctions(key)
    parts = [k for k in centred if k["type"].startswith(partitions)]
    pfound = 0
    for k in parts:
        for a, b, t in read:
            e = min(max(math.dist(a, k["ends"][0]), math.dist(b, k["ends"][1])),
                    max(math.dist(a, k["ends"][1]), math.dist(b, k["ends"][0])))
            if e <= END_M and abs(t - k["thickness"]) <= THICK_M:
                pfound += 1
                break
    return {"walls": summary, "read_walls": len(read),
            "read_wall_length_m": round(sum(math.dist(a, b) for a, b, _ in read), 1),
            "false_reads": len(false), "false_reads_over_1m": sum(1 for x in false if x > 1.0),
            "false_read_lengths_m": sorted(false), "openings": openings,
            "partitions": {"prefix": partitions, "model": len(parts), "found": pfound,
                           "ids_sha256": hashlib.sha256("\n".join(sorted(k["guid"] for k in parts)).encode())
                           .hexdigest()[:16]}}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m bim.realcheck", description=__doc__.split("\n")[0])
    ap.add_argument("ifc", type=Path)
    ap.add_argument("pdf", type=Path)
    ap.add_argument("registration", type=Path)
    ap.add_argument("--storey", default="03")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    res = check(a.ifc, a.pdf, a.registration, a.storey)
    text = json.dumps(res, indent=1)
    if a.out:
        a.out.write_text(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
