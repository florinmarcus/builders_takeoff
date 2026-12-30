"""Signs, drawn inside one space, that a second space stands in it: a door that shuts where no wall is held, a door with the same space on
both sides, a flight of stairs in a room the sheet does not call one. And signs of a void in it: the word, or a crossed box. Plain geometry in
metres, no AI. A sign makes a question, never a wall and never a hole (design: architecture/design/bim-reader-job.md, "Signs of a second space").
"""
from __future__ import annotations

import math
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise

from bim.bimmodel import geometry as g
from bim.bimmodel.elements import Line, Pt
from bim.reader.job.doors import Host, Ink, Swing, point_on
from bim.reader.job.doors import candidates as doorways
from bim.reader.job.screens import Screen
from bim.reader.job.screens import candidates as crossing

PANE_M = 0.015                # a front drawn thinner than this is glass, or one line: a shower's screen, the edge of a bath
DEEP_M = 0.7                  # a space less deep than this behind its door is a wardrobe: clothes hang about 0.6 m deep
BESIDE_M = 0.15               # how far past a wall's face to look for the space there
GOING_M = (0.22, 0.4)         # a tread, front to back: the least and the most of Approved Document K, table 1.1
EVEN_M = 0.01                 # the treads of a flight are all alike
CROSS_M2 = 1.0                # a crossed box this small is a machine or a unit; a hole up to this size stays in the floor (measuring.md, holes)
VOID = re.compile(r"\bvoid\b", re.IGNORECASE)
GOINGS = 3                    # as many alike, one after the other, are a flight

DOOR = "a door shuts in a thin wall drawn across it, and no wall is held there"
SAME = "a door in a held wall has this same space on both sides"
STAIR = "a flight of stairs is drawn across it, and the sheet's name for it is not a stair's"
WORD = "the word void is printed in it"
CROSS = "a crossed box is drawn in it"

Space = Sequence[Sequence[Pt]]


@dataclass(frozen=True)
class Sign:
    space: str
    what: str
    at: Pt


def signs(spaces: Mapping[str, Space], stairs: frozenset[str], walls: Sequence[Host], drawn: Sequence[Line], found: Sequence[Swing], ink: Ink) -> list[Sign]:
    """Every sign in the spaces, each an outline and one round each thing standing free in it. `stairs`: those the sheet names as a stair;
    `walls`: the walls held."""
    fronts, out = {}, []
    for i, space in spaces.items():
        lines = crossing(space, drawn)
        if i not in stairs and (at := _flight(lines)):
            out.append(Sign(i, STAIR, at))
        for n, s in enumerate(lines):
            if s.thick >= PANE_M:
                fronts[f"{i} front {n}"] = i, _host(f"{i} front {n}", s)
    held = [c for c in doorways(walls, found, ink) if c.how == "swing" and c.broken]          # these have their wall
    for c in held:
        h = next(w for w in walls if w.id == c.wall)
        a, b = (_beside(h, c.middle, way, spaces) for way in (1, -1))
        if a is not None and a == b:
            out.append(Sign(a, SAME, point_on(h, c.middle)))
    taken = {s for c in held for s in c.curves}
    for c in doorways([h for _, h in fronts.values()], [s for s in found if s not in taken], ink):
        i, h = fronts[c.wall]
        if c.how == "swing" and c.broken and all(d >= DEEP_M for d in _depths(h, c.middle, spaces[i])):
            out.append(Sign(i, DOOR, point_on(h, c.middle)))
    return out


def ask(spaces: Mapping[str, Space], names: Mapping[str, Sequence[str]], walls: Sequence[Host], drawn: Sequence[Line], found: Sequence[Swing], ink: Ink,
        question: Callable[[str, str], str]) -> tuple[list[Sign], dict[str, str]]:
    """The signs in the spaces the sheet gives one room's name, each asked about, and the first question of each such space. No name, or two,
    is a question already. `question`: from its text and the space's id, its own id."""
    one = {i: names[i][0] for i in spaces if len(names[i]) == 1}
    got = [s for s in signs(spaces, frozenset(i for i, n in one.items() if "stair" in n.casefold()), walls, drawn, found, ink) if s.space in one]
    first: dict[str, str] = {}
    for s in got:
        first.setdefault(s.space, question(f"{s.space} ({one[s.space]}): {s.what}. Is there a second space in it?", s.space))
    return got, first


