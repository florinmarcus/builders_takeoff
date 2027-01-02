"""One wall measured on the page's own drawn lines: a trace, a strip or a pier (design: architecture/design/reader-walls.md).
Paper mm on the sheet as displayed. Needs PyMuPDF."""
from __future__ import annotations

import math
from pathlib import Path

import pymupdf

from bim.bimmodel import geometry as g
from bim.bimmodel.rules import JOIN_M
from bim.reader.floor.texts import displayed
from bim.reader.job.faces import faces
from bim.reader.job.hatched import hatched
from bim.reader.job.meets import IN_LINE_DEG, meet, no_meeting
from bim.reader.sheet_vectors import read_vectors

FACE_MM = 1.2                   # a pier's side snaps to a drawn line this close on paper
END_MM = 1.6                    # a traced end snaps to a line drawn across it this close
BESIDE_MM = 0.4
ACROSS_DEG = 30                 # a wall ends at a held wall's side that crosses it by more than this; along a flatter one it would run on and on


class Lines:
    """The page's own drawn lines, paper mm on the sheet as displayed."""

    def __init__(self, plan: Path):
        page = pymupdf.open(plan)[0]
        show, vec = displayed(page), read_vectors(plan, 0)
        self.all = [(show(s.a), show(s.b)) for s in vec.segments] + [
            (show(p), show(q)) for o in vec.outlines for p, q in zip(o.corners, o.corners[1:] + o.corners[:1],
                                                                      strict=True)]
        self.all = [s for s in self.all if math.dist(*s) > 0.05]

    def along(self, face, reach, share):
        """The drawn line that runs along the face, nearest first: offset (left of the face is above 0) and line."""
        n = math.dist(*face)
        u = ((face[1][0] - face[0][0]) / n, (face[1][1] - face[0][1]) / n)
        groups: dict[float, list] = {}
        for a, b in self.all:
            if g.angle_between_deg(face, (a, b)) > 1.5:
                continue
            s = sorted((g.dot(g.sub(p, face[0]), u), g.cross(u, g.sub(p, face[0]))) for p in (a, b))
            over = min(s[1][0], n) - max(s[0][0], 0)
            off = (s[0][1] + s[1][1]) / 2
            if over > 0 and abs(off) <= reach:
                key = next((k for k in groups if abs(k - off) < 0.08), off)
                groups.setdefault(key, []).append((over, a, b))
        out = []
        for off, segs in groups.items():
            if sum(o for o, _, _ in segs) >= share * n:
                out.append((off, fitted([p for _, a, b in segs for p in (a, b)], face[0], u)))
        return sorted(out, key=lambda o: abs(o[0]))

    def across(self, face_a, face_b, at, reach):
        """Where a line drawn across the wall near `at` (a point on its middle) cuts its two faces."""
        best = None
        for a, b in self.all:
            if g.angle_between_deg(face_a, (a, b)) < 30:
                continue
            pa, pb = meet(face_a, (a, b)), meet(face_b, (a, b))
            mid = g.midpoint(pa, pb)
            lo, hi = sorted((g.dot(g.sub(p, a), g.sub(b, a)) / math.dist(a, b)) for p in (pa, pb))
            leans = g.angle_between_deg(face_a, (a, b)) < 85
            touches = min(hi, math.dist(a, b) + BESIDE_MM) - max(lo, -BESIDE_MM) > 0
            d = math.dist(mid, at)
            if touches and d <= reach and (best is None or (leans, d) < best[0]):
                best = ((leans, d), pa, pb)                  # a line square across before a hatch line
        return best and best[1:]


def fitted(pts, at, u):
    """The straight line that lies best through the ends of a face's pieces: a piece that leans a little does not turn
    the whole face."""
    st = [(g.dot(g.sub(p, at), u), g.cross(u, g.sub(p, at))) for p in pts]
    ms, mt = sum(s for s, _ in st) / len(st), sum(t for _, t in st) / len(st)
    lean = sum((s - ms) * (t - mt) for s, t in st) / sum((s - ms) ** 2 for s, _ in st)

    def on(s):
        t = mt + lean * (s - ms)
        return (at[0] + u[0] * s - u[1] * t, at[1] + u[1] * s + u[0] * t)
    return on(min(s for s, _ in st)), on(max(s for s, _ in st))


def stem(i: str) -> str:
    """The found or traced wall a part came from: T3.2/1 is of T3."""
    return i.split("/")[0].split(".")[0]


def rough(t):
    """A trace's two faces in paper mm, face b running as face a does."""
    a, b = [((f[0] / 10, f[1] / 10), (f[2] / 10, f[3] / 10)) for f in (t["face_a"], t["face_b"])]
    return a, (b[1], b[0]) if g.dot(g.sub(a[1], a[0]), g.sub(b[1], b[0])) < 0 else b


