"""Walls of one storey, read from its plan sheet (ADR 0094, increment 1). Plain code, no model.

Method (architecture/design/bim-reader.md, fixed before the first run):
1. Scale from the sheet's own text (`extract.vectors.scale_of`).
2. Every black-filled path (poche: architects fill cut walls only), split into its closed shapes.
3. Each shape: its minimum-area rectangle; a wall piece when the shape fills at least 80% of it and it is 60 to
   600 mm thick.
4. One path is one wall object: its pieces on one line (parallel within 1 degree, midlines within 10 mm, thickness
   within 10 mm) join across the openings between them; a square piece takes the line it sits on. Pieces of one path
   on another line make another wall. The path's other shapes (a mitred corner's triangle, a strip of wall between
   two windows: not wall pieces by step 3) stretch the wall whose band holds all their corners (within half its
   thickness and 10 mm of its line); never a wall of another path.
5. The building is the largest group of walls within 1.5 m of each other; walls away from it (a scale bar) are
   dropped, and so is a wall shorter than 0.5 m.
Frame: metres on the sheet, origin its top-left corner, y down.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

from extract.vectors import scale_of

MM_PER_PT = 25.4 / 72
BLACK = 0.05               # every colour channel under this: black
FILL_MIN = 0.80            # shape area / its rectangle's area, for a wall piece
THICK_M = (0.06, 0.60)     # wall piece thickness range
PARALLEL_DEG = 1.0
LINE_M = 0.010             # midlines this close are one line
SAME_THICK_M = 0.010
SQUARE = 1.2               # long / short under this: a square piece, no direction of its own
NEAR_M = 1.5               # walls this close are one building
MIN_LEN_M = 0.5

Pt = tuple[float, float]


@dataclass(frozen=True)
class Wall:
    storey: str
    start: Pt                # metres on the sheet
    end: Pt
    thickness: float         # metres
    cover: tuple[tuple[float, float], ...] = field(default=(), compare=False, repr=False)
    # the stretches of its axis its shapes cover, metres from `start` (the gaps between them are openings)

    def as_dict(self) -> dict:
        return {"storey": self.storey, "start": list(self.start), "end": list(self.end),
                "thickness": self.thickness, "length": round(math.dist(self.start, self.end), 4)}


@dataclass
class Piece:
    centre: Pt
    u: Pt                    # unit vector along the long side (any, for a square)
    length: float
    thick: float
    square: bool


def shapes(drawing: dict) -> list[list[Pt]]:
    """The closed shapes of one drawing, in PDF points."""
    out, cur = [], []
    for it in drawing["items"]:
        if it[0] == "re":
            r = it[1]
            out.append([(r.x0, r.y0), (r.x1, r.y0), (r.x1, r.y1), (r.x0, r.y1)])
        elif it[0] == "qu":
            q = it[1]
            out.append([(q.ul.x, q.ul.y), (q.ur.x, q.ur.y), (q.lr.x, q.lr.y), (q.ll.x, q.ll.y)])
        elif it[0] in ("l", "c"):
            a, b = (it[1].x, it[1].y), (it[-1].x, it[-1].y)
            if cur and math.dist(cur[-1], a) > 1e-3:
                out.append(cur)
                cur = []
            if not cur:
                cur = [a]
            cur.append(b)
    if cur:
        out.append(cur)
    return [s[:-1] if len(s) > 3 and math.dist(s[0], s[-1]) < 1e-3 else s for s in out if len(s) >= 3]


def _area(p: list[Pt]) -> float:
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(p, p[1:] + p[:1]))) / 2


def piece(shape: list[Pt], m_per_unit: float) -> Piece | None:
    """The shape's minimum-area rectangle as a wall piece, or None when it is not one."""
    best = None
    for (ax, ay), (bx, by) in zip(shape, shape[1:] + shape[:1]):
        n = math.hypot(bx - ax, by - ay)
        if n < 1e-9:
            continue
        u = ((bx - ax) / n, (by - ay) / n)
        s = [x * u[0] + y * u[1] for x, y in shape]
        t = [-x * u[1] + y * u[0] for x, y in shape]
        area = (max(s) - min(s)) * (max(t) - min(t))
        if best is None or area < best[0] - 1e-12:
            best = (area, u, min(s), max(s), min(t), max(t))
    if best is None or best[0] <= 0:
        return None
    area, u, s0, s1, t0, t1 = best
    if _area(shape) / area < FILL_MIN:
        return None
    if s1 - s0 < t1 - t0:
        u, s0, s1, t0, t1 = (-u[1], u[0]), t0, t1, -s1, -s0
    sm, tm = (s0 + s1) / 2, (t0 + t1) / 2
    centre = (sm * u[0] - tm * u[1], sm * u[1] + tm * u[0])
    length, thick = (s1 - s0) * m_per_unit, (t1 - t0) * m_per_unit
    if not THICK_M[0] <= thick <= THICK_M[1]:
        return None
    if u[0] < -1e-9 or (abs(u[0]) <= 1e-9 and u[1] < 0):
        u = (-u[0], -u[1])
    return Piece((centre[0] * m_per_unit, centre[1] * m_per_unit), u, length, thick, length / thick < SQUARE)


def _on_line(p: Piece, line: Piece) -> bool:
    off = abs(-(p.centre[0] - line.centre[0]) * line.u[1] + (p.centre[1] - line.centre[1]) * line.u[0])
    if off > LINE_M or abs(p.thick - line.thick) > SAME_THICK_M:
        return False
    if p.square:
        return True
    cross = abs(p.u[0] * line.u[1] - p.u[1] * line.u[0])
    return math.degrees(math.asin(min(1.0, cross))) <= PARALLEL_DEG