def voids(spaces: Mapping[str, Space], texts: Sequence[tuple[str, Pt]], drawn: Sequence[Line]) -> list[Sign]:
    """The spaces with a void printed or drawn in them, one sign each: the word `void`, or else a box of over 1 m2 with its two corner lines
    drawn. How large the void is, nobody says here."""
    out = {}
    for text, at in texts:
        if VOID.search(text) and (i := next((i for i, space in spaces.items() if g.point_in(at, space)), None)):
            out.setdefault(i, Sign(i, WORD, at))
    for a, b in crosses(drawn):
        ends = [g.midpoint(p, g.midpoint(p, g.midpoint(*s))) for s in (a, b) for p in s]          # a quarter of the way in: a corner may stand on a wall
        if i := next((i for i, space in spaces.items() if i not in out and all(g.point_in(p, space) for p in ends)), None):
            out[i] = Sign(i, CROSS, g.midpoint(*a))
    return list(out.values())


def crosses(drawn: Sequence[Line], least: float = CROSS_M2) -> list[tuple[Line, Line]]:
    """Two lines as long as each other that cross at their middles, each one whole line: the corner lines of a box over `least` m2. Dashes: `boxes.py`."""
    long = sorted(((g.midpoint(*s), g.length(s), s) for s in dict.fromkeys(drawn) if g.length(s) ** 2 / 2 > least), key=lambda x: x[0])
    out = []
    for n, (m, size, s) in enumerate(long):
        for o, other, t in long[n + 1:]:
            if o[0] - m[0] > EVEN_M:
                break
            if math.dist(m, o) <= EVEN_M and abs(size - other) <= 2 * EVEN_M and size * other / 2 * math.sin(math.radians(g.angle_between_deg(s, t))) > least:
                out.append((s, t))
    return out


def _host(i: str, s: Screen) -> Host:
    v = _left((s.start, s.end))

    def off(t: float) -> Line:
        return (s.start[0] + v[0] * t, s.start[1] + v[1] * t), (s.end[0] + v[0] * t, s.end[1] + v[1] * t)
    return Host(i, off(s.thick / 2), off(-s.thick / 2))


def _left(line: Line) -> Pt:
    d, n = g.sub(line[1], line[0]), g.length(line)
    return -d[1] / n, d[0] / n


def _depths(h: Host, along: float, space: Space) -> tuple[float, float]:
    """How far the space goes on from the middle of the door, straight ahead, on each side of the front."""
    p, v, far = point_on(h, along), _left(h.axis), 1000.0
    sides = [(q, loop[(k + 1) % len(loop)]) for loop in space for k, q in enumerate(loop)]

    def ahead(way: int) -> float:
        ray = p, (p[0] + v[0] * way * far, p[1] + v[1] * way * far)
        return min((math.dist(p, x) for s in sides if (x := g.crossing_point(ray, s))), default=0.0)
    return ahead(1), ahead(-1)


def _beside(h: Host, along: float, way: int, spaces: Mapping[str, Space]) -> str | None:
    p, v = point_on(h, along), _left(h.axis)
    off = way * (g.distance_to_line(h.face_a[0], h.face_b) / 2 + BESIDE_M)
    return next((i for i, space in spaces.items() if g.point_in((p[0] + v[0] * off, p[1] + v[1] * off), space)), None)


def _flight(lines: Sequence[Screen]) -> Pt | None:
    """The middle of a flight: lines from side to side, one after the other a going apart, all alike. Lines as far apart the other way too
    are a floor of tiles."""
    runs = []
    for first in lines:
        base = first.start, first.end
        v = _left(base)
        mid = [(g.dot(g.sub(m, base[0]), v), m) for s in lines if g.angle_between_deg(base, (s.start, s.end)) <= 1
               for m in [g.midpoint(s.start, s.end)]]
        mid.sort()
        steps = [q[0] - p[0] for p, q in pairwise(mid)]
        for k in range(len(steps) - GOINGS + 1):
            run = steps[k:k + GOINGS]
            if GOING_M[0] - EVEN_M <= min(run) and max(run) <= GOING_M[1] + EVEN_M and max(run) - min(run) <= EVEN_M:
                runs.append((base, mid[k + GOINGS // 2][1]))
                break
    if not runs or any(g.angle_between_deg(runs[0][0], r) > 45 for r, _ in runs):
        return None
    return runs[0][1]


__all__ = ["CROSS", "DOOR", "SAME", "STAIR", "VOID", "WORD", "Sign", "ask", "crosses", "signs", "voids"]
