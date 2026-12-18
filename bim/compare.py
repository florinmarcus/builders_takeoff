"""The BIM comparer (design: architecture/design/bim.md, stage 1 step 2): what a drawing reader found on a sheet against the BIM model, object by object.

Everything is in sheet mm at 1:100 (10 mm per metre). Plain code, standard library only. Rules, fixed before the
first run (S3 `takeoff/bt-cloud/ifc-target/STAGE1-STEP2.md`):

- room: the found room shape that holds the model room's label point (else its centre); band by area, ours / model.
- wall: the share of the wall's axis that a found wall run runs beside, parallel (within 15 degrees) and within
  300 mm measured square to the run;
  band by that share.
- door, window: found when a found door arc lies within 1 m of its centre; else not found.

Bands by number (design: architecture/design/evals.md): |ratio - 1| within 10%, 25%, 50%, else over 50%; no match: not found.
Flow doc: architecture/design/bim.md.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

MM_PER_M = 10.0          # sheet mm per real metre at 1:100
NEAR_WALL_MM = 3.0       # 300 mm real
NEAR_DOOR_MM = 10.0      # 1 m real
PARALLEL_DEG = 15.0
STEP_MM = 0.5            # 50 mm real: axis sample spacing
BANDS = ("within 10%", "within 25%", "within 50%", "over 50%", "not found")

Pt = tuple[float, float]


@dataclass
class Obj:
    """One BIM model object on a sheet: GlobalId, IFC class, name, outline (sheet mm), area m2 (rooms) or None."""
    guid: str
    kind: str
    name: str
    outline: list[Pt]
    area_m2: float | None
    at: Pt | None = None     # a point inside it (a room's label); else the outline's centre


@dataclass
class Found:
    """What the readers found on one sheet: rooms (name or None, shape, area m2), wall runs, door arcs (points)."""
    rooms: list[tuple[str | None, list[Pt], float]] = field(default_factory=list)
    walls: list[tuple[Pt, Pt]] = field(default_factory=list)
    doors: list[Pt] = field(default_factory=list)


def band(ratio: float | None) -> str:
    if ratio is None:
        return "not found"
    d = abs(ratio - 1)
    for limit, name in ((0.10, "within 10%"), (0.25, "within 25%"), (0.50, "within 50%")):
        if d <= limit + 1e-9:
            return name
    return "over 50%"


def centre(poly: list[Pt]) -> Pt:
    return sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly)


def inside(pt: Pt, poly: list[Pt]) -> bool:
    x, y, hit = pt[0], pt[1], False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def wall_axis(outline: list[Pt]) -> tuple[tuple[Pt, Pt], float]:
    """((start, end), length m): the midline of the outline along its longest edge's direction."""
    best = max(zip(outline, outline[1:] + outline[:1]), key=lambda e: math.dist(*e))
    (ax, ay), (bx, by) = best
    ln = math.dist(best[0], best[1])
    ux, uy = (bx - ax) / ln, (by - ay) / ln
    along = [p[0] * ux + p[1] * uy for p in outline]
    across = [-p[0] * uy + p[1] * ux for p in outline]
    s0, s1, mid = min(along), max(along), (min(across) + max(across)) / 2

    def pt(s):
        return round(s * ux - mid * uy, 6) + 0.0, round(s * uy + mid * ux, 6) + 0.0
    return (pt(s0), pt(s1)), round((s1 - s0) / MM_PER_M, 6)


def _beside(p: Pt, a: Pt, b: Pt) -> float:
    """Distance from p to the run a-b measured square to it; infinite when p's foot falls beyond either end."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    ll = dx * dx + dy * dy
    if ll == 0:
        return math.inf
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / ll
    if t < 0 or t > 1:
        return math.inf
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))


def _angle(a: Pt, b: Pt) -> float:
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180


def covered_share(axis: tuple[Pt, Pt], runs: list[tuple[Pt, Pt]]) -> float:
    """Share of the axis (0-1) with a parallel run within NEAR_WALL_MM, sampled every STEP_MM."""
    a, b = axis
    ln = math.dist(a, b)
    if ln == 0:
        return 0.0
    ang = _angle(a, b)
    near = [r for r in runs if min(abs(_angle(*r) - ang), 180 - abs(_angle(*r) - ang)) <= PARALLEL_DEG]
    n = max(1, int(ln / STEP_MM))
    pts = [(a[0] + (b[0] - a[0]) * (i + 0.5) / n, a[1] + (b[1] - a[1]) * (i + 0.5) / n) for i in range(n)]
    return sum(1 for p in pts if any(_beside(p, *r) <= NEAR_WALL_MM for r in near)) / n


def compare(key: dict[str, list[Obj]], found: dict[str, Found]) -> list[dict]:
    """One row per key object, in key order: storey, guid, kind, name, ratio (or None), band."""
    rows = []
    for storey, objs in key.items():
        f = found.get(storey) or Found()
        for o in objs:
            ratio, b = None, None
            if o.kind == "IfcSpace":
                c = o.at or centre(o.outline)
                hit = [r for r in f.rooms if inside(c, r[1])]
                if hit and o.area_m2:
                    ratio = hit[0][2] / o.area_m2
            elif o.kind == "IfcWall":
                share = covered_share(wall_axis(o.outline)[0], f.walls)
                ratio = share if share > 0 else None
            else:
                c = centre(o.outline)
                b = "found" if any(math.dist(c, d) <= NEAR_DOOR_MM for d in f.doors) else "not found"
            rows.append({"storey": storey, "guid": o.guid, "kind": o.kind, "name": o.name, "ratio": ratio,
                         "band": b or band(ratio)})
    return rows


def summary(rows: list[dict]) -> dict[str, dict[str, int]]:
    """{kind: {objects, within 10%, within 25%, within 50% (cumulative), over 50%, not found, found}}."""
    out: dict[str, dict[str, int]] = {}
    for r in rows:
        s = out.setdefault(r["kind"], {"objects": 0, **{b: 0 for b in BANDS}})
        s["objects"] += 1
        if r["band"] == "found":
            s["found"] = s.get("found", 0) + 1
            continue
        s[r["band"]] += 1
    for s in out.values():
        s["within 25%"] += s["within 10%"]
        s["within 50%"] += s["within 25%"]
    return out