def _wall(group: list[tuple[Piece, list[Pt]]], extra: list[list[Pt]], storey: str) -> Wall:
    """One wall from its pieces on one line, stretched over the path's other shapes inside its band (`extra`)."""
    line = max((p for p, _ in group), key=lambda p: (not p.square, p.length))
    u, c = line.u, line.centre
    spans = []
    for shape in [sh for _, sh in group] + extra:
        s = [(x - c[0]) * u[0] + (y - c[1]) * u[1] for x, y in shape]
        spans.append((min(s), max(s)))
    lo, hi = min(a for a, _ in spans), max(b for _, b in spans)
    a = (round(c[0] + lo * u[0], 4), round(c[1] + lo * u[1], 4))
    b = (round(c[0] + hi * u[0], 4), round(c[1] + hi * u[1], 4))
    merged: list[list[float]] = []
    for s0, s1 in sorted(spans):
        if merged and s0 <= merged[-1][1] + 1e-4:
            merged[-1][1] = max(merged[-1][1], s1)
        else:
            merged.append([s0, s1])
    cover = tuple((round(s0 - lo, 4), round(s1 - lo, 4)) for s0, s1 in merged)
    return Wall(storey, a, b, round(sum(p.thick for p, _ in group) / len(group), 4), cover)


def _in_band(shape: list[Pt], line: Piece) -> float | None:
    """The largest offset of the shape's corners from the line, when all lie inside its band; else None."""
    off = max(abs(-(x - line.centre[0]) * line.u[1] + (y - line.centre[1]) * line.u[0]) for x, y in shape)
    return off if off <= line.thick / 2 + LINE_M else None


def walls_of(paths: list[tuple[list[tuple[Piece, list[Pt]]], list[list[Pt]]]], storey: str) -> list[Wall]:
    """Step 4: per path, its pieces on one line make one wall. The path's other shapes, and any group of its pieces
    lying wholly inside a longer wall's band (a mitred corner's triangle, a strip of wall between two windows), stretch
    that wall instead of making their own."""
    out = []
    for pieces, others in paths:
        groups = []                       # [pieces with shapes, extra shapes]
        left = sorted(pieces, key=lambda ps: (ps[0].square, -ps[0].length))
        while left:
            line = left[0][0]
            group = [ps for ps in left if ps[0] is line or _on_line(ps[0], line)]
            left = [ps for ps in left if ps not in group]
            groups.append([group, []])

        def main(g):
            return max((ps[0] for ps in g[0]), key=lambda p: (not p.square, p.length))

        def length(g):
            return sum(ps[0].length for ps in g[0])
        for g in sorted(groups, key=length):
            hosts = []
            for i, h in enumerate(groups):
                if h is g or not h[0] or length(h) <= length(g):
                    continue
                offs = [_in_band(ps[1], main(h)) for ps in g[0]]
                if all(o is not None for o in offs):
                    hosts.append((max(offs), i, h))
            if hosts:
                host = min(hosts, key=lambda x: x[:2])[2]
                host[1] += [ps[1] for ps in g[0]] + g[1]
                g[0], g[1] = [], []
        groups = [g for g in groups if g[0]]
        for shape in others:
            fits = [(off, i) for i, g in enumerate(groups) if (off := _in_band(shape, main(g))) is not None]
            if fits:
                groups[min(fits)[1]][1].append(shape)
        out += [_wall(g[0], g[1], storey) for g in groups]
    return out


def _dist(a: Wall, b: Wall) -> float:
    def seg(p, s, e):
        dx, dy = e[0] - s[0], e[1] - s[1]
        ll = dx * dx + dy * dy
        t = 0.0 if ll == 0 else max(0.0, min(1.0, ((p[0] - s[0]) * dx + (p[1] - s[1]) * dy) / ll))
        return math.dist(p, (s[0] + t * dx, s[1] + t * dy))
    return min(seg(a.start, b.start, b.end), seg(a.end, b.start, b.end), seg(b.start, a.start, a.end),
               seg(b.end, a.start, a.end))


def building(walls: list[Wall]) -> list[Wall]:
    """Step 5: the largest group of walls within NEAR_M of each other (by total length), walls of MIN_LEN_M or more."""
    groups: list[list[Wall]] = []
    for w in walls:
        near = [g for g in groups if any(_dist(w, x) <= NEAR_M for x in g)]
        merged = [w] + [x for g in near for x in g]
        groups = [g for g in groups if g not in near] + [merged]
    if not groups:
        return []
    best = max(groups, key=lambda g: sum(math.dist(x.start, x.end) for x in g))
    return sorted((w for w in best if math.dist(w.start, w.end) >= MIN_LEN_M),
                  key=lambda w: (w.start, w.end))


def read_walls(pdf: Path, storey: str, page: int = 0) -> list[Wall]:
    """The cut walls of one storey's plan sheet. Refuses a sheet with no printed scale (rule 4: never guess)."""
    pg = pymupdf.open(str(pdf))[page]
    scale, how = scale_of([ln for ln in pg.get_text().splitlines() if ln.strip()])
    if not scale:
        raise ValueError(f"no printed scale on the sheet ({how})")
    m_per_unit = MM_PER_PT * scale / 1000.0
    paths = []
    for d in pg.get_drawings():
        fill = d.get("fill")
        if d["type"] in ("f", "fs") and fill and len(fill) >= 3 and max(fill) < BLACK:
            pieces, others = [], []
            for sh in shapes(d):
                p = piece(sh, m_per_unit)
                metres = [(x * m_per_unit, y * m_per_unit) for x, y in sh]
                if p:
                    pieces.append((p, metres))
                else:
                    others.append(metres)
            if pieces:
                paths.append((pieces, others))
    return building(walls_of(paths, storey))