def traced(t, lines: Lines, bodies, scale):
    """The traced wall measured on drawn lines, as walls end to end where a face steps (W1.239): each face on one line, each
    end on the line drawn across there, or on the face of a wall held that it runs up to. Says what it could not find, and which face, a or b, is only
    the edge of its hatch (W1.394)."""
    a, b = rough(t)
    walls, edge = faces(a, b, lines.all, scale), None
    if not walls:
        if (one := hatched(a, b, lines.all, scale)) is None:
            return None, "no drawn line along a face", None
        walls, edge = [one.faces], "ab"[one.edge]
    loose = 0
    for i, at in ((0, 0), (-1, 1)):
        la, lb = walls[i]
        mid = g.midpoint(la[at], lb[at])
        cut = lines.across(la, lb, mid, END_MM)
        for body, *near in at_faces(la, lb, mid, bodies):     # up to a wall held, or into it: stop at its face
            # W1.367: a slanted wall that reaches a held one ends along its side: a line drawn square across it just before is a window's end, or a door's
            if cut is None or g.point_in(g.midpoint(*cut), [body]) or IN_LINE_DEG < g.angle_between_deg(la, near) < 90 - IN_LINE_DEG:
                cut = tuple(near)
        done = cut and tuple((c, f[1]) if at == 0 else (f[0], c) for f, c in zip((la, lb), cut, strict=True))
        if done and min(map(g.length, done)) * scale / 1000 > JOIN_M:
            walls[i] = done
        else:                                                 # W1.336: nor is a wall shorter than the reach cut to nothing at its other end
            loose += 1
    return walls, "" if not loose else f"{loose} end(s) as traced: no line drawn across there", edge


def at_faces(la, lb, mid, bodies):
    """Where a wall's two faces, run on or cut short, meet a side of a held wall near `mid`, the middle of its end."""
    for body in bodies:
        for k, p in enumerate(body):
            q = body[(k + 1) % len(body)]
            if g.angle_between_deg(la, (p, q)) > ACROSS_DEG and not no_meeting(lb, (p, q)):
                pa, pb = meet(la, (p, q)), meet(lb, (p, q))
                if g.distance_to_segment(g.midpoint(pa, pb), (p, q)) < 0.2 and math.dist(g.midpoint(pa, pb), mid) <= END_MM:
                    yield body, pa, pb


def square_cut(a, b, bodies):
    """A strip that runs into a wall held stops at that wall's side, both faces at one line. At a side that
    runs nearly its own way it is not cut: the end stays where it is drawn (W1.581)."""
    for body in bodies:
        for at in (0, 1):
            hits = []
            sides = [s for s in zip(body, body[1:] + body[:1], strict=True) if all(g.angle_between_deg(f, s) > ACROSS_DEG for f in (a, b))]
            for face in (a, b):
                x, y = face[at], face[1 - at]
                if g.point_in(x, [body]):
                    hits += [(math.dist(c, y), s) for s in sides if (c := g.crossing_point((x, y), s))]
            if hits:
                side = min(hits)[1]
                a, b = [(meet(f, side), f[1]) if at == 0 else (f[0], meet(f, side)) for f in (a, b)]
    return a, b


def boxed(box, lines: Lines, bodies):
    """A traced pier's sides, each on the drawn line nearest to it; a side at a wall held runs just into that wall."""
    x0, y0, x1, y1 = min(box[0], box[2]), min(box[1], box[3]), max(box[0], box[2]), max(box[1], box[3])
    sides = [((x0, y0), (x0, y1)), ((x1, y0), (x1, y1)), ((x0, y0), (x1, y0)), ((x0, y1), (x1, y1))]
    at = []
    for n, s in enumerate(sides):
        c = 0 if n < 2 else 1
        near = lines.along(s, FACE_MM, 0.25)
        v = g.midpoint(*near[0][1])[c] if near else s[0][c]
        mid, way = [(x0 + x1) / 2, (y0 + y1) / 2], -1 if n in (0, 2) else 1
        into = [v]
        # each from the same place: many short pieces side by side do not push it on and on (W1.383)
        for body in bodies:
            for out in (0.0, 0.4, 0.8, 1.2, 1.6):
                probe = list(mid)
                probe[c] = v + out * way
                if g.point_in(tuple(probe), [body]):
                    into.append(probe[c] + 0.1 * way)                     # clear of a face that leans a little
                    break
        at.append(min(into[1:] or into, key=lambda x: x * way))
    return ((at[0], at[2]), (at[1], at[2]), (at[1], at[3]), (at[0], at[3]))


__all__ = ["END_MM", "Lines", "at_faces", "boxed", "rough", "square_cut", "stem", "traced"]
